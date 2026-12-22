"use strict";
/* ---------- crafting page ---------- */
const money = v => v == null ? `<span class="na">–</span>` : fmt(v);
/* Chain costs and profits rest on expected attempts (luck-based), so they are shown as estimates with "≈". */
const approx = v => v == null ? money(v) : `≈${fmt(v)}`;
const profitCell = (v, est) => v == null ? `<span class="na">–</span>`
  : `<span class="profit ${v > 0 ? "pos" : "neg"}">${est ? "≈" : ""}${v > 0 ? "+" : ""}${fmt(v)}</span>`;

/* When a lone listing asks more than the item usually goes for, the profit is counted at the lower price; say so. */
const soldAt = x => x.sell_price != null && x.market_price != null && x.sell_price < x.market_price
  ? `<span class="save" title="${t("İlan fiyatı 7 gün ortalamasının üstünde; kâr ortalamadan hesaplandı")}">${t("satış {0} sayıldı", fmt(x.sell_price))}</span>` : "";
const thinMark = x => x.listings != null && x.listings < 3
  ? `<span class="note"><span class="warn" title="${t("Az ilan var; bu fiyattan alıcı bulmak zor olabilir")}">⚠ ${t("az ilan")}</span></span>` : "";

// The market price cell on the crafting page, with the World Market's under it when it has one.
const craftPrice = x => `${money(x.market_price)}${worldOn() && x.world_price != null
  ? `<span class="save" title="${t("Dünya marketindeki en ucuz birim fiyat")}">🌐 ${fmt(x.world_price)}</span>` : ""}${soldAt(x)}`;
const npcMark = x => x.npc ? `<span class="npcmark" title="${t("NPC'den alınan malzemeler (Bound) fiyatı bilinmediği için maliyete katılmadı")}">+NPC</span>` : "";
const crafted = m => m.via === "craft" || m.via === "craft_npc";
/* How a material is obtained: [css class, mark after the name, explanation]. Shared by the crafting tables and the drawer's recipe. */
const matVia = m => m.price == null ? ["miss", t(" (fiyat yok)"), ""]
  : m.via === "npc" ? ["npc", " (NPC)", t("NPC'den alınır, fiyatı bilinmiyor")]
  : m.via === "odyle" ? ["odyle", " (Odyle)", t("Odyle'dan dönüştürmek daha ucuz")]
  : m.via === "convert" ? ["odyle", t(" (böl)"), t("Üst kademesini alıp bölmek daha ucuz (1 → 3)")]
  : m.via === "world" ? ["world", t(" (dünya)"), t("Dünya marketinden almak daha ucuz")]
  : crafted(m) ? ["crafted", t(" (üret)"), t("Kendin üretmek marketten ucuz")] : ["", "", t("Marketten")];
/* A material in the crafting tables: opens its own drawer on click (data-mat) and shows the item card on hover;
   the explanation rides in the card (data-tip-note) because a native title would sit on top of it. */
function matLine(m) {
  const [cls, mark, why] = matVia(m);
  return `<span class="mat ${cls}" data-mat="${esc(m.item_key)}"${tipAttr(m.item_key)} data-tip-name="${esc(m.name)}" data-tip-note="${esc(why)}">` +
    `${m.qty}× ${esc(m.name)}${m.price == null || m.via === "npc" ? "" : " " + fmt(m.price)}${mark}</span>`;
}

