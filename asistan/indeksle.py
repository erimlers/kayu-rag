"""ADIM 2 - İNDEKSLEME: Her parçayı 768 sayılık bir vektöre çevirip kaydeder.

Vektör = metnin anlamının sayılarla ifadesi. Anlamı yakın metinlerin sayıları da yakındır.
Bu iş bir kez yapılır; PDF'ler değişirse yeniden çalıştırılır.

Çalıştır:  python3 asistan/indeksle.py
"""
import json
from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from parcala import KOK, tum_maddeler, tum_parcalar

MODEL_ADI = "intfloat/multilingual-e5-base"
PARCA_DOSYASI = KOK / "db" / "parcalar.json"
MADDE_DOSYASI = KOK / "db" / "maddeler.json"
VEKTOR_DOSYASI = KOK / "db" / "vektorler.npy"


@lru_cache(maxsize=1)          # model bir kez yüklenir, sonraki çağrılar hazır modeli alır
def model_yukle() -> SentenceTransformer:
    try:
        return SentenceTransformer(MODEL_ADI, local_files_only=True)
    except OSError:            # bilgisayarda yoksa internetten indir
        return SentenceTransformer(MODEL_ADI)


def vektore_cevir(metinler: list[str], tur: str) -> np.ndarray:
    """tur: 'query' (soru) veya 'passage' (belge). E5 modeli bu etiketlerle eğitildi, şarttır."""
    return model_yukle().encode([f"{tur}: {m}" for m in metinler], normalize_embeddings=True)


def arama_metni(parca: dict) -> str:
    """Parçanın başına belge ve madde adını ekler; parça tek başına okununca da neyle ilgili olduğu belli olur."""
    return f"[{parca['belge']} | {parca['baslik']}] {parca['metin']}"


def indeksle() -> None:
    parcalar = tum_parcalar()
    vektorler = vektore_cevir([arama_metni(p) for p in parcalar], "passage")
    PARCA_DOSYASI.parent.mkdir(exist_ok=True)
    PARCA_DOSYASI.write_text(json.dumps(parcalar, ensure_ascii=False, indent=1), encoding="utf-8")
    MADDE_DOSYASI.write_text(json.dumps(tum_maddeler(), ensure_ascii=False, indent=1), encoding="utf-8")
    np.save(VEKTOR_DOSYASI, vektorler)
    print(f"{vektorler.shape[0]} parça, her biri {vektorler.shape[1]} sayı olarak kaydedildi.")


if __name__ == "__main__":
    indeksle()
