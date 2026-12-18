"""ÖLÇÜM: Doğru sayfa kaçıncı sırada geldi?

İlk1 / İlk3 / İlk6 = doğru sayfanın ilk 1 / 3 / 6 farklı sayfa içinde olma yüzdesi.
Ayarlar yalnızca dev ve noisy setlerine bakılarak yapılır. --kilitli, en sonda bir kez çalıştırılır.

Çalıştır:  python3 yeni/test.py [--kilitli]
"""
import json
import sys

from ara import asamalar, indeksi_yukle
from parcala import KOK


def sorulari_oku(set_adi: str) -> list[dict]:
    sorular = json.loads((KOK / "eval" / f"{set_adi}.json").read_text(encoding="utf-8"))
    return [s for s in sorular if not s.get("cevapsiz")]


def dogru_sayfalar(s: dict) -> set:
    return {(s["beklenen_dosya"], s["beklenen_sayfa"])} | {(e["dosya"], e["sayfa"]) for e in s.get("ek_kabul") or []}


def sira_bul(sonuc: list[tuple[int, float]], dogrular: set) -> int | None:
    parcalar, _ = indeksi_yukle()
    sayfalar = list(dict.fromkeys((parcalar[no]["dosya"], parcalar[no]["sayfa"]) for no, _ in sonuc))[:6]
    return next((i for i, s in enumerate(sayfalar, 1) if s in dogrular), None)


def olc(set_adi: str) -> None:
    sorular = sorulari_oku(set_adi)
    siralar: dict[str, list] = {}
    for s in sorular:
        for ad, sonuc in asamalar(s["soru"]).items():
            siralar.setdefault(ad, []).append(sira_bul(sonuc, dogru_sayfalar(s)))
    print(f"\n{set_adi} ({len(sorular)} soru)")
    for ad, liste in siralar.items():
        yuzde = lambda k: 100 * sum(r is not None and r <= k for r in liste) / len(liste)
        kacan = [s["id"] for s, r in zip(sorular, liste) if r is None]
        print(f"  {ad:12s} İlk1 %{yuzde(1):5.1f}  İlk3 %{yuzde(3):5.1f}  İlk6 %{yuzde(6):5.1f}  kaçan: {kacan}")


if __name__ == "__main__":
    for ad in ["test_locked"] if "--kilitli" in sys.argv else ["dev", "noisy"]:
        olc(ad)
