"""ADIM 3 - ARAMA: Soruya en uygun parçaları dört aşamada bulur.

  1. VEKTÖR   : anlamı yakın parçalar
  2. BM25     : aynı kelimeleri içeren parçalar
  3. RRF      : iki listeyi tek listede birleştirir
  4. RERANKER : en iyi adayları soruyla birlikte okuyup yeniden sıralar

Çalıştır:  python3 asistan/ara.py "devamsızlık sınırı kaç"     (her aşamanın sonucunu gösterir)
"""
import json
import math
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache

import numpy as np
from sentence_transformers import CrossEncoder

from indeksle import MADDE_DOSYASI, PARCA_DOSYASI, VEKTOR_DOSYASI, arama_metni, vektore_cevir

RERANKER_ADI = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
ADAY = 30               # vektör ve BM25'in her birinden alınan sonuç sayısı
HAVUZ = 20              # reranker'ın okuduğu aday sayısı
RRF_K = 10              # büyüdükçe ilk sıraların üstünlüğü azalır
RERANKER_PAYI = 0.5     # son puanda reranker'ın payı; kalanı RRF'in
LISANSUSTU_CEZASI = 0.85

KISALTMALAR = {
    "gano": "genel ağırlıklı not ortalaması", "dno": "dönem not ortalaması",
    "çap": "çift anadal", "cap": "çift anadal", "yandal": "yan dal",
    "akts": "avrupa kredi transfer sistemi", "ime": "işletmede mesleki eğitim",
    "vize": "ara sınav", "final": "yarıyıl sonu sınavı", "büt": "bütünleme sınavı",
}
LISANSUSTU_KELIMELERI = re.compile(
    r"\b(lisans[uü]st[uü]\w*|y[uü]ksek lisans\w*|doktora\w*|tez|tezi\w*|tezli|tezsiz|enstit[uü]\w*|seminer\w*|yeterlik|bilimsel hazırlık)\b")


def kucult(metin: str) -> str:
    """Python'un lower() işlevi Türkçe I/İ harflerini yanlış çevirir; önce onları düzeltir."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


# ---------- 1. VEKTÖR ----------
@lru_cache(maxsize=1)
def indeksi_yukle() -> tuple[list[dict], np.ndarray]:
    if not PARCA_DOSYASI.exists():
        raise SystemExit("İndeks yok. Önce şunu çalıştır: python3 asistan/indeksle.py")
    return json.loads(PARCA_DOSYASI.read_text(encoding="utf-8")), np.load(VEKTOR_DOSYASI)


@lru_cache(maxsize=1)
def maddeleri_yukle() -> dict[str, dict]:
    return json.loads(MADDE_DOSYASI.read_text(encoding="utf-8"))


def vektor_ara(soru: str) -> list[tuple[int, float]]:
    """[(parça_no, benzerlik)] döner. Benzerlik 1'e yaklaştıkça anlam yakındır."""
    _, vektorler = indeksi_yukle()
    benzerlik = vektorler @ vektore_cevir([soru], "query")[0]
    return [(int(i), float(benzerlik[i])) for i in np.argsort(-benzerlik)[:ADAY]]


# ---------- 2. BM25 ----------
def kelimelere_ayir(metin: str) -> list[str]:
    """Türkçe harfleri sadeleştirir, her kelimenin ilk 5 harfini de 'kök' olarak ekler.
    'devamsızlığı' -> ['devamsizligi', '#devam']   böylece 'devam' ile de eşleşir."""
    sade = kucult(metin).translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    kelimeler = [k for k in re.findall(r"[a-z0-9]+", sade) if len(k) > 1]
    return kelimeler + ["#" + k[:5] for k in kelimeler if len(k) >= 5]


