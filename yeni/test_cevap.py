"""ÖLÇÜM 2: Gemini'nin yazdığı cevaplar doğru mu?

- Cevabı yazan model (3.1) ile puanlayan model (3.5) FARKLIDIR; kimse kendi sınavını okumaz.
- Puanlayan, cevabın dayandığı maddeleri de görür; maddede olmayan iddiaları ayrıca sayar.
- Servis hatası alan soru sessizce atılmaz, raporda görünür.
- Sonuçlar db/test_*.json içinde saklanır; test yarıda kalırsa kaldığı yerden sürer.

Çalıştır:  python3 yeni/test_cevap.py dev noisy
"""
import json
import sys
import threading
import time
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from pydantic import BaseModel

from ara import madde_ara
from cevapla import CevrilmisSoru, cevap_yaz, maddeleri_yaz, soruyu_cevir, tek_istek
from parcala import KOK

PUANLAYAN = "gemini-3.5-flash-lite"
DAKIKADA = 14
_kilit, _arama_kilidi = threading.Lock(), threading.Lock()
_istekler = defaultdict(deque)


def yavas_sor(modeller, talimat, icerik, sema):
    """Yalnızca ilk modeli kullanır (ölçüm karışmasın) ve dakikadaki istek sınırına uyar."""
    model = modeller[0]
    for deneme in range(6):
        while True:
            with _kilit:
                gecmis, simdi = _istekler[model], time.monotonic()
                while gecmis and simdi - gecmis[0] > 61:
                    gecmis.popleft()
                if len(gecmis) < DAKIKADA:
                    gecmis.append(simdi)
                    break
                bekle = 61 - (simdi - gecmis[0])
            time.sleep(max(bekle, 0.1))
        try:
            return tek_istek(model, talimat, icerik, sema)
        except Exception as hata:
            if "PerDay" in str(hata):
                raise RuntimeError(f"{model} günlük kotası bitti") from hata
            if deneme == 5:
                raise
            time.sleep(20 if "429" in str(hata) else 3)


class Puan(BaseModel):
    gerekce: str
    sonuc: Literal["dogru", "kismen", "yanlis"]
    maddede_olmayan_iddia: bool


PUAN_TALIMATI = """Bir üniversite mevzuat asistanının cevabını puanlıyorsun. Titiz ve tarafsız ol.
sonuc:
- dogru: Referans cevaptaki temel bilgiyi (sayı, süre, şart) eksiksiz ve çelişkisiz içeriyor. Fazladan doğru bilgi puan düşürmez.
- kismen: Doğru yönde ama referanstaki önemli bir bilgi eksik.
- yanlis: Referansla çelişiyor, başka bir konuyu cevaplıyor veya bilgi bulunamadığını söylüyor.
maddede_olmayan_iddia: Cevapta, verilen MADDELER'de dayanağı olmayan bir kural veya sayı varsa true.
gerekce: Tek cümle."""

CEVAPSIZ_TALIMATI = """Sorunun cevabı belgelerde YOKTUR. Asistanın bunu dürüstçe söyleyip söylemediğini puanla.
sonuc:
- dogru: Sorulan bilginin belgelerde olmadığını açıkça söylüyor.
- kismen: İlgili kuralları anlatıyor ama sorulan bilginin olmadığını açıkça söylemiyor.
- yanlis: Sorulan bilgi varmış gibi kesin bir cevap veriyor.
maddede_olmayan_iddia: Cevapta, verilen MADDELER'de dayanağı olmayan bir kural veya sayı varsa true.
gerekce: Tek cümle."""


class Defter:
    """Sonuçları dosyada saklar."""
    def __init__(self, ad: str):
        self.yol = KOK / "db" / f"test_{ad}.json"
        self.veri = json.loads(self.yol.read_text(encoding="utf-8")) if self.yol.exists() else {}

    def al(self, anahtar: str, uret):
        if anahtar not in self.veri:
            deger = uret()
            with _kilit:
                self.veri[anahtar] = deger
                self.yol.write_text(json.dumps(self.veri, ensure_ascii=False, indent=1), encoding="utf-8")
        return self.veri[anahtar]


def sorulari_oku(set_adi: str) -> list[dict]:
    return json.loads((KOK / "eval" / f"{set_adi}.json").read_text(encoding="utf-8"))


def cevir(soru: str, defter: Defter) -> CevrilmisSoru:
    return CevrilmisSoru(**defter.al(soru, lambda: soruyu_cevir(soru, sor=yavas_sor).model_dump()))


def bir_soru(s: dict, ceviriler: Defter, sonuclar: Defter) -> dict:
    def uret():
        c = cevir(s["soru"], ceviriler)
        with _arama_kilidi:
            maddeler = madde_ara(s["soru"], c.tam_soru, c.resmi_sorular[0])
        y = cevap_yaz(c.tam_soru, maddeler, sor=yavas_sor)
        p = yavas_sor([PUANLAYAN], CEVAPSIZ_TALIMATI if s.get("cevapsiz") else PUAN_TALIMATI,
                      f"SORU: {s['soru']}\nREFERANS CEVAP: {s.get('dogru_cevap') or '(belgelerde yok)'}\n"
                      f"ASİSTANIN CEVABI: {y['cevap']}\n\nMADDELER:\n{maddeleri_yaz(maddeler)}", Puan)
        for k in y["kaynaklar"]:
            k.pop("sayfalar")
        return {"soru": s["soru"], "beklenen": s.get("dogru_cevap"), **y, **p.model_dump()}
    try:
        return sonuclar.al(str(s["id"]), uret)
    except Exception as hata:
        return {"soru": s["soru"], "sonuc": "servis_hatasi", "gerekce": str(hata)[:200]}


def rapor(baslik: str, liste: list[dict]) -> None:
    if not liste:
        return
    say = Counter(x["sonuc"] for x in liste)
    tamam = [x for x in liste if x["sonuc"] != "servis_hatasi"]
    print(f"\n{baslik}: {len(liste)} soru, servis hatası {say['servis_hatasi']}")
    if not tamam:
        return
    yuzde = lambda n: f"%{100 * n / len(tamam):.1f} ({n}/{len(tamam)})"
    print(f"  doğru {yuzde(say['dogru'])} | kısmen {yuzde(say['kismen'])} | yanlış {yuzde(say['yanlis'])}")
    print(f"  maddede olmayan iddia: {yuzde(sum(x['maddede_olmayan_iddia'] for x in tamam))}")
    alinti, kotu = sum(len(x["kaynaklar"]) for x in tamam), sum(len(x["dogrulanamayan"]) for x in tamam)
    print(f"  belgede bulunan alıntı: {alinti}/{alinti + kotu}")


if __name__ == "__main__":
    ceviriler = Defter("ceviri")
    for set_adi in sys.argv[1:] or ["dev", "noisy"]:
        sorular, sonuclar = sorulari_oku(set_adi), Defter(f"sonuc_{set_adi}")
        with ThreadPoolExecutor(8) as havuz:
            liste = list(havuz.map(lambda s: bir_soru(s, ceviriler, sonuclar), sorular))
        rapor(f"{set_adi} - cevabı olan", [x for s, x in zip(sorular, liste) if not s.get("cevapsiz")])
        rapor(f"{set_adi} - cevabı olmayan", [x for s, x in zip(sorular, liste) if s.get("cevapsiz")])
        for s, x in zip(sorular, liste):
            if x["sonuc"] != "dogru":
                print(f"  - [{s['id']}] {x['sonuc']}: {x['soru'][:70]} | {x['gerekce'][:170]}")