function renderCraft() {
  const fee = craftData.fee_pct ?? 12;
  const craftIntro = document.getElementById("craftIntro");
  craftIntro.innerHTML = t("Her kademe için en ucuz yol: marketten <b>al</b> ya da bir önceki kademenin en ucuz yolundan <b>üret</b>.") +
    `<span class="save">${t("≈ işaretli üretim maliyeti ve kârı beklenen deneme sayısına göre hesaplanır; şansa bağlı olduğu için gerçek sonuç sapabilir.")}</span>` +
    help(craftIntro, "Nasıl hesaplanıyor?", t("Üretim maliyeti = bir deneme × beklenen deneme sayısı − kalan normal itemlerin satışı. Her deneme, önceki kademenin Splendent itemini de harcar; %25 kombo (Splendent), ~%5 fail, gerisi normal item verir (4. adımın normal sonucu ~1,06 denemede). " +
      "Malzeme en ucuz yoldan hesaplanır: marketten, Odyle'dan ya da üst kademesinden dönüştürerek (mor) veya kendi tarifinden üreterek (yeşil). " +
      "NPC'den alınan (Bound) malzemelerin fiyatı bilinmediğinden maliyete katılmaz (+NPC). Kâr, market kesintisi ({0}) düşüldükten sonra. Transfer (garantili yükseltme) itemi karaktere bağlar; en ucuz yol olarak sayılır ama satış kârına katılmaz. " +
      "Tarifler aion2.app'in crafting veritabanından (NCSOFT verisi), kombo oranları topluluğun tablosundan; şansa bağlı olduğundan gerçek maliyet sapabilir. Fiyatlar şu anki market listesi.",
      pctRaw(fee)) + (worldOn() ? " " + t("Malzeme ya da hazır kademe dünya marketinde daha ucuzsa oradan alınmış sayılır (🌐, mavi). Satış fiyatı sunucu marketinin; dünya fiyatı altında 🌐 ile yazar.") : worldHelp()));
  const named = x => `<div class="item"${tipAttr(x.item_key)}>${iconHtml(x.icon)}<div class="txt"><span class="nm ${gradeCls(x)}">${esc(x.name)}</span>` +
    `<span class="sub">${x.listings ? t("{0} ilan", x.listings) : t("markette yok")}</span></div></div>`;
  const profs = [...new Set([...craftData.chains, ...(craftData.recipes || [])].map(x => x.profession))];
  if (state.craftProf && !profs.includes(state.craftProf)) state.craftProf = "";
  const profBox = document.getElementById("craftProf");
  profBox.innerHTML = ["", ...profs].map(p => `<button data-prof="${p}" class="${(state.craftProf || "") === p ? "on" : ""}">${p ? esc(p) : t("Hepsi")}</button>`).join("");
  profBox.onclick = e => { const b = e.target.closest("button[data-prof]"); if (b) { state.craftProf = b.dataset.prof; save(); render(); } };
  const inProf = x => !state.craftProf || x.profession === state.craftProf;
  // Search looks at the product and at what it is made of.
  const q = state.q.trim().toLocaleLowerCase("tr");
  const hit = (...names) => !q || names.some(n => (n || "").toLocaleLowerCase("tr").includes(q));
  const mats = x => (x.materials || []).map(m => m.name);
  const noHit = text => q ? t("Aramana uyan üretim yok.") : text;
  const best = craftData.best_sales.filter(x => inProf(x) && hit(x.name, x.slot));
  document.getElementById("craftBest").innerHTML = best.length
    ? best.slice(0, 12).map(x => `<tr data-key="${x.item_key}">
        <td class="l">${named(x)}${thinMark(x)}</td><td class="muted">${x.step ? t("{0} · {1}. adım", x.slot, x.step) : esc(x.slot)}</td>
        <td>${x.step ? approx(x.craft_cost) : money(x.craft_cost)}${npcMark(x)}</td><td class="price">${craftPrice(x)}</td>
        <td>${profitCell(x.sell_profit, !!x.step)}<span class="save">${pct(x.profit_pct)}</span></td></tr>`).join("")
    : `<tr><td colspan="5" class="empty">${noHit(t("Şu an üretip satınca kâr eden kademe yok."))}</td></tr>`;
  const singles = (craftData.recipes || []).filter(x => inProf(x) && hit(x.name, x.category, ...mats(x)));
  document.getElementById("craftSingles").innerHTML = singles.length ? singles.map(r => `<tr data-key="${r.item_key}">
      <td class="l">${named(r)}<div class="mats">${r.materials.map(matLine).join("")}</div></td>
      <td class="muted">${esc(r.category || r.profession)}<span class="save">${t("Mastery {0}", r.mastery)}${r.qty > 1 ? " · ×" + r.qty : ""}</span></td>
      <td>${money(r.cost)}${npcMark(r)}${r.qty > 1 && r.unit_cost != null ? `<span class="save">${t("adet {0}", fmt(r.unit_cost))}</span>` : ""}</td>
      <td class="price">${craftPrice(r)}</td><td>${money(r.revenue)}</td>
      <td>${profitCell(r.profit)}${r.profit_pct != null ? `<span class="save">${pct(r.profit_pct)}</span>` : ""}</td></tr>`).join("")
    : `<tr><td colspan="6" class="empty">${noHit(t("Bu meslekte tek adımlı tarif yok."))}</td></tr>`;
  // every attempt also uses up one item of the tier before
  const prevLine = p => p && p.exact_cost != null ? matLine({ item_key: p.item_key, name: p.name, qty: 1, price: p.exact_cost,
    icon: p.icon, grade_name: p.grade_name, via: p.best === "craft" ? "craft" : p.buy_world ? "world" : "market" }) : "";
  const tierRow = (st, x, normal, prev) => `<tr data-key="${x.item_key}" class="${normal ? "normal" : ""}">
      <td class="rank">${normal ? "" : st.step}</td>
      <td class="l">${named(x)}${normal ? "" : `<div class="mats">${prevLine(prev)}${st.materials.map(matLine).join("")}</div>`}</td>
      <td>${money(x.attempt_cost)}<span class="save">× ${t("{0} deneme", PF.format(x.tries))}${normal ? t(" (normal sonuç)") : ""}</span></td>
      <td${x.leftover ? ` title="${leftoverText(x.leftover)}"` : ""}>${approx(x.craft_cost)}${x.leftover && x.leftover.income && !x.by_succession ? `<span class="save">${t("normaller −{0}", fmt(x.leftover.income))}</span>` : ""}</td><td class="price">${craftPrice(x)}</td>
      <td>${x.best ? `<span class="badge ${x.best}">${t(x.best === "buy" ? (x.buy_world ? "Dünyadan al" : "Al") : "Üret")}</span> ${x.best === "buy" ? money(x.cost) : approx(x.cost)}` : `<span class="na">–</span>`}</td>
      <td>${x.bound ? `<span class="na" title="${t("Transfer ile yapılan item karaktere bağlanır, satılamaz.")}">${t("satılamaz")}</span>` : profitCell(x.sell_profit, true)}${
        x.by_succession && x.sell_profit != null ? `<span class="save" title="${t("Transfer ile yapılan item karaktere bağlanır, satılamaz. Kâr, kombo yolunun maliyetiyle hesaplanır.")}">${t("komboyla ≈{0}", fmt(x.sell_cost))}</span>` : ""}</td></tr>`;
  const lastProfit = c => { const st = c.steps.filter(s => !s.result.bound).pop(); return !st ? [] : [st.result, st.normal_result].map(x => x && x.sell_profit).filter(v => v != null); };
  const chains = craftData.chains.filter(c => inProf(c) &&
    hit(c.slot, ...c.steps.flatMap(s => [s.result.name, s.normal_result && s.normal_result.name, ...mats(s)])));
  document.getElementById("craftChains").innerHTML = !chains.length ? `<div class="empty">${noHit(t("Bu meslekte ekipman zinciri yok."))}</div>`
    : chains.map(c => `<details class="chain"${(state.craftOpen || {})[c.slot] ? " open" : ""} data-slot="${esc(c.slot)}">
      <summary><div class="ch"><h2>${esc(c.slot)}</h2><span class="muted">${esc(c.profession)}</span><span class="route">${t("En ucuz yol: {0}", esc(c.route))}</span>
        ${lastProfit(c).length ? `<span class="muted">${t("son satılabilir adım üret-sat: {0}", lastProfit(c).map(v => "≈" + (v > 0 ? "+" : "") + fmt(v)).join(" / "))}</span>` : ""}${npcMark(c)}</div></summary>
      <div class="tablebox"><table class="deals">
        <thead><tr><th>${t("Adım")}</th><th class="l">${t("Sonuç ve bir denemenin malzemesi")}</th><th>${t("Bir deneme")}</th>
          <th title="${t("Beklenen deneme × (önceki kademe + bu adımın malzemesi) − kalan normal itemlerin satışı")}">${t("Üretim maliyeti")}</th><th>${t("Market fiyatı")}</th>
          <th>${t("En ucuz yol")}</th><th title="${t("Üretip satarsan, kesinti sonrası")}">${t("Üret-sat kârı")}</th></tr></thead>
        <tbody>${c.steps.map((st, i) => tierRow(st, st.result, false, i ? c.steps[i - 1].result : null) + (st.normal_result ? tierRow(st, st.normal_result, true) : "")).join("")}</tbody>
      </table></div></details>`).join("");
  document.querySelectorAll("#craftChains details.chain").forEach(d => d.ontoggle = () => {
    state.craftOpen = { ...(state.craftOpen || {}), [d.dataset.slot]: d.open };
    dressTables();
  });
}

