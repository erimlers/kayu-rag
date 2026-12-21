"""ADIM 4 - CEVAPLAMA: Bulunan maddeleri Gemini'ye verip kaynaklı cevap yazdırır.

  1. soruyu_cevir  : "kaç gün gelmezsem kalırım" -> "derslere devam zorunluluğu" (resmi dil)
  2. madde_ara     : 3. adımdaki arama
  3. cevap_yaz     : Gemini yalnızca bu maddelere bakarak yazar, dayandığı cümleyi alıntılar
  4. kaniti_bul    : alıntı maddede gerçekten var mı? Sayfa numarasını da kod bulur

Çalıştır:  python3 asistan/cevapla.py "kaç gün okula gelmezsem kalırım"
"""
import difflib
import json
import logging
import os
import re
import sys
import threading
import time
from functools import lru_cache

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from ara import kucult, madde_ara
from parcala import BELGE_ADLARI, KOK

# Ücretsiz kota model başına dakikada 15 istek. İki iş iki ayrı modelde olunca kota iki katına çıkar.
# Listedeki ilk model yanıt vermezse ikincisi denenir.
CEVIRI_MODELLERI = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
YAZAR_MODELLERI = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]
BULUNAMADI = "Bu konu hakkında Kayseri Üniversitesi yönetmelik ve yönergelerinde bir bilgi bulamadım."


KILIT = threading.Lock()
log = logging.getLogger("uvicorn.error")


class GeminiHatasi(Exception):
    """Gemini'ye ulaşılamadı. Sessizce yutulmaz; kullanıcıya 'cevap yok' değil 'servis hatası' denir."""


# ---------- Gemini ile konuşma ----------
@lru_cache(maxsize=1)
def _istemci_kur() -> genai.Client:
    load_dotenv(KOK / ".env", override=True)
    anahtar = os.getenv("GEMINI_API_KEY", "").strip()
    if not anahtar or "your_gemini" in anahtar:
        raise GeminiHatasi("GEMINI_API_KEY tanımlı değil (.env dosyasına ekle).")
    return genai.Client(api_key=anahtar, http_options={"timeout": 30000})


def istemci() -> genai.Client:
    with KILIT:                # iki soru aynı anda gelirse iki bağlantı kurulmasın
        return _istemci_kur()


def tek_istek(model: str, talimat: str, icerik: str, sema: type[BaseModel]) -> BaseModel:
    """sema: cevabın hangi alanlardan oluşacağı. Gemini serbest metin yerine bu kalıbı doldurur."""
    yanit = istemci().models.generate_content(model=model, contents=icerik, config=types.GenerateContentConfig(
        system_instruction=talimat, temperature=0, response_mime_type="application/json", response_schema=sema))
    return sema.model_validate_json(yanit.text or "")


def gemini_sor(modeller: list[str], talimat: str, icerik: str, sema: type[BaseModel]) -> BaseModel:
    """Modelleri sırayla dener. Hiçbiri yanıt vermezse GeminiHatasi verir."""
    son_hata = None
    for deneme in range(2):
        for model in modeller:
            try:
                return tek_istek(model, talimat, icerik, sema)
            except GeminiHatasi:
                raise
            except Exception as hata:          # kota, zaman aşımı, bozuk JSON: sıradaki modeli dene
                log.warning("%s yanıt vermedi: %s", model, str(hata)[:120])
                son_hata = hata
        if deneme == 0:
            time.sleep(2)
    raise GeminiHatasi(str(son_hata)[:300])


# ---------- 1. Soruyu resmi dile çevir ----------
class CevrilmisSoru(BaseModel):
    tam_soru: str
    resmi_sorular: list[str]


CEVIRI_TALIMATI = f"""Bir üniversitenin mevzuat arama motoruna yardım ediyorsun. Soruyu CEVAPLAMA, yalnızca aranabilir hale getir.

tam_soru: Öğrencinin son mesajının tek başına anlaşılır hali. Önceki konuşmaya gönderme yapıyorsa ("peki doktorada?") konuyu oradan tamamla. Zaten anlaşılırsa yalnızca yazım hatalarını düzelt.
resmi_sorular: Aynı sorunun yönetmelik diliyle yazılmış 2 farklı, kısa arama ifadesi. Günlük sözcüklerin resmi karşılığını kullan (hoca: öğretim elemanı, okulu bırakmak: kayıt sildirme, mezun olurken gereken ortalama: mezuniyet derecesi).
Kısaltmalar: MYP = Mikro Yeterlilik Programı, ÇAP = Çift Anadal Programı, İME = İşletmede Mesleki Eğitim. Anlamını bilmediğin kısaltmayı açma, olduğu gibi bırak.
Soruda olmayan sayı, süre veya kural ekleme.

Aranan belgeler: {"; ".join(BELGE_ADLARI.values())}"""


