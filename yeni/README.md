# KAYÜ Mevzuat Asistanı: nasıl çalışır?

Öğrencinin sorusunu 19 resmi belgede arar, bulduğu maddelere dayanarak cevap yazar ve dayandığı cümleyi gösterir. Bu yönteme **RAG** denir: önce *bul*, sonra *cevapla*.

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
python3 yeni/indeksle.py
```

Sunucuyu aç, tarayıcıda http://127.0.0.1:8000 adresine git:

```bash
python3 yeni/sunucu.py
```

## Denemelerle öğren

```bash
python3 yeni/ara.py "devamsızlık sınırı"
```

Aynı soru için dört aşamanın sonucunu alt alta gösterir. Hangi aşamanın neyi düzelttiğini görürsün.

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
- Ücretsiz Gemini kotası model başına dakikada 15 istektir. Her soru iki istek kullanır.
