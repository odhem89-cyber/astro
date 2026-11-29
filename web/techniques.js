"use strict";
/* Schede «Rivoluzioni», «Progressioni» e «Composito».
   Nessun calcolo qui: tutto arriva da /api/compare, /api/returns, /api/progressions/*, /api/composite.
   Le carte a doppio anello, i filtri, la tabella e le finestre di dettaglio sono quelli della scheda Confronto (CompView). */
AstroUI.ready.then(() => {
const U = AstroUI, { $, $$, esc, api, run, toast, fmtDeg, fmtLocal, SIGNG } = U;
const G = s => document.querySelector(s);
const MAJOR = ["conjunction", "opposition", "trine", "square", "sextile"];
const zod = () => U.zodiacOf(G("#natalForm [name=zodiac]").value);
const jd2ms = jd => (jd - 2440587.5) * 864e5;
const pad = n => String(n).padStart(2, "0");
const yearNow = new Date().getFullYear();
const bodyOpts = (keys, sel) => keys.map(k => `<option value="${k}"${k === sel ? " selected" : ""}>${esc(U.bodyGlyph(k))} ${esc(U.bodyName(k))}</option>`).join("");
const fmtLon = l => { const s = Math.floor((((l % 360) + 360) % 360) / 30), d = (((l % 360) + 360) % 360) - 30 * s; return `${fmtDeg(d, false)} ${SIGNG[s]}`; };

/* ---------- elementi comuni ---------- */
const savedOptions = () => '<option value="">Tema nel modulo «Tema natale»</option>' + U.SAVED.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join("");
const natalRef = v => v ? { chart_id: +v } : { chart: U.chartInput(G("#natalForm")) };
function placeHtml(label = "Luogo") {
  return `<label class="city">${label} <input data-f="place" autocomplete="off" placeholder="Come nel tema natale — oppure cerca una località…"><div class="suggest" data-f="sug"></div></label>
  <div class="row"><label>Lat. <input type="number" step="any" data-f="lat" placeholder="natale"></label><label>Long. <input type="number" step="any" data-f="lon" placeholder="natale"></label>
  <label>Fuso <select data-f="tz"></select></label><label>Case <select data-f="hs"></select></label></div>`;
}
function placeInit(root) {
  const q = f => root.querySelector(`[data-f=${f}]`), inp = q("place"), box = q("sug"); let t;
  q("tz").innerHTML = G("#tzGlobal").innerHTML; U.setTz(q("tz"), U.tzNow());
  q("hs").innerHTML = '<option value="">Come il tema natale</option>' + Object.entries(U.META.house_systems).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("");
  inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(async () => {
    const s = inp.value.trim(); if (s.length < 2) { box.style.display = "none"; return; }
    const r = await api("/api/cities?q=" + encodeURIComponent(s)).catch(() => []);
    box.innerHTML = r.map((c, i) => `<div data-i="${i}">${esc(c.label)} <small>${esc(c.tz)}</small></div>`).join(""); box.style.display = r.length ? "block" : "none"; box._r = r; }, 180); });
  box.addEventListener("click", e => { const d = e.target.closest("div"); if (!d) return; const c = box._r[+d.dataset.i];
    inp.value = c.label; q("lat").value = c.lat; q("lon").value = c.lon; U.setTz(q("tz"), c.tz); box.style.display = "none"; });
  return () => ({ lat: q("lat").value === "" || q("lon").value === "" ? null : +q("lat").value, lon: q("lat").value === "" || q("lon").value === "" ? null : +q("lon").value,
    place: q("place").value, tz: q("tz").value, house_system: q("hs").value || null });
}
function refreshSelects() { $$(".tchart").forEach(s => { const v = s.value; s.innerHTML = savedOptions(); s.value = [...s.options].some(o => o.value === v) ? v : ""; }); }
$("#tabs").addEventListener("click", e => { if (e.target.closest("[data-tab=returns],[data-tab=prog],[data-tab=composite]")) refreshSelects(); });
const lazyView = host => { let v; return { show(d, c) { if (!v) v = CompView.create(host); v.show(d, c); } }; };
const when = iso => iso ? fmtLocal(iso, U.tzNow()) : "—";
const years = jd => jd == null ? "—" : jd.toFixed(2);

/* =====================================================================================
   RIVOLUZIONI
   ===================================================================================== */
