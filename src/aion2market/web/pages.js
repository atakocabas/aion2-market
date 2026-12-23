"use strict";
function starCell(r) {
  const tip = r.watched ? t("Favorilerden çıkar") + (r.target ? t(" (hedef {0})", fmt(r.target)) : "") : t("Favorilere ekle");
  return `<td class="star ${r.watched ? "on" : ""}" data-star="${r.item_key}" title="${tip}">${r.watched ? "★" : "☆"}</td>`;
}

async function toggleFavorite(key) {
  const rows = [data.items.find(r => r.item_key === key), dealsData.items.find(r => r.item_key === key),
                ...[...(salesData.listings || []), ...(salesData.settled || [])].filter(r => r.item_key === key)].filter(Boolean);
  const adding = !rows.some(r => r.watched);
  if (!adding && rows.some(r => r.target) &&
      !confirmSafe(t("Bu item'ın hedef fiyatı var; favorilerden çıkarılırsa bildirimler de durur. Devam edilsin mi?"))) return;
  rows.forEach(r => { r.watched = adding; if (!adding) r.target = null; });       // instant feedback
  render();
  try {
    const res = await fetch("/api/watch", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(adding ? { item_key: key, target: "" } : { item_key: key, watch: false }) });
    if (!res.ok) throw new Error(res.status);
    toast(t(adding ? "Favorilere eklendi" : "Favorilerden çıkarıldı"));
  } catch {
    toast(t("Kaydedilemedi"));
  }
  refresh();
}

// confirm() is unavailable in some embedded browsers; there, removal just proceeds.
function confirmSafe(msg) {
  try { return window.confirm(msg); } catch { return true; }
}

function render() {
  const focus = rememberFocus();
  if (state.view === "deals") renderDeals();
  else if (state.view === "craft") renderCraft();
  else if (state.view === "inv") renderInventory();
  else if (state.view === "sales") renderSales();
  else if (state.view === "fav") renderFavorites();
  else renderChanges();
  const hidden = data.items.filter(isHidden).length, hb = document.getElementById("hideBtn");
  hb.textContent = hidden ? `${t("⊘ Gizle")} (${hidden}${exclude.show_hidden ? t(", gösteriliyor") : ""})` : t("⊘ Gizle");
  hb.classList.toggle("on", hidden > 0);
  const v = state.view, changes = !["deals", "craft", "inv", "sales", "fav"].includes(v);
  const active = [changes && state.dir !== "all", state.minc > 0, changes && state.hideEmpty,
                  v !== "fav" && state.favOnly, v === "deals" && state.hideSliding].filter(Boolean).length;
  const fb = document.getElementById("filterBtn");
  fb.textContent = active ? `${t("Filtreler")} · ${active}` : t("Filtreler");
  fb.classList.toggle("on", active > 0);
  renderChips();
  dressTables();
  focus();
}

/* ---------- active filters ---------- */
// Everything narrowing the open page's list: [label, state key, its neutral value].
function activeFilters() {
  const v = state.view, craft = v === "craft", changes = !["deals", "craft", "inv", "sales", "fav"].includes(v);
  const out = [];
  if (state.q.trim()) out.push([`"${state.q.trim()}"`, "q", ""]);
  if (craft) return out;                          // the crafting page only has the search box
  if (state.cat) out.push([state.cat, "cat", ""]);
  if (changes && state.dir !== "all") out.push([t(state.dir === "down" ? "Sadece düşenler" : "Sadece yükselenler"), "dir", "all"]);
  if (state.minc > 0) out.push([`${t("Min. ilan")} ${state.minc}`, "minc", 0]);
  if (changes && state.hideEmpty) out.push([t("İlanı olmayanları gizle"), "hideEmpty", false]);
  if (v !== "fav" && state.favOnly) out.push([t("★ Sadece favoriler"), "favOnly", false]);
  if (v === "deals" && state.hideSliding) out.push([t("Düşüşü sürenleri gizle"), "hideSliding", false]);
  return out;
}
function syncFilterInputs() {
  ["q", "cat", "dir", "minc"].forEach(id => { document.getElementById(id).value = state[id]; });
  ["hideEmpty", "favOnly", "hideSliding"].forEach(id => { document.getElementById(id).checked = !!state[id]; });
  document.getElementById("cat").classList.toggle("on", !!state.cat);
}
function clearFilters(list) {
  list.forEach(([, key, neutral]) => { state[key] = neutral; });
  save(); syncFilterInputs(); render();
}
function renderChips() {
  const box = document.getElementById("fchips"), list = activeFilters();
  box.hidden = !list.length;
  box.innerHTML = list.map(([label], i) => `<button data-i="${i}" aria-label="${esc(t("{0} filtresini kaldır", label))}">${esc(label)}<span aria-hidden="true">✕</span></button>`).join("") +
    (list.length > 1 ? `<button class="all" data-i="all">${t("Filtreleri temizle")}</button>` : "");
  box.onclick = e => {
    const b = e.target.closest("button"); if (!b) return;
    clearFilters(b.dataset.i === "all" ? list : [list[+b.dataset.i]]);
    document.getElementById("q").focus({ preventScroll: true });
  };
}

