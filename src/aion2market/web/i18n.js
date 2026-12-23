"use strict";
/* ---------- language ---------- */
// English texts keyed by the Turkish original; t() falls back to the Turkish text. {0}, {1}… are arguments.
const EN = {
  // tabs, header, toolbar
  "Fiyat değişimleri": "Price changes", "Fırsatlar": "Deals", "Üretim": "Crafting", "Envanterim": "My inventory",
  "Favoriler": "Favorites", "Market sunucusu": "Market server", "Sunucuya ad ver": "Name this server",
  "Oyundaki sunucu adı": "Server name in game", "Kaydet": "Save", "Yükleniyor…": "Loading…", "Yenile": "Refresh",
  "↻ Yenile": "↻ Refresh", "Dil": "Language",
  "Güncel listede": "In current listing", "Fiyatı düşen": "Price dropped", "En çok düşen": "Biggest drop",
  "Son market listesi": "Last market listing", "Son listeleme": "Last listing", "7 gün": "7 days", "30 gün": "30 days",
  "Item adı ya da kodu ara…": "Search item name or code…", "Tüm kategoriler": "All categories",
  "Kategori filtresini sıfırla": "Clear category filter", "Tümü": "All", "Sadece düşenler": "Falling only",
  "Sadece yükselenler": "Rising only", "En az bu kadar ilanı olan itemler": "Items with at least this many listings",
  "Min. ilan": "Min. listings",
  "Son market listesinde olmayan (0 ilanlı) itemler normalde listenin en altında gösterilir":
    "Items missing from the last market listing (0 listings) are normally shown at the bottom",
  "İlanı olmayanları gizle": "Hide items without listings", "Sadece adı olanlar": "Named only",
  "★ Sadece favoriler": "★ Favorites only",
  "Bir haftadır sürekli düşen itemlerin dibi daha aşağıda olabilir": "Items falling all week may not have bottomed yet",
  "Düşüşü sürenleri gizle": "Hide ongoing slides", "Görmek istemediğin itemleri gizle": "Hide items you don't want to see",
  "⊘ Gizle": "⊘ Hide", ", gösteriliyor": ", shown",
  "Burada satılabilir item yok.": "Nothing sellable here.",
  "Ayarlar": "Settings", "Seçili sunucunun adı": "Name of the selected server", "Item ara": "Search items", "Kategori": "Category",
  "Fiyat yönü": "Price direction", "Satırlar arasında gez": "Move between rows", "Detayı aç": "Open details", "Sürüm": "Version",
  "{0} filtresini kaldır": "Remove filter {0}", "Filtreleri temizle": "Clear filters", "Veri yok": "No data",
  "Bağlantı yok": "No connection", "Aramana uyan üretim yok.": "No crafting matches your search.",
  "Bu meslekte ekipman zinciri yok.": "No equipment chains in this profession.",
  // table headers
  "Item": "Item", "Birim fiyat": "Unit price", "İlan": "Listings", "Trend": "Trend", "Güncelleme": "Updated",
  "Adet": "Qty", "7 gün ort.": "7-day avg.", "7 gün ort. göre": "vs 7-day avg.",
  "Son 7 günün fiyat ortalaması (uydurma uç ilanlar hariç)": "Average price over the last 7 days (bogus outlier listings excluded)",
  "Adet × fiyat, market kesintisi düşülmüş": "Qty × price, after the market fee", "Toplam (net)": "Total (net)",
  "Öneri": "Advice", "Hedef": "Target", "Şu anki fiyatın hedefe uzaklığı": "How far the current price is from the target",
  "Hedefe kalan": "To target", "Sende": "You own", "Durum": "Status", "İndirim": "Discount",
  "Satış hedefi": "Sell target", "Beklenen kâr": "Expected profit",
  "İlanı açman önerilen fiyat ve 3 günlük ilan süresinde satılma ihtimali (geçmiş fiyatlardan)":
    "The price to list at and the chance of selling within the 3 days a listing lasts (from past prices)",
  "Satılmama ihtimali ve market kesintisi hesaba katılınca adet başına ortalama kalan":
    "What's left per unit on average, counting the chance that it doesn't sell and the market fee",
  "şans ~{0}": "~{0} chance",
  "Satılırsa: {0} × {1} − {2} = +{3}. Satılmama ihtimali düşülünce ortalama +{4}.":
    "If it sells: {0} × {1} − {2} = +{3}. Counting the chance that it doesn't, +{4} on average.",
  "Satış hedefi: <b>{0}</b> · 3 günde satılma ihtimali ~{1}": "Sell target: <b>{0}</b> · ~{1} chance to sell within 3 days",
  "Gerçek satışlar ({0} gün): ortalama <b>{1}</b> · günde ~<b>{2}</b> adet · {3} – {4}":
    "Actual sales ({0} days): average <b>{1}</b> · ~<b>{2}</b> a day · {3} – {4}",
  "Oyunun fiyat penceresinden, {0}": "From the game's price window, {0}",
  "İlan fiyatı 7 gün ortalamasının üstünde; kâr ortalamadan hesaplandı": "The listing asks more than the 7-day average; profit is counted at the average",
  "satış {0} sayıldı": "counted at {0}", "az ilan": "few listings",
  "Az ilan var; bu fiyattan alıcı bulmak zor olabilir": "Few listings; finding a buyer at this price may be hard",
  "{0} fiyatından satılırsa": "If sold at {0}",
  "Al-sat kârı": "Flip profit", "30 gün aralığı": "30-day range", "Malzeme": "Material", "Malzeme fiyatı": "Material price",
  "En ucuz kaynak": "Cheapest source", "Üretimde tasarruf": "Crafting saving",
  "Dönüştürüp satma kârı": "Morph-and-sell profit", "Adım": "Step", "Üretim maliyeti": "Crafting cost",
  "Market fiyatı": "Market price", "Vergi sonrası kâr": "Profit after tax", "Toplam": "Total", "Birim": "Unit",
  "Sonuç ve bir denemenin malzemesi": "Result and one attempt's materials", "Bir deneme": "One attempt",
  "Beklenen deneme × (önceki kademe + bu adımın malzemesi) − kalan normal itemlerin satışı": "Expected attempts × (previous tier + this step's materials) − selling the leftover normal items",
  "normaller −{0}": "normals −{0}", "satılamaz": "can't be sold", "komboyla ≈{0}": "by combo ≈{0}",
  "Transfer ile yapılan item karaktere bağlanır, satılamaz.": "Transfer crafting binds the item to your character, so it can't be sold.",
  "Transfer ile yapılan item karaktere bağlanır, satılamaz. Kâr, kombo yolunun maliyetiyle hesaplanır.": "Transfer crafting binds the item to your character, so it can't be sold. Profit uses the combo route's cost.",
  "En ucuz yol": "Cheapest route", "Üretip satarsan, kesinti sonrası": "If you craft and sell, after the fee",
  "Üret-sat kârı": "Craft-and-sell profit",
  "Tek adımlı tarifler": "Single-step recipes", "Ekipman zincirleri": "Equipment chains",
  "Ürün ve malzemeler": "Product and materials", "Tür": "Type", "Malzeme maliyeti": "Material cost",
  "Satış (kesinti sonrası)": "Sale (after fee)", "Kâr": "Profit", "Hepsi": "All",
  "Mastery {0}": "Mastery {0}", "adet {0}": "{0} each", " (üret)": " (craft)",
  "Kendin üretmek marketten ucuz": "Cheaper to craft yourself than to buy",
  "NPC'den alınır, fiyatı bilinmiyor": "Bought from an NPC; price unknown",
  "NPC'den alınan malzemeler (Bound) fiyatı bilinmediği için maliyete katılmadı": "NPC materials (Bound) are left out of the cost because their price is unknown",
  "Bu meslekte tek adımlı tarif yok.": "No single-step recipes in this profession.",
  "son satılabilir adım üret-sat: {0}": "last step craft-and-sell: {0}",
  // page sections
  "Envanter değeri": "Inventory value", "Satılmaya değer": "Worth selling", "Envanter zamanı": "Inventory updated",
  "oyun sırasında canlı güncellenir": "updated live while you play", "Satış günü": "Best day to sell",
  "7 günde yükselen": "Rose in 7 days", "Son listelemede yükselen": "Rose since last listing",
  "7 gün ort. üstünde": "Over 7-day avg.", "Değer": "Value", "Sat": "Sell", "Normal": "Normal", "Bekle": "Wait",
  "Kontrol et": "Check", "Hedefe yakınlık": "Closest to target", "7 günde düşen": "Fell in 7 days", "Ada göre": "By name",
  "Hedefi olanlar": "With target", "Hedefsiz": "No target",
  "Hedef fiyatı değiştirmek için satıra tıkla.": "Click a row to change its target price.",
  "Hedefi olan item hedefin altına inince bildirim gelir; hedefsiz favoriler 7 gün ortalamasının %20 altına inince bildirilir.":
    "Items with a target alert you when they drop below it; favorites without a target alert you when they fall 20% under their 7-day average.",
  "Puana göre": "By score", "Al-sat kârına göre": "By flip profit", "Sadece vergi sonrası kârlı olanlar": "Profitable after tax only",
  "Malzeme dönüştürme farkı": "Material conversion margin",
  "Odyle, aynı kademedeki her malzemeye 1:1 dönüşür; her malzeme (Odyle dahil) bir alt kademesinden 3 adede bölünür. Her malzeme için en ucuz kaynak:":
    "Odyle converts 1:1 into every material of its grade; every material (Odyle included) breaks down into 3 of its next lower grade. The cheapest source for each material:",
  "Birim maliyet": "Unit cost", ": kaynağın fiyatı ÷ verdiği adet (ör. 1 Radiant → 9 Fine).": ": the source's price ÷ the units it gives (e.g. 1 Radiant → 9 Fine).",
  "Üretim için": "For crafting",
  ": malzeme birim maliyetten pahalıysa kaynağı alıp dönüştürmek daha ucuz.": ": if the material costs more than the unit cost, buying the source and converting is cheaper.",
  "Satış için": "For selling",
  ": kaynağı alıp dönüştürüp malzemeyi satınca market kesintisinden sonra adet başı kalan; çok adet çıkıyorsa ilan sayısına dikkat. Dönüştürmenin kendi maliyeti (varsa) hesaba katılmadı.":
    ": what's left per unit after the market fee when you buy the source, convert it and sell the material; when it gives many units, mind the listing count. The conversion's own cost (if any) is not included.",
  "Öneriler sadece geçmiş market fiyatlarına dayanır; fiyatın daha da düşmeyeceğinin garantisi yoktur. Almadan önce oyundaki ilanı kontrol et.":
    "Suggestions are based only on past market prices; there's no guarantee the price won't fall further. Check the in-game listing before buying.",
  "Üretip satınca en kârlı olanlar": "Most profitable to craft and sell",
  // time and generic
  "az önce": "just now", "{0} dk önce": "{0} min ago", "{0} sa önce": "{0} h ago", "{0} gün önce": "{0} days ago",
  "son listelemeye göre": "vs last listing", "7 güne göre": "vs 7 days", "30 güne göre": "vs 30 days",
  "Karşılaştıracak eski kayıt yok": "No older record to compare with",
  "Veri {0} tarihinden beri; bu süreden kısa": "Data since {0}; shorter than this period",
  "Adsız": "Unnamed", "Adsız item": "Unnamed item", "{0} ilan": "{0} listings", "{0} item": "{0} items", "yok": "none",
  "Kaydedilemedi": "Couldn't save", "Filtrelere uyan item yok.": "No items match the filters.",
  "En ucuz ilan 30 günlük fiyatlara göre uç değerde": "The cheapest listing is an outlier against 30-day prices",
  // hide settings
  "Zırh": "Armor", "Silah": "Weapon", "Aksesuar": "Accessory", "Diğer": "Other",
  "Ayar kaydedilemedi": "Couldn't save the setting", "Her nadirlik": "Any grade", "her kategori": "any category",
  "tüm {0}": "all {0}", "Listede gösterme": "Hide from list",
  "Burada seçtiklerin listeden gizlenir. Ayar veritabanına kaydedilir; tarayıcı değişse de kalır.":
    "What you pick here is hidden from the list. The setting is saved in the database, so it stays even if you switch browsers.",
  "Yeni kural": "New rule",
  "Nadirlik <b>ve</b> kategori birlikte eşleşirse gizlenir. Birini boş bırakırsan “hepsi” sayılır.":
    "Hidden when grade <b>and</b> category both match. Leave one empty to mean “all”.",
  "Nadirlik": "Grade", "seçimi kaldır": "clear selection", "tümünü seç": "select all", "Kuralı ekle": "Add rule",
  "Bu kural {0} item'ı gizler": "This rule hides {0} items", "Nadirlik ya da kategori seç": "Pick a grade or category",
  "Kurallar": "Rules", "Kuralı sil": "Delete rule", "Henüz kural yok.": "No rules yet.",
  "Tek tek gizlenen itemler": "Individually hidden items", "Tekrar göster": "Show again",
  "Yok. Bir item'ı tek başına gizlemek için satırına tıkla, detay panelinde “Listede gösterme”yi seç.":
    "None. To hide a single item, click its row and choose “Hide from list” in the detail panel.",
  "Gizlenenleri geçici olarak göster": "Temporarily show hidden items", "Kural eklendi": "Rule added",
  "Kural silindi": "Rule deleted", "Item tekrar gösteriliyor": "Item shown again",
  // favorites
  "Favorilerden çıkar": "Remove from favorites", " (hedef {0})": " (target {0})", "Favorilere ekle": "Add to favorites",
  "Bu item'ın hedef fiyatı var; favorilerden çıkarılırsa bildirimler de durur. Devam edilsin mi?":
    "This item has a target price; removing it from favorites also stops its alerts. Continue?",
  "Favorilere eklendi": "Added to favorites", "Favorilerden çıkarıldı": "Removed from favorites",
  "{0} altında": "{0} under", "{0} üstünde": "{0} over", "{0} fark": "{0} to go", "Markette yok": "Not on market",
  "Hedefin altında": "Under target", "7 gün ort. {0} altında": "{0} under 7-day avg.", "Bekleniyor": "Waiting",
  "İzleniyor": "Watching", "Filtrelere uyan favori yok.": "No favorites match the filters.",
  "Henüz favorin yok. Diğer sayfalarda bir item'ın ☆ işaretine tıkla ya da item'ı açıp hedef fiyat gir.":
    "No favorites yet. Click an item's ☆ on the other pages, or open an item and enter a target price.",
  // deals
  "Her item için son 7 ve 2 günün fiyatlarından <b>en kazançlı satış hedefi</b> ve o fiyattan <b>3 günde satılma ihtimali</b> bulunur. Beklenen kâr, satılırsa kalan kâr ile satılmazsa bugünkü fiyattan çıkmanın zararının ihtimalle ağırlıklı ortalamasıdır; kesinti dahildir. Beklenen getirisi en az {0}, ilanı en az {1}, geçmişi en az {2} gün olan itemler listelenir; uydurma uç fiyatlar sayılmaz. Ayrıca <b>dönüştürüp satınca</b> (Odyle → aynı kademedeki malzeme 1:1, her malzeme → bir alt kademesi 1:3) vergi sonrası en az {3} kâr bırakan malzemeler de listelenir. Sıralama: beklenen getiri × ilan sayısı. Tek tek öneriler zarar edebilir; paranı birkaç iteme böl.":
    "For each item, the prices of the last 7 and 2 days give the <b>best price to list at</b> and the <b>chance of selling there within 3 days</b>. Expected profit averages the profit if it sells and the loss of leaving at today's price if it doesn't, weighted by that chance; the fee is included. Items with an expected return of at least {0}, at least {1} listings and {2} days of history are listed; bogus outlier prices don't count. Materials that leave at least {3} after tax when <b>converted and sold</b> (Odyle → a material of the same grade 1:1, any material → its lower grade 1:3) are listed too. Order: expected return × number of listings. Single suggestions can lose money; spread yours over several items.",
  "Şu an alıp satmaya değer görünen itemler: <b>{0}</b> öneri": "Items that look worth buying to resell right now: <b>{0}</b> suggestions",
  " (filtrelerle {0} tanesi gizli)": " ({0} hidden by filters)", "adet başı {0} ucuz": "{0} cheaper each",
  "Fiyatın 30 günlük aralıktaki yeri; en dipteki önce": "Where the price sits in its 30-day range; lowest first",
  "{0} getiri": "{0} return","30 günlük aralık (uç değerler hariç) {0} – {1}": "30-day range (outliers excluded) {0} – {1}",
  "Filtrelere uyan öneri yok.": "No suggestions match the filters.", "Şu an bu kurallara uyan fırsat yok.": "No deals match these rules right now.",
  "Son 30 gün: en ucuz gün <b>{0}</b>, en pahalı gün <b>{1}</b>.": "Last 30 days: cheapest day <b>{0}</b>, dearest day <b>{1}</b>.",
  "dönüştür, {0} ucuz": "convert, {0} cheaper", "malzemeyi al": "buy the material",
  "Malzemelerin ve kaynaklarının güncel fiyatı yok.": "No current prices for the materials and their sources.",
  // inventory
  "{0} satılabilir item çeşidi · kesinti sonrası": "{0} sellable item types · after fee",
  '{0} item "Sat" önerisinde': '{0} items marked "Sell"', "henüz yok": "none yet",
  "fiyatlar en yüksek; en düşük {0} (fark {1})": "highest prices; lowest on {0} (spread {1})",
  "{0}'den listele": "list at {0}",
  "Envanter henüz yok. Oyuna giriş yaptığında kendiliğinden gelir.": "No inventory yet. It arrives by itself when you log in to the game.",
  "Çanta": "Bag", "Depo": "Warehouse",
  "Depo henüz yok. Bir sonraki oyuna girişte dolar.": "No warehouse yet. It fills in at your next login to the game.",
  '"Sat": fiyat 7 gün ortalamasının en az %10 üstünde ya da 7 günde en az %15 yükselmiş. "Bekle": daha yüksek bir fiyattan listelemek, satılmama ihtimaline rağmen ortalama en az %5 fazla bırakıyor ya da fiyat 7 gün ortalamasının en az %10 altında. ':
    '"Sell": at least 10% over the 7-day average or up at least 15% in 7 days. "Wait": listing at a higher price brings at least 5% more on average even counting the chance that it doesn\'t sell, or the price is at least 10% under the 7-day average. ',
  "Odyle ve üretim malzemeleri için: \"Sat, geri al\": fiyat bir sıçrama (7 gün ortalamasının en az %10 üstünde ve 30 günlük medyanın üstünde) ve şimdi satıp en ucuz yoldan geri almak vergi sonrası geri alma maliyetinin en az %5'i kadar kâr bırakıyor. Geri alma maliyeti 7 gün ortalamalarıyla hesaplanır: itemin kendisi ya da ona dönüşen bir üst kademe veya Odyle (verdiği adede bölünerek). Diğer durumlarda \"Üretime sakla\". ":
    "For Odyle and crafting materials: \"Sell, buy back\": the price is a spike (at least 10% over its 7-day average and above its 30-day median) and selling now, then buying back the cheapest way, leaves at least 5% of the buy-back cost after tax. The buy-back cost uses 7-day averages: the item itself, or a higher grade or Odyle that converts into it (divided by the units it gives). Otherwise \"Keep for crafting\". ",
  "Önerilen fiyat, en ucuz ilanın 1 altı (en ucuz ilan uydurma ya da hatalıysa normal fiyatı). Market kesintisi {0}. ":
    "The suggested price is 1 under the cheapest listing (its normal price if that listing is bogus or mistyped). Market fee {0}. ",
  "Markette şu an ilanı olmayan {0} item listede yok: {1}.": "{0} items with no listings on the market right now aren't shown: {1}.",
  // my sales
  "Satışlarım": "My sales", "Satıştaki ilanlarım": "My active listings", "Geçildiğin ilanlar": "Undercut listings",
  "Satılanlar (hesap)": "Sold (settlement)", "Son güncelleme": "Last updated", "Birim fiyatın": "Your unit price",
  "En düşük fiyat": "Lowest price", "Fark": "Difference", "Bitiş": "Expires", "Satış birim fiyatı": "Sold unit price",
  "Kazanç": "Earnings", "Satış zamanı": "Sold at", "Şu anki en düşük": "Current lowest",
  "Markette şu an en ucuz ilanın birim fiyatı (senin ilanın da olabilir)": "Unit price of the cheapest listing on the market now (may be your own)",
  "Senin fiyatının en düşük fiyata göre farkı": "Your price compared with the lowest price",
  "Market kesintisinden sonra eline geçen": "What you receive after the market fee",
  "Şu anki en düşük fiyatın senin sattığın fiyata göre farkı; artı: market şimdi daha pahalı":
    "Current lowest price compared with what you sold at; plus: the market is higher now",
  "En ucuz sensin": "You're the cheapest", "Geçildin": "Undercut", "{0}'den yeniden listele": "relist at {0}",
  "Fiyat yok": "No price", "{0} ilan · {1}": "{0} listings · {1}",
  "{0} ilan · kesinti sonrası {1}": "{0} listings · {1} after fee", "{0} ilanda en ucuz sensin": "cheapest on {0} listings",
  "tahsil edilmeyen {0}": "{0} to collect", "hepsi tahsil edildi": "all collected",
  "ilanlar {0} · hesap {1}": "listings {0} · settlement {1}", "toplam {0}": "total {0}", "süresi doldu": "expired",
  "Tahsil edilmedi": "Not collected", "Satış verisi alınamadı.": "Couldn't load sales data.",
  "Henüz ilan yok. Oyunda markette 'Satışlarım' sayfasını açınca gelir.":
    "No listings yet. They arrive when you open the 'My sales' page of the market in game.",
  "Filtrelere uyan ilan yok.": "No listings match the filters.", "Şu an satışta ilanın yok.": "You have no active listings right now.",
  "Henüz satış kaydı yok. Oyunda markette 'Hesap' sayfasını açınca gelir.":
    "No sales yet. They arrive when you open the 'Settlement' page of the market in game.",
  "Filtrelere uyan satış yok.": "No sales match the filters.", "Hesapta satılmış item yok.": "No sold items in your settlement.",
  "Bu sayfa hakkında": "About this page",
  "İlanların ve satılanlar, oyunda markette 'Satışlarım' ve 'Hesap' sayfalarını açtığında güncellenir; aradaki değişiklikler o sayfaları tekrar açana kadar görünmez. ":
    "Your listings and sales update when you open the market's 'My sales' and 'Settlement' pages in game; changes in between don't show until you open those pages again. ",
  "En düşük fiyat, item'ın son market aramasındaki en ucuz ilanıdır ve senin kendi ilanın da olabilir; yanındaki süre o fiyatın ne kadar eski olduğunu gösterir. ":
    "The lowest price is the cheapest listing from the item's last market search and may be your own listing; the time next to it shows how old that price is. ",
  "Kazanç ve net toplam, market kesintisi ({0}) düşülmüş hâlidir.": "Earnings and the net total are after the market fee ({0}).",
  // crafting
  "Her kademe için en ucuz yol: marketten <b>al</b> ya da bir önceki kademenin en ucuz yolundan <b>üret</b>.":
    "The cheapest way to each tier: <b>buy</b> it on the market or <b>craft</b> it from the previous tier's cheapest route.",
  "Üretim maliyeti = bir deneme × beklenen deneme sayısı − kalan normal itemlerin satışı. Her deneme, önceki kademenin Splendent itemini de harcar; %25 kombo (Splendent), ~%5 fail, gerisi normal item verir (4. adımın normal sonucu ~1,06 denemede). Malzeme en ucuz yoldan hesaplanır: marketten, Odyle'dan ya da üst kademesinden dönüştürerek (mor) veya kendi tarifinden üreterek (yeşil). NPC'den alınan (Bound) malzemelerin fiyatı bilinmediğinden maliyete katılmaz (+NPC). Kâr, market kesintisi ({0}) düşüldükten sonra. Transfer (garantili yükseltme) itemi karaktere bağlar; en ucuz yol olarak sayılır ama satış kârına katılmaz. Tarifler aion2.app'in crafting veritabanından (NCSOFT verisi), kombo oranları topluluğun tablosundan; şansa bağlı olduğundan gerçek maliyet sapabilir. Fiyatlar şu anki market listesi.":
    "Crafting cost = one attempt × expected attempts − selling the leftover normal items. Every attempt also uses up the previous tier's Splendent item; 25% combo (Splendent), ~5% fail, the rest give the normal item (step 4's normal result takes ~1.06 attempts). Each material takes its cheapest route: the market, converting from Odyle or its higher grade (purple) or crafting it from its own recipe (green). NPC (Bound) materials are left out of the cost because their price is unknown (+NPC). Profit is after the market fee ({0}). A transfer (guaranteed upgrade) binds the item to your character; it counts as a cheapest route but never as sale profit. Recipes come from aion2.app's crafting database (NCSOFT data), combo rates from the community sheet; since it's luck-based the real cost can differ. Prices are the current market listing.",
  "markette yok": "not on market", "{0} · {1}. adım": "{0} · step {1}",
  "Şu an üretip satınca kâr eden kademe yok.": "No tier is profitable to craft and sell right now.",
  " (fiyat yok)": " (no price)", "Odyle'dan dönüştürmek daha ucuz": "Cheaper to morph from Odyle",
  "Sat, geri al": "Sell, buy back", "Sat-al": "Rebuy", "Sakla": "Keep",
  '{0} item "Sat" ya da "Sat, geri al" önerisinde': '{0} items marked "Sell" or "Sell, buy back"',
  "geri alınca +{0} kâr": "+{0} profit after buying back", "Üretime sakla": "Keep for crafting", "en ucuz gün: {0}": "cheapest day: {0}",
  " (böl)": " (break down)", "Üst kademesini alıp bölmek daha ucuz (1 → 3)": "Cheaper to buy its higher grade and break it down (1 → 3)", "Marketten": "From the market",
  "{0} deneme": "{0} attempts", " (normal sonuç)": " (normal result)", "Al": "Buy", "Üret": "Craft",
  "En ucuz yol: {0}": "Cheapest route: {0}",
  "≈ işaretli üretim maliyeti ve kârı beklenen deneme sayısına göre hesaplanır; şansa bağlı olduğu için gerçek sonuç sapabilir.":
    "Crafting costs and profits marked ≈ are based on the expected number of attempts; since crafting is luck-based, the real result can differ.",
  // price changes page
  "Senin verdiğin ad": "Name you gave",
  "Son 30 günün fiyatlarının çok üstünde (7 gün ort. {0}); büyük ihtimalle tek bir uydurma ilan. Değişim gösterilmiyor.":
    "Far above the last 30 days' prices (7-day avg. {0}); most likely a single bogus listing. Change not shown.",
  "Son 30 günün fiyatlarının çok altında (7 gün ort. {0}); fırsat da olabilir, hatalı ilan da.":
    "Far below the last 30 days' prices (7-day avg. {0}); could be a bargain or a mistaken listing.",
  "Önceki: {0} · {1}": "Previous: {0} · {1}", "7 gün önce: {0} · {1}": "7 days ago: {0} · {1}",
  "30 gün önce: {0} · {1}": "30 days ago: {0} · {1}",
  "Son market listesinde yok. Son görüldüğünde {0} ilan, {1}": "Not in the last market listing. Last seen with {0} listings, {1}",
  "Henüz fiyat yok. Oyunda pazarı aç ya da bir item ara; fiyatlar burada görünür.":
    "No prices yet. Open the market or search an item in game; prices show up here.",
  "Henüz fiyat yok. Oyundaki pazar fiyatlarını kaydetmek için Npcap gerekli; sağ üstteki bağlantıdan indirebilirsin.":
    "No prices yet. Recording in-game market prices needs Npcap; you can download it from the link at the top right.",
  "Bu tablo hakkında": "About this table", "Nasıl seçiliyor?": "How are they picked?", "Nasıl hesaplanıyor?": "How is this calculated?",
  "Öneriler nasıl hesaplanıyor?": "How is the advice calculated?", "Bildirim ne zaman gelir?": "When do alerts come?",
  "Filtreler": "Filters", "Item ara…": "Search items…",
  "toplam {0} item kayıtlı": "{0} items recorded in total", "{0} · görünen {1} item içinde": "{0} · among {1} shown items",
  "düşen item yok": "no item fell",
  "Son veri: {0} · {1}": "Latest data: {0} · {1}", "Son veri: henüz yok": "Latest data: none yet",
  "oyundan": "from the game", "ortak veri": "shared data",
  "Bu bilgisayarda oyunda market açıldığında okundu": "Read from the game when the market was opened on this computer",
  "aion2.exchange sitesinden çekildi": "Fetched from the aion2.exchange site",
  "Ortak veriden, diğer oyuncuların gördüğü fiyatlardan geldi": "From shared data: prices other players saw", "kayıtlar {0} tarihinden beri": "records since {0}",
  "Fiyatlar birim fiyattır (Kinah). “Son listeleme” bir önceki market açılışıyla karşılaştırır. ":
    "Prices are unit prices (Kinah). “Last listing” compares with the previous market opening. ",
  "<b>*</b> Kayıtlar {0} günlük; daha kısa sürenin değişimi gösteriliyor. ":
    "<b>*</b> Records span {0} days; the change over that shorter period is shown. ",
  "Soluk satırlar en son market listesinde yer almayan (0 ilanlı) itemler; her zaman en altta gösterilir, fiyatları son görüldükleri andan.":
    "Faded rows are items missing from the latest market listing (0 listings); they're always shown at the bottom, with prices from when they were last seen.",
  // servers and status
  "Sunucu {0}": "Server {0}", " (senin)": " (yours)", "Ortak veri: kapalı": "Shared data: off",
  "Ortak veri hatası: {0}": "Shared data error: {0}", "Ortak veri: eşitlendi {0}": "Shared data: synced {0}",
  "Ortak veri: bekleniyor": "Shared data: waiting", "Ortak veri ayarı": "Shared data setting",
  "Ortak veri açıldı": "Shared data on", "Ortak veri kapatıldı": "Shared data off",
  "Fiyatları diğer oyuncularla paylaş": "Share prices with other players",
  "Açıkken oyunda gördüğün market fiyatları ortak depoya gönderilir, diğer oyuncuların gördükleri de sana gelir. Böylece market, sen açmasan da güncel kalır. Karakter, hesap ya da oturum bilgisi gönderilmez.":
    "While on, the market prices you see in game go to a shared store, and what other players see comes to you, so the market stays current even when you don't open it. No character, account or session data is sent.",
"Npcap kurulumu aktif": "Npcap installation active",
  "Canlı kayıt çalışmıyor": "Live recording not working",
  "Yeni sürüm {0} · indir": "New version {0} · download",
  "Yeni sürüm çıktı, indirmek için tıkla": "A new version is out, click to download",
  "Canlı kayıt çalışmıyor: {0}": "Live recording not working: {0}",
  "Item adları NCSOFT'tan alınamıyor ({0}); ortak veriden gelmesi bekleniyor.":
    "Item names can't be fetched from NCSOFT ({0}); waiting for them from shared data.",
  "Npcap kurulu değil · indir": "Npcap not installed · download",
  "Oyunda açtığın pazar aramaları anında kaydediliyor.": "Market searches you open in game are recorded instantly.",
  "Npcap kurarsan oyunda açtığın pazar aramaları anında kaydedilir; en güncel fiyatlar böyle gelir.":
    "With Npcap installed, market searches you open in game are recorded instantly; that's how the freshest prices come in.",
"Güncellendi {0}": "Updated {0}",
  "Sunucuya ulaşılamıyor": "Can't reach the server", "Sunucu adı kaydedildi": "Server name saved",
  // detail drawer
  "Kapat": "Close", "Bu item'a bir ad ver": "Give this item a name",
  "Resmi item verisinde ve aion2.exchange'de bu item'ın adı yok; adını sen verebilirsin.":
    "Neither the official item data nor aion2.exchange has a name for this item; you can name it yourself.",
  "Ad aion2.exchange'den: <b>{0}</b> (NCSoft'un resmi verisinde yok). İstersen kendi adını ver; boş bırakıp kaydedersen bu ada döner.":
    "Name from aion2.exchange: <b>{0}</b> (not in NCSoft's official data). You can give it your own name; saving it empty goes back to this one.",
  "Resmi ad: <b>{0}</b>. İstersen kendi adını ver; boş bırakıp kaydedersen resmi ada döner.":
    "Official name: <b>{0}</b>. You can give it your own name; saving it empty goes back to the official one.",
  "Kinah / adet": "Kinah / unit",
  "Son 30 günün fiyatlarının çok üstünde (7 gün ort. {0}); büyük ihtimalle tek bir uydurma ilan, değişim hesaplanmadı.":
    "Far above the last 30 days' prices (7-day avg. {0}); most likely a single bogus listing, change not calculated.",
  "30 gün en düşük {0} · en yüksek {1} · {2} kayıt": "30-day low {0} · high {1} · {2} records",
  " · mavi bant: 6 saatlik en düşük–en yüksek (aion2.exchange)": " · blue band: 6-hour low–high (aion2.exchange)",
  " · {0} uç değer (30 günlük medyan {1}'in ×{2} üstü ya da ¼ altı) gösterilmedi":
    " · {0} outliers (over ×{2} or under ¼ of the 30-day median {1}) not shown",
  "Haftalık düzen (bu item)": "Weekly pattern (this item)",
  "En ucuz <b>{0}</b>, en pahalı <b>{1}</b> (fark {2}). Son 30 güne dayanır; her gün için birkaç örnek var, kesin değildir.":
    "Cheapest on <b>{0}</b>, dearest on <b>{1}</b> (spread {2}). Based on the last 30 days with only a few samples per day, so not definitive.",
  "Listede tekrar göster": "Show in list again", "⊘ Listede gösterme": "⊘ Hide from list",
  "Bu item bir gizleme kuralına uyuyor.": "This item matches a hide rule.", "Favori ve hedef fiyat": "Favorite and target price",
  "Hedef birim fiyat (ör. 2.5m)": "Target unit price (e.g. 2.5m)", "Geçersiz fiyat": "Invalid price", "Hedefi kaydet": "Save target", "★ Favorilere ekle": "★ Add to favorites",
  "Hedef fiyat girersen fiyat hedefin altına inince, girmezsen 7 gün ortalamasının %20 altına inince bildirim gelir.":
    "With a target price you're alerted when the price drops below it; without one, when it falls 20% under its 7-day average.",
  "Son aramadaki ilanlar": "Listings from the last search",
  "Bu item oyunda henüz aranmadı. Aradığında ilanlar burada görünür.": "This item hasn't been searched in game yet. Its listings show up here once you do.",
  "Ad kaydedildi": "Name saved", "Resmi ada dönüldü": "Back to the official name", "Ad silindi": "Name removed",
  "Hedef kaydedildi": "Target saved", "Listeden gizlendi": "Hidden from list", "Listede tekrar gösteriliyor": "Shown in list again",
  "Grafik için en az iki kayıt gerekli.": "At least two records are needed for a chart.", " · aralık {0}–{1}": " · range {0}–{1}",
  // recipe in the drawer
  "{0} eksik": "{0} missing", "Elindekiyle üretilebilir": "Craftable with what you have",
  "Eksikleri tamamlama": "Completing what's missing", "eksik yok": "nothing missing",
  "{0} malzemenin fiyatı bilinmiyor, katılmadı": "{0} materials without a known price left out",
  "Azalt": "Decrease", "Artır": "Increase", "Üretim adedi": "Number of crafts",
  "Elindeki sayıların görünmesi için uygulama açıkken oyuna bir kez gir.":
    "To see what you own, log in to the game once while the app is running.",
  "Elindekiler: çanta + depo, bağlı (Bound) olanlar dahil · {0}": "Owned: bag + warehouse, bound items included · {0}",
  "Tarif": "Recipe", "tarifi var": "has a recipe", "Kombo": "Combo", "Kombo (Splendent) sonucu": "Combo (Splendent) result",
  "≈ {0} deneme": "≈ {0} attempts", "Adet maliyeti": "Cost per unit",
  "Bir malzemeye tıklayınca onun fiyatı ve tarifi açılır.": "Click a material to open its price and recipe.",
  "Her denemede bu malzemelerin hepsi harcanır, önceki kademe de dahil.":
    "Every attempt uses up all of these materials, the previous tier included.",
  "Kombo tutana kadar kalan ≈{0} normal item satışından gelen {1} düşüldü.":
    "Selling the ≈{0} normal items left before the combo lands took off {1}.",
  "Kombo tutana kadar ≈{0} normal item de kalır; ilanı az olduğundan geliri sayılmadı.":
    "≈{0} normal items are also left before the combo lands; too few are listed to count on their income.",
  // item hover card
  "Item Seviyesi": "Item Level", "Gereken seviye {0}": "Requires level {0}", "Rastgele özellikler": "Random stats",
  "Rastgele özellikler ({0} tanesi gelir)": "Random stats ({0} of these roll)", "Manastone yuvası": "Manastone slots",
  "Godstone yuvası": "Godstone slots", "Azami güçlendirme": "Max enchant", "aşma +{0}": "exceed +{0}",
  "Güçlendirilemez": "Cannot be enchanted", "Elde edilişi": "Obtained from", "Takas edilebilir": "Tradable",
  "Takas edilemez": "Not tradable", "Resmi ad: {0}": "Official name: {0}",
  // World Market comparison
  "Dünya marketi": "World Market", "Sunucu marketi": "Server market", "ilan yok": "no listings",
  "Dünya marketindeki en ucuz birim fiyat; hangisinden almanın daha ucuz olduğu altında":
    "Cheapest unit price on the World Market; which market is cheaper to buy from is shown under it",
  "Dünya marketindeki en ucuz birim fiyat; vergiler düşülünce hangisinde satmanın daha çok bıraktığı altında":
    "Cheapest unit price on the World Market; which market leaves you more after tax when selling is shown under it",
  "Dünya marketindeki en ucuz birim fiyat": "Cheapest unit price on the World Market",
  "sadece dünyada": "World Market only", "dünya {0} ucuz": "World {0} cheaper", "sunucu {0} ucuz": "server {0} cheaper",
  "aynı fiyat": "same price", "Dünya marketinde ilan yok": "No listings on the World Market",
  "Dünya marketi: {0} · {1} ilan · {2}": "World Market: {0} · {1} listings · {2}",
  "Satarsan eline geçen (adet): sunucu {0} (kesinti {1}) · dünya {2} (kesinti {3})":
    "If you sell, you keep (each): server {0} ({1} fee) · World {2} ({3} fee)",
  "dünyada sat +{0}": "sell on World +{0}", "sunucuda sat +{0}": "sell on server +{0}",
  "<b>dünyada sat</b> (+{0})": "<b>sell on the World Market</b> (+{0})", "<b>sunucuda sat</b> (+{0})": "<b>sell on the server</b> (+{0})",
  "Dünya marketi henüz görülmedi: oyunda dünya marketini bir kez açınca fiyatları gelir ve her sayfada sunucu marketiyle karşılaştırılır. Kendi bulamazsa sağ üstte o sunucuyu seçip ayarlardan işaretleyebilirsin.":
    "The World Market hasn't been seen yet: open it once in game and its prices are compared with the server market on every page. If it isn't recognised, pick that server at the top right and mark it in the settings.",
  "Dünya marketi karşılaştırması: alırken iki markette de vergi yok, sadece fiyat karşılaştırılır. Satarken sunucu marketi {0}, dünya marketi {1} keser; hangisinin eline daha çok bıraktığı buna göre hesaplanır.":
    "World Market comparison: buyers pay no tax on either market, so buying compares prices alone. When selling, the server market takes {0} and the World Market {1}; which leaves you more is worked out from that.",
  "Bu sunucuyu dünya marketi olarak işaretle": "Mark this server as the World Market",
  "Dünya marketi işaretini kaldır": "Unmark the World Market", "Dünya marketi olarak işaretlendi": "Marked as the World Market",
  "Dünya marketi işareti kaldırıldı": "World Market mark removed",
  "Sunucu ↔ dünya marketi farkı": "Server ↔ World Market gap", "Yön": "Direction", "Kâr (adet)": "Profit (each)",
  "Satılan marketin kesintisinden sonra adet başına kalan": "Left per unit after the selling market's fee",
  "Bir marketten alıp diğerinde satınca, satılan marketin kesintisinden sonra kâr bırakan itemler: <b>{0}</b>.":
    "Items that turn a profit when bought on one market and sold on the other, after the selling market's fee: <b>{0}</b>.",
  "Sunucudan alıp dünyada satmak: dünya fiyatı × {0} − sunucu fiyatı. Dünyadan alıp sunucuda satmak: sunucu fiyatı × {1} − dünya fiyatı. Alırken en ucuz ilan, satarken en ucuz ilan ile 7 gün ortalamasının düşüğü kullanılır; satılacak markette en az 2 ilan olmalı ve fiyatlar en fazla 2 günlük olmalı. Sıralama adet başı kâra göre; satılacak markette ilanı az olanlar geriye alınır. Almadan önce oyunda kontrol et.":
    "Buy on the server, sell on the World Market: World price × {0} − server price. Buy on the World Market, sell on the server: server price × {1} − World price. Buying counts at the cheapest listing, selling at the lower of the cheapest listing and the 7-day average; the selling market needs at least 2 listings and prices may be at most 2 days old. Ordered by profit each, with thin selling markets moved down. Check in game before buying.",
  "sunucudan al → dünyada sat": "buy on server → sell on World", "dünyadan al → sunucuda sat": "buy on World → sell on server",
  "Şu an iki market arasında vergi sonrası kâr bırakan fark yok.": "No gap between the two markets pays after tax right now.",
  "dünyada satılması gerekenlerle +{0}": "+{0} by selling the right ones on the World Market", "dünyada {0}": "World {0}",
  " (dünya)": " (World)", "Dünya marketinden almak daha ucuz": "Cheaper to buy on the World Market", "Dünyadan al": "Buy on World",
  "Malzeme ya da hazır kademe dünya marketinde daha ucuzsa oradan alınmış sayılır (🌐, mavi). Satış fiyatı sunucu marketinin; dünya fiyatı altında 🌐 ile yazar.":
    "A material or ready-made tier that is cheaper on the World Market is bought there (🌐, blue). Sale prices are the server market's; the World price is shown under them with 🌐.",
};
const LANGS = ["tr", "en"];
let LANG = "tr", LOC = "tr-TR", NF, PF1, PF2;
const t = (s, ...a) => ((LANG === "en" && EN[s]) || s).replace(/\{(\d)\}/g, (_, i) => a[i]);
const pct = v => LANG === "en" ? PF.format(v) + "%" : "%" + PF.format(v);       // Turkish puts % first
const pctRaw = v => LANG === "en" ? v + "%" : "%" + v;
function setLocale(lang) {
  LANG = lang; LOC = lang === "en" ? "en-US" : "tr-TR";
  NF = new Intl.NumberFormat(LOC, { maximumFractionDigits: 0 });
  PF1 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  PF2 = new Intl.NumberFormat(LOC, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  document.documentElement.lang = lang;
}
// The page's own static texts and titles, remembered in Turkish so they can be switched back and forth.
const STATIC = [];
{
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) if (n.nodeValue.trim() && n.parentElement.tagName !== "SCRIPT") STATIC.push([n, n.nodeValue]);
  document.querySelectorAll("[title], [placeholder], [aria-label]").forEach(el =>
    ["title", "placeholder", "aria-label"].forEach(a => { if (el.hasAttribute(a)) STATIC.push([el, el.getAttribute(a), a]); }));
}
function translateStatic() {
  STATIC.forEach(([n, orig, attr]) => {
    if (attr) n.setAttribute(attr, t(orig));
    else n.nodeValue = orig.replace(orig.trim(), t(orig.trim()));
  });
}
