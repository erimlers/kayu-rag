# KAYÜ Mevzuat Asistanı

Kayseri Üniversitesi öğrencilerinin yönetmelik ve yönergelerle ilgili sorularını, **resmî belgedeki maddeyi göstererek** cevaplayan yapay zekâ asistanı.

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google-Gemini-4285F4)
[![Lisans: MIT](https://img.shields.io/badge/Lisans-MIT-lightgrey)](LICENSE)

![Öğrenci çift anadal ortalamasını soruyor, asistan cevabı yazıyor ve dayandığı cümleyi yönergede işaretliyor](docs/demo.gif)

> Bu bir öğrenci projesidir, resmî bağlayıcılığı yoktur. Önemli işlemlerde Öğrenci İşleri'ne danışın.

## Bu proje ne işe yarar?

"Kaç gün gelmezsem kalırım?" gibi basit bir sorunun cevabı, 20 belge ve 141 sayfa arasında tek bir maddede yazar. Öğrencinin önce doğru belgeyi, sonra doğru maddeyi bulması, ardından da resmî dili çözmesi gerekir.

Mevzuat Asistanı bunu tek adıma indirir:

1. **Sorunu günlük dille sorarsın.** "ff alırsam ne olur" gibi kısa ve eksik yazılmış sorular da olur.
2. **Sade bir cevap alırsın.** Her kuralın yanında kaynak numarası bulunur.
3. **Kaynağı görürsün.** Numaraya tıklayınca ilgili madde açılır, cevabın dayandığı cümle işaretlenir. İstersen PDF'in kendisini açarsın.

Cevap belgelerde yoksa bunu söyler. Önceki soruyu da hatırlar; "peki yüksek lisansta?" diye devam edebilirsin.

**Sorulabilecek konular:** sınav ve not, devam ve kayıt, yatay geçiş, çift anadal ve yan dal, staj ve iş yeri eğitimi, yaz okulu, muafiyet, yüksek lisans ve doktora.

## Kurulum

Python 3.10 veya üstü ve ücretsiz bir [Gemini API anahtarı](https://aistudio.google.com/) gerekir.

```bash
git clone https://github.com/erimlers/kayu-rag.git
cd kayu-rag
pip install -r requirements.txt
cp .env.example .env
```

`.env` dosyasını açıp `GEMINI_API_KEY` satırına anahtarını yaz. Sonra belgeleri bir kez indeksle ve siteyi başlat:

```bash
python3 asistan/indeksle.py
python3 asistan/sunucu.py
```

Tarayıcıda http://127.0.0.1:8000 adresini aç. İlk çalıştırmada arama modelleri indirildiği için biraz bekleyebilirsin.

## Nasıl çalışır?

Proje **RAG** (Retrieval-Augmented Generation) yöntemini kullanır: yapay zekâ ezberinden konuşmaz, önce ilgili maddeler *bulunur*, sonra cevap yalnızca o maddelerden *yazılır*.

```mermaid
flowchart TD
    S[Öğrencinin sorusu] --> C[Gemini soruyu resmî dile çevirir]
    C --> V[Vektör araması: anlamı yakın parçalar]
    C --> B[BM25: aynı kelimeleri içeren parçalar]
    V --> R[RRF iki listeyi birleştirir]
    B --> R
    R --> K[Reranker en iyi adayları okuyup sıralar]
    K --> M[En uygun 6 maddenin tamamı]
    M --> G[Gemini cevabı yazar ve dayandığı cümleyi alıntılar]
    G --> D{Alıntı belgede var mı?}
    D -- Evet --> E[Cevap, sayfa numarası ve işaretli kaynak]
    D -- Hayır --> U[Kaynak silinir, kullanıcı uyarılır]
```

| Aşama | Ne yapılıyor? | Neden? |
|---|---|---|
| **Parçalama** | PDF'ler maddelere, maddeler 30 kelime örtüşen 170 kelimelik parçalara bölünür | Arama küçük parçada daha isabetlidir |
| **Soru çevirisi** | Soru ve sohbet geçmişi tam bir cümleye dönüşür | Öğrencinin dili ile mevzuatın dili farklıdır |
| **Vektör araması** | `intfloat/multilingual-e5-base`, 768 boyut, NumPy | Farklı kelimelerle yazılmış aynı anlamı yakalar |
| **BM25** | Türkçe ekler için kelime kökü destekli kelime araması | "AKTS", "FF" gibi birebir terimleri kaçırmaz |
| **RRF** | İki arama sonucunu sıralarına göre birleştirir | İki yöntemin puanları aynı ölçekte değildir |
| **Reranker** | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Soru ile metni birlikte okuyup sıralamayı düzeltir |
| **Cevap** | Gemini, yapılandırılmış JSON çıktısı | Cevap ile alıntı birbirinden ayrı gelir |
| **Alıntı kontrolü** | Kod her alıntıyı belge metninde arar, sayfayı kendisi bulur | Yapay zekânın uydurduğu kaynak ekrana çıkmaz |

Hazır bir RAG çatısı veya vektör veritabanı kullanılmaz; her adım okunabilir, sade Python koduyla yazılmıştır. Kodu adım adım öğrenmek için: [asistan/README.md](asistan/README.md).

## Ne kadar başarılı?

Son ölçüm: 18 Aralık 2026.

| Soru seti | Soru | Doğru sayfa ilk 3'te | Tam doğru cevap | Yanlış cevap |
|---|---:|---:|---:|---:|
| Geliştirme | 40 | %92,5 | %80,0 | %10,0 |
| Kısa ve bozuk yazılmış | 60 | %93,3 | %88,3 | %3,3 |
| Kilitli test | 80 | %100 | %96,2 | %0 |
| Cevabı belgelerde olmayan | 30 | - | %96,7 | %3,3 |

Kalan cevaplar kısmen doğrudur. Cevabı olmayan sorularda "tam doğru", bilginin belgelerde bulunmadığını söylemek demektir.

Bu sayıları okurken:

- İlk iki seti Gemini'nin cevabı yazmayan bir modeli, son iki seti Claude puanladı. Setler bu yüzden birbiriyle birebir kıyaslanamaz.
- Son satır, bu 30 soruya bakılarak yapılan düzeltmeden sonraki sonuçtur; öncesinde %76,7 idi. Diğer satırlar düzeltmeden önce ölçüldü.
- Kilitli set, projenin önceki sürümünde de kullanılmıştı. Yeni sorularda sonuç daha düşük çıkabilir.
- Tablo 19 belgeyle ölçüldü. 19 Aralık'ta Pedagojik Formasyon Esasları eklendikten sonra arama yeniden ölçüldü, ilk 3 oranları değişmedi. Cevaplar yeniden ölçülmedi.

Hatalı cevapların listesi ve önceki sürümle karşılaştırma [asistan/README.md](asistan/README.md#ölçülen-başarı-18-aralık-2026) içinde.

## Sınırları

- **Yakın konuda yanılabilir.** Cevap belgelerde yoksa nadiren de olsa bunu söylemek yerine benzer bir kuralı anlatabilir.
- **Alıntı gerçektir, yorum hatalı olabilir.** Kontrol, cümlenin belgede geçtiğini kanıtlar; doğru yorumlandığını kanıtlamaz. Karar vermeden maddeyi oku.
- **Yalnızca bu 20 belgeyi bilir.** Akademik takvimi, ücretleri, 2547 sayılı Kanun'u ve bölümlere özel kuralları bilmez.
- **Sorular Google Gemini'ye gönderilir.** Kişisel bilgi yazma. Sohbet geçmişi yalnızca kendi tarayıcında saklanır.
- **Ücretsiz Gemini kotası sınırlıdır.** Kota dolarsa yedek modele geçilir; o da dolarsa beklemek gerekir.

## Proje yapısı

```text
kayu-rag/
├── asistan/               Uygulama
│   ├── parcala.py         PDF'leri maddelere ve parçalara böler
│   ├── indeksle.py        Parçaları vektöre çevirip kaydeder
│   ├── ara.py             Vektör, BM25, RRF ve reranker ile arar
│   ├── cevapla.py         Cevabı yazdırır, alıntıları kontrol eder
│   ├── sunucu.py          Web sunucusu
│   ├── web/               Arayüz (HTML, CSS, JavaScript)
│   ├── test.py            Arama testi
│   └── test_cevap.py      Cevap testi
├── data/                  20 resmî PDF
├── eval/                  Test soruları
└── docs/                  README tanıtım GIF'i
```

Projenin ilk sürümü [git geçmişinde](https://github.com/erimlers/kayu-rag/tree/28ba4eb) duruyor.

## Testler

```bash
python3 asistan/test.py                # arama doğru sayfayı buluyor mu?
python3 asistan/test_cevap.py dev      # yazılan cevaplar doğru mu? (Gemini kotası kullanır)
```

<details>
<summary><b>Taranan 20 belge</b></summary>

**Yönetmelikler (3)**

- Ön Lisans ve Lisans Eğitim-Öğretim ve Sınav Yönetmeliği (12 sayfa)
- Lisansüstü Eğitim ve Öğretim Yönetmeliği (24 sayfa)
- YÖK Yatay Geçiş, Çift Anadal ve Yan Dal Yönetmeliği (13 sayfa)

**Yönerge ve esaslar (17)**

- AKTS Uygulama Yönergesi (4 sayfa)
- Azami Öğrenim Süresi Sonunda Mezun Olamayanlar Esasları (6 sayfa)
- Bologna Süreci Yönergesi (3 sayfa)
- Haklı ve Geçerli Nedenler Esasları (4 sayfa)
- İşletmede Mesleki Eğitim (İME) Esasları (7 sayfa)
- KAYÜ Kurum İçi Yatay Geçiş, Çift Anadal (ÇAP) ve Yan Dal Yönergesi (8 sayfa)
- Ön Lisans ve Lisans Özel Öğrenci Yönergesi (4 sayfa)
- Ön Lisans ve Lisans Sınav ve Başarı Değerlendirme Yönergesi (9 sayfa)
- Ön Lisans ve Lisans Uygulamalı Eğitimler (Staj) Yönergesi (10 sayfa)
- Yabancı Uyruklu Öğrenci Başvuru, Kabul ve Kayıt Yönergesi (7 sayfa)
- Mikro Yeterlilik Programı Esasları (5 sayfa)
- Ders Muafiyeti ve İntibak İşlemleri Yönergesi (4 sayfa)
- Yabancı Dil ve Bilgisayar Muafiyet Sınavları Esasları (5 sayfa)
- Önceki Öğrenmelerin Tanınması Esasları (3 sayfa)
- Pedagojik Formasyon Eğitimi Esasları (7 sayfa)
- Seçmeli Dersler Yönergesi (3 sayfa)
- Yaz Okulu Eğitim Öğretim Yönergesi (3 sayfa)

</details>

## Lisans

Kod [MIT lisansı](LICENSE) ile paylaşılmıştır. Mevzuat metinlerinin ve üniversite logosunun hakları Kayseri Üniversitesi'ne aittir.