/* ---------- tables: keyboard, sticky header, phone cards ---------- */
const PHONE = window.matchMedia("(max-width: 720px)");
const rowsShown = () => [...document.querySelectorAll("#views tr[data-key]")].filter(tr => tr.getClientRects().length);
function dressTables() {
  document.querySelectorAll("#views .tablebox").forEach(box => {
    if (!box.getClientRects().length) return;
    const table = box.querySelector("table"), heads = [...table.querySelectorAll("thead th")];
    box.classList.toggle("fits", table.offsetWidth <= box.clientWidth);
    heads.forEach(th => {
      if (!th.dataset.col) return;
      th.tabIndex = 0;
      if (th.classList.contains("sorted")) th.setAttribute("aria-sort", th.textContent.includes("▲") ? "ascending" : "descending");
    });
    const first = table.querySelector("tbody tr[data-key]");
    if (first) first.tabIndex = 0;                 // Tab reaches the list; the arrow keys move inside it
    if (!PHONE.matches) return;
    const labels = heads.map(th => th.firstChild ? th.firstChild.textContent : "");
    table.querySelectorAll("tbody tr").forEach(tr => [...tr.cells].forEach((td, i) => { if (labels[i]) td.dataset.label = labels[i]; }));
  });
}
// Every render rewrites the tables: returns a function that puts keyboard focus back on the same row or column.
function rememberFocus() {
  const el = document.activeElement, row = el?.closest?.("#views tr[data-key]"), th = el?.closest?.("#views th[data-col]");
  if (row) {
    const key = row.dataset.key, body = row.parentElement.id;
    return () => focusRow(rowsShown().find(tr => tr.dataset.key === key && tr.parentElement.id === body));
  }
  if (th) {
    const head = th.parentElement.id, col = th.dataset.col;
    return () => document.querySelector(`#${head} [data-col="${col}"]`)?.focus({ preventScroll: true });
  }
  return () => {};
}
function focusRow(tr, scroll) {
  if (!tr) return;
  tr.tabIndex = 0;
  tr.focus({ preventScroll: true });
  if (scroll) tr.scrollIntoView({ block: "nearest" });
}

/* A "?" section for long explanations; stays open across re-renders. */
function help(el, label, body) {
  const open = el.querySelector("details.help")?.open ? " open" : "";
  return `<details class="help"${open}><summary>${t(label)}</summary>${body}</details>`;
}

/* Filters every list page applies: hide rules, plus the open page's search, category, minimum listings, favorites only.
   `own` rows (the player's own sales) ignore hide rules so a listing never drops out of view. */
function passesCommon(r, own) {
  if (own !== true && !exclude.show_hidden && isHidden(r)) return false;
  if (state.favOnly && !r.watched) return false;
  if (r.count < state.minc) return false;
  if (state.cat && r.category !== state.cat) return false;
  const q = state.q.trim().toLocaleLowerCase("tr");
  return !q || r.item_key.includes(q) || [r.name, r.official_name, r.category].some(s => (s || "").toLocaleLowerCase("tr").includes(q));
}

