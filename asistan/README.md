# KAYÜ Mevzuat Asistanı: nasıl çalışır?

Öğrencinin sorusunu 20 resmi belgede arar, bulduğu maddelere dayanarak cevap yazar ve dayandığı cümleyi gösterir. Bu yönteme **RAG** denir: önce *bul*, sonra *cevapla*.

## Bir sorunun yolculuğu

```mermaid
flowchart TD
    S["Kaç gün gelmezsem kalırım?"] --> C[Gemini: resmi dile çevir]
    C --> V[Vektör: anlamı yakın parçalar]
    C --> B[BM25: aynı kelimeli parçalar]
    V --> R[RRF: iki listeyi birleştir]
    B --> R
    R --> K[Reranker: en iyi 20 adayı oku, sırala]
    K --> M[En iyi 6 maddenin tamamı]
    M --> G[Gemini: cevap yaz, cümle alıntıla]
    G --> D[Kod: alıntı belgede var mı, hangi sayfada?]
    D --> E[Cevap ve işaretli kaynak]
```

## Dosyalar (bu sırayla oku)

| Sıra | Dosya | Görevi |
|---|---|---|
| 1 | `parcala.py` | PDF'leri maddelere, maddeleri parçalara böler |
| 2 | `indeksle.py` | Her parçayı 768 sayılık vektöre çevirip `db/` klasörüne yazar |
| 3 | `ara.py` | Vektör, BM25, RRF ve reranker ile en uygun maddeleri bulur |
| 4 | `cevapla.py` | Gemini'ye cevap yazdırır, alıntıları belgede kontrol eder |
| 5 | `sunucu.py`, `web/` | Web sayfası |
| | `test.py` | Arama doğru sayfayı buluyor mu? |
| | `test_cevap.py` | Yazılan cevap doğru mu? |

Her dosya tek başına çalışır ve ne yaptığını ekrana yazar.

## Çalıştırma

```bash
pip install -r requirements.txt
```

`.env` dosyasına `GEMINI_API_KEY=...` satırını ekle. Sonra bir kez indeksle:

```bash
python3 asistan/indeksle.py
```

Sunucuyu aç, tarayıcıda http://127.0.0.1:8000 adresine git:

```bash
python3 asistan/sunucu.py
```

## Denemelerle öğren

```bash
python3 asistan/ara.py "devamsızlık sınırı"
```

Aynı soru için dört aşamanın sonucunu alt alta gösterir. Hangi aşamanın neyi düzelttiğini görürsün.

## Ölçülen başarı (18 Aralık 2026)