class BM25:
    """Kelime eşleşme puanı. Üç kural:
      - soru kelimesi parçada geçiyorsa puan ver (çok geçmesi biraz daha artırır)
      - nadir kelimeye çok, her yerde geçen kelimeye az puan ver (idf)
      - uzun parçaya avantaj tanıma (uzunluk düzeltmesi)"""
    K1, B, KOK_AGIRLIGI = 1.5, 0.75, 0.45

    def __init__(self, metinler: list[str]):
        self.gecisler = defaultdict(dict)       # kelime -> {parça_no: kaç kez geçtiği}
        self.uzunluk = []
        for no, metin in enumerate(metinler):
            kelimeler = kelimelere_ayir(metin)
            self.uzunluk.append(len(kelimeler))
            for kelime, adet in Counter(kelimeler).items():
                self.gecisler[kelime][no] = adet
        self.ortalama = sum(self.uzunluk) / len(self.uzunluk)

    def ara(self, soru: str) -> list[tuple[int, float]]:
        puanlar = Counter()
        for kelime in kelimelere_ayir(soru):
            parcalar = self.gecisler.get(kelime, {})
            n = len(parcalar)
            idf = math.log((len(self.uzunluk) - n + 0.5) / (n + 0.5) + 1)
            agirlik = self.KOK_AGIRLIGI if kelime.startswith("#") else 1.0
            for no, adet in parcalar.items():
                boy = 1 - self.B + self.B * self.uzunluk[no] / self.ortalama
                puanlar[no] += agirlik * idf * adet * (self.K1 + 1) / (adet + self.K1 * boy)
        return puanlar.most_common(ADAY)


@lru_cache(maxsize=1)
def bm25_yukle() -> BM25:
    return BM25([arama_metni(p) for p in indeksi_yukle()[0]])


def kisaltmalari_ac(soru: str) -> str:
    """'çap şartları' -> 'çap şartları çift anadal'"""
    kelimeler = re.findall(r"\w+", kucult(soru))
    ekler = [uzun for kisa, uzun in KISALTMALAR.items() if any(k.startswith(kisa) if len(kisa) > 3 else k == kisa for k in kelimeler)]
    return " ".join([soru, *ekler])


def myp_ac(soru: str) -> str:
    """'MYP notları' -> 'mikro yeterlilik programı notları'. Belgede "MYP" az geçer; BM25 nadir kelimeye çok puan
    verdiği için asıl kuralı değil, kısaltmanın yazıldığı maddeleri öne itiyordu. Bu yüzden eklemek yerine değiştiriyoruz."""
    soru = re.sub(r"\s*\(MYP\)", "", soru, flags=re.IGNORECASE)
    return re.sub(r"\bMYP\b", "mikro yeterlilik programı", soru, flags=re.IGNORECASE)


def terim_ekle(soru: str) -> str:
    """'gano kaç olunca mezun olurum' -> sona 'mezuniyet derecesi' ekler. Yönetmelik mezuniyet ortalamasına
    'mezuniyet derecesi' diyor; bu terim geçmeyince genel kural (Madde 32) aranırken kaçıyor, ÇAP kuralı öne çıkıyordu."""
    k = kucult(soru)
    if re.search(r"\bmezun", k) and re.search(r"ortalama|\ba?g?no\b|\bganom?\b|\bnot\b", k) and "mezuniyet derecesi" not in k:
        return f"{soru} mezuniyet derecesi"
    return soru


def terimleri_duzelt(soru: str) -> str:
    return terim_ekle(myp_ac(soru)) if soru else soru