function renderDeals() {
  const rules = dealsData.rules || {};
  const rows = dealTable.sort(dealsData.items.filter(r => passesCommon(r) && !(state.hideSliding && r.deal.sliding)
                                                         && !(state.profitOnly && !(r.deal.net_profit > 0))));
  dealTable.renderHead();
  renderWeek(dealsData.weekdays);
  renderConversions(dealsData.conversions || []);
  renderCross(dealsData.cross || []);
  const intro = document.getElementById("dealsIntro");
  intro.innerHTML = t("Şu an alıp satmaya değer görünen itemler: <b>{0}</b> öneri", rows.length) +
    (rows.length !== dealsData.items.length ? t(" (filtrelerle {0} tanesi gizli)", dealsData.items.length - rows.length) : "") + "." +
    help(intro, "Nasıl seçiliyor?",
      t("Her item için son 7 ve 2 günün fiyatlarından <b>en kazançlı satış hedefi</b> ve o fiyattan <b>3 günde satılma ihtimali</b> bulunur. " +
        "Beklenen kâr, satılırsa kalan kâr ile satılmazsa bugünkü fiyattan çıkmanın zararının ihtimalle ağırlıklı ortalamasıdır; kesinti dahildir. " +
        "Beklenen getirisi en az {0}, ilanı en az {1}, geçmişi en az {2} gün olan itemler listelenir; uydurma uç fiyatlar sayılmaz. " +
        "Ayrıca <b>dönüştürüp satınca</b> (Odyle → aynı kademedeki malzeme 1:1, her malzeme → bir alt kademesi 1:3) vergi sonrası en az {3} kâr bırakan malzemeler de listelenir. " +
        "Sıralama: beklenen getiri × ilan sayısı. Tek tek öneriler zarar edebilir; paranı birkaç iteme böl.",
        pctRaw(rules.min_expected ?? 10), rules.min_listings ?? 5, rules.min_days ?? 3, pctRaw(rules.min_convert ?? 10)));
  document.getElementById("dealRows").innerHTML = rows.map((r, i) => {
    const d = r.deal;
    const name = r.name ? `<span class="nm ${gradeCls(r)}"${tipAttr(r.item_key)}>${esc(r.name)}</span>`
      : `<span class="nm unnamed"${tipAttr(r.item_key)}>${t("Adsız")}</span>`;
    const sub = esc(r.category || "");
    // One short line with what the columns don't show; the full reasons stay on hover
    // (on the lines under the name: the name and icon show the item card instead).
    const full = [...d.reasons, ...(d.warning ? d.warning.split(" · ").map(w => "⚠ " + w) : [])].join("\n");
    const note = (d.note || []).map(n => n.warn ? `<span class="warn">⚠ ${esc(n.text)}</span>` : esc(n.text)).join(" · ");
    return `<tr data-key="${r.item_key}">
      <td class="rank">${i + 1}</td>
      ${starCell(r)}
      <td class="l"><div class="item">${iconHtml(r.icon, false, r.item_key)}<div class="txt">${name}<span class="sub" title="${esc(full)}">${sub}</span>
        ${note ? `<span class="note" title="${esc(full)}">${note}</span>` : ""}</div></div></td>
      <td class="price">${fmt(r.price)}</td>
      ${worldOn() ? worldCell(r) : ""}
      <td class="muted">${fmt(r.typical)}</td>
      <td>${d.saving > 0 ? `<span class="disc">${pct(d.discount)}</span><span class="save">${t("adet başı {0} ucuz", fmt(d.saving))}</span>` : `<span class="na">–</span>`}</td>
      <td class="price">${d.plan ? `${fmt(d.plan.sell_at)}<span class="save">${t("şans ~{0}", pctRaw(Math.round(d.plan.chance * 100)))}</span>` : `<span class="na">–</span>`}</td>
      <td title="${profitFormula(r)}"><span class="profit ${d.net_profit > 0 ? "pos" : "neg"}">${d.net_profit > 0 ? "+" : ""}${fmt(d.net_profit)}</span>
        <span class="save">${t("{0} getiri", pct(d.profit_pct))}</span></td>
      <td title="${t("30 günlük aralık (uç değerler hariç) {0} – {1}", fmt(r.low30), fmt(r.high30))}">
        <span class="range"><i style="left:${(d.position * 100).toFixed(0)}%"></i></span>
        <div class="range-l"><span>${fmt(r.low30)}</span><span>${fmt(r.high30)}</span></div></td>
      <td>${chg(r.week.change, r.week.partial, r.week.ts)}</td>
      <td class="muted">${r.count}</td>
    </tr>`;
  }).join("");
  const empty = document.getElementById("dealsEmpty");
  empty.hidden = rows.length > 0;
  empty.textContent = t(dealsData.items.length ? "Filtrelere uyan öneri yok." : "Şu an bu kurallara uyan fırsat yok.");
}