(() => {
  const root = $("#tab-returns");
  root.innerHTML = `
  <div class="panel form"><h2>Rivoluzione solare e rivoluzioni planetarie</h2>
    <p class="hint">Il ritorno è l'istante astronomico esatto in cui il corpo torna alla longitudine natale (non il compleanno). Il luogo scelto serve solo a Ascendente, MC e case: non cambia l'istante.</p>
    <div class="row"><label>Tema natale <select class="tchart" data-f="chart"></select></label>
      <label>Corpo <select data-f="body">${bodyOpts(["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto", "true_node"], "sun")}</select></label>
      <label>Anno <input type="number" data-f="year" value="${yearNow}" min="1201" max="2998"></label>
      <label data-f="idxw" hidden>Ritorno n. <select data-f="idx"></select></label></div>
    ${placeHtml("Luogo in cui si trascorre il compleanno")}
    <div class="btns"><button type="button" class="primary" data-f="go">Calcola rivoluzione</button></div></div>
  <div data-o="out" hidden><div class="panel" data-o="sum"></div><div data-o="view"></div></div>
  <div class="panel form"><h3>Cronologia e archivio delle rivoluzioni</h3>
    <div class="row"><label>Dal <input type="number" data-f="y0" value="${yearNow - 3}"></label><label>Al <input type="number" data-f="y1" value="${yearNow + 6}"></label>
      <button type="button" data-f="chrono">Mostra cronologia</button><button type="button" data-f="arch">Mostra archivio</button>
      <button type="button" class="primary" data-f="cmp2">Confronta le selezionate (2–4)</button></div>
    <p class="hint">Spunta due o più rivoluzioni (dalla cronologia o dall'archivio) e confrontale tra loro. «Archivia» richiede un tema salvato.</p>
    <div class="scroll" data-o="chrono"></div><div class="scroll" data-o="archive"></div></div>
  <div data-o="view2"></div>`;
  const q = f => root.querySelector(`[data-f=${f}]`), o = n => root.querySelector(`[data-o=${n}]`);
  const place = placeInit(root), view = lazyView(o("view")), view2 = lazyView(o("view2"));
  let rows = [];
  const retCfg = (r, ref) => ({ kind: "return", ...ref, body: r.body, year: r.year, index: r.index, lat: r.lat, lon: r.lon, place: r.place, tz: r.tz, house_system: r.house_system || null });
  const listReturns = (ref, body, ys, pl) => api("/api/returns", { ...ref, zodiac: zod(), body, years: ys, place: pl });

  async function calc(keepIdx) {
    const ref = natalRef(q("chart").value), body = q("body").value, year = +q("year").value, pl = place();
    const r = await listReturns(ref, body, [year], pl); rows = r.returns;
    if (!rows.length) { o("out").hidden = true; return toast(`${U.bodyName(body)} non ha un ritorno natale nel ${year}.`); }
    const idx = keepIdx ? +q("idx").value : 0; q("idxw").hidden = rows.length < 2;
    q("idx").innerHTML = rows.map((x, i) => `<option value="${i}">${i + 1}° — ${esc(when(x.utc.replace(" ", "T")))}</option>`).join(""); q("idx").value = idx;
    const x = rows[idx], cfgs = [{ kind: "natal", ...ref }, retCfg(x, ref)];
    const d = await api("/api/compare", { configs: cfgs, zodiac: zod(), orb_profile: "natal" });
    o("out").hidden = false; view.show(d, cfgs);
    o("sum").innerHTML = `<h3>${esc(x.body_name)} — ritorno ${year}${rows.length > 1 ? ` (${idx + 1}° di ${rows.length})` : ""}</h3>
      <dl class="dl2"><dt>Istante esatto (UTC)</dt><dd><b>${esc(x.utc.replace("T", " ").replace("Z", ""))}</b></dd>
      <dt>Ora locale a ${esc(x.place || "luogo natale")}</dt><dd><b>${esc(x.local ? x.local.replace("T", " ").slice(0, 19) + " (" + x.tz + ")" : "—")}</b></dd>
      <dt>Scarto dalla longitudine natale</dt><dd>${(x.check_error_arcsec).toExponential(1)}″ (verifica numerica del ritorno)</dd>
      <dt>Ascendente RS</dt><dd>${esc(x.asc)} — cade nella <b>casa natale ${x.asc_in_natal_house ?? "—"}</b></dd>
      <dt>Medio Cielo RS</dt><dd>${esc(x.mc)} — casa natale ${x.mc_in_natal_house ?? "—"}</dd>
      <dt>Sole / Luna RS</dt><dd>Sole nella casa ${x.sun_house ?? "—"} della RS · Luna in ${esc(x.moon_sign || "—")}, casa ${x.moon_house ?? "—"}</dd></dl>`;
  }
  q("go").onclick = () => run(root, () => calc(false));
  q("idx").onchange = () => run(root, () => calc(true));

  const selBox = (cfg, label) => `<input type="checkbox" class="sel" data-cfg="${esc(JSON.stringify(cfg))}" aria-label="${esc(label)}">`;
  const rowHtml = (r, ref, extra) => `<tr><td>${selBox(retCfg(r, ref), `${r.body_name} ${r.year}`)}</td><td>${r.year}${r.index ? ` (${r.index + 1}°)` : ""}</td><td class=n>${esc(when(r.utc.replace(" ", "T")))}</td>
    <td>${esc(r.asc)}</td><td class=n>${r.asc_in_natal_house ?? "—"}</td><td>${esc(r.mc)}</td><td class=n>${r.mc_in_natal_house ?? "—"}</td><td class=n>${r.sun_house ?? "—"}</td><td>${esc(r.moon_sign || "")}${r.moon_house ? ` (${r.moon_house})` : ""}</td><td>${extra}</td></tr>`;
  const head = '<tr><th></th><th>Anno</th><th>Data e ora (locale)</th><th>Ascendente RS</th><th class=n>AC in casa natale</th><th>MC RS</th><th class=n>MC in casa natale</th><th class=n>Sole in casa RS</th><th>Luna RS</th><th></th></tr>';
  q("chrono").onclick = () => run(root, async () => {
    const ref = natalRef(q("chart").value), body = q("body").value, y0 = +q("y0").value, y1 = +q("y1").value;
    if (y1 < y0 || y1 - y0 > 150) throw new Error("Intervallo di anni non valido (max 150)");
    const r = await listReturns(ref, body, Array.from({ length: y1 - y0 + 1 }, (_, i) => y0 + i), place());
    o("chrono").innerHTML = `<h4>Cronologia: ${esc(U.bodyName(body))}</h4><table class="tbl small">${head}` + (r.returns.map(x => rowHtml(x, ref,
      `<button type="button" class="ghost op" data-y="${x.year}" data-i="${x.index}">Apri</button> <button type="button" class="ghost ar" data-y="${x.year}" data-i="${x.index}">Archivia</button>`)).join("") || "<tr><td colspan=10>Nessun ritorno nell'intervallo.</td></tr>") + "</table>";
  });
  o("chrono").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return;
    if (b.classList.contains("op")) { q("year").value = b.dataset.y; run(root, async () => { await calc(false); q("idx").value = b.dataset.i; if (+b.dataset.i) await calc(true); window.scrollTo({ top: root.offsetTop, behavior: "smooth" }); }); }
    if (b.classList.contains("ar")) run(root, async () => { if (!q("chart").value) throw new Error("Per archiviare seleziona un tema salvato (salvalo dalla scheda «Tema natale»).");
      await api("/api/returns/archive", { chart_id: +q("chart").value, body: q("body").value, year: +b.dataset.y, index: +b.dataset.i, place: place() }); toast("Rivoluzione archiviata"); q("arch").click(); }); });
  q("arch").onclick = () => run(root, async () => {
    const cid = q("chart").value, list = await api("/api/returns/archive" + (cid ? "?chart_id=" + cid : "")), names = Object.fromEntries(U.SAVED.map(c => [c.id, c.name]));
    o("archive").innerHTML = `<h4>Archivio (${list.length})</h4><table class="tbl small"><tr><th></th><th>Tema</th><th>Corpo</th><th>Anno</th><th>Luogo</th><th class=n>Istante (UTC)</th><th></th></tr>` + list.map(a => {
      const cfg = { kind: "return", chart_id: a.chart_id, body: a.body, year: a.year, index: a.index, lat: a.place.lat, lon: a.place.lon, place: a.place.place, tz: a.place.tz, house_system: a.place.house_system };
      return `<tr><td>${selBox(cfg, "archivio " + a.year)}</td><td>${esc(names[a.chart_id] || "#" + a.chart_id)}</td><td>${esc(U.bodyName(a.body))}</td><td>${a.year}</td><td>${esc(a.place.place || "luogo natale")}</td><td class=n>${esc(U.fmtIso ? U.fmtIso(new Date((a.jd - 2440587.5) * 864e5).toISOString()) : "")}</td>
        <td><button type="button" class="ghost del" data-id="${a.id}">Elimina</button></td></tr>`; }).join("") + (list.length ? "" : "<tr><td colspan=7>Archivio vuoto.</td></tr>") + "</table>";
  });
  o("archive").addEventListener("click", e => { const b = e.target.closest(".del"); if (b) run(root, async () => { await api("/api/returns/archive/" + b.dataset.id, null, "DELETE"); q("arch").click(); }); });
  q("cmp2").onclick = () => run(root, async () => {
    const cfgs = $$(".sel:checked", root).map(c => JSON.parse(c.dataset.cfg));
    if (cfgs.length < 2 || cfgs.length > 4) throw new Error("Seleziona da 2 a 4 rivoluzioni da confrontare");
    const d = await api("/api/compare", { configs: cfgs, zodiac: zod(), orb_profile: "natal" });
    view2.show(d, cfgs); o("view2").scrollIntoView({ behavior: "smooth" }); toast(`Confronto di ${cfgs.length} rivoluzioni: ${d.aspects.length} aspetti`);
  });
  refreshSelects();
})();

