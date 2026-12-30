# aion2market

Aion 2 market fiyat takipçisi. Faz 0: oyunun TCP trafiğini Npcap ile **pasif** olarak kaydeder (oyuna paket gönderilmez, bellek okunmaz).

## Kurulum

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

Npcap kurulu olmalı (WinPcap uyumlu mod açık). Npcap "yalnızca yönetici" modunda kurulduysa terminali Yönetici olarak aç.

## Kullanım

```bash
# Oyunun süreçlerini ve bağlantılarını göster
.venv\Scripts\python -m aion2market.capture --list

# Kaydet (Ctrl+C ile dur); 443 = TLS telemetri, oyun protokolü değil
.venv\Scripts\python -m aion2market.capture --exclude-port 443
```

Varsayılan ağ arayüzü ve loopback birlikte dinlenir. ExitLag gibi araçlar oyunu `127.0.0.1` üzerindeki yerel bir proxy'ye bağladığı için oyun trafiği loopback'ten geçer.

Çıktı `captures/<tarih>/` klasörüne yazılır:

- `raw.pcap`: sadece oyun paketleri (Wireshark'ta açılabilir)
- `index.jsonl`: her veri parçasının zamanı, yönü ve akıştaki konumu
- `connNN_*/c2s.bin`, `s2c.bin`: sıraya dizilmiş ham akış (istemciden sunucuya / sunucudan istemciye). Kayıp paketlerin yeri sıfırla doldurulur ve `index.jsonl` dosyasına `gap` olarak yazılır.

## Protokol ve rapor

Sunucudan gelen akışın çerçeve yapısı ve LZ4 açma işlemi [protocol.py](src/aion2market/protocol.py) içinde. İstemciden giden akış anahtar değişiminden sonra şifreli olduğu için çözülmüyor.

```bash
# Hangi opcode ne zaman, kaç kez, ne boyutta geldi
.venv\Scripts\python -m aion2market.report captures\<kayıt>

# Belirli opcode'ların örnek içeriği (bir saatten sonrası için)
.venv\Scripts\python -m aion2market.report captures\<kayıt> --after 04:44:20 --opcode 0x8a05
```

## Market trafiğini çözme (SSLKEYLOGFILE)

Oyunun libcurl/OpenSSL'i `SSLKEYLOGFILE` kullanıcı ortam değişkenine uyuyor ve TLS 1.3 oturum anahtarlarını dosyaya yazıyor. Değişken ayarlandıktan sonra Steam'in tamamen kapatılıp yeniden açılması gerekir.

```powershell
[Environment]::SetEnvironmentVariable('SSLKEYLOGFILE', "$PWD\captures\sslkeys.log", 'User')
# geri almak için:
[Environment]::SetEnvironmentVariable('SSLKEYLOGFILE', $null, 'User')
```

```bash
.venv\Scripts\python -m aion2market.capture
.venv\Scripts\python -m aion2market.tls13 captures\<kayıt> captures\sslkeys.log
```

Her bağlantı klasörüne `c2s.plain`, `s2c.plain` ve `http.txt` yazılır. **Bu dosyalarda ve `sslkeys.log`'da oturum token'ları var; paylaşma.** `captures/` git'e girmez.

### Market API'si (`qos-api.g.nc.com`, JSON)

| İstek | Ne döner |
|---|---|
| `POST /trade/v1.0/sales/valid/summary/min_unit_price` `{"game_server_id":12306}` | Sunucudaki **tüm** itemlerin en düşük birim fiyatı ve ilan sayısı (~560 item) |
| aynı uç + `"game_item_keys":"610610015"` | Tek item için aynı özet |
| `POST /trade/v1.0/sales/valid/pages` `{"game_server_id":"12306","page_no":1,"page_size":100,"game_item_keys":"…","sort":{"key":"SalePrice","order_by":"ASC"}}` | İlanlar: `game_item_quantity`, `sale_price`, `unit_price`, `effective_from/to`, `grade_id`, `category_id`; `has_next_page` |
| `GET /trade/v1.0/policies` | Komisyon oranları, sıralama/arama seçenekleri |
| `GET /trade/v1.0/me/earnings`, `/me/sales`, `/me/favorites` | Kendi satışların |

- Doğrulama (29 Ekim 2026, 23:37 sunucu saati): `610610015` için 80 ilan vardı. 1 adetlik en ucuz ilan 81.999 idi; bu, oyunda not edilen Pure Odyle 82.000 ile uyuşuyor. Özetteki `min_unit_price` 56.500 ise yığın ilanlarının birim fiyatı.
- `game_server_id` iki biçimde geçiyor: `2306` (karakter sunucusu) ve `12306` (market). Para birimi item'ı `930100031`.
- Yanıtlarda item adı yok, sadece `game_item_key` var. Ad eşlemesi ayrıca tutulmalı.

## Fiyat servisi (Faz 2)

443 trafiğini pasif dinler, TLS sunucu adı `qos-api.g.nc.com` olan bağlantıları anahtar dosyasıyla çözer ve `/trade/v1.0/sales/` yanıtlarını `data/market.db` dosyasına yazar. Oyunda market ekranını açtığında ya da bir item aradığında kayıt düşer. Servis kendisi hiçbir istek göndermez.

```bash
# Canlı (Ctrl+C ile dur). Anahtar dosyası SSLKEYLOGFILE değişkeninden bulunur.
.venv\Scripts\python -m aion2market.service run

# Eski kayıtları veritabanına aktar (aynı veri iki kez yazılmaz)
.venv\Scripts\python -m aion2market.service replay captures\<kayıt>

# Item koduna ad ver, son fiyatları gör
.venv\Scripts\python -m aion2market.service name 610610015 "Pure Odyle"
.venv\Scripts\python -m aion2market.service show odyle
```

Tablolar:
- `price_snapshots`: item başına en düşük birim fiyat ve ilan sayısı. Market açıldığında tüm itemler için (~560) bir kez gelir.
- `listings`: arama sonucu sayfasındaki her ilan (adet, toplam, birim fiyat).
- `items`: senin verdiğin adlar.
- `responses`: ham JSON gövdeleri (başlıklar ve token'lar saklanmaz), ileride yeniden işlemek için.

Zaman damgası, yanıttaki sunucu saatinden (`loaded`) alınır.

## MCP sunucusu (Faz 3)

`data/market.db`'yi okuyan stdio MCP sunucusu. Proje kökündeki `.mcp.json` sayesinde bu klasörde açılan Claude Code oturumları onu görür (ilk seferde onay ister).

```bash
.venv\Scripts\python -m aion2market.mcp_server
```

| Araç | Ne yapar |
|---|---|
| `get_price(item)` | Son bilinen fiyat: piyasa geneli en düşük birim fiyat + son aramadaki 1 adetlik en ucuz ilan |
| `price_history(item, days=7)` | Kaydedilen fiyat noktaları (değişmeyen ardışık noktalar atlanır) |
| `cheapest_listings(item, limit=10, quantity=None)` | Son aramadaki en ucuz ilanlar; `quantity=1` sadece tekli ilanlar |
| `watch_item(item, target_price=None)` / `unwatch_item(item)` / `list_watchlist()` | İzleme listesi; hedef fiyatın altına inen item işaretlenir |
| `name_item(item_key, name)` / `recent_searches()` | Koda ad verme; son aranan itemlerin kodları |
| `recent_alerts(limit=10)` | Gönderilen fiyat bildirimleri |

`item` bir ad (kısmi, büyük/küçük harf duyarsız) ya da sayısal `game_item_key` olabilir. Her yanıt fiyatın ne kadar eski olduğunu (`as_of`, `age_minutes`) içerir; fiyatlar yalnızca servis çalışırken oyunda market açıldığında güncellenir. Veritabanı yolu `AION2_DB` ile değiştirilebilir.

## Fiyat arayüzü

Tüm itemleri ve fiyat değişimlerini gösteren yerel web sayfası. Sadece bu bilgisayardan erişilir (`127.0.0.1`), internet gerekmez.

```bash
.venv\Scripts\python -m aion2market.dashboard      # tarayıcıda http://127.0.0.1:8765 açılır
```

- Her item için üç değişim: **son listeleme** (bir önceki market açılışına göre), **7 gün** ve **30 gün**. Dönem seçilince liste o döneme göre en çok düşenden sıralanır; her sütun başlığına tıklayarak sıralama değiştirilir.
- Arama (ad ya da kod), sadece düşenler/yükselenler, en az ilan sayısı, sadece adı olanlar filtreleri.
- **⊘ Gizle:** görmek istemediğin itemleri listeden çıkarır. Kurallar nadirlik ve kategori birleşimiyle çalışır (ör. "Epic · tüm zırh"; oyundaki renkler: Common beyaz, Rare yeşil, Epic mavi, Unique sarı, Heroic turuncu); tek bir item da detay panelinden gizlenebilir. Ayar veritabanında (`meta` tablosu, `ui.exclude`) saklanır, tarayıcı değişse de kalır.
- **Favoriler:** satırdaki ☆ yıldızına tıklamak item'ı favorilere (izleme listesine) ekler ya da çıkarır; "★ Sadece favoriler" kutusu listeyi süzer. Favoriye hedef fiyat detay panelinden verilir; hedef yoksa fiyat 7 gün ortalamasının %20 altına inince bildirim gelir.
- **Klavye:** `/` arama kutusuna gider, ↑ ↓ satırlar arasında gezer, Enter detayı açar, Esc kapatır. Açık filtreler tablonun üstünde etiket olarak görünür, tıklayınca kalkar.
- Satıra tıklayınca detay paneli: fiyat grafiği, ad verme, izleme listesine alma ve hedef fiyat, son aramadaki ilanlar.
- Kayıtlar 7/30 günden kısaysa değişim eldeki en eski kayda göre hesaplanır ve `*` ile işaretlenir.
- Aynı market açılışında saniyeler arayla gelen kayıtlar tek listeleme sayılır (5 dakika kuralı).
- **7 gün ortalaması ("7 gün ort."):** fiyatların karşılaştırıldığı referans; son 7 günün fiyat kayıtlarının ortalaması, uç değerler hariç. En az 3 kayıt gerekir.
- **Uç değerler:** her item için son 30 günün medyan fiyatına bakılır. Bunun 3 katından yüksek ya da 4'te 1'inden düşük kayıtlar (ör. markette tek kalan 10.000.000'lik uydurma ilan) değişim tabanı, trend grafiği ve 30 günlük en düşük/en yüksek hesabına katılmaz. Şu anki fiyat uç değerdeyse ⚠ ile işaretlenir; çok yüksekse değişim gösterilmez, çok altındaysa gösterilir (fırsat olabilir). 5'ten az kaydı olan itemlere dokunulmaz.
- Sayfa 30 saniyede bir kendini yeniler; servis çalışırken market açtıkça yeni fiyatlar gelir.

### Masaüstü uygulaması (release)

Geliştirirken `service run` + `dashboard` tarayıcıda kullanılır. Dağıtılan sürüm ise ikisini tek süreçte çalıştıran, kendi penceresi olan bir exe'dir ([app.py](src/aion2market/app.py); pencere Windows'un Edge WebView2'si ile açılır).

```bash
.venv\Scripts\python -m aion2market            # uygulama penceresi
.venv\Scripts\python -m aion2market --browser  # aynısı tarayıcıda
```

- Veriler `%LOCALAPPDATA%\aion2market` klasöründe durur (`market.db`, `app.log`). `--db` ya da `AION2_DB` ile değiştirilebilir.
- Npcap yoksa uygulama yine açılır, ama canlı kayıt yapmaz; sadece arka plan kaynakları (item adları, ortak veri, aion2.exchange) çalışır. Bu durumda sağ üstte indirme bağlantısı görünür; canlı kaydın durumu ayarlar menüsünde yazar. Npcap varsa ve `SSLKEYLOGFILE` ayarlı değilse, ayarlamak için onay istenir; onaydan sonra Steam'in yeniden başlatılması gerekir.
- Ortak veri: uygulama ilk açılışta ortak depodan kendi anahtarını alır ve fiyatları diğer kullanıcılarla dakikada bir eşitler; sağ üstteki ayarlar menüsünden kapatılabilir. Deponun kurulumu ve korumaları: [cloud/README.md](cloud/README.md).
- Pencere kapanınca servis de durur.

Exe'yi derlemek için:

```bash
.venv\Scripts\pip install -e ".[app]"
.venv\Scripts\pyinstaller aion2market.spec     # dist\Aion2Market.exe
```

Kurulum dosyası ([installer/aion2market.iss](installer/aion2market.iss), Inno Setup 6) exe'den sonra derlenir:

```bash
iscc /DAppVersion=0.1.0 installer\aion2market.iss   # dist\Aion2Market-Setup-0.1.0.exe
```

Kurulum yönetici izni istemez (`%LOCALAPPDATA%\Programs\Aion 2 Market`). Sihirbazda bir Npcap sayfası var: Npcap kuruluysa canlı kaydın aktif olacağını söyler, değilse Npcap ile daha güncel fiyat alınacağını anlatır ve kurulumdan sonra indirme sayfasını açmayı önerir. Kaldırıcı, uygulamanın veri klasörünü gösteren `SSLKEYLOGFILE` değişkenini siler ve veri klasörünün de silinip silinmeyeceğini sorar.

GitHub'da `v*` etiketi gönderilince [release.yml](.github/workflows/release.yml) testleri çalıştırır, exe'yi ve kurulum dosyasını derler, ikisini de release'e ekler: `git tag v0.1.0 && git push origin v0.1.0`. Npcap'in lisansı kurulum dosyasına gömülmesine izin vermediği için kullanıcı onu kendisi kurar.

#### İmzalama

İmzasız exe'lerde Windows SmartScreen "Unknown publisher" uyarısı gösterir. [installer/sign.ps1](installer/sign.ps1) dosyaları bir kod imzalama sertifikasıyla imzalar (signtool, SHA-256, zaman damgası). Sertifika tanımlı değilse hiçbir şey yapmaz, yani derleme imzasız devam eder.

- **Yerelde** (sertifika Windows deposunda ya da donanım token'ında; Windows SDK'nın signtool'u gerekir):

  ```powershell
  $env:AION2_SIGN_THUMBPRINT = "<sertifika parmak izi>"
  installer\sign.ps1 dist\Aion2Market.exe
  iscc /DAppVersion=0.1.0 "/Ssigner=powershell -NoProfile -ExecutionPolicy Bypass -File `$q$PWD\installer\sign.ps1`$q `$f" installer\aion2market.iss
  ```

  Sertifika `.pfx` dosyasıysa parmak izi yerine `AION2_SIGN_PFX` (dosya yolu) ve `AION2_SIGN_PFX_PASSWORD` kullanılır. Zaman damgası sunucusu `AION2_SIGN_TIMESTAMP` ile değiştirilebilir.
- **GitHub'da:** `AION2_SIGN_PFX_BASE64` (`.pfx` dosyasının base64 hali) ve `AION2_SIGN_PFX_PASSWORD` secret'ları tanımlanınca release iş akışı exe'yi, kurulum dosyasını ve kaldırıcıyı imzalar.

İmzalamak uyarıdaki yayıncı adını düzeltir. "Windows protected your PC" ekranı ise sertifika yeterince indirme itibarı kazanınca kaybolur.

### Fırsatlar sayfası

Arayüzde üstteki **Fırsatlar** sekmesi, şu an alıp satmaya değer görünen itemleri listeler. Hesap [pricing.py](src/aion2market/pricing.py) içinde:

- **Satış hedefi ve satılma ihtimali:** ilan 3 gün durur. Son 7 ve son 2 günde fiyatın bir seviyede ya da üstünde geçirdiği sürenin payı, o seviyeden 3 günde satılma ihtimalini verir (%5 + 0,4 × pay). Ortalama eline en çok geçen seviye hedef olur.
- **Beklenen kâr:** satılırsa hedef fiyat − kesinti − alış; satılmazsa bugünkü fiyattan çıkış ve yeniden ilan ücreti. İkisinin ihtimalle ağırlıklı ortalaması.
- **Listeye giriş:** beklenen getiri en az %10, en az 5 ilan, 3 günlük geçmiş; fiyat uydurma bir uç değer değil. Ayrıca dönüştürüp satınca vergi sonrası en az %10 bırakan malzemeler.

Kuralların geçmişte tutup tutmadığını kayıtlı fiyatlarla ölçmek için (veritabanını değiştirmez):

```bash
.venv\Scripts\python scripts\backtest.py --start 2026-12-05 --end 2026-12-19 --step 3
```

22 Aralık 2026 ölçümü: 5–19 Aralık'ta harcanan Kinah başına +%24, 2–8 Kasım'da +%23 (önceki "ortalamanın %10 altı" kuralı aynı dönemlerde zarardaydı). Önerilerin yaklaşık yarısı zarar eder, kazancı azınlıktaki büyük farklar getirir; o yüzden para birkaç iteme bölünmeli. Ölçüm yaklaşıktır: fiyatları bilir, gerçekten alıcı çıkıp çıkmadığını bilmez.

Ek olarak:

- **Haftalık düzen:** son 30 günde her günün fiyatı, haftanın ortalamasına göre (piyasa geneli; detay panelinde item'ın kendisi için). Şu an en ucuz Çarşamba, en pahalı Perşembe.
- **Odyle dönüştürme farkı:** Odyle aynı seviyedeki cevher/mücevher/kütüğe 1:1 dönüşür. Tablo, üretim için Odyle almanın ne kadar ucuz olduğunu ve Odyle alıp dönüştürüp satmanın vergi sonrası kârını gösterir. Dönüştürmenin kendi maliyeti hesaba katılmaz. Eşleşmeler topluluğun crafting tablosundan.
- **Favori fırsatı bildirimi:** hedef fiyatı olmayan favoriler, fiyat 30 günlük medyanın %20 altına inince bildirim gönderir.
- Oyunun "satışlarım" ve "kazançlarım" yanıtları `responses` tablosuna kaydedilir (ileride kendi ilanlarının ucuzla geçilip geçilmediğini göstermek için).

Puan = beklenen getiri % (en çok 100) × ilan sayısı (0,5–1,0). Her satırda gerekçeler ve uyarılar yazar; satıra tıklayınca detay paneli açılır. Arama, kategori, en az ilan sayısı ve gizleme kuralları bu sayfada da geçerli. Eşikler `dashboard.py` içindeki `DEAL_*` sabitlerinde. Öneriler sadece geçmiş fiyatlara dayanır.

### Envanterim sayfası (ne satılmalı)

Servis, oyunun kendi bağlantısının sunucudan gelen tarafını da pasif olarak okur (ExitLag varsa loopback üzerinden). Oyuna her girişte sunucu envanterin tamamını tek bir mesajla (opcode `0x5611`) gönderir; servis çantayı `inventory`, depoyu `warehouse` tablosuna yazar. Oyun sırasında her değişiklik (loot, kullanma, depoya koyma, Kinah) ayrı bir mesajla (`0x561b`) gelir; servis son kaydı bunlarla canlı günceller. Sayfadaki zaman, son değişikliğin zamanıdır. Oyuna hiçbir şey gönderilmez. Kapatmak için: `service run --no-inventory`.

**Envanterim** sekmesi, markette ilanı olan her item için şunları gösterir: adet, şu anki fiyat, 7 gün ortalaması, ortalamaya göre fark, son listeleme ve 7 gün değişimi, kesinti sonrası toplam değer ve öneri:

- **Sat:** fiyat 7 gün ortalamasının en az %10 üstünde ya da 7 günde en az %15 yükselmiş. Önerilen ilan fiyatı en ucuz ilanın 1 altı.
- **Bekle:** önerilen daha yüksek fiyattan listelemek, satılmama ihtimaline rağmen ortalama en az %5 fazla bırakıyor ya da fiyat 7 gün ortalamasının en az %10 altında. En ucuz ilan hatalı görünecek kadar düşükse onun altına inmek önerilmez.
- **Kontrol et:** en ucuz ilan uydurma görünüyor; 7 gün ortalamasından satmak önerilir.

Varsayılan sıralama 7 günde en çok yükselenden; son listeleme, 7 gün ortalamasının üstünde olma ve toplam değere göre de sıralanabilir. Sağ üstteki kartta haftanın en pahalı günü (satmak için) yazar.

Sayfanın üstündeki **Çanta / Depo / Tümü** düğmeleri hangi envanterin gösterileceğini seçer: çanta, depo (warehouse) ya da ikisinin item başına toplamı (varsayılan: Tümü). Depo da oyun sırasında canlı güncellenir; ilk kez görünmesi için bir sonraki oyuna giriş beklenir. Seçim tarayıcıda hatırlanır; öneri kuralları üçünde de aynıdır.

Sınırlar: kuşanılmış ekipman aynı mesajlarda gelir ama sayılmaz. Servis oyun açıkken başlatıldıysa canlı güncelleme bir sonraki girişe kadar bekler (değişiklikler, girişte gelen listeye göre uygulanır). Markette alım satımın ve postanın nasıl geldiği henüz kaydedilmedi. Kayıtlı bir yakalamadan içe aktarmak için: `.venv\Scripts\python -m aion2market.inventory import captures\<kayıt>`.

### Üretim sayfası (al mı, üret mi)

**Üretim** sekmesi Guard, Earring, Ring, Necklace, Mace, Longsword ve Greatsword zincirlerinin 4 adımını şu anki market fiyatlarıyla hesaplar. Tarifler, malzeme miktarları ve beklenen deneme sayıları topluluğun crafting tablosundan ([recipes.py](src/aion2market/recipes.py), Mastery 100):

- Her kademe için en ucuz yol: marketten **al** ya da bir önceki kademeyi en ucuz yoldan edinip bu adımın malzemesiyle **üret**. Böylece "Artisan's'ı al, 4. adımı üret" gibi karışık yollar da bulunur.
- Üretim maliyeti = bir deneme × beklenen deneme sayısı − kalan normal itemlerin satışı. Her deneme önceki kademenin Splendent itemini de harcar ve üç sonuçtan birini verir: fail (~%5, bir şey kalmaz), success (normal item) ya da combo (%25, Splendent). Bir kombo için ortalama ~4,2 deneme gerekir ve ~3 normal item kalır.
- Kalan normal itemin geliri yalnızca markette en az 5 ilanı varsa, kesinti düşülerek ve en fazla bir denemenin maliyeti kadar sayılır.
- Bir malzeme, Odyle alıp dönüştürmekle daha ucuza geliyorsa o fiyat kullanılır (mor gösterilir).
- **Transfer (succession):** garantilidir ama itemi karaktere bağlar. Kendin kullanacağın item için en ucuz yol olabilir; satılamadığından üret-sat kârına katılmaz.
- **Üret-sat kârı:** satılabilir şekilde (4. adımın Splendent'ı için komboyla) üretip markette satınca kesinti sonrası kalan. Sayfanın başında en kârlı kademeler listelenir.
- Tarif itemleri her zaman aion2.exchange sorgusuna eklenir, fiyatları güncel kalır. Şansa bağlı olduğu için gerçek maliyet sapabilir.

- **Eksik malzemeler:** bir iteme tıklayınca açılan tarifte her malzeme için elindeki / gereken sayı, eksik adet, elindekiyle kaç tane üretilebileceği ve eksikleri tamamlamanın tutarı yazar. Sağ üstteki sayaçla üretim adedini değiştirebilirsin. Sayılar çanta + depo toplamıdır ve bağlı (Bound) malzemeleri de içerir; bunların kaydedilmesi için uygulama açıkken oyuna bir kez girmek gerekir. NPC'den alınan ya da fiyatı bilinmeyen malzemeler tutara katılmaz.

### Item adları ve ikonlar

Market yanıtlarında item adı yok; adlar NCSOFT'un herkese açık resmi item verisinden alınır:
`https://tw.ncsoft.com/aion2/api/gameconst/item?id=<kod>&lang=en` (ad, nadirlik, kategori, ikon).
Bu adres oyunun Tayvan sürümünü verir; item seviyesi ve statlar Global'de farklıdır (Star Dragon Lord Ring: Tayvan 70, Global 62).
Bu yüzden item kartındaki seviye ve statlar, karta ilk bakıldığında `https://aion2.app/db/items/<kod>` sayfasından alınıp saklanır; alınamazsa boş kalır.

- `service run` yeni görülen itemleri arka planda, yarım saniyede bir istekle sorgular (`--no-item-info` ile kapatılır). Oyuna ya da oyun hesabına dokunmaz.
- Elle hepsini sorgulamak için: `.venv\Scripts\python -m aion2market.iteminfo`
- Resmi veride olmayan kodlar (`id: 0` döner) bir hafta sonra yeniden denenir; bunlara arayüzden ad verebilirsin.
- Senin verdiğin ad resmi adın önüne geçer. Arayüzde adı boş bırakıp kaydedersen resmi ada döner.
- NCSoft'un verisinde olmayan itemler (ör. yeni "Sealed … Wings" kanatları) için ad ve kategori, aion2.exchange'in düzenli sorgusundaki `name` ve `category` alanlarından alınır (`exchange_names` tablosu). Öncelik: senin adın > NCSoft > aion2.exchange. İkisinde de adı olmayan itemler (şu an 4 Artwork) "Adsız" görünür ve kategorileri bilinir.

### Sunucular

Fiyatlar marketin sunucu koduna (`game_server_id`, ör. 12306) göre ayrı tutulur. Arayüz, MCP araçları ve bildirimler varsayılan olarak senin oyun istemcinin en son kullandığı sunucuyu kullanır. Arayüzde sağ üstten başka sunucu seçilebilir ve ayarlar menüsünden sunucuya ad verilir. MCP'de `list_servers` ve fiyat araçlarının `server_id` parametresi var.

### Dünya marketi (sunucu marketiyle karşılaştırma)

25 Kasım 2026'dan beri oyunda sunucular arası bir **Dünya Marketi** var (aynı fraksiyon ve bölge; kesinti %20 + %2 = %22, sunucu marketinde %12). Uygulama onun fiyatlarını ayrı bir sunucu gibi tutar ve her sayfada sunucu marketinle karşılaştırır:

- **Almak:** iki markette de alıcı vergi ödemez, sadece fiyat karşılaştırılır ("dünya %18 ucuz" / "sunucu %5 ucuz").
- **Satmak:** her marketin en ucuz ilanı, o marketin kesintisi düşülerek karşılaştırılır ("dünyada sat +1.200").
- **Fiyat değişimleri, Fırsatlar, Favoriler:** "Dünya marketi" sütunu ve nereden almanın ucuz olduğu.
- **Fırsatlar:** "Sunucu ↔ dünya marketi farkı" tablosu: birinden alıp diğerinde satınca vergi sonrası kâr bırakan itemler. Satış, en ucuz ilan ile 7 gün ortalamasının düşüğünden sayılır; satılan markette en az 2 ilan ve en fazla 2 günlük fiyat gerekir.
- **Envanterim, Satışlarım:** her item için hangi markette satmanın eline daha çok bıraktığı; envanter kartında toplam fark.
- **Üretim:** malzeme ya da hazır kademe dünya marketinde daha ucuzsa oradan alınmış sayılır (🌐, mavi).
- **Detay paneli:** dünya fiyatı ve iki marketteki net satış.

Yakalamaya göre (30 Kasım 2026) Dünya Marketi `api.g.nc.com` adresine **TLS 1.2** ile bağlanır (sunucu marketi `qos-api.g.nc.com`, TLS 1.3) ve `game_server_id=73` kullanır (sunucunun iç adı `aion2global73`). Servis iki adresi de dinler, TLS 1.2 (AES-GCM) bağlantılarını anahtar dosyasındaki `CLIENT_RANDOM` satırıyla çözer ve 73'ü (ya da 1000'den küçük herhangi bir kimliği) Dünya Marketi sayar. Kesinti oyunun gönderdiği kurallardan okunur (`market.world_fee_pct`, varsayılan %22). Dünya Marketi'nin `/me/` yanıtları `?game_server_id=73` ile ayrı saklanır, sunucu marketindeki satışlarının yerine geçmez. Oyunun Dünya Marketi araması `/trade/v1.0/sales/summary/higher/min_unit_price` isteğini eşya seviyesi filtreleriyle gönderir; bu, item'ın gerçek en düşük fiyatı olmadığı için sadece ham saklanır. Tanınmayan bir durumda arayüzde sağ üstten o sunucuyu seçip 🌐 düğmesiyle işaretleyebilirsin (`market.world_server`). Not: TLS'nin çözülebilmesi için bağlantının baştan görülmesi gerekir; servis oyun marketi açıkken başlatıldıysa marketi kapatıp birkaç dakika sonra yeniden aç.

### Ortak fiyat deposu

Birden fazla kişi kullanıyorsa herkesin gördüğü fiyatlar ortak bir Cloudflare deposunda toplanabilir; kim marketi en son açtıysa herkes o fiyatı görür. Kurulum, kullanıcı anahtarları, ne gönderildiği ve sınırlar: [cloud/README.md](cloud/README.md).

### aion2.exchange'den fiyat alma

[aion2.exchange](https://aion2.exchange/) bütün sunucuların market fiyatlarını tutuyor. Uygulama varsayılan olarak kendi sunucunun (oyunun marketi en son açtığı sunucu) fiyatlarını oradan da alır; oyunu bir kez açıp marketi açman yeterli, sonrasında oyun kapalıyken de gelir.

```bash
# Başka bir sunucu: aion2.exchange'de sunucunu seçince adresteki ?server= değeri (ör. EU Zemurru = 12315)
.venv\Scripts\python -m aion2market.exchange setup <sunucu-id>
.venv\Scripts\python -m aion2market.exchange now        # hemen dene
.venv\Scripts\python -m aion2market.exchange disable    # kapat (enable ile tekrar açılır)
```

- Uygulama ya da `service run` çalışırken 30 dakikada bir alır (site saatte bir örnek alıyor). Bilinen itemleri 100'erli gruplar halinde, istekler arasında 2 saniye bekleyerek sorgular; kendini `aion2market price tracker` ve bu deponun adresiyle tanıtır.
- Her item için hangi kaynaktan gelirse gelsin (kendi oyunun, ortak depo, aion2.exchange) en yeni fiyat gösterilir.
- Geçmiş: `.venv\Scripts\python -m aion2market.exchange history` her item için bir kez 30 günlük, 6 saatlik dilimleri (en düşük, en yüksek, ortalama, son fiyat, ilan sayısı) indirir. Item başına bir istek ve aralarında 2 saniye beklediği için ~580 item yaklaşık 20 dakika sürer. Yarıda kesilirse kaldığı yerden devam eder; bir kez yüklenen item tekrar istenmez. Dilimler `price_ranges` tablosuna, dilim sonu fiyatları fiyat geçmişine yazılır. Detay panelindeki grafikte mavi bant olarak görünür. Sitenin geçmişi 6 Ekim 2026'dan başlıyor, bu yüzden 30 günlük değişim şimdilik `*` ile işaretli kalır.
- Kayıtlar `origin = 'exchange'` olarak saklanır, arayüzde o sunucunun fiyatları arasında görünür. Ortak Cloudflare deposuna asla yüklenmez.
- Kendi sunucunun taze (son 30 dakika) fiyatları izleme listesi bildirimlerini tetikleyebilir.
- Bu, başkasının ücretsiz hizmeti. Sitenin robots.txt dosyası yapay zeka ajanlarını engelliyor ve verinin "referans" amaçlı kullanılmasını istiyor. Aralığı kısaltma; site sahibi itiraz ederse varsayılanı kapat (`exchange.enabled`) ve yeni sürüm çıkar.

## Bildirimler (Faz 4)

`service run` çalışırken, izleme listesindeki bir item'ın gözlenen birim fiyatı hedefin altına (ya da hedefe) inerse bildirim gönderilir. Fiyat hem market açılınca gelen tüm item listesinden hem de item aramalarından okunur; yani izlenen item'ı ayrıca aramana gerek yok, marketi açman yeterli.

- Aynı fiyat için tekrar bildirim gelmez. Fiyat daha da düşerse yeni bildirim gelir.
- Fiyat hedefin üstüne çıkınca sayaç sıfırlanır, sonraki düşüşte yine bildirim gelir. Hedefi değiştirmek de sıfırlar.
- `replay` eski kayıtlar için bildirim göndermez.

Kanallar:
- **Ekran kartı:** varsayılan olarak açık (`--no-popup` ile kapatılır). Kendi penceremiz ([popup.py](src/aion2market/popup.py), tkinter, ek paket yok). Sağ altta, görev çubuğunun üstünde koyu bir kart: item adı, birim fiyat, hedef ve yüzde fark. Birden çok bildirim üst üste dizilir. 12 saniyede kendiliğinden kapanır; fare üstündeyken süre durur, tıklayınca kapanır. Kenarlıksız pencere modunda oyunun üstünde görünür; özel tam ekran modunda görünmeyebilir. Önizleme: `.venv\Scripts\python -m aion2market.popup --demo`
- **Discord:** bir kanal webhook'u verirsen oraya da gönderilir: `--discord-webhook <url>` ya da `AION2_DISCORD_WEBHOOK` ortam değişkeni.

```bash
# Kanalları dene
.venv\Scripts\python -m aion2market.service notify-test
```

Hedef fiyatı MCP'deki `watch_item("Pure Odyle", target_price=55000)` ile verirsin. Gönderilen bildirimler `alerts` tablosunda tutulur.

## Test

```bash
.venv\Scripts\python -m pytest -q
```