function setTitle() {
  const page = { deals: "Fırsatlar", craft: "Üretim", inv: "Envanterim", sales: "Satışlarım", fav: "Favoriler" }[state.view];
  document.title = page ? `${t(page)} · Aion 2 Market` : "Aion 2 Market";
}

/* Each page keeps its own toolbar filters; state.q, state.cat, ... hold the open page's and
   state.pageFilters the others', so clearing a filter on Deals leaves Price changes as it was. */
const PAGE_FILTERS = { q: "", cat: "", minc: 0, favOnly: false };
function swapPageFilters(from, to) {
  state.pageFilters = state.pageFilters || {};
  state.pageFilters[from] = Object.fromEntries(Object.keys(PAGE_FILTERS).map(k => [k, state[k]]));
  Object.assign(state, PAGE_FILTERS, state.pageFilters[to]);
  syncFilterInputs();
}

// Until a page's first data arrives its tables would claim there is nothing to show.
const loaded = new Set();
const showLoading = () => document.body.classList.toggle("loading", !loaded.has(state.view));

function setView(v) {
  swapPageFilters(state.view, v);
  state.view = v; save();
  const deals = v === "deals", craft = v === "craft", inv = v === "inv", sales = v === "sales", fav = v === "fav";
  const changes = !deals && !craft && !inv && !sales && !fav;
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.view === v));
  document.querySelector("#tabs .on").scrollIntoView({ block: "nearest", inline: "nearest" });    // the row scrolls sideways on phones
  document.getElementById("changesView").hidden = !changes;
  document.getElementById("cards").hidden = !changes;
  document.getElementById("cat").hidden = document.querySelector(".filterbox").hidden = craft;
  showLoading();
  document.getElementById("craftView").hidden = !craft;
  document.getElementById("dealsView").hidden = !deals;
  document.getElementById("invView").hidden = !inv;
  document.getElementById("salesView").hidden = !sales;
  document.getElementById("favView").hidden = !fav;
  document.getElementById("favOnly").parentElement.hidden = fav;
  document.getElementById("period").hidden = !changes;
  document.getElementById("dir").hidden = !changes;
  document.getElementById("hideEmpty").parentElement.hidden = !changes;
  document.getElementById("slidingBox").hidden = !deals;
  setTitle();
  closeDrawer();
  refresh();
}