def soruyu_cevir(soru: str, gecmis: list[dict] = (), sor=gemini_sor) -> CevrilmisSoru:
    """gecmis: [{"soru": ..., "cevap": ...}]  - 'peki yüksek lisansta?' gibi devam soruları için."""
    konusma = "\n".join(f"Öğrenci: {g['soru']}\nAsistan: {g['cevap'][:400]}" for g in list(gecmis)[-3:])
    sonuc = sor(CEVIRI_MODELLERI, CEVIRI_TALIMATI, f"ÖNCEKİ KONUŞMA:\n{konusma or '(yok)'}\n\nSON MESAJ: {soru}", CevrilmisSoru)
    sonuc.resmi_sorular = sonuc.resmi_sorular[:2] or [sonuc.tam_soru]
    return sonuc


# ---------- 2. Cevabı yaz ----------
class Kanit(BaseModel):
    no: int
    alinti: str


class GeminiCevabi(BaseModel):
    """Alanlar bu sırayla doldurulur: Gemini önce ne sorulduğunu ve belgede yazıp yazmadığını düşünür, cevabı en son yazar."""
    sorulan: str
    kontrol: str
    kanitlar: list[Kanit]
    bulundu: bool
    cevap: str


CEVAP_TALIMATI = """Kayseri Üniversitesi öğrencilerine mevzuatı açıklayan bir danışmansın. YALNIZCA verilen maddelere dayan; kendi bilgini veya tahminini ekleme.

Alanları bu sırayla doldur:
- sorulan: Öğrencinin öğrenmek istediği bilgi, birkaç kelimeyle (ör. "yurt başvuru tarihi").
- kontrol: Maddeler tam olarak bu konuyu ve bu işlemi mi anlatıyor, yoksa yalnızca benzer kelimeler geçen başka bir konuyu mu? Tek cümle.
- kanitlar: Cevabın dayandığı cümleler. no: 1'den başlayan sıra. alinti: maddelerden AYNEN kopyalanmış, kısaltılmamış tek cümle veya bent (en fazla 40 kelime).
- bulundu: Maddeler soruyu cevaplıyorsa true. Kural farklı bir ölçüyle yazılmış olsa da (gün yerine yüzde, yıl yerine yarıyıl) bu bir cevaptır: true. Sorulan bilginin kendisi (ör. ücret tutarı, takvim tarihi, belirli bir bölümün bilgisi) maddelerde yoksa, konu benzer olsa bile false. Başka bir işlemin, sınavın veya başvurunun kuralı da cevap sayılmaz: false.
- cevap: Öğrencinin anlayacağı sade Türkçe. İlk cümlede doğrudan cevabı ver, sonra yalnızca gerekli şart ve istisnaları yaz. Her kuralın sonuna dayandığı kanıtın numarasını [1] biçiminde koy. Sayfa numarası veya dosya adı yazma. bulundu false ise ilk cümle şu kalıpta olsun: "<Sorulan bilgi> yönetmelik ve yönergelerde yer almıyor."; doğrudan ilgili bir kural varsa ikinci cümlede kanıtıyla belirt, yoksa başka bir şey yazma.

Dikkat:
- Maddelerin bir şeyden söz etmemesi, onun yasak, serbest, ücretsiz veya gereksiz olduğunu göstermez. Böyle bir sonuç çıkarma; bilginin yer almadığını söyle.
- Soru tek kelime veya yarım cümleyse o konudaki temel kuralları özetle: tanımı, sayısal sınırları (puan, süre, hak sayısı) ve uyulmazsa ne olacağını atlama.
- Öğrenci genel bir soru sorduysa ve maddelerde yalnızca özel bir programın (ör. çift anadal, yaz okulu, staj) kuralı varsa, bunu genel kural gibi sunma: genel kuralın verilen maddelerde bulunmadığını söyle, sonra hangi program için geçerli olduğunu belirterek aktar.
- Öğrenci yüksek lisans veya doktora demediyse ön lisans/lisans kurallarını anlat. Yalnızca lisansüstü kuralı varsa bunun lisansüstü için olduğunu belirt.
- KAYÜ yönergesi ile YÖK yönetmeliği aynı konudaysa önce KAYÜ kuralını ver.
- Farklı belgelerin kurallarını tek kuralmış gibi birleştirme; hangi durum için geçerli olduğunu söyle."""


def maddeleri_yaz(maddeler: list[dict]) -> str:
    return "\n\n".join(f"=== {m['belge']} | {m['baslik']} ===\n{' '.join(m['sayfalar'].values())}" for m in maddeler)


# ---------- 3. Kanıtı kontrol et ----------
def sadelestir(metin: str) -> str:
    return " ".join(re.findall(r"\w+", kucult(metin)))


def parantezsiz(metin: str) -> str:
    """"(Değişik: RG-16/7/2023)" gibi ara notları siler; iç içe parantez için iki kez çalışır."""
    for _ in range(2):
        metin = re.sub(r"\([^()]*\)", " ", metin)
    return metin


