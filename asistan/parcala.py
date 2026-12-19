"""ADIM 1 - PARÇALAMA: PDF'leri madde madde okur, küçük parçalara böler.

Neden? Arama motoru 24 sayfalık bir PDF'i tek seferde karşılaştıramaz.
Her parça tek bir konuyu anlatırsa doğru kuralı bulmak kolaylaşır.

Çalıştır:  python3 asistan/parcala.py
"""
import re
from collections import Counter
from pathlib import Path

import pymupdf

KOK = Path(__file__).resolve().parent.parent
PARCA_KELIME = 170   # bir parçadaki en fazla kelime
ORTAK_KELIME = 30    # art arda gelen iki parçanın paylaştığı kelime (cümle ortadan bölünürse kaybolmasın)

BELGE_ADLARI = {
    "akts": "AKTS Uygulama Yönergesi",
    "azami_sure_mezun_olamayanlar": "Azami Öğrenim Süresi Sonunda Mezun Olamayanlar Esasları",
    "bologna_sureci": "Bologna Süreci Yönergesi",
    "hakli_gecerli_nedenler": "Haklı ve Geçerli Nedenler Esasları",
    "isletmede_mesleki_egitim": "İşletmede Mesleki Eğitim (İME) Esasları",
    "kurum_ici_yatay_gecis_cap_yandal": "KAYÜ Kurum İçi Yatay Geçiş, Çift Anadal (ÇAP) ve Yan Dal Yönergesi",
    "lisans_onlisans_ozel_ogrenciler": "Ön Lisans ve Lisans Özel Öğrenci Yönergesi",
    "lisans_onlisans_sinav_basari_degerlendirme": "Ön Lisans ve Lisans Sınav ve Başarı Değerlendirme Yönergesi",
    "lisans_onlisans_uygulamali_egitimler": "Ön Lisans ve Lisans Uygulamalı Eğitimler (Staj) Yönergesi",
    "lisans_onlisans_yabanci_uyruklu_basvuru": "Yabancı Uyruklu Öğrenci Başvuru, Kabul ve Kayıt Yönergesi",
    "mikro_yeterlilik": "Mikro Yeterlilik Programı Esasları",
    "muafiyet_intibak": "Ders Muafiyeti ve İntibak İşlemleri Yönergesi",
    "muafiyet_sinavlari": "Yabancı Dil ve Bilgisayar Muafiyet Sınavları Esasları",
    "onceki_ogrenmelerin_taninmasi": "Önceki Öğrenmelerin Tanınması Esasları",
    "pedagojik_formasyon": "Pedagojik Formasyon Eğitimi Esasları",
    "secmeli_dersler": "Seçmeli Dersler Yönergesi",
    "yaz_okulu": "Yaz Okulu Eğitim Öğretim Yönergesi",
    "lisans_onlisans_egitim_ogretim_sinav": "Ön Lisans ve Lisans Eğitim-Öğretim ve Sınav Yönetmeliği",
    "lisansustu_egitim": "Lisansüstü Eğitim ve Öğretim Yönetmeliği",
    "yok_yatay_gecis_cap_yandal_yonetmeligi": "YÖK Yatay Geçiş, Çift Anadal ve Yan Dal Yönetmeliği",
}

MADDE = re.compile(r"^(?:GEÇİCİ\s+|EK\s+)?MADDE\s*\d+\b", re.IGNORECASE)
UST_BILGI = {"doküman no", "ilk yayın tarihi", "revizyon tarihi", "revizyon no",
             "sayfa no", "hazırlayan", "onaylayan"}


def sayfayi_temizle(metin: str) -> list[str]:
    """Her sayfanın başında tekrar eden 'Doküman No / Revizyon No...' tablosunu ve sayfa numarasını atar."""
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    if "doküman no" in [s.lower() for s in satirlar[:10]]:
        etiketler = [i for i, s in enumerate(satirlar[:28]) if s.lower() in UST_BILGI]
        satirlar = satirlar[etiketler[-1] + 2:]      # son etiket + onun değeri
    while satirlar and satirlar[0].isdigit():
        satirlar.pop(0)
    while satirlar and satirlar[-1].isdigit():
        satirlar.pop()
    return satirlar


