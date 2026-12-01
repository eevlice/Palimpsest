# Değişiklikler

## 1.3.0 — 2026-12-01

### Yeni
- **Yeni PDF okuyucusu.** Sayfa düzeni ve okuma sırası (sütunlar, başlıklar, kutular, listeler, diyaloglar, dipnot
  ve kaynakça girdileri) artık bir düzen modeliyle (Marker) okunur; metnin kendisi yine PDF'ten alınır, kaybolmaz.
  Paragrafların yanlış yerden bölünmesi ve alıntı, liste, başlık gibi rollerin karışması belirgin azaldı.
- **Görseller dosya olarak.** Görseller ve diyagramlar yer tutucu yazı yerine görselin kendisi olarak gelir:
  çeviri ekranında görünür, Word çıktısına gömülür. Bir diyagramın parçaları tek görselde birleşir.
- **Künye sayfası** (© ve ISBN'li sayfa) gövde yazısıyla dizilmiş olsa da çeviriden çıkarılır.
- **Kontrol ekranı:** sayfada hiçbir bloğa düşmeyen satırlar kaybolmaz; "Bu satırlar nereye ait?" diye sorulur
  (üstteki bloğa ekle / ayrı paragraf / atılsın).

### Değişenler
- Görsel ve diyagram içindeki yazılar çevrilmez, ayrı paragraf olmaz.
- **Kurulum:** uygulama klasöründeki ortam yaklaşık 1,4 GB yer tutar. İlk açılışta PDF okuyucusunun modelleri bir
  kez iner (yaklaşık 150 MB, bir iki dakika); internet yoksa uygulama yine açılır, PDF içe aktarma internetli bir
  sonraki açılışta hazır olur.
- **Lisans:** PDF okuyucusunun modelleri RAIL-M lisanslıdır: kişisel kullanım ve geliri 5 milyon doların altındaki
  kuruluşlar için serbest.

### Bilinen sınırlar
- Renkli zeminli bazı kutular kutu olarak tanınmıyor (içindeki maddeler liste olarak gelir).
- Çizgisiz tablolar metin olarak gelir.
- Windows başlatıcısı (`start.bat`) gerçek bir Windows'ta denenmedi.

## 1.2.0 — 2026-10-26

### Yeni
- **Kontrol ekranı.** PDF içe aktarıldıktan sonra, ücretli kurulumdan önce, içe aktarıcının emin olmadığı yerler
  sayfa görüntüsünün yanında tek tek sorulur. Benzer yerler tek soruda toplanır (kaynakça, tablo, aynı görünen
  satırlar); "Tek tek sor" ile grup açılıp her yer ayrı cevaplanabilir. Bir alıntı ya da övgü ile altındaki isim
  satırı birlikte sorulur.
- **Projede rol değiştirme.** Bir paragrafın rolü (başlık, epigraf, alıntı, şiir, atıf, kutu…) çeviri ekranında
  değiştirilebilir.
- **Birimler.** Birkaç paragraflık epigraf, alıntı, şiir ve kutular tek parça olarak tanınır ve birlikte değişir.
- **Notlar.** Birkaç sayfaya yayılan son notlar ve harfli ya da simgeli (*, †) dipnotlar eşleştirilir; eşleşmeyen
  notlar kontrol ekranında sorulur.
- **İçindekiler** çeviriden çıkarılır, başlıkları doğrulamak için kullanılır; istenirse kontrol ekranından geri
  alınır.
- **Ön sayfalar.** Künye ve başlık sayfası dışındaki ön sayfa metni (ithaf, övgüler, yazar notu) korunur ve sayfa
  başına "çevrilsin mi?" diye sorulur.

### Değişenler
- Homebrew ile dağıtım bırakıldı; kurulum yalnız başlatıcılarla.

### Bilinen sınırlar
- Başlık seviyeleri (kısım/bölüm/alt başlık) bazı kitaplarda doğru çıkmıyor.
- Görsel kutular (renkli zeminli kutular, şekil başlıkları) her zaman tanınmıyor.
- Windows başlatıcısı (`start.bat`) gerçek bir Windows'ta denenmedi.

## 1.1.0 — 2026-10-25

### Yeni
- **PDF içe aktarma.** Kitabı PDF olarak yükleyebilirsiniz: başlıklar, paragraflar, listeler, epigraf, alıntı,
  şiir, atıf ve kutular ayrı ayrı tanınır; görseller ve tablolar yer tutucu ya da tablo olarak gelir, dizin
  çeviriye girmez. Üst/alt bilgi, sayfa numarası, filigran ayıklanır; sayfa geçişinde bölünen paragraflar ve
  satır sonu tireleri birleştirilir.
- **Kaynak önizleme.** Her paragrafın yanından PDF'teki sayfasını, paragraf işaretli olarak açabilirsiniz.
- **Dipnot ve son notlar.** Sayfa altı dipnotları ve kitap/bölüm sonundaki "Notes" bölümleri metindeki atıflarla
  eşleştirilir; her not, ona ilk atıf yapan paragrafın hemen ardına gelir. Eşleşmeyenler işaretlenir.
- **Kitap içi sayfa göndermeleri** ("see p. 42" gibi) işaretlenir: Türkçe baskıda sayfa numarası değişeceği için
  kenarda küçük bir simge, Word çıktısında yorum olarak.
- **Taranmış PDF'ler.** Metin katmanı olmayan taranmış PDF açık bir mesajla reddedilir (ne yapılacağıyla); OCR
  katmanı bozuksa yedek bir okuyucuyla yeniden okunur, yine de çok bozuksa reddedilir. Taranmış sayfalarda şüpheli
  sözcüklerin altı noktalı çizilir; tıklayınca kaynak sayfa açılır.
- **Word dışa aktarma.** Çeviri, biçemleriyle (başlıklar, epigraf, alıntı, şiir, dipnotlar) Word dosyası olarak;
  ayrıca kaynak | çeviri iki sütunlu bir redaksiyon kopyası.

### Değişenler
- **Markdown dışa aktarma** artık `<proje adı>.md` olarak iniyor (önceden `.txt`).
- **Başlatıcılar** (`start.command`, `start.bat`) kütüphaneleri uygulama klasöründeki kendi ortamına (`.venv`)
  kurar ve bir güncelleme yeni kütüphane getirdiğinde onu kendiliğinden kurar. İlk açılış birkaç dakika sürebilir.
  İnternet yokken ilk açılış durur ve nedenini söyler; daha önce kurulmuş bir ortam varsa onunla açılır.
- Varsayılan model Claude Opus 5.5; model listesi güncellendi.

### Düzeltilenler
- Türkçe ayarlı sistemlerde arama ve sözlükte "I" harfinin bozulması.
- Kurulum özetinin kesik ya da biçimsiz gelmesi artık kabul edilmiyor.
- Model bir dipnot işaretinin önüne boşluk koyduğunda dipnot numarası sözcükten ayrık kalıyordu.

### Bilinen sınırlar
- Windows başlatıcısı (`start.bat`) gerçek bir Windows'ta denenmedi.

## 1.0.0 — 2026-08-04
- İlk yayın: kitabı bir kez okuyup özet ve terim listesi çıkaran, paragraf paragraf çeviren, çalışmayı otomatik
  kaydeden yerel çeviri aracı; Homebrew ile kurulum.
