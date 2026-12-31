# ◈ NOVA FINANCE

Minimalist Dark Neon tasarıma sahip, **Python (CustomTkinter)** tabanlı yerel kişisel finans, nakit akışı ve bütçe takip uygulamasıdır. Banka ekstrelerinizi (`CSV` / `XLSX`) içe aktararak tüm harcamalarınızı, aboneliklerinizi, taksitlerinizi ve yatırımlarınızı yerel bir **SQLite** veritabanında analiz eder.

---

## 🎯 Amacı Nedir?

Klasik bütçe uygulamalarında her kahveyi, market alışverişini veya transferi tek tek elle girmek bir süre sonra sürdürülemez hale gelir. **NOVA FINANCE** bu sorunu ortadan kaldırmak için tasarlandı:

- Bankanızdan indirdiğiniz hesap hareketleri dosyasını tek tıkla içeri aktarırsınız.
- Uygulama, **bir sonraki maaş / harçlık gününüze kadar kaç gün kaldığını** ve elinizdeki güncel bakiyeyi hesaplar.
- **"Ay sonuna kadar günde ne kadar harcayabilirim?"** sorusuna hem **Sabit Günlük Hedef** hem de harcamalarınıza göre her gün güncellenen **Dinamik Günlük Limit** ile anlık cevap verir.
- Yaklaşan sabit aboneliklerinizi ve taksitlerinizi bakiyenizden düşerek, gerçekten harcayabileceğiniz **net günlük limiti** görmenizi sağlar.

---

## ⚙️ Nasıl Çalışır?

1. **Ekstreni İndir ve Yükle:** Bankanızın mobil uygulamasından veya internet şubesinden hesap hareketlerinizi `CSV` ya da `XLSX` formatında indirin ve üst menüdeki **`+ Ekstre Yükle`** butonuyla uygulamaya aktarın. Aynı ekstreyi tekrar yükleseniz bile mükerrer işlemler otomatik olarak atlanır.
2. **Otomatik Sınıflandırma:** İşlemleriniz; **Ana Gelir**, **Harcama**, **Yatırım**, **Kredi Kartı**, **Arkadaş Transferi** ve **Kendi Hesaplarım Arası Transfer** olarak otomatik ayrıştırılır ve kategorilere (Market, Yeme-İçme, Ulaşım vb.) atanır.
3. **Dönem ve Günlük Limit Hesabı:** Uygulama gelir girişlerinizi (veya belirlediğiniz sabit takvim gününü) baz alarak dönem başlangıcını tespit eder. Güncel bakiyenizi bir sonraki gelir gününe kadar kalan gün sayısına bölerek **Dinamik Günlük Limitinizi** her gün yeniden hesaplar.
4. **Harcama Simülasyonu ve Takip:** Büyük bir harcama yapmadan önce **"Bunu Alsam Ne Olur?"** simülatörüne tutarı yazıp kalan günlerdeki günlük limitinizin ne kadar düşeceğini görebilir, grafikteki herhangi bir güne tıklayarak o günün tüm detaylarını inceleyebilirsiniz.
5. **Sabit Ödemeler ve 30 Günlük Tahmin:** Abonelik ve taksitlerinizi girdiğinizde ekstreden otomatik eşleştirme yapılır; fiyat artışı olursa uyarı verilir ve harcama hızınıza göre 30 gün sonraki tahmini bakiyeniz (İyimser / Beklenen / Temkinli) hesaplanır.

---

## ✨ Özellikler

- **Genel Bakış & Nakit Akışı:** Güncel bakiye, aylık gelir, net harcama, sabit ve dinamik günlük limit grafikleri, gün detayı ve **"Bunu Alsam Ne Olur?"** harcama simülatörü.
- **İşlemler & Harcama Analizi:** Arama, kategori/tür filtreleme, işlem düzenleme, **işlem bölme (Split)**, haftanın günlerine göre harcama alışkanlıkları, en çok gidilen 5 işyeri ve arkadaş transferleri netleştirmesi.
- **Akıllı Analiz:** 30 günlük iyimser, beklenen ve temkinli bakiye senaryoları ile otomatik harcama uyarıları.
- **Planlama:** Sabit abonelik takibi (ekstreden otomatik eşleştirme ve fiyat artışı uyarısı), taksitli harcamalar, 3 aylık ödeme tahmini ve hedef kumbara.
- **Portföy & Bankalar:** Banka ve yatırım kanalı bazlı portföy dağılımı, zaman içinde kümülatif yatırım grafiği ve hızlı ekstre yükleme.
- **Tamamen Yerel & Gizli:** Tüm verileriniz yalnızca kendi bilgisayarınızda (`butce_veritabani.db`) saklanır; dış sunucuya gönderilmez.

---

## 🛠 Gereksinimler

- **Python 3.9 veya üzeri:** [Python İndir](https://www.python.org/downloads/)  
  *(Windows kurulumunda **"Add python.exe to PATH"** seçeneğini işaretleyin.)*

Gerekli kütüphaneleri proje klasöründe tek komutla kurun:

```bash
pip install -r requirements.txt
```

*(Windows'ta `pip` tanınmazsa `py -m pip install -r requirements.txt` komutunu kullanabilirsiniz.)*

---

## 🚀 Çalıştırma

Windows'ta **`baslat.bat`** dosyasına çift tıklayabilir veya terminalden şu komutu çalıştırabilirsiniz:

```bash
python app.py
```

---

## 📁 Proje Yapısı

- `app.py` — Ana uygulama ve sayfa yönetimi
- `core.py` — Ekstre ayrıştırma (`CSV`/`XLSX`), sınıflandırma, dönem analizi ve SQLite veritabanı motoru
- `charts.py` — Matplotlib tabanlı koyu tema grafik motoru
- `ui_components.py` — Özel CustomTkinter bileşenleri ve akıcı kaydırma kontrolcüsü
- `theme.py` — Dark Neon renk paleti ve Türkçe para birimi biçimlendirme
- `config.json` — Dönem kuralları, kategori anahtar kelimeleri ve banka listesi
- `baslat.bat` — Windows hızlı başlatıcı

---

## 👨‍💻 Geliştirici

- **GitHub:** [https://github.com/Selampakk](https://github.com/Selampakk)
- Uygulama içindeki **Geliştirici** sekmesinden doğrudan ulaşabilirsiniz.