def baslik_mi(satir: str) -> bool:
    """'Devam zorunluluğu' gibi kısa, noktasız satırlar madde başlığıdır."""
    return (len(satir.split()) <= 10
            and not satir.endswith((".", ",", ";", ":"))
            and not re.match(r"^(\(\d+\)|[a-zçğıöşü]\)|MADDE)", satir))


def maddelere_ayir(pdf: Path) -> list[dict]:
    """PDF'i maddelere ayırır. Madde sonraki sayfaya taşsa bile bölünmez."""
    maddeler = [{"baslik": "", "satirlar": []}]
    with pymupdf.open(pdf) as belge:
        for sayfa_no, sayfa in enumerate(belge, 1):
            for satir in sayfayi_temizle(sayfa.get_text()):
                eslesme = MADDE.match(satir)
                if eslesme:
                    onceki = maddeler[-1]["satirlar"]
                    baslik = eslesme.group(0)
                    # Madde başlığı PDF'te "MADDE 5" satırının bir üstünde durur
                    if onceki and baslik_mi(onceki[-1][0]):
                        baslik = f"{onceki.pop()[0]} ({baslik})"
                    maddeler.append({"baslik": baslik, "satirlar": []})
                maddeler[-1]["satirlar"].append((satir, sayfa_no))
    return [m for m in maddeler if m["satirlar"]]


def parcala(pdf: Path) -> list[dict]:
    """Maddeleri en fazla PARCA_KELIME kelimelik parçalara böler."""
    parcalar = []
    belge_adi = BELGE_ADLARI.get(pdf.stem, pdf.stem)
    for madde_no, madde in enumerate(maddelere_ayir(pdf)):
        kelimeler = [(k, sayfa) for satir, sayfa in madde["satirlar"] for k in satir.split()]
        for bas in range(0, len(kelimeler), PARCA_KELIME - ORTAK_KELIME):
            dilim = kelimeler[bas:bas + PARCA_KELIME]
            if len(dilim) >= 8:
                parcalar.append({
                    "dosya": pdf.name,
                    "belge": belge_adi,
                    "baslik": madde["baslik"],
                    "madde_id": f"{pdf.stem}#{madde_no}",
                    "sayfa": Counter(s for _, s in dilim).most_common(1)[0][0],
                    "metin": " ".join(k for k, _ in dilim),
                })
            if bas + PARCA_KELIME >= len(kelimeler):
                break
    return parcalar


def pdf_listesi() -> list[Path]:
    return sorted((KOK / "data").rglob("*.pdf"))


def tum_parcalar() -> list[dict]:
    return [p for pdf in pdf_listesi() for p in parcala(pdf)]


def tum_maddeler() -> dict[str, dict]:
    """Maddelerin bölünmemiş hali. Arama küçük parçayla yapılır, Gemini'ye maddenin tamamı verilir.
    'sayfalar': maddenin her sayfadaki metni, ör. {"6": "...", "7": "..."}"""
    maddeler = {}
    for pdf in pdf_listesi():
        for no, madde in enumerate(maddelere_ayir(pdf)):
            sayfalar = {}
            for satir, sayfa in madde["satirlar"]:
                sayfalar.setdefault(str(sayfa), []).append(satir)
            maddeler[f"{pdf.stem}#{no}"] = {
                "dosya": pdf.name, "belge": BELGE_ADLARI.get(pdf.stem, pdf.stem), "baslik": madde["baslik"],
                "sayfalar": {s: " ".join(satirlar) for s, satirlar in sayfalar.items()},
            }
    return maddeler


if __name__ == "__main__":
    parcalar = tum_parcalar()
    print(f"{len({p['dosya'] for p in parcalar})} belge -> {len({p['madde_id'] for p in parcalar})} madde -> {len(parcalar)} parça\n")
    ornek = next(p for p in parcalar if "devam" in p["baslik"].lower())
    for alan, deger in ornek.items():
        print(f"{alan:9s}: {deger}")