/* =====================================================================================
   PROGRESSIONI
   ===================================================================================== */
(() => {
  const root = $("#tab-prog"), M = U.META;
  root.innerHTML = `
  <div class="panel form"><h2>Progressioni astrologiche</h2>
    <p class="hint" data-o="rule"></p>
    <div class="row"><label>Tema natale <select class="tchart" data-f="chart"></select></label>
      <label>Tecnica <select data-f="tech">${M.techniques.map(t => `<option value="${t.key}">${esc(t.name)}</option>`).join("")}</select></label>
      <label>Angoli e case <select data-f="meth">${Object.entries(M.progression_angle_methods).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></label></div>
    <div class="row"><label>Riferimento <select data-f="mode"><option value="age">Età (anni)</option><option value="date">Data (anche futura)</option></select></label>
      <label data-m="age">Età <input type="number" step="0.01" min="0" max="150" value="40" data-f="age"></label>
      <label data-m="date" hidden>Data <input type="date" data-f="date" value="${yearNow}-${pad(new Date().getMonth() + 1)}-${pad(new Date().getDate())}"></label>
      <label>Lunghezza dell'anno <select data-f="ylen"><option value="365.2422">Tropicale (365,2422 g)</option><option value="365.25">Giuliano (365,25 g)</option></select></label>
      <label>Orbo maggiori (°) <input type="number" step="0.1" min="0" value="1" data-f="om"></label><label>Orbo minori (°) <input type="number" step="0.1" min="0" value="0.5" data-f="on"></label></div>
    <div class="btns"><button type="button" class="primary" data-f="go">Calcola carta progressa</button></div></div>
  <div data-o="out" hidden><div class="panel" data-o="sum"></div><div data-o="view"></div></div>
  <div class="panel form evo"><h3>Ricerca temporale</h3>
    <div class="row"><label>Dall'età <input type="number" step="1" min="0" value="40" data-f="a0"></label><label>All'età <input type="number" step="1" min="1" max="150" value="50" data-f="a1"></label>
      <label>Passo evoluzione <select data-f="step"><option value="1">1 anno</option><option value="0.5">6 mesi</option><option value="0.25">3 mesi</option><option value="0.0833333333">1 mese</option></select></label></div>
    <div class="row chks"><label class="chk"><input type="checkbox" data-k="aspects" checked> Aspetti ai punti natali</label><label class="chk"><input type="checkbox" data-k="ingresses" checked> Ingressi nei segni</label>
      <label class="chk"><input type="checkbox" data-k="stations" checked> Cambi di direzione</label><label class="chk"><input type="checkbox" data-k="houses" checked> Cambi di casa</label>
      <label class="chk"><input type="checkbox" data-f="minor"> Includi aspetti minori</label></div>
    <div class="btns"><button type="button" class="primary" data-f="search">Cerca eventi</button><button type="button" data-f="series">Evoluzione delle posizioni</button></div>
    <div class="viewsw" data-o="sw"><button data-v="tl" class="on">Linea temporale</button><button data-v="asp">Aspetti</button><button data-v="ing">Ingressi</button><button data-v="sta">Direzione</button><button data-v="hou">Case</button><button data-v="ser">Posizioni</button></div>
    <div data-o="res" class="scroll"></div></div>`;
  const q = f => root.querySelector(`[data-f=${f}]`), o = n => root.querySelector(`[data-o=${n}]`), view = lazyView(o("view"));
  let EV = null, SER = null, cur = "tl";
  const tech = () => M.techniques.find(t => t.key === q("tech").value);
  const syncUi = () => { const m = q("mode").value; $$("[data-m]", root).forEach(e => e.hidden = e.dataset.m !== m);
    o("rule").innerHTML = `<b>${esc(tech().name)}</b>: ${esc(tech().rule)}.` + (tech().kind === "arc" ? " Tecnica ad arco: carta e confronti sì; la ricerca di eventi nel tempo è per le tecniche da effemeride." : " Posizioni reali del giorno simbolico, non velocità medie.");
    q("meth").disabled = tech().kind === "arc"; };
  q("tech").onchange = q("mode").onchange = syncUi; syncUi();
  const ref = () => natalRef(q("chart").value);
  const base = () => ({ technique: q("tech").value, angles_method: q("meth").value, year_length: +q("ylen").value });
  const orbs = () => ({ aspect_orbs: Object.fromEntries(M.aspects.map(a => [a.key, MAJOR.includes(a.key) ? +q("om").value : +q("on").value])) });

  q("go").onclick = () => run(root, async () => {
    const p = { kind: "progressed", ...ref(), ...base(), tz: U.tzNow() };
    if (q("mode").value === "age") p.age = +q("age").value; else p.target_date = q("date").value;
    const cfgs = [{ kind: "natal", ...ref() }, p], d = await api("/api/compare", { configs: cfgs, zodiac: zod(), orb_profile: "progression", orbs: orbs() });
    o("out").hidden = false; view.show(d, cfgs);
    const C = d.configs[1], pt = k => C.points.find(x => x.key === k), moon = pt("moon"), sun = pt("sun"), asc = C.angles.find(x => x.key === "asc"), mc = C.angles.find(x => x.key === "mc");
    o("sum").innerHTML = `<h3>${esc(C.label)}</h3><p class=hint>${esc(C.note)}</p>
      <dl class="dl2"><dt>Luna progredita</dt><dd><b>${esc(moon.formatted)}</b>${moon.retrograde ? " ℞" : ""} — casa ${moon.house ?? "—"}</dd>
      <dt>Sole progredito</dt><dd>${esc(sun.formatted)} — casa ${sun.house ?? "—"}</dd>
      <dt>Ascendente / MC progressi</dt><dd>${asc ? esc(asc.formatted) : "—"} / ${mc ? esc(mc.formatted) : "—"}</dd>
      <dt>Retrogradi</dt><dd>${C.points.filter(x => x.retrograde && !/node/.test(x.key)).map(x => esc(x.glyph + " " + x.name)).join(", ") || "nessuno"}</dd></dl>`;
    // allinea il periodo di ricerca all'età scelta
    const a = q("mode").value === "age" ? +q("age").value : null; if (a != null) { q("a0").value = Math.max(0, Math.floor(a)); q("a1").value = Math.floor(a) + 10; }
  });
  const evReq = () => ({ ...ref(), zodiac: zod(), ...base(), start_age: +q("a0").value, end_age: +q("a1").value, tz: U.tzNow(), orb_major: +q("om").value, orb_minor: +q("on").value, minor_aspects: q("minor").checked,
    kinds: $$("[data-k]", root).filter(c => c.checked).map(c => c.dataset.k), step_years: +q("step").value });
  q("search").onclick = () => run(root, async () => { EV = await api("/api/progressions/events", evReq()); cur = cur === "ser" ? "tl" : cur; draw(); toast(`${(EV.aspects || []).length} aspetti, ${(EV.ingresses || []).length} ingressi, ${(EV.stations || []).length} cambi di direzione, ${(EV.house_changes || []).length} cambi di casa`); });
  q("series").onclick = () => run(root, async () => { SER = await api("/api/progressions/series", evReq()); cur = "ser"; draw(); });
  o("sw").onclick = e => { const b = e.target.closest("button"); if (!b) return; cur = b.dataset.v; draw(); };

  const dateAge = (iso, age) => iso ? `${esc(when(iso))} <small>(età ${age.toFixed(2)})</small>` : "—";
  function draw() {
    $$("button", o("sw")).forEach(b => b.classList.toggle("on", b.dataset.v === cur));
    const el = o("res");
    if (cur === "ser") { if (!SER) { el.innerHTML = "<p class=hint>Premi «Evoluzione delle posizioni».</p>"; return; }
      const keys = SER.rows[0].points.map(p => p.key);
      el.innerHTML = `<table class="tbl small"><tr><th class=n>Età</th><th>Data</th>${keys.map(k => `<th>${esc(U.bodyGlyph(k))}</th>`).join("")}<th>AC</th><th>MC</th></tr>` +
        SER.rows.map(r => `<tr><td class=n>${r.age.toFixed(2)}</td><td>${esc(when(r.iso))}</td>${r.points.map(p => `<td title="casa ${p.house ?? "—"}" class="${p.key === "moon" ? "mo" : ""}">${esc(fmtLon(p.lon))}${p.retrograde ? "℞" : ""}</td>`).join("")}<td>${r.asc != null ? esc(fmtLon(r.asc)) : ""}</td><td>${r.mc != null ? esc(fmtLon(r.mc)) : ""}</td></tr>`).join("") + "</table>"; return; }
    if (!EV) { el.innerHTML = "<p class=hint>Premi «Cerca eventi»: sono calcolati istanti di ingresso in orbita, esattezza (anche multipla) e uscita.</p>"; return; }
    if (cur === "tl") { const a = EV.aspects || []; U.timelineSvg(el, a.map(t => ({ ...t, a_label: t.a_label, b_label: t.b_label })), jd2ms(EV.range.start_jd), jd2ms(EV.range.end_jd)); return; }
    if (cur === "asp") { const a = EV.aspects || [];
      el.innerHTML = `<table class="tbl small"><tr><th>Aspetto progresso–natale</th><th>Ingresso in orbita</th><th>Esatto</th><th>Uscita</th><th class=n>Durata (anni)</th></tr>` + (a.map(t => `<tr><td class="${esc(t.nature)}">${esc(t.a_label)} ${esc(t.glyph)} ${esc(t.b_label)}<br><small>${esc(t.aspect_name)}${t.before_birth ? " · iniziato prima della nascita" : ""}</small></td>
        <td>${t.start_jd ? dateAge(t.start, t.start_age) : "—"}</td><td>${t.exact.map(x => dateAge(x.iso, x.age)).join("<br>") || "—"}</td><td>${t.end_jd ? dateAge(t.end, t.end_age) : "—"}</td><td class=n>${t.start_jd && t.end_jd ? ((t.end_jd - t.start_jd) / 365.2422).toFixed(2) : "—"}</td></tr>`).join("") || "<tr><td colspan=5>Nessun aspetto.</td></tr>") + "</table>"; return; }
    const tbl = (list, f, h) => `<table class="tbl small"><tr>${h.map(x => `<th>${x}</th>`).join("")}</tr>` + (list.map(f).join("") || `<tr><td colspan=${h.length}>Nessun evento.</td></tr>`) + "</table>";
    if (cur === "ing") el.innerHTML = tbl(EV.ingresses || [], e => `<tr><td>${esc(U.bodyGlyph(e.body))} ${esc(e.label)}</td><td>${dateAge(e.iso, e.age)}</td></tr>`, ["Ingresso nel segno", "Data"]);
    if (cur === "sta") el.innerHTML = tbl(EV.stations || [], e => `<tr><td>${esc(U.bodyGlyph(e.body))} ${esc(e.label)} <small>a ${esc(fmtLon(e.lon))}</small></td><td>${dateAge(e.iso, e.age)}</td></tr>`, ["Cambio di direzione", "Data"]);
    if (cur === "hou") el.innerHTML = tbl(EV.house_changes || [], e => `<tr><td>${esc(U.bodyGlyph(e.body))} ${esc(e.label)}${e.retrograde ? " (retrogrado)" : ""}</td><td>${dateAge(e.iso, e.age)}</td></tr>`, ["Cambio di casa", "Data"]);
  }
  draw(); refreshSelects();
})();