def kaniti_bul(alinti: str, maddeler: list[dict]) -> tuple[dict, int] | None:
    """Alıntının geçtiği (madde, sayfa) bilgisini döner. Hiçbir maddede yoksa None: uydurma alıntı.
    Gemini bazen parantez içini atlayarak kopyalar; o yüzden ikinci denemede parantezler sayılmaz."""
    return _ara(alinti, maddeler, str) or _ara(alinti, maddeler, parantezsiz)


def _ara(alinti: str, maddeler: list[dict], temizle) -> tuple[dict, int] | None:
    aranan = sadelestir(temizle(alinti))
    if len(aranan) < 10:
        return None
    for madde in maddeler:
        sayfalar = [(int(s), sadelestir(temizle(m))) for s, m in madde["sayfalar"].items()]
        butun = " ".join(m for _, m in sayfalar)
        yer = butun.find(aranan)
        if yer < 0:            # birebir yoksa: en az %80'i kesintisiz geçiyorsa kabul et (küçük yazım farkı)
            ortak = difflib.SequenceMatcher(None, butun, aranan, autojunk=False).find_longest_match()
            if ortak.size < 0.8 * len(aranan):
                continue
            yer = ortak.a
        son = 0
        for sayfa, metin in sayfalar:
            son += len(metin) + 1
            if yer < son:
                return madde, sayfa
    return None


def cevap_yaz(soru: str, maddeler: list[dict], sor=gemini_sor) -> dict:
    """Döner: cevap, bulundu, kaynaklar (doğrulanmış), dogrulanamayan (maddede bulunamayan alıntılar)."""
    g = sor(YAZAR_MODELLERI, CEVAP_TALIMATI, f"MADDELER:\n{maddeleri_yaz(maddeler)}\n\nSORU: {soru}", GeminiCevabi)
    kaynaklar, dogrulanamayan = [], []
    for k in g.kanitlar:
        yer = kaniti_bul(k.alinti, maddeler)
        if yer is None:
            dogrulanamayan.append(k.alinti)
        else:
            madde, sayfa = yer
            kaynaklar.append({"no": k.no, "dosya": madde["dosya"], "belge": madde["belge"],
                              "baslik": madde["baslik"], "sayfa": sayfa, "alinti": k.alinti,
                              "sayfalar": madde["sayfalar"]})
    # Cevapta yalnızca doğrulanmış kanıtların numarası kalsın
    gecerli = {k["no"] for k in kaynaklar}
    cevap = re.sub(r"\[(\d+(?:\s*,\s*\d+)*)\]", lambda m: "".join(
        f"[{n}]" for n in re.findall(r"\d+", m.group(1)) if int(n) in gecerli), g.cevap)
    cevap = re.sub(r"(?:\s*,)*\s+(?=[.,;](?:\s|$))", "", cevap)     # silinen numaradan kalan " , ." temizliği
    return {"cevap": cevap.strip() or BULUNAMADI, "bulundu": g.bulundu, "kaynaklar": kaynaklar, "dogrulanamayan": dogrulanamayan}


# ---------- HEPSİ BİRLİKTE ----------
def cevapla_adim_adim(soru: str, gecmis: list[dict] = ()):
    """Her aşama bitince ekrana ne bulunduğunu bildirir: ("adim", {...}) ... en sonda ("sonuc", cevap)."""
    ceviri = soruyu_cevir(soru, gecmis)
    yield "adim", {"no": 1, "bilgi": ceviri.tam_soru}
    maddeler = madde_ara(soru if not gecmis else "", ceviri.tam_soru, ceviri.resmi_sorular[0])
    yield "adim", {"no": 2, "bilgi": [m["baslik"] or m["belge"] for m in maddeler]}
    cevap = cevap_yaz(ceviri.tam_soru, maddeler)
    yield "adim", {"no": 3, "bilgi": len(cevap["kaynaklar"])}
    yield "sonuc", {"soru": soru, "anlasilan": ceviri.tam_soru, "aranan": ceviri.resmi_sorular, **cevap}


def cevapla(soru: str, gecmis: list[dict] = ()) -> dict:
    return list(cevapla_adim_adim(soru, gecmis))[-1][1]


if __name__ == "__main__":
    s = cevapla(" ".join(sys.argv[1:]) or "kaç gün okula gelmezsem kalırım")
    print(f"\nSORU     : {s['soru']}\nANLAŞILAN: {s['anlasilan']}\nARANAN   : {s['aranan']}\n\n{s['cevap']}\n")
    for k in s["kaynaklar"]:
        print(f"[{k['no']}] {k['belge']}, s.{k['sayfa']} - {k['baslik']}\n    \"{k['alinti']}\"")
    if s["dogrulanamayan"]:
        print("\nUYARI, belgede bulunamayan alıntılar:", s["dogrulanamayan"])