function renderChanges() {
  renderHead();
  const rows = sorted(filtered());
  const tb = document.getElementById("rows");
  tb.innerHTML = rows.map(r => {
    const name = r.name
      ? `<span class="nm ${gradeCls(r)}">${esc(r.name)}${r.custom_name ? `<span class="custom">●</span>` : ""}</span>`
      : `<span class="nm unnamed">${t("Adsız")}</span>`;
    const sub = esc(r.category || "");
    const ap = id => id === state.period ? "active-period" : "";
    return `<tr data-key="${r.item_key}" class="${r.listed ? "" : "stale"} ${selected === r.item_key ? "sel" : ""}">
      ${starCell(r)}
      <td class="l"><div class="item"${tipAttr(r.item_key)}>${iconHtml(r.icon)}<div class="txt">${name}<span class="sub">${sub}</span></div></div></td>
      <td class="price">${r.suspect ? `<span class="warn" title="${r.suspect === "high"
          ? t("Son 30 günün fiyatlarının çok üstünde (7 gün ort. {0}); büyük ihtimalle tek bir uydurma ilan. Değişim gösterilmiyor.", fmt(r.typical))
          : t("Son 30 günün fiyatlarının çok altında (7 gün ort. {0}); fırsat da olabilir, hatalı ilan da.", fmt(r.typical))}">⚠</span> ` : ""}${fmt(r.price)}</td>
      ${worldOn() ? worldCell(r) : ""}
      <td class="${ap("prev")}" title="${t("Önceki: {0} · {1}", fmt(r.prev.price), fmtTime(r.prev.ts))}">${chg(r.prev.change)}</td>
      <td class="${ap("week")}" title="${t("7 gün önce: {0} · {1}", fmt(r.week.price), fmtTime(r.week.ts))}">${chg(r.week.change, r.week.partial, r.week.ts)}</td>
      <td class="${ap("month")}" title="${t("30 gün önce: {0} · {1}", fmt(r.month.price), fmtTime(r.month.ts))}">${chg(r.month.change, r.month.partial, r.month.ts)}</td>
      <td class="muted" title="${r.count ? "" : t("Son market listesinde yok. Son görüldüğünde {0} ilan, {1}", r.last_count, fmtTime(r.ts))}">${r.count}</td>
      <td>${spark(r.spark)}</td>
      <td class="muted" title="${fmtTime(r.ts)}">${ago(r.ts)}</td>
    </tr>`;
  }).join("");
  const empty = document.getElementById("empty");
  empty.hidden = rows.length > 0;
  empty.textContent = t(data.items.length ? "Filtrelere uyan item yok."
    : (servers.npcap || {}).installed === false
      ? "Henüz fiyat yok. Oyundaki pazar fiyatlarını kaydetmek için Npcap gerekli; sağ üstteki bağlantıdan indirebilirsin."
      : "Henüz fiyat yok. Oyunda pazarı aç ya da bir item ara; fiyatlar burada görünür.");
  renderCards(rows);
}

function renderCards(rows) {
  const listed = data.items.filter(r => r.listed);
  document.getElementById("c-count").textContent = NF.format(listed.length);
  document.getElementById("c-count-s").textContent = t("toplam {0} item kayıtlı", NF.format(data.items.length));
  const p = state.period;
  const downs = rows.filter(r => r[p].change < 0);
  document.getElementById("c-down").textContent = NF.format(downs.length);
  document.getElementById("c-down-s").textContent = t("{0} · görünen {1} item içinde", t(PERIOD_LABEL[p]), NF.format(rows.length));
  const top = downs.slice().sort((a, b) => a[p].change - b[p].change)[0];
  document.getElementById("c-top").textContent = top ? pct(Math.abs(top[p].change)) : "–";
  document.getElementById("c-top-s").textContent = top ? `${top.name || t("Adsız") + " " + top.item_key} · ${fmt(top[p].price)} → ${fmt(top.price)}` : t("düşen item yok");
  document.getElementById("c-last").textContent = data.latest ? fmtTime(data.latest) : "–";
  document.getElementById("c-last-s").textContent = data.first ? t("kayıtlar {0} tarihinden beri", fmtDate(data.first)) : " ";
  const days = data.first ? (data.now - data.first) / 86400 : 0;
  const foot = document.getElementById("foot");
  foot.innerHTML = help(foot, "Bu tablo hakkında",
    t("Fiyatlar birim fiyattır (Kinah). “Son listeleme” bir önceki market açılışıyla karşılaştırır. ") +
    (days < 30 ? t("<b>*</b> Kayıtlar {0} günlük; daha kısa sürenin değişimi gösteriliyor. ", PF.format(days)) : "") +
    t("Soluk satırlar en son market listesinde yer almayan (0 ilanlı) itemler; her zaman en altta gösterilir, fiyatları son görüldükleri andan.") +
    worldHelp());
}

// One explanation of the World Market comparison, appended to each page's help text.
const worldHelp = () => servers.world == null
  ? " " + t("Dünya marketi henüz görülmedi: oyunda dünya marketini bir kez açınca fiyatları gelir ve her sayfada sunucu marketiyle karşılaştırılır. Kendi bulamazsa sağ üstte o sunucuyu seçip ayarlardan işaretleyebilirsin.")
  : " " + t("Dünya marketi karşılaştırması: alırken iki markette de vergi yok, sadece fiyat karşılaştırılır. Satarken sunucu marketi {0}, dünya marketi {1} keser; hangisinin eline daha çok bıraktığı buna göre hesaplanır.",
            pctRaw(serverFee()), pctRaw(worldFee()));

let servers = { servers: [], home: null, world: null, sync: {} };
const serverLabel = s => `${s.world ? "🌐 " + (s.name || t("Dünya marketi")) : s.name || t("Sunucu {0}", s.server_id)}${s.mine ? t(" (senin)") : ""} · ${t("{0} item", NF.format(s.items))}`;

async function loadServers() {
  servers = await (await fetch("/api/servers", { cache: "no-store" })).json();
  const ids = servers.servers.map(s => s.server_id);
  if (!ids.includes(state.server)) state.server = servers.home || ids[0] || null;
  const sel = document.getElementById("server");
  sel.innerHTML = servers.servers.map(s => `<option value="${s.server_id}">${esc(serverLabel(s))}</option>`).join("");
  sel.value = state.server ?? "";
  sel.hidden = document.getElementById("srvBox").hidden = servers.servers.length < 2;
  const wb = document.getElementById("srvworld"), isWorld = servers.world != null && servers.world === state.server;
  wb.classList.toggle("on", isWorld);
  wb.textContent = "🌐 " + t(isWorld ? "Dünya marketi işaretini kaldır" : "Bu sunucuyu dünya marketi olarak işaretle");
  const sy = servers.sync || {}, el = document.getElementById("sync");
  document.getElementById("syncBox").hidden = !sy.configured;           // no shared store built in: nothing to switch
  el.className = "sync" + (!sy.enabled ? "" : sy.last_error ? " err" : sy.last_ok ? " ok" : "");
  el.textContent = !sy.enabled ? t("Ortak veri: kapalı")
    : sy.last_error ? t("Ortak veri hatası: {0}", sy.last_error)
    : sy.last_ok ? t("Ortak veri: eşitlendi {0}", ago(sy.last_ok)) : t("Ortak veri: bekleniyor");
  document.getElementById("syncOn").checked = !!sy.enabled;
  const np = servers.npcap || {}, nel = document.getElementById("npcap");
  const broken = np.installed && np.error;
  // Fine: one line in the settings. Missing or broken: also a notice in the header.
  const text = broken ? t("Canlı kayıt çalışmıyor") : np.installed ? t("Npcap kurulumu aktif") : t("Npcap kurulu değil · indir");
  const why = (broken ? t("Canlı kayıt çalışmıyor: {0}", np.error)
    : np.installed ? t("Oyunda açtığın pazar aramaları anında kaydediliyor.")
    : t("Npcap kurarsan oyunda açtığın pazar aramaları anında kaydedilir; en güncel fiyatlar böyle gelir."))
    + (np.names_error ? "\n" + t("Item adları NCSOFT'tan alınamıyor ({0}); ortak veriden gelmesi bekleniyor.", np.names_error) : "");
  nel.hidden = np.installed && !broken;
  nel.className = "alert" + (broken ? " err" : "");
  nel.textContent = text; nel.title = why;
  if (np.installed) nel.removeAttribute("href"); else nel.href = np.url;
  const live = document.getElementById("live");
  live.className = "live " + (broken ? "err" : np.installed ? "ok" : "");
  live.textContent = np.installed ? why : text;
  const up = servers.update || {}, uel = document.getElementById("update");
  uel.hidden = !up.available;
  if (up.available) {
    uel.textContent = t("Yeni sürüm {0} · indir", up.latest.replace(/^v/i, ""));
    uel.title = t("Yeni sürüm çıktı, indirmek için tıkla");
    uel.href = up.url;
  }
}

// Where the newest price for this server came from, and when (dashboard.latest_origin).
const ORIGIN_LABEL = { local: "oyundan", exchange: "aion2.exchange", shared: "ortak veri" };
const ORIGIN_HELP = {
  local: "Bu bilgisayarda oyunda market açıldığında okundu",
  exchange: "aion2.exchange sitesinden çekildi",
  shared: "Ortak veriden, diğer oyuncuların gördüğü fiyatlardan geldi",
};
function showSource() {
  const el = document.getElementById("source"), o = data.latest_origin;
  el.textContent = o ? t("Son veri: {0} · {1}", t(ORIGIN_LABEL[o] || o), fmtTime(data.latest)) : t("Son veri: henüz yok");
  el.title = o ? t(ORIGIN_HELP[o] || "") + "\n" + ago(data.latest) : "";
  // Prices older than a day may no longer hold: the age in the header turns yellow.
  setFresh(data.latest ? ago(data.latest) : t("Veri yok"), !data.latest || Date.now() / 1000 - data.latest > 86400 ? "old" : "ok",
           el.textContent + "\n" + t("Yenile"));
}
function setFresh(text, cls, title) {
  document.getElementById("fresh").textContent = text;
  const b = document.getElementById("refresh");
  b.className = "btn fresh " + cls;
  b.title = title;
}

async function refresh() {
  const view = state.view, btn = document.getElementById("refresh");
  btn.classList.add("busy");
  try {
    await loadServers();
    exclude = (await (await fetch("/api/settings", { cache: "no-store" })).json()).exclude;
    const qs = "?lang=" + LANG + (state.server ? "&server=" + state.server : "");
    const r = await fetch(`/api/items${qs}`, { cache: "no-store" });
    data = await r.json();
    if (view === "deals") dealsData = await (await fetch(`/api/deals${qs}`, { cache: "no-store" })).json();
    if (view === "craft") craftData = await (await fetch(`/api/crafting${qs}`, { cache: "no-store" })).json();
    if (view === "inv" || view === "fav") invData = await (await fetch(`/api/inventory${qs}${invPlaceQs()}`, { cache: "no-store" })).json();
    if (view === "sales") salesData = await loadSales(qs);
    loaded.add(view);
    showLoading();
    fillCategories();
    document.getElementById("status").textContent = t("Güncellendi {0}", new Date().toLocaleTimeString(LOC, { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
    showSource();
    render();
    if (selected) openItem(selected, true);
  } catch (e) {
    const msg = t("Sunucuya ulaşılamıyor");
    document.getElementById("status").textContent = document.getElementById("loadmsg").textContent = msg;
    setFresh(t("Bağlantı yok"), "err", msg);
  }
  btn.classList.remove("busy");
}

// A failing sales endpoint only empties the sales page; the rest of the dashboard keeps updating.
async function loadSales(qs) {
  try {
    const r = await fetch(`/api/my-sales${qs}`, { cache: "no-store" });
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } catch {
    return { ...NO_SALES, error: true };
  }
}

function fillCategories() {
  const counts = {};
  data.items.forEach(r => { if (r.category) counts[r.category] = (counts[r.category] || 0) + 1; });
  const cats = Object.keys(counts).sort((a, b) => a.localeCompare(b, "tr"));
  const sel = document.getElementById("cat");
  sel.innerHTML = `<option value="">${t("Tüm kategoriler")}</option>` +
    cats.map(c => `<option value="${esc(c)}">${esc(c)} (${counts[c]})</option>`).join("");
  sel.value = cats.includes(state.cat) ? state.cat : "";
  sel.classList.toggle("on", !!sel.value);
}
