"""ADIM 5 - SUNUCU: Web arayüzünü açar ve soruları cevapla.py'ye iletir.

Çalıştır:  python3 asistan/sunucu.py     ->  http://127.0.0.1:8000
"""
import json
import logging
import threading
from contextlib import asynccontextmanager
from collections import Counter
from pathlib import Path

import pymupdf
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ara import madde_ara, maddeleri_yukle
from cevapla import GeminiHatasi, cevapla_adim_adim
from parcala import BELGE_ADLARI, KOK, pdf_listesi

BELGELER = {pdf.name: pdf for pdf in pdf_listesi()}
SIRA = threading.Semaphore(4)          # aynı anda en fazla 4 soru işlenir
log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def baslangic(_):
    madde_ara("deneme")                # modelleri baştan yükle ki ilk soru beklemesin
    yield


app = FastAPI(title="KAYÜ Mevzuat Asistanı", lifespan=baslangic)


class Mesaj(BaseModel):
    soru: str = Field(max_length=500)
    cevap: str = Field(max_length=10000)


class Istek(BaseModel):
    soru: str = Field(min_length=2, max_length=500)
    gecmis: list[Mesaj] = Field(default=[], max_length=10)


@app.post("/api/sor")
def sor(istek: Istek):
    """Her satırı ayrı bir JSON olan akış döner: adim, adim, adim, sonuc (veya hata)."""
    def akis():
        try:
            with SIRA:
                for tur, veri in cevapla_adim_adim(istek.soru, [m.model_dump() for m in istek.gecmis]):
                    yield json.dumps({"tur": tur, "veri": veri}, ensure_ascii=False) + "\n"
        except GeminiHatasi as hata:
            log.error("Gemini hatası: %s", hata)
            yield json.dumps({"tur": "hata", "veri": "Yapay zekâ servisine şu an ulaşılamıyor. Biraz sonra yeniden dene."}, ensure_ascii=False) + "\n"
        except Exception:
            log.exception("Beklenmeyen hata")
            yield json.dumps({"tur": "hata", "veri": "Beklenmeyen bir hata oluştu. Ayrıntısı sunucu kaydında."}, ensure_ascii=False) + "\n"
    return StreamingResponse(akis(), media_type="application/x-ndjson")


@app.get("/api/belgeler")
def belgeler():
    """Arayüzdeki sayılar buradan gelir; elle yazılmış sayı yoktur."""
    madde = Counter(m["dosya"] for m in maddeleri_yukle().values() if m["baslik"])
    liste = []
    for ad, yol in BELGELER.items():
        with pymupdf.open(yol) as pdf:
            liste.append({"dosya": ad, "belge": BELGE_ADLARI.get(yol.stem, yol.stem), "sayfa": len(pdf),
                          "madde": madde[ad], "tur": "Yönetmelik" if yol.parent.name == "yonetmelikler" else "Yönerge"})
    return liste


@app.get("/belge/{dosya}")
def belge(dosya: str):
    if dosya not in BELGELER:          # yalnızca bilinen PDF'ler; başka dosyalara erişilemez
        raise HTTPException(404)
    return FileResponse(BELGELER[dosya], media_type="application/pdf", content_disposition_type="inline")


@app.get("/logo")
def logo():
    for dosya in KOK.glob("*logo*.jp*g"):
        return FileResponse(dosya)
    raise HTTPException(404)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