const DAYS = { tr: ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"], en: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] };

function renderWeek(w) {
  const el = document.getElementById("weekStrip");
  el.hidden = !w;
  if (!w) return;
  el.innerHTML = w.by_day.map((v, i) => {
    const cls = v == null ? "" : v === Math.min(...w.by_day.filter(x => x != null)) ? "cheap"
              : v === Math.max(...w.by_day.filter(x => x != null)) ? "dear" : "";
    return `<div class="d ${cls}"><div class="n">${DAYS[LANG][i]}</div><div class="v">${v == null ? "–" : (v > 0 ? "+" : "") + PF.format(v) + "%"}</div></div>`;
  }).join("") + `<div class="cap">${t("Son 30 gün: en ucuz gün <b>{0}</b>, en pahalı gün <b>{1}</b>.", w.cheapest, w.dearest)}</div>`;
}

/* The deals table's profit cell tooltip: list at the plan's price, or convert and sell. */
function profitFormula(r) {
  const keep = pctRaw(100 - (dealsData.fee_pct ?? 12)), c = r.deal.convert;
  return r.deal.profit_via === "convert" && c
    ? `${c.yield} × ${fmt(c.sell_price)} (${c.name}) × ${keep} − ${fmt(r.price)}`
    : t("Satılırsa: {0} × {1} − {2} = +{3}. Satılmama ihtimali düşülünce ortalama +{4}.", fmt(r.deal.plan.sell_at), keep, fmt(r.price), fmt(r.deal.plan.profit), fmt(r.deal.plan.expected));
}

function renderConversions(list) {
  const fee = dealsData.fee_pct ?? 12;
  const intro = document.getElementById("morphIntro");
  intro.innerHTML = t("Odyle, aynı kademedeki her malzemeye 1:1 dönüşür; her malzeme (Odyle dahil) bir alt kademesinden 3 adede bölünür. Her malzeme için en ucuz kaynak:") +
    help(intro, "Nasıl hesaplanıyor?",
      `<b>${t("Birim maliyet")}</b>${t(": kaynağın fiyatı ÷ verdiği adet (ör. 1 Radiant → 9 Fine).")} ` +
      `<b>${t("Üretim için")}</b>${t(": malzeme birim maliyetten pahalıysa kaynağı alıp dönüştürmek daha ucuz.")} ` +
      `<b>${t("Satış için")}</b>${t(": kaynağı alıp dönüştürüp malzemeyi satınca market kesintisinden sonra adet başı kalan; çok adet çıkıyorsa ilan sayısına dikkat. Dönüştürmenin kendi maliyeti (varsa) hesaba katılmadı.")}`);
  const cell = (it, sub) => `<div class="item"${tipAttr(it.item_key)}>${iconHtml(it.icon)}<div class="txt"><span class="nm ${gradeCls(it)}">${esc(it.name || it.item_key)}</span><span class="sub">${sub}</span></div></div>`;
  document.getElementById("morphRows").innerHTML = list.length ? list.map(m => `<tr>
      <td class="l">${cell(m.material, t("{0} ilan", m.material.count))}</td><td class="price">${fmt(m.material.price)}</td>
      <td class="l">${cell(m.source, `1 → ${m.source.yield} · ${t("{0} ilan", m.source.count)}`)}</td>
      <td class="price" title="${fmt(m.source.price)} ÷ ${m.source.yield}">${fmt(m.unit_cost)}</td>
      <td><span class="profit ${m.craft_saving > 0 ? "pos" : "neg"}">${m.craft_saving > 0 ? t("dönüştür, {0} ucuz", fmt(m.craft_saving)) : t("malzemeyi al")}</span></td>
      <td title="${fmt(m.material.price)} × ${pctRaw(100 - fee)} − ${fmt(m.unit_cost)}"><span class="profit ${m.sell_profit > 0 ? "pos" : "neg"}">${m.sell_profit > 0 ? "+" : ""}${fmt(m.sell_profit)}</span>
        <span class="save">${pct(m.sell_profit_pct)}</span></td></tr>`).join("")
    : `<tr><td colspan="6" class="empty">${t("Malzemelerin ve kaynaklarının güncel fiyatı yok.")}</td></tr>`;
}

/* Buy on one market, sell on the other: what's left per unit after the selling market's tax. */
function renderCross(list) {
  const box = document.getElementById("crossBox");
  box.hidden = !worldOn();
  if (!worldOn()) return;
  const rows = list.filter(r => passesCommon(r));
  const intro = document.getElementById("crossIntro");
  intro.innerHTML = t("Bir marketten alıp diğerinde satınca, satılan marketin kesintisinden sonra kâr bırakan itemler: <b>{0}</b>.", rows.length) +
    help(intro, "Nasıl hesaplanıyor?",
      t("Sunucudan alıp dünyada satmak: dünya fiyatı × {0} − sunucu fiyatı. Dünyadan alıp sunucuda satmak: sunucu fiyatı × {1} − dünya fiyatı. " +
        "Alırken en ucuz ilan, satarken en ucuz ilan ile 7 gün ortalamasının düşüğü kullanılır; satılacak markette en az 2 ilan olmalı ve fiyatlar en fazla 2 günlük olmalı. " +
        "Sıralama adet başı kâra göre; satılacak markette ilanı az olanlar geriye alınır. Almadan önce oyunda kontrol et.",
        pctRaw(100 - worldFee()), pctRaw(100 - serverFee())));
  const cell = r => `<div class="item"${tipAttr(r.item_key)}>${iconHtml(r.icon)}<div class="txt"><span class="nm ${gradeCls(r)}">${esc(r.name || t("Adsız"))}</span><span class="sub">${esc(r.category || "")}</span></div></div>`;
  document.getElementById("crossRows").innerHTML = rows.length ? rows.map(r => {
    const toWorld = r.direction === "to_world";
    return `<tr data-key="${r.item_key}">
      ${starCell(r)}
      <td class="l">${cell(r)}</td>
      <td class="price">${fmt(r.price)}<span class="save">${t("{0} ilan", r.count)}</span></td>
      <td class="price">${fmt(r.world.price)}<span class="save">${t("{0} ilan", r.world.count)}</span></td>
      <td class="l"><span class="wb ${toWorld ? "server" : "world"}">${t(toWorld ? "sunucudan al → dünyada sat" : "dünyadan al → sunucuda sat")}</span></td>
      <td title="${t("{0} fiyatından satılırsa", fmt(r.sell_at))}"><span class="profit pos">+${fmt(r.profit)}</span><span class="save">${pct(r.profit_pct)} · ${ago(r.ts)}</span></td>
    </tr>`;
  }).join("") : `<tr><td colspan="6" class="empty">${t("Şu an iki market arasında vergi sonrası kâr bırakan fark yok.")}</td></tr>`;
}

/* ---------- inventory page ---------- */
const SIGNAL_LABEL = { sell: "Sat", hold: "Bekle", normal: "Normal", check: "Kontrol et", rebuy: "Sat, geri al", keep: "Üretime sakla" };

function renderInventory() {
  const sig = state.invSignal || "", place = invPlace();
  document.querySelectorAll("#invPlace button").forEach(b => b.classList.toggle("on", b.dataset.g === place));
  document.querySelectorAll("#invSignal button").forEach(b => b.classList.toggle("on", b.dataset.g === sig));
  const rows = invTable.sort(invData.items.filter(r => passesCommon(r) && (!sig || r.signal === sig)));
  invTable.renderHead();
  const sells = invData.items.filter(r => r.signal === "sell" || r.signal === "rebuy");
  document.getElementById("i-total").textContent = invData.ts ? fmt(invData.total_value) : "–";
  document.getElementById("i-total-s").textContent = t("{0} satılabilir item çeşidi · kesinti sonrası", invData.items.length) +
    (worldOn() && invData.world_gain ? " · " + t("dünyada satılması gerekenlerle +{0}", fmt(invData.world_gain)) : "");
  document.getElementById("i-sell").textContent = sells.length ? fmt(invData.sell_value) : "–";
  document.getElementById("i-sell-s").textContent = t('{0} item "Sat" ya da "Sat, geri al" önerisinde', sells.length) +
    (invData.rebuy_value ? " · " + t("geri alınca +{0} kâr", fmt(invData.rebuy_value)) : "");
  document.getElementById("i-ts").textContent = invData.ts ? fmtTime(invData.ts) : t("henüz yok");
  const w = invData.weekdays;
  document.getElementById("i-day").textContent = w ? w.dearest : "–";
  document.getElementById("i-day-s").textContent = w ? t("fiyatlar en yüksek; en düşük {0} (fark {1})", w.cheapest, pct(w.spread)) : " ";
  document.getElementById("invRows").innerHTML = rows.map(r => {
    const name = r.name ? `<span class="nm ${gradeCls(r)}">${esc(r.name)}</span>` : `<span class="nm unnamed">${t("Adsız")}</span>`;
    const prem = r.premium == null ? `<span class="na">–</span>`
      : `<span class="chg ${r.premium > 0.05 ? "up" : r.premium < -0.05 ? "down" : "flat"}"><span class="p">${r.premium > 0 ? "+" : ""}${pct(r.premium)}</span></span>`;
    return `<tr data-key="${r.item_key}">
      ${starCell(r)}
      <td class="l"><div class="item"${tipAttr(r.item_key)}>${iconHtml(r.icon)}<div class="txt">${name}<span class="sub">${esc(r.category || "")}</span></div></div></td>
      <td class="price">${fmt(r.owned)}</td>
      <td class="price">${r.suspect ? `<span class="warn" title="${t("En ucuz ilan 30 günlük fiyatlara göre uç değerde")}">⚠</span> ` : ""}${fmt(r.price)}</td>
      ${worldOn() ? worldCell(r, true) : ""}
      <td class="muted">${fmt(r.typical)}</td>
      <td>${prem}</td>
      <td>${chg(r.prev.change)}</td>
      <td>${chg(r.week.change, r.week.partial, r.week.ts)}</td>
      <td class="price">${fmt(r.value_net)}</td>
      <td class="l"><span class="badge ${r.signal}">${t(SIGNAL_LABEL[r.signal])}</span>
        ${["sell", "check", "rebuy"].includes(r.signal) || r.suspect === "low" ? `<span class="muted" style="font-size:12px"> ${t("{0}'den listele", fmt(r.suggest_price))}</span>` : ""}
        <span class="why">${esc(r.why)}${r.signal === "rebuy" && invData.weekdays ? " · " + esc(t("en ucuz gün: {0}", invData.weekdays.cheapest)) : ""}</span></td>
    </tr>`;
  }).join("");
  const empty = document.getElementById("invEmpty");
  empty.hidden = rows.length > 0;
  empty.textContent = t(place === "warehouse" && !invData.warehouse_ts ? "Depo henüz yok. Bir sonraki oyuna girişte dolar."
    : !invData.ts ? "Envanter henüz yok. Oyuna giriş yaptığında kendiliğinden gelir."
    : !invData.items.length ? "Burada satılabilir item yok." : "Filtrelere uyan item yok.");
  const up = invData.unpriced || [];
  const invFoot = document.getElementById("invFoot");
  invFoot.innerHTML = help(invFoot, "Öneriler nasıl hesaplanıyor?",
    t('"Sat": fiyat 7 gün ortalamasının en az %10 üstünde ya da 7 günde en az %15 yükselmiş. "Bekle": daha yüksek bir fiyattan listelemek, satılmama ihtimaline rağmen ortalama en az %5 fazla bırakıyor ya da fiyat 7 gün ortalamasının en az %10 altında. ') +
    t("Odyle ve üretim malzemeleri için: \"Sat, geri al\": fiyat bir sıçrama (7 gün ortalamasının en az %10 üstünde ve 30 günlük medyanın üstünde) ve şimdi satıp en ucuz yoldan geri almak vergi sonrası geri alma maliyetinin en az %5'i kadar kâr bırakıyor. Geri alma maliyeti 7 gün ortalamalarıyla hesaplanır: itemin kendisi ya da ona dönüşen bir üst kademe veya Odyle (verdiği adede bölünerek). Diğer durumlarda \"Üretime sakla\". ") +
    t("Önerilen fiyat, en ucuz ilanın 1 altı (en ucuz ilan uydurma ya da hatalıysa normal fiyatı). Market kesintisi {0}. ", pctRaw(invData.fee_pct ?? 12)) +
    (up.length ? t("Markette şu an ilanı olmayan {0} item listede yok: {1}.", up.length,
                   up.slice(0, 6).map(u => esc(u.name || u.item_key) + " ×" + u.count +
                     (u.world_price ? " (" + t("dünyada {0}", fmt(u.world_price)) + ")" : "")).join(", ") + (up.length > 6 ? "…" : "")) : "") +
    worldHelp());
}

/* ---------- my sales page ---------- */
// Rows carry market_count instead of count; passesCommon's minimum-listings filter reads count.
const withCount = r => (r.count = r.market_count ?? 0, r);
const itemCell = r => {
  const name = r.name ? `<span class="nm ${gradeCls(r)}">${esc(r.name)}</span>` : `<span class="nm unnamed">${t("Adsız")}</span>`;
  return `<td class="l"><div class="item"${tipAttr(r.item_key)}>${iconHtml(r.icon)}<div class="txt">${name}<span class="sub">${esc(r.category || "")}</span></div></div></td>`;
};
// Signed % against the market; positive (you're above / the market is above) is red, like a rise.
const signedPct = v => v == null ? `<span class="na">–</span>`
  : `<span class="chg ${v > 0.05 ? "up" : v < -0.05 ? "down" : "flat"}"><span class="p">${v > 0 ? "+" : v < 0 ? "−" : ""}${pct(Math.abs(v))}</span></span>`;
const lowestCell = r => r.lowest == null ? `<td class="price"><span class="na">–</span></td>`
  : `<td class="price" title="${t("{0} ilan · {1}", r.market_count ?? 0, fmtTime(r.lowest_ts))}">${fmt(r.lowest)}<span class="save">${ago(r.lowest_ts)}</span></td>`;

function saleStatus(r) {
  if (r.status === "lowest") return `<span class="badge sell">${t("En ucuz sensin")}</span>`;
  if (r.status === "undercut") return `<span class="badge hold">${t("Geçildin")}</span>` +
    (r.suggest_price != null ? `<span class="why">${t("{0}'den yeniden listele", fmt(r.suggest_price))}</span>` : "");
  return `<span class="badge normal">${t("Fiyat yok")}</span>`;
}

function renderSales() {
  const sd = salesData, now = Date.now() / 1000;
  const listings = (sd.listings || []).map(withCount), settled = (sd.settled || []).map(withCount);
  const lrows = salesTable.sort(listings.filter(r => passesCommon(r, true))), srows = settledTable.sort(settled.filter(r => passesCommon(r, true)));
  salesTable.renderHead();
  settledTable.renderHead();
  const under = listings.filter(r => r.status === "undercut").length, cheapest = listings.filter(r => r.status === "lowest").length;
  document.getElementById("s-total").textContent = sd.listings_ts ? fmt(sd.listings_total) : "–";
  document.getElementById("s-total-s").textContent = sd.listings_ts ? t("{0} ilan · kesinti sonrası {1}", listings.length, fmt(sd.listings_net)) : t("henüz yok");
  const ue = document.getElementById("s-under");
  ue.textContent = sd.listings_ts ? NF.format(under) : "–";
  ue.className = "v" + (under ? " up" : "");
  document.getElementById("s-under-s").textContent = sd.listings_ts ? t("{0} ilanda en ucuz sensin", cheapest) : " ";
  document.getElementById("s-settled").textContent = sd.settled_ts ? fmt(sd.settled_total) : "–";
  document.getElementById("s-settled-s").textContent = !sd.settled_ts ? t("henüz yok")
    : sd.pending_total ? t("tahsil edilmeyen {0}", fmt(sd.pending_total)) : t("hepsi tahsil edildi");
  const last = Math.max(sd.listings_ts || 0, sd.settled_ts || 0);
  document.getElementById("s-ts").textContent = last ? fmtTime(last) : t("henüz yok");
  document.getElementById("s-ts-s").textContent = last ? t("ilanlar {0} · hesap {1}", ago(sd.listings_ts), ago(sd.settled_ts)) : " ";

  document.getElementById("salesRows").innerHTML = lrows.map(r => `<tr data-key="${r.item_key}" class="${selected === r.item_key ? "sel" : ""}">
      ${starCell(r)}
      ${itemCell(r)}
      <td class="price">${fmt(r.quantity)}${r.quantity > 1 && r.sale_price != null ? `<span class="save">${t("toplam {0}", fmt(r.sale_price))}</span>` : ""}</td>
      <td class="price">${fmt(r.unit_price)}</td>
      ${lowestCell(r)}
      <td>${signedPct(r.gap_pct)}</td>
      ${worldOn() ? worldCell(r, true) : ""}
      <td class="l">${saleStatus(r)}</td>
      <td class="muted">${r.expires == null ? "–" : r.expires < now ? t("süresi doldu") : fmtTime(r.expires)}</td>
    </tr>`).join("");
  const le = document.getElementById("salesEmpty");
  le.hidden = lrows.length > 0;
  le.textContent = t(sd.error ? "Satış verisi alınamadı." : !sd.listings_ts ? "Henüz ilan yok. Oyunda markette 'Satışlarım' sayfasını açınca gelir."
    : listings.length ? "Filtrelere uyan ilan yok." : "Şu an satışta ilanın yok.");

  document.getElementById("settledRows").innerHTML = srows.map(r => `<tr data-key="${r.item_key}" class="${selected === r.item_key ? "sel" : ""}">
      ${starCell(r)}
      ${itemCell(r)}
      <td class="price">${fmt(r.quantity)}${r.quantity > 1 && r.sale_price != null ? `<span class="save">${t("toplam {0}", fmt(r.sale_price))}</span>` : ""}</td>
      <td class="price">${fmt(r.unit_price)}</td>
      <td class="price">${fmt(r.earnings)}${r.pending ? `<span class="why"><span class="badge check">${t("Tahsil edilmedi")}</span></span>` : ""}</td>
      <td class="muted" title="${ago(r.sold)}">${fmtTime(r.sold)}</td>
      ${lowestCell(r)}
      <td>${signedPct(r.diff_pct)}</td>
      ${worldOn() ? worldCell(r, true) : ""}
    </tr>`).join("");
  const se = document.getElementById("settledEmpty");
  se.hidden = srows.length > 0;
  se.textContent = t(sd.error ? "Satış verisi alınamadı." : !sd.settled_ts ? "Henüz satış kaydı yok. Oyunda markette 'Hesap' sayfasını açınca gelir."
    : settled.length ? "Filtrelere uyan satış yok." : "Hesapta satılmış item yok.");

  const foot = document.getElementById("salesFoot");
  foot.innerHTML = help(foot, "Bu sayfa hakkında",
    t("İlanların ve satılanlar, oyunda markette 'Satışlarım' ve 'Hesap' sayfalarını açtığında güncellenir; aradaki değişiklikler o sayfaları tekrar açana kadar görünmez. ") +
    t("En düşük fiyat, item'ın son market aramasındaki en ucuz ilanıdır ve senin kendi ilanın da olabilir; yanındaki süre o fiyatın ne kadar eski olduğunu gösterir. ") +
    t("Kazanç ve net toplam, market kesintisi ({0}) düşülmüş hâlidir.", pctRaw(sd.fee_pct ?? 12)) + worldHelp());
}

/* ---------- favorites page ---------- */
const toTarget = r => r.target && r.price ? (r.price - r.target) / r.target * 100 : null;   // ≤ 0: at or under target
let favOwned = {};
// Status badge and its rank (most urgent first) for the favorites table.
function favStatus(r) {
  const gap = toTarget(r);
  if (!r.listed) return [4, `<span class="badge hold">${t("Markette yok")}</span>`];
  if (gap != null && gap <= 0) return [0, `<span class="badge sell">${t("Hedefin altında")}</span>`];
  if (r.typical && r.price <= r.typical * 0.8) return [1, `<span class="badge sell">${t("7 gün ort. {0} altında", pctRaw(20))}</span>`];
  return r.target ? [2, `<span class="badge normal">${t("Bekleniyor")}</span>`] : [3, `<span class="badge normal">${t("İzleniyor")}</span>`];
}

function renderFavorites() {
  const kind = state.favKind || "";
  document.querySelectorAll("#favKind button").forEach(b => b.classList.toggle("on", b.dataset.g === kind));
  const owned = favOwned = Object.fromEntries((invData.items || []).map(r => [r.item_key, r.owned]));
  const favs = data.items.filter(r => r.watched);
  const rows = favTable.sort(favs.filter(r => passesCommon(r) && (kind !== "target" || r.target) && (kind !== "none" || !r.target)));
  favTable.renderHead();
  document.getElementById("favRows").innerHTML = rows.map(r => {
    const name = r.name ? `<span class="nm ${gradeCls(r)}">${esc(r.name)}</span>` : `<span class="nm unnamed">${t("Adsız")}</span>`;
    const gap = toTarget(r);
    const gapCell = gap == null ? `<span class="na">–</span>`
      : gap <= 0 ? `<span class="profit pos">${t("{0} altında", pct(-gap))}</span>`
      : `<span class="muted">${t("{0} üstünde", pct(gap))}</span><span class="save">${t("{0} fark", fmt(r.price - r.target))}</span>`;
    const status = favStatus(r)[1];
    return `<tr data-key="${r.item_key}">
      ${starCell(r)}
      <td class="l"><div class="item"${tipAttr(r.item_key)}>${iconHtml(r.icon)}<div class="txt">${name}<span class="sub">${esc(r.category || "")}</span></div></div></td>
      <td class="price">${r.suspect ? `<span class="warn" title="${t("En ucuz ilan 30 günlük fiyatlara göre uç değerde")}">⚠</span> ` : ""}${fmt(r.price)}</td>
      ${worldOn() ? worldCell(r) : ""}
      <td class="price">${r.target ? fmt(r.target) : `<span class="na">${t("yok")}</span>`}</td>
      <td>${gapCell}</td>
      <td class="muted">${fmt(r.typical)}</td>
      <td>${chg(r.prev.change)}</td>
      <td>${chg(r.week.change, r.week.partial, r.week.ts)}</td>
      <td>${chg(r.month.change, r.month.partial, r.month.ts)}</td>
      <td class="muted">${r.count}</td>
      <td class="muted">${owned[r.item_key] ? fmt(owned[r.item_key]) : "–"}</td>
      <td class="l">${status}</td>
    </tr>`;
  }).join("");
  const favFoot = document.getElementById("favFoot");
  favFoot.innerHTML = t("Hedef fiyatı değiştirmek için satıra tıkla.") + help(favFoot, "Bildirim ne zaman gelir?",
    t("Hedefi olan item hedefin altına inince bildirim gelir; hedefsiz favoriler 7 gün ortalamasının %20 altına inince bildirilir."));
  const empty = document.getElementById("favEmpty");
  empty.hidden = rows.length > 0;
  empty.textContent = t(favs.length ? "Filtrelere uyan favori yok."
    : "Henüz favorin yok. Diğer sayfalarda bir item'ın ☆ işaretine tıkla ya da item'ı açıp hedef fiyat gir.");
}