Doğru sayfanın bulunma oranı. "Eski", projenin [ilk sürümüdür](https://github.com/erimlers/kayu-rag/tree/28ba4eb):

| Soru seti | İlk1 eski / yeni | İlk3 eski / yeni | İlk6 eski / yeni |
|---|---|---|---|
| dev (40) | %62,5 / %72,5 | %92,5 / %92,5 | %97,5 / %97,5 |
| noisy, kısa ve bozuk (60) | %76,7 / %71,7 | %90,0 / %93,3 | %95,0 / %98,3 |
| test_locked (80) | %96,2 / %87,5 | %100 / %100 | %100 / %100 |

**20. belge eklendikten sonra (19 Aralık 2026):** Pedagojik Formasyon Esasları eklenip arama yeniden ölçüldü. İlk 3 ve ilk 6 oranları üç sette de aynı kaldı. İlk 1'de noisy %71,7'den %70,0'a indi, test_locked %87,5'ten %88,8'e çıktı; ikisi de birer soruluk fark. Yeni belge için yazılan 6 soruda (`eval/formasyon.json`) doğru sayfa 5 soruda ilk 3'te, 6 soruda ilk 6'da.

Yazılan cevapların puanı (hiçbir cevabı, onu yazan model puanlamadı):

| Soru seti | Puanlanan | Doğru | Kısmen | Yanlış | Dayanaksız iddia |
|---|---|---|---|---|---|
| dev, cevabı olan | 40/40 | %80,0 | %10,0 | %10,0 | 0 |
| dev, cevabı olmayan | 10/10 | %100 | - | - | 0 |
| noisy | 60/60 | %88,3 | %8,3 | %3,3 | 0 |
| test_locked | 80/80 | %96,2 (77) | %3,8 (3) | %0 | 0 |
| unanswerable, cevabı olmayan (düzeltmeden sonra) | 30/30 | %96,7 (29) | %0 | %3,3 (1) | 0 |

- **Kim puanladı:** dev ve noisy'yi `gemini-3.5-flash-lite`. Günlük kota bittiği için test_locked ve unanswerable cevaplarını Claude referans cevaplarla ve belgelerle karşılaştırarak okudu. Puanlayanlar farklı olduğundan satırlar birbiriyle birebir kıyaslanamaz. Karşılaştırma için: `gemini-4-helium` kilitli cevapların 18 tanesini puanladı, 2 tanesine (A-T19, A-T20) "kısmen" dedi; `gemini-3.5-flash-lite` 22 tanesini puanladı, 22 tanesine "doğru" dedi.
- **Kilitli sette kısmen:** A-T19 (üstün onur sınırı eksik), A-T20 (tek ders sınavından sonra başvurulacağı eksik), C-T05 (öğrenim ücretinde KAYÜ yönergesi ile YÖK yönetmeliğinin çeliştiğini söylemiyor).
- **Cevapsız set, düzeltmeden önce ve sonra:** İlk ölçümde 30 sorunun 23'ü doğru, 3'ü kısmen, 4'ü yanlıştı. Sistem cevap yoksa benzer bir kuralı anlatıyordu (yurt başvurusu sorulunca yatay geçiş tarihleri gibi). `cevapla.py` içinde Gemini artık cevaptan önce ne sorulduğunu ve maddenin tam o konuyu anlatıp anlatmadığını yazıyor. Sonuç 29 doğru, 1 yanlış: D-U02, muafiyet *sınavı* sorulunca genel muafiyet itirazının süresini veriyor.
- Düzeltme bu 30 soruya bakılarak yapıldığı için sistemin görmediği 20 soruyla da denendi: cevabı olmayan 14 sorunun hiçbirinde uydurma kural yok; cevabı olan 6 sorunun 5'i doğru, 1'i kısmen (stajı işletmede mesleki eğitim maddesiyle cevapladı).
- **Yan etki kontrolü yarım:** noisy setinden 52 soru yeni talimatla yeniden yazıldı, hiçbirinde yanlışlıkla "yer almıyor" denmedi. Günlük kota bittiği için kalan 8 soru, dev ve test_locked yeniden yazılamadı; tablodaki puanları düzeltmeden öncesine aittir.
- test_locked seti eski sistem geliştirilirken de kullanılmıştı; sıfırdan yazılmış sorularda sonuç daha düşük çıkabilir.
- dev ve noisy cevapları, sonraki küçük düzeltmelerden (kısaltmalar, talimat) önce puanlandı.

## Sözlük

- **Parça:** Bir maddenin en fazla 170 kelimelik bölümü. Arama parçayla yapılır, Gemini'ye maddenin tamamı verilir.
- **Vektör:** Metnin anlamını temsil eden sayı dizisi.
- **BM25:** Nadir kelimelere daha çok puan veren kelime araması.
- **RRF:** İki listeyi puana değil sıraya bakarak birleştirme.
- **Reranker:** Soru ile metni birlikte okuyup puanlayan model.
- **İlk3:** Doğru sayfanın ilk üç sonuçta çıkma oranı.

## Sınırları

- Yalnızca `data/` içindeki belgeleri bilir. Güncel takvimi, ücretleri ve bölüm kurallarını bilmez.
- Alıntı kontrolü cümlenin belgede geçtiğini kanıtlar; Gemini'nin o cümleyi doğru yorumladığını kanıtlamaz. Bu yüzden kaynak cümle her zaman gösterilir.
- Sorular ve ilgili maddeler cevap için Google Gemini'ye gönderilir. Kişisel bilgi yazma.
- Ücretsiz Gemini kotası model başına dakikada 15 istektir, ayrıca günlük sınır vardır. Her soru iki istek kullanır. Bir modelin kotası biterse diğeri devreye girer.