/* =====================================================================================
   COMPOSITO
   ===================================================================================== */
(() => {
  const root = $("#tab-composite"), M = U.META;
  root.innerHTML = `
  <div class="panel form"><h2>Tema composito</h2>
    <p class="hint">Carta autonoma costruita con i punti medi (sull'arco zodiacale più breve, con la gestione di 0°/360°) delle posizioni di due o più temi natali. Non è una sinastria.</p>
    <div class="slots" data-o="members"></div>
    <div class="btns"><button type="button" data-f="add">+ Aggiungi persona</button></div>
    <div class="row"><label>Angoli e case <select data-f="meth">${Object.entries(M.composite_angle_methods).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select></label>
      <label>Sistema di case <select data-f="hs">${Object.entries(M.house_systems).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}</select></label>
      <label class="chk"><input type="checkbox" data-f="dav"> Mostra anche la carta di Davison (istante e luogo medi)</label></div>
    <details><summary>Punti da includere</summary><div class="chips" data-o="bodies">${M.bodies.map(b => `<label class="chk"><input type="checkbox" value="${b.key}" ${M.default_bodies.includes(b.key) ? "checked" : ""}> ${esc(b.glyph)} ${esc(b.name)}</label>`).join("")}</div></details>
    <div class="btns"><button type="button" class="primary" data-f="go">Calcola composito</button></div></div>
  <div data-o="out" hidden>
    <div class="cmpgrid"><div class="panel"><h3>Carta composita <small data-o="meth"></small></h3><svg data-o="wheel" viewBox="0 0 600 600" class="cwheel" role="img" aria-label="Ruota del tema composito"></svg></div>
      <div class="panel"><h3>Punti medi</h3><div class="scroll" data-o="pos"></div><p class="hint" data-o="note"></p></div></div>
    <div class="cols" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr)"><div class="panel"><h3>Case</h3><div data-o="houses"></div><h3>Aspetti tra i punti compositi</h3><div class="scroll" data-o="asp"></div></div>
      <div class="panel interp"><h3>Interpretazione <small>(testo generato separatamente dai calcoli)</small></h3><div data-o="interp"></div><div data-o="dav"></div></div></div>
    <div class="btns"><button type="button" data-f="over">Sovrapponi il composito alle persone (ruota a più anelli e aspetti)</button></div>
    <div data-o="view"></div></div>`;
  let view;
  const q = f => root.querySelector(`[data-f=${f}]`), o = n => root.querySelector(`[data-o=${n}]`);
  view = lazyView(o("view"));
  const addMember = () => { const box = o("members"), n = box.children.length; if (n >= 4) return toast("Massimo 4 temi");
    box.insertAdjacentHTML("beforeend", `<div class="slot"><div class="slothead"><span class="chip c${n}">${n + 1}</span><select class="tchart" data-f="m"></select></div></div>`);
    refreshSelects(); const s = box.lastElementChild.querySelector("select"); if (n === 1 && U.SAVED[1]) s.value = U.SAVED[1].id; if (n === 0 && U.SAVED[0]) s.value = U.SAVED[0].id; };
  addMember(); addMember(); q("add").onclick = addMember;
  const members = () => $$("[data-f=m]", root).map(s => natalRef(s.value));
  const body = () => ({ members: members(), zodiac: zod(), angles_method: q("meth").value, house_system: q("hs").value, davison: q("dav").checked,
    bodies: $$("[data-o=bodies] input:checked", root).map(i => i.value) });
  let LAST = null;
  [o("wheel"), o("asp")].forEach(el => el.addEventListener("click", e => { const t = e.target.closest("[data-aid]"); if (t && LAST) U.aspectDialog(LAST.composite, LAST.interpretation, t.dataset.aid); }));
  q("go").onclick = () => run(root, async () => {
    const mem = members(); if (mem.filter(m => m.chart).length > 1) throw new Error("Con più persone, salva i temi e selezionali dall'elenco: il modulo «Tema natale» contiene un solo tema.");
    const r = await api("/api/composite", body()), c = r.composite; LAST = r; o("out").hidden = false;
    U.drawWheel(c, o("wheel")); o("meth").textContent = c.angles_method_name;
    const pn = Object.fromEntries(c.points.concat(c.angles).map(p => [p.key, `${p.glyph} ${p.name}`]));
    o("pos").innerHTML = `<table class="tbl small"><tr><th>Punto</th><th>Composito</th><th>Casa</th>${c.labels.map(l => `<th>${esc(l)}</th>`).join("")}</tr>` + c.points.map(p => `<tr><td>${esc(p.glyph)} ${esc(p.name)}</td><td><b>${esc(p.formatted)}</b>${p.retrograde && !/node/.test(p.key) ? " ℞" : ""}${p.ambiguous ? ' <span title="Punti opposti: il punto medio ha due soluzioni valide">⚠</span>' : ""}</td><td class=n>${p.house ?? "—"}</td>${p.sources.map(s => `<td><small>${esc(fmtLon(s))}</small></td>`).join("")}</tr>`).join("") +
      c.angles.map(p => `<tr><td>${esc(p.glyph)} ${esc(p.name)}</td><td><b>${esc(p.formatted)}</b></td><td class=n>${p.house ?? "—"}</td>${c.labels.map(() => "<td></td>").join("")}</tr>`).join("") + "</table>";
    o("note").textContent = c.ambiguous.length ? `⚠ Coppie esattamente opposte (punto medio ambiguo, scelto il primo): ${c.ambiguous.join(", ")}.` : "Punto medio = arco più breve tra le due longitudini (0°/360° gestito).";
    o("houses").innerHTML = c.houses ? `<p class=hint>${esc(c.houses.system_name)}${c.houses.requested_system !== c.houses.system ? " (sistema richiesto non applicabile al metodo scelto)" : ""} · latitudine media ${c.reference.lat_mean.toFixed(3)}°</p><div class="scroll"><table class="tbl small"><tr>${c.houses.cusps.map((x, i) => `<th>${i + 1}</th>`).join("")}</tr><tr>${c.houses.cusps.map(x => `<td><small>${esc(fmtLon(x))}</small></td>`).join("")}</tr></table></div>` : "<p class=hint>Case non disponibili.</p>";
    o("asp").innerHTML = `<table class="tbl small"><tr><th>Aspetto</th><th>Corpo 1</th><th>Corpo 2</th><th class=n>Orbo</th></tr>` + c.aspects.map(a => `<tr class="cl" data-aid="${esc(a.a + "|" + a.b + "|" + a.aspect)}"><td class="${esc(a.nature)}">${esc(a.glyph)} ${esc(a.aspect_name)}</td><td>${esc(pn[a.a])}</td><td>${esc(pn[a.b])}</td><td class=n>${fmtDeg(a.orb, false)}</td></tr>`).join("") + "</table>";
    const I = r.interpretation;
    o("interp").innerHTML = I ? `<p class=hint>Il composito descrive la relazione come entità propria: i significati sono quelli del tema natale, riletti come dinamiche della coppia.</p>` + I.core.map(t => `<p>${esc(t)}</p>`).join("") + `<p>${esc(I.balance)}</p><details><summary>Aspetti del composito</summary>${I.aspects.map(t => `<p>${esc(t)}</p>`).join("")}</details>` : "";
    o("dav").innerHTML = r.davison ? `<h4>Carta di Davison</h4><p class=hint>Carta reale: ${esc(r.davison.time.utc.replace("T", " ").replace("Z", " UTC"))}, punto medio dei luoghi. Ascendente ${esc(r.davison.angles[0].formatted)}, MC ${esc(r.davison.angles[1].formatted)}, Sole ${esc(r.davison.points[0].formatted)}, Luna ${esc(r.davison.points[1].formatted)}.</p>` : "";
    o("view").innerHTML = ""; view = lazyView(o("view"));
  });
  q("over").onclick = () => run(root, async () => {
    const mem = members(); if (mem.length > 3) throw new Error("La sovrapposizione accetta fino a 3 persone");
    const cfgs = [{ kind: "composite", members: mem.map(m => ({ kind: "natal", ...m })), angles_method: q("meth").value, house_system: q("hs").value, bodies: $$("[data-o=bodies] input:checked", root).map(i => i.value) }, ...mem.map(m => ({ kind: "natal", ...m }))];
    const d = await api("/api/compare", { configs: cfgs, zodiac: zod(), orb_profile: "natal" }); o("view").innerHTML = ""; view = lazyView(o("view")); view.show(d, cfgs); o("view").scrollIntoView({ behavior: "smooth" });
  });
  refreshSelects();
})();
});
