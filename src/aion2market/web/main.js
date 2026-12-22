"use strict";
/* ---------- wiring ---------- */
function setPeriod(p) {
  state.period = p; state.sort = p; state.asc = true; save();
  document.querySelectorAll("#period button").forEach(b => b.classList.toggle("on", b.dataset.p === p));
  render();
}
document.querySelectorAll("#period button").forEach(b => b.onclick = () => setPeriod(b.dataset.p));
document.getElementById("head").onclick = e => {
  const th = e.target.closest("th"); if (!th) return;
  const col = COLS.find(c => c.id === th.dataset.col); if (!col || col.nosort) return;
  if (state.sort === col.id) state.asc = !state.asc; else { state.sort = col.id; state.asc = true; }
  save(); render();
};
// A click on the star toggles the favorite; anywhere else on the row opens the detail panel.
const rowClick = e => {
  const star = e.target.closest("[data-star]");
  if (star) return toggleFavorite(star.dataset.star);
  const tr = e.target.closest("tr");
  if (tr) openItem(tr.dataset.key);
};
document.getElementById("rows").onclick = rowClick;
document.getElementById("dealRows").onclick = rowClick;
document.getElementById("crossRows").onclick = rowClick;
document.getElementById("invRows").onclick = rowClick;
document.getElementById("salesRows").onclick = rowClick;
document.getElementById("settledRows").onclick = rowClick;
document.getElementById("favRows").onclick = rowClick;
document.querySelectorAll("#favKind button").forEach(b => b.onclick = () => { state.favKind = b.dataset.g; save(); render(); });
document.querySelectorAll("#invSignal button").forEach(b => b.onclick = () => { state.invSignal = b.dataset.g; save(); render(); });
document.querySelectorAll("#invPlace button").forEach(b => b.onclick = () => {
  if (state.invPlace !== b.dataset.g) { state.invPlace = b.dataset.g; save(); render(); refresh(); }
});
// A material line opens that material's own drawer; anywhere else on the row opens the row's item.
document.getElementById("craftView").onclick = e => {
  const hit = e.target.closest("[data-mat], tr[data-key]");
  if (hit) openItem(hit.dataset.mat || hit.dataset.key);
};
document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => { if (state.view !== b.dataset.view) setView(b.dataset.view); });
const bind = (id, key, get) => { const el = document.getElementById(id); el.addEventListener("input", () => { state[key] = get(el); save(); render(); }); };
bind("q", "q", el => el.value);
bind("dir", "dir", el => el.value);
bind("cat", "cat", el => el.value);
document.getElementById("cat").addEventListener("input", syncFilterInputs);
bind("minc", "minc", el => Math.max(0, +el.value || 0));
bind("hideEmpty", "hideEmpty", el => el.checked);
bind("hideSliding", "hideSliding", el => el.checked);
document.getElementById("hideSliding").checked = state.hideSliding;
bind("favOnly", "favOnly", el => el.checked);
document.getElementById("favOnly").checked = !!state.favOnly;
bind("profitOnly", "profitOnly", el => el.checked);
document.getElementById("profitOnly").checked = !!state.profitOnly;
const dealTable = sortableTable("dealHead", "dealSort", [
  { id: "score", label: "#", desc: true, sort: r => r.deal.score },
  { id: "star", label: "★", cls: "star", title: "Favoriler", sort: r => r.watched ? 0 : 1 },
  { id: "name", label: "Item", cls: "l", sort: byName },
  { id: "price", label: "Birim fiyat", sort: r => r.price },
  { id: "world", label: "Dünya marketi", when: worldOn, desc: true, sort: worldEdge,
    title: "Dünya marketindeki en ucuz birim fiyat; hangisinden almanın daha ucuz olduğu altında" },
  { id: "typical", label: "7 gün ort.", title: AVG_TITLE, sort: r => r.typical },
  { id: "discount", label: "İndirim", desc: true, sort: r => r.deal.discount },
  { id: "target", label: "Satış hedefi", desc: true, sort: r => r.deal.plan ? r.deal.plan.chance : null,
    title: "İlanı açman önerilen fiyat ve 3 günlük ilan süresinde satılma ihtimali (geçmiş fiyatlardan)" },
  { id: "profit", label: "Beklenen kâr", desc: true, sort: r => r.deal.net_profit,
    title: "Satılmama ihtimali ve market kesintisi hesaba katılınca adet başına ortalama kalan" },
  { id: "range", label: "30 gün aralığı", title: "Fiyatın 30 günlük aralıktaki yeri; en dipteki önce", sort: r => r.deal.position },
  { id: "week", label: "7 gün", sort: r => r.week.change },
  { id: "count", label: "İlan", desc: true, sort: r => r.count },
], "score");
const SIGNAL_RANK = { sell: 0, check: 1, normal: 2, hold: 3 };
const invTable = sortableTable("invHead", "invSort", [
  { id: "star", label: "★", cls: "star", title: "Favoriler", sort: r => r.watched ? 0 : 1 },
  { id: "name", label: "Item", cls: "l", sort: byName },
  { id: "owned", label: "Adet", desc: true, sort: r => r.owned },
  { id: "price", label: "Birim fiyat", desc: true, sort: r => r.price },
  { id: "world", label: "Dünya marketi", when: worldOn, desc: true,
    sort: r => r.world && r.world.sell_gain != null ? (r.world.sell === "world" ? 1 : -1) * r.world.sell_gain : null,
    title: "Dünya marketindeki en ucuz birim fiyat; vergiler düşülünce hangisinde satmanın daha çok bıraktığı altında" },
  { id: "typical", label: "7 gün ort.", title: AVG_TITLE, desc: true, sort: r => r.typical },
  { id: "premium", label: "7 gün ort. göre", desc: true, sort: r => r.premium },
  { id: "prev", label: "Son listeleme", desc: true, sort: r => r.prev.change },
  { id: "week", label: "7 gün", desc: true, sort: r => r.week.change },
  { id: "value", label: "Toplam (net)", title: "Adet × fiyat, market kesintisi düşülmüş", desc: true, sort: r => r.value_net },
  { id: "signal", label: "Öneri", cls: "l", sort: r => SIGNAL_RANK[r.signal] },
], "week");
const SALE_RANK = { undercut: 0, unknown: 1, lowest: 2 };
const salesTable = sortableTable("salesHead", "salesSort", [
  { id: "star", label: "★", cls: "star", title: "Favoriler", sort: r => r.watched ? 0 : 1 },
  { id: "name", label: "Item", cls: "l", sort: byName },
  { id: "qty", label: "Adet", desc: true, sort: r => r.quantity },
  { id: "unit", label: "Birim fiyatın", desc: true, sort: r => r.unit_price },
  { id: "lowest", label: "En düşük fiyat", title: "Markette şu an en ucuz ilanın birim fiyatı (senin ilanın da olabilir)", desc: true, sort: r => r.lowest },
  { id: "gap", label: "Fark", title: "Senin fiyatının en düşük fiyata göre farkı", desc: true, sort: r => r.gap_pct },
  { id: "world", label: "Dünya marketi", when: worldOn, desc: true, sort: r => r.world && r.world.listed ? r.world.price : null,
    title: "Dünya marketindeki en ucuz birim fiyat; vergiler düşülünce hangisinde satmanın daha çok bıraktığı altında" },
  { id: "status", label: "Durum", cls: "l", sort: r => SALE_RANK[r.status] },
  { id: "expires", label: "Bitiş", sort: r => r.expires },
], "status");
const settledTable = sortableTable("settledHead", "settledSort", [
  { id: "star", label: "★", cls: "star", title: "Favoriler", sort: r => r.watched ? 0 : 1 },
  { id: "name", label: "Item", cls: "l", sort: byName },
  { id: "qty", label: "Adet", desc: true, sort: r => r.quantity },
  { id: "unit", label: "Satış birim fiyatı", desc: true, sort: r => r.unit_price },
  { id: "earnings", label: "Kazanç", title: "Market kesintisinden sonra eline geçen", desc: true, sort: r => r.earnings },
  { id: "sold", label: "Satış zamanı", desc: true, sort: r => r.sold },
  { id: "lowest", label: "Şu anki en düşük", desc: true, sort: r => r.lowest },
  { id: "diff", label: "Fark", title: "Şu anki en düşük fiyatın senin sattığın fiyata göre farkı; artı: market şimdi daha pahalı", desc: true, sort: r => r.diff_pct },
  { id: "world", label: "Dünya marketi", when: worldOn, desc: true, sort: r => r.world && r.world.listed ? r.world.price : null,
    title: "Dünya marketindeki en ucuz birim fiyat; vergiler düşülünce hangisinde satmanın daha çok bıraktığı altında" },
], "sold");
const favTable = sortableTable("favHead", "favSort", [
  { id: "star", label: "★", cls: "star", title: "Favoriler", nosort: true },
  { id: "name", label: "Item", cls: "l", sort: byName },
  { id: "price", label: "Birim fiyat", sort: r => r.price },
  { id: "world", label: "Dünya marketi", when: worldOn, sort: r => { const e = worldEdge(r); return e == null ? null : -e; },
    title: "Dünya marketindeki en ucuz birim fiyat; hangisinden almanın daha ucuz olduğu altında" },
  { id: "tgt", label: "Hedef", sort: r => r.target },
  { id: "target", label: "Hedefe kalan", title: "Şu anki fiyatın hedefe uzaklığı", sort: toTarget },
  { id: "typical", label: "7 gün ort.", title: AVG_TITLE, sort: r => r.typical },
  { id: "prev", label: "Son listeleme", sort: r => r.prev.change },
  { id: "week", label: "7 gün", sort: r => r.week.change },
  { id: "month", label: "30 gün", sort: r => r.month.change },
  { id: "count", label: "İlan", desc: true, sort: r => r.count },
  { id: "owned", label: "Sende", desc: true, sort: r => favOwned[r.item_key] },
  { id: "status", label: "Durum", cls: "l", sort: r => favStatus(r)[0] },
], "target");
document.getElementById("q").value = state.q;
document.getElementById("dir").value = state.dir;
document.getElementById("minc").value = state.minc;
document.getElementById("hideEmpty").checked = state.hideEmpty;
document.querySelectorAll("#period button").forEach(b => b.classList.toggle("on", b.dataset.p === state.period));
document.getElementById("refresh").onclick = refresh;
document.getElementById("server").onchange = e => { state.server = +e.target.value; save(); closeDrawer(); refresh(); };
// Marks (or unmarks) the open server as the World Market, for when it isn't recognised on its own.
document.getElementById("srvworld").onclick = async () => {
  if (!state.server) return;
  const on = servers.world !== state.server;
  await post("/api/world-server", { server_id: on ? state.server : null },
             t(on ? "Dünya marketi olarak işaretlendi" : "Dünya marketi işareti kaldırıldı"));
  if (on) { state.server = null; save(); }       // back to the own server, now compared against the World Market
  refresh();
};
document.getElementById("srvsave").onclick = () => {
  const name = document.getElementById("srvinput").value.trim();
  if (name && state.server) post("/api/server-name", { server_id: state.server, name }, t("Sunucu adı kaydedildi"));
};
document.getElementById("srvinput").onkeydown = e => { if (e.key === "Enter") document.getElementById("srvsave").click(); };
scrim.onclick = closeDrawer;
document.getElementById("hideBtn").onclick = openHide;
const filterPanel = document.getElementById("filterPanel"), filterBtn = document.getElementById("filterBtn");
const showFilters = on => { filterPanel.hidden = !on; filterBtn.setAttribute("aria-expanded", on); };
filterBtn.onclick = e => { e.stopPropagation(); showFilters(filterPanel.hidden); };
document.addEventListener("click", e => { if (!filterPanel.hidden && !e.target.closest(".filterbox")) showFilters(false); });
const setPanel = document.getElementById("setPanel"), setBtn = document.getElementById("setBtn");
const showSettings = on => {
  if (on) document.getElementById("srvinput").value = servers.servers.find(s => s.server_id === state.server)?.name || "";
  setPanel.hidden = !on; setBtn.setAttribute("aria-expanded", on);
};
setBtn.onclick = () => showSettings(setPanel.hidden);
document.addEventListener("click", e => { if (!setPanel.hidden && !e.target.closest(".setbox")) showSettings(false); });
document.getElementById("syncOn").onchange = async e => {
  await post("/api/sync", { enabled: e.target.checked }, t(e.target.checked ? "Ortak veri açıldı" : "Ortak veri kapatıldı"));
};
document.getElementById("hideModal").onclick = e => { if (e.target.id === "hideModal") closeHide(); };
const modalOpen = () => document.getElementById("hideModal").classList.contains("on");
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (!filterPanel.hidden) { showFilters(false); return filterBtn.focus(); }
  if (!setPanel.hidden) { showSettings(false); return setBtn.focus(); }
  if (modalOpen()) closeHide();
  else if (selected) closeDrawer();
  else if (e.target.id === "q") e.target.blur();
});
// "/" jumps to the search box; from there or from a row the arrow keys walk the list and Enter opens the item.
document.addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey || selected || modalOpen()) return;
  const typing = e.target.matches("input, select, textarea");
  if (e.key === "/" && !typing) {
    e.preventDefault();
    const q = document.getElementById("q"); q.focus(); q.select();
    return;
  }
  const step = { ArrowDown: 1, ArrowUp: -1 }[e.key], row = e.target.matches("tr[data-key]") ? e.target : null;
  if (step && (row || (step === 1 && e.target.id === "q"))) {
    e.preventDefault();
    const rows = rowsShown();
    focusRow(row ? rows[rows.indexOf(row) + step] : rows[0], true);
  } else if (e.key === "Enter" && (row || e.target.matches("th[data-col]"))) e.target.click();
});

// The table headers stick right under the page header, whose height changes with the window.
new ResizeObserver(([x]) => {
  document.documentElement.style.setProperty("--head-h", x.target.offsetHeight + "px");
  dressTables();
}).observe(document.querySelector("header"));
document.fonts?.ready.then(dressTables);

function applyLang() {
  setLocale(state.lang);
  translateStatic();
  setTitle();
  document.querySelectorAll("#lang button").forEach(b => b.classList.toggle("on", b.dataset.l === state.lang));
}
document.querySelectorAll("#lang button").forEach(b => b.onclick = () => {
  if (state.lang === b.dataset.l) return;
  state.lang = b.dataset.l; save(); applyLang();
  render();
  if (document.getElementById("hideModal").classList.contains("on")) renderHide();
  refresh();                                     // server-made texts (reasons, advice, weekdays) come in the new language
});

applyLang();
setView(["deals", "craft", "inv", "sales", "fav"].includes(state.view) ? state.view : "changes");       // also does the first refresh
setInterval(refresh, 30000);
