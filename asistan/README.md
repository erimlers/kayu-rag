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

## Ölçülen başarı

Doğru sayfanın bulunma oranı (18 Aralık 2026, 19 belge). "Eski", projenin [ilk sürümüdür](https://github.com/erimlers/kayu-rag/tree/28ba4eb):

| Soru seti | İlk1 eski / yeni | İlk3 eski / yeni | İlk6 eski / yeni |
|---|---|---|---|
| dev (40) | %62,5 / %72,5 | %92,5 / %92,5 | %97,5 / %97,5 |
| noisy, kısa ve bozuk (60) | %76,7 / %71,7 | %90,0 / %93,3 | %95,0 / %98,3 |
| test_locked (80) | %96,2 / %87,5 | %100 / %100 | %100 / %100 |

**20. belge eklendikten sonra (19 Aralık 2026):** Pedagojik Formasyon Esasları eklenip arama yeniden ölçüldü. İlk 3 ve ilk 6 oranları üç sette de aynı kaldı. İlk 1'de noisy %71,7'den %70,0'a indi, test_locked %87,5'ten %88,8'e çıktı; ikisi de birer soruluk fark. Yeni belge için yazılan 6 soruda (`eval/formasyon.json`) doğru sayfa 5 soruda ilk 3'te, 6 soruda ilk 6'da.

Yazılan cevapların puanı (19 Aralık 2026, yeni talimatla):

| Soru seti | Puanlanan | Doğru | Kısmen | Yanlış |
|---|---|---|---|---|
| dev, cevabı olan | 40/40 | %85,0 (34) | %10,0 (4) | %5,0 (2) |
| dev, cevabı olmayan | 10/10 | %100 (10) | %0 | %0 |
| noisy | 60/60 | %90,0 (54) | %8,3 (5) | %1,7 (1) |
| test_locked | 80/80 | %97,5 (78) | %2,5 (2) | %0 |
| unanswerable, cevabı olmayan (18 Aralık) | 30/30 | %96,7 (29) | %0 | %3,3 (1) |

- **Kim puanladı:** Hepsini Claude, cevapları referans cevaplarla karşılaştırarak, kararsız kaldığında belgedeki maddeye bakarak okudu. İkinci bir puanlayan yok. Önceki ölçümde dev %80,0 ve noisy %88,3 idi ama onları `gemini-3.5-flash-lite` puanlamıştı; puanlayan değiştiği için aradaki fark kesin bir iyileşme sayılmaz. test_locked'ı önceki ölçümde de Claude okumuştu (%96,2).
- **Belgeyle uyuşmayan referanslar:** dev setinde 16, 17, 33, 38, 39 ve 40. soruların `dogru_cevap` alanı belgelerde yazanla uyuşmuyor (örneğin 33 devamsızlık notuna FD diyor, yönetmelikte NT yazıyor). Bu 6 soruda belge esas alındı ve cevaplar doğru sayıldı. Referansa birebir bakılsaydı dev %70,0 (28/40) olurdu.
- **Belge sayısı:** noisy'nin 52 cevabı ve unanswerable 19 belgeyle, kalan bütün cevaplar 20 belgeyle yazıldı.
- **Yanlış (3):** D-N10 ("MYP dersi" için en az 10 öğrenci kuralına "yer almıyor" diyor), dev 21 (lisanstaki 45 kredi sınırını bulamayıp "yer almıyor" diyor), dev 23 (ders muafiyeti puanı olan 50'yi hazırlık muafiyeti puanı gibi veriyor).
- **Kısmen (11):** dev 22, 27, 35, 36; noisy B-N03, C-N15, D-N03, D-N07, D-N11; test_locked A-T20 (tek ders sınavından sonra başvurulacağı eksik), C-T05 (KAYÜ yönergesi ile YÖK yönetmeliğinin çeliştiğini söylemiyor).
- **Alıntı kontrolü:** dev, noisy ve test_locked setlerindeki 190 cevapta 303 alıntı belgede bulundu, 3 alıntı bulunamadığı için silindi. Bu yüzden dev 10 ve A-T06 doğru cevap veriyor ama kaynak gösteremiyor.
- **Cevapsız set, düzeltmeden önce ve sonra:** İlk ölçümde 30 sorunun 23'ü doğru, 3'ü kısmen, 4'ü yanlıştı. Sistem cevap yoksa benzer bir kuralı anlatıyordu (yurt başvurusu sorulunca yatay geçiş tarihleri gibi). `cevapla.py` içinde Gemini artık cevaptan önce ne sorulduğunu ve maddenin tam o konuyu anlatıp anlatmadığını yazıyor. Sonuç 29 doğru, 1 yanlış: D-U02, muafiyet *sınavı* sorulunca genel muafiyet itirazının süresini veriyor.
- Düzeltme bu 30 soruya bakılarak yapıldığı için sistemin görmediği 20 soruyla da denendi: cevabı olmayan 14 sorunun hiçbirinde uydurma kural yok; cevabı olan 6 sorunun 5'i doğru, 1'i kısmen (stajı işletmede mesleki eğitim maddesiyle cevapladı).
- **Yan etki kontrolü tamamlandı:** Cevabı olan 180 sorunun hepsi yeni talimatla yeniden yazıldı. 5 cevap bilginin yer almadığını söylüyor. İkisi yanlış (D-N10, dev 21), biri eksik (dev 27), ikisinde bilgi gerçekten belgelerde yok (dev 39, 40). D-N10 düzeltmenin yan etkisi: doğru madde Gemini'ye gitti ama "MYP" soru çevirisinde "merkezî yerleştirme puanı" sanıldığı için cevap sayılmadı; eski talimat bu soruyu doğru cevaplıyordu. dev 21'de ise arama doğru maddeyi bulamadı.
- **D-N10 ölçümden sonra düzeltildi:** Soru çevirisine kısaltmaların açılımı eklendi, arama da "MYP" yerine "mikro yeterlilik programı" arıyor. D-N10 ve 3 yeni MYP sorusu denendi, dördü de doğru cevaplandı. noisy soruları yeni çeviriyle yeniden arandı: ilk 3'te 56/60 aynı kaldı, ilk 6'da 59'dan 60'a çıktı. Tablodaki cevap puanları bu düzeltmeden öncesine aittir.
- **Eskiye göre kötüleşen 4 soru:** D-N10, dev 21, D-N03 (AKTS'nin iş yükü ölçüsü olduğunu artık söylemiyor), D-N07 (DD/DC notları için değişim programı şartını herkese uyguluyor).
- test_locked seti eski sistem geliştirilirken de kullanılmıştı; sıfırdan yazılmış sorularda sonuç daha düşük çıkabilir.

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