# ---------- 3. RRF ----------
def rrf_birlestir(*listeler: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """Vektör puanı (0-1) ile BM25 puanı (0-40) toplanamaz. Bu yüzden puana değil SIRAYA bakarız:
    her listede 1 / (K + sıra) puan. Birçok listede üstte olan parça kazanır."""
    toplam = Counter()
    for liste in listeler:
        for sira, (no, _) in enumerate(liste, 1):
            toplam[no] += 1 / (RRF_K + sira)
    return toplam.most_common()


# ---------- 4. RERANKER ----------
@lru_cache(maxsize=1)
def reranker_yukle() -> CrossEncoder:
    try:
        return CrossEncoder(RERANKER_ADI, local_files_only=True)
    except OSError:
        return CrossEncoder(RERANKER_ADI)


def olcekle(puanlar: list[float]) -> list[float]:
    """Puanları 0-1 arasına getirir ki iki farklı puan karıştırılabilsin."""
    alt, ust = min(puanlar), max(puanlar)
    return [(p - alt) / ((ust - alt) or 1) for p in puanlar]


def yeniden_sirala(soru: str, adaylar: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """Soru ve parçayı yan yana okuyup puanlar. Yavaş ama dikkatlidir; o yüzden sadece ilk HAVUZ adaya bakar."""
    if not adaylar:
        return []
    parcalar, _ = indeksi_yukle()
    adaylar = adaylar[:HAVUZ]
    okuma = olcekle([float(x) for x in reranker_yukle().predict([(soru, arama_metni(parcalar[no])) for no, _ in adaylar])])
    onceki = olcekle([p for _, p in adaylar])
    son = [(no, RERANKER_PAYI * o + (1 - RERANKER_PAYI) * r) for (no, _), o, r in zip(adaylar, okuma, onceki)]
    return sorted(son, key=lambda x: -x[1])


# ---------- HEPSİ BİRLİKTE ----------
def duzey_ayari(soru: str, sonuclar: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """Öğrenci 'yüksek lisans', 'tez' vb. demediyse Lisansüstü Yönetmeliği'ni biraz geriye alır."""
    if LISANSUSTU_KELIMELERI.search(kucult(soru)):
        return sonuclar
    parcalar, _ = indeksi_yukle()
    ayarli = [(no, p * (LISANSUSTU_CEZASI if parcalar[no]["dosya"] == "lisansustu_egitim.pdf" else 1)) for no, p in sonuclar]
    return sorted(ayarli, key=lambda x: -x[1])


def asamalar(soru: str, tam_soru: str = "", resmi_soru: str = "") -> dict[str, list[tuple[int, float]]]:
    """tam_soru ve resmi_soru 4. adımda Gemini'den gelir; boşsa yalnızca öğrencinin yazdığı aranır.
    Ölçtük: resmi_soru'yu ayrıca aramak sonucu bozuyor, reranker'a okutmak ise iyileştiriyor."""
    soru, tam_soru, resmi_soru = terimleri_duzelt(soru), terimleri_duzelt(tam_soru), terimleri_duzelt(resmi_soru)
    sorular = list(dict.fromkeys(s for s in (soru, tam_soru) if s))
    vektor = [vektor_ara(s) for s in sorular]
    # Gemini çevirisi kısaltmaları zaten açar; ikinci kez açmak 'ortalama' geçen her maddeyi öne itiyor
    ac = (lambda s: s) if resmi_soru else kisaltmalari_ac
    kelime = [bm25_yukle().ara(ac(s)) for s in sorular]
    tum_soru = " ".join([*sorular, resmi_soru])
    birlesik = duzey_ayari(tum_soru, rrf_birlestir(*vektor, *kelime))
    okunan = ac(resmi_soru or soru)
    return {"1. VEKTÖR": vektor[0], "2. BM25": kelime[0], "3. RRF": birlesik,
            "4. RERANKER": duzey_ayari(tum_soru, yeniden_sirala(okunan, birlesik))}


def madde_ara(soru: str, tam_soru: str = "", resmi_soru: str = "", adet: int = 6) -> list[dict]:
    """En uygun maddeleri BÖLÜNMEMİŞ halleriyle döner."""
    parcalar, _ = indeksi_yukle()
    sirali = dict.fromkeys(parcalar[no]["madde_id"] for no, _ in asamalar(soru, tam_soru, resmi_soru)["4. RERANKER"])
    return [maddeleri_yukle()[madde_id] for madde_id in list(sirali)[:adet]]


if __name__ == "__main__":
    soru = " ".join(sys.argv[1:]) or "devamsızlık sınırı kaç"
    parcalar, _ = indeksi_yukle()
    for ad, sonuc in asamalar(soru).items():
        print(f"\n{ad}")
        for sira, (no, puan) in enumerate(sonuc[:5], 1):
            p = parcalar[no]
            print(f"  {sira}. {puan:7.3f}  {p['dosya'][:-4]}, s.{p['sayfa']}  {p['baslik'][:60]}")
