"use strict";
/* Scheda «Confronto»: sinastria, tema + oroscopo, due oroscopi, confronto multiplo (2-4 configurazioni).
   Usa solo /api/compare (stesso motore del resto dell'app): qui non si calcola nulla di astronomico.
   Tabella, linee della ruota e interpretazioni derivano tutte dallo stesso elenco filtrato `view()`. */
if (!window.AstroUI) { document.querySelector("#tab-compare").innerHTML = "<p class=hint>Versione vecchia di app.js nella cache del browser: premi Ctrl+F5.</p>"; throw new Error("AstroUI mancante"); }
AstroUI.ready.then(() => {
const U = AstroUI, { $, $$, esc, api, toast, fmtDeg, fmtLocal, SIGNG } = U;
const LET = "ABCD", MAXC = 4;
const ASPCOL = { conjunction: "#d9a400", opposition: "#8b2fc9", trine: "#2c6fd6", square: "#d6402b", sextile: "#1b9bb8", quincunx: "#6f8f1f",
  semisquare: "#e07b39", sesquisquare: "#b4577f", semisextile: "#8b919a", quintile: "#16a085", biquintile: "#5865d8" };
const evoState = { month: null };
const root = $("#tab-compare"), ST = { data: null, req: null, evo: null }, q = (el, f) => el.querySelector(`[data-f=${f}]`);
const chip = id => `<span class="chip c${LET.indexOf(id)}">${esc(id)}</span>`;
const stateTxt = a => a.applying === true ? "applicante" : a.applying === false ? "separante" : "—";

/* ---------------- struttura della scheda ---------------- */
root.innerHTML = `
<div class="panel form">
  <h2>Confronto di configurazioni astrologiche</h2>
  <div class="presets"><strong>Modalità</strong>
    <button type="button" data-preset="syn">Sinastria (due temi)</button>
    <button type="button" data-preset="tr">Tema + oroscopo</button>
    <button type="button" data-preset="mom">Due oroscopi</button>
    <button type="button" data-preset="multi">Confronto multiplo</button></div>
  <div class="slots" id="cmpSlots"></div>
  <div class="row">
    <label>Zodiaco <select id="cmpZod"><option value="trop">Tropicale</option><option value="sid">Siderale (ayanamsa delle impostazioni)</option></select></label>
    <label>Orbi <select id="cmpOrb"><option value="auto">Automatici (natali / transiti)</option><option value="natal">Natali (impostazioni)</option><option value="transit">Transiti (impostazioni)</option></select></label>
  </div>
  <div class="btns"><button type="button" id="cmpAdd">+ Aggiungi configurazione</button><button type="button" id="cmpGo" class="primary">Confronta</button></div>
  <p class="hint">Tutte le configurazioni usano lo stesso zodiaco. Gli aspetti sono sempre calcolati tra configurazioni diverse (A–B, A–C…), mai dentro la stessa.</p>
</div>
<div id="cmpOut" hidden>
  <div class="panel timebar" id="cmpTime" hidden><h3>Sposta nel tempo <small>(ricalcola il confronto a ogni passo)</small></h3>
    <div class="tb">
      <label>Configurazione <select id="tbCfg"></select></label>
      <label>Data e ora <input type="datetime-local" step="1" id="tbDt"></label>
      <label>Passo <input type="number" id="tbN" min="1" step="1" value="1" inputmode="numeric"></label>
      <label>Unità <select id="tbUnit"><option value="s">secondi</option><option value="min">minuti</option><option value="h">ore</option><option value="d" selected>giorni</option><option value="w">settimane</option><option value="mo">mesi</option><option value="y">anni</option></select></label>
      <div class="tbbtn"><button type="button" id="tbBack" title="Indietro di un passo" aria-label="Indietro">◀</button><button type="button" id="tbFwd" title="Avanti di un passo" aria-label="Avanti">▶</button></div>
    </div>
    <p class="hint" id="tbNote"></p></div>
  <div id="cmpView"></div>
  <div class="panel evo" id="cmpEvo" hidden><h3>Evoluzione nel tempo: transiti sul tema natale</h3>
    <div class="form inline">
      <label>Tema natale <select id="evoNatal"></select></label>
      <label>Dal <input type="date" id="evoStart"></label><label>Al <input type="date" id="evoEnd"></label>
      <label>Pianeti in transito <select id="evoSet"><option value="slow">Lenti (Giove–Plutone)</option><option value="all">Tutti tranne la Luna</option><option value="moon">Tutti con la Luna</option></select></label>
      <button type="button" class="primary" id="evoGo">Analizza</button></div>
    <div class="viewsw" id="evoSw"><button data-v="timeline" class="on">Linea temporale</button><button data-v="calendar">Calendario</button><button data-v="table">Tabella</button></div>
    <div id="evoTimeline" class="view on"></div><div id="evoCalendar" class="view"></div><div id="evoTable" class="view scroll"></div></div>
</div>`;

const view = CompView.create($("#cmpView"));

/* ---------------- configurazioni (slot A-D) ---------------- */
const slotHtml = i => `
<div class="slot" data-i="${i}">
  <div class="slothead">${chip(LET[i])}
    <select data-f="kind"><option value="current">Tema della scheda «Tema natale»</option><option value="saved">Tema salvato</option><option value="natal">Nuovo tema natale</option><option value="moment">Momento (oroscopo)</option></select>
    <button type="button" class="ghost" data-f="rm" title="Rimuovi">✕</button></div>
  <p class="hint" data-k="current">Usa i dati attualmente inseriti nella scheda «Tema natale».</p>
  <label data-k="saved">Tema salvato <select data-f="saved"></select></label>
  <label data-k="natal">Nome <input data-f="name" placeholder="Nome"></label>
  <div class="row" data-k="natal"><label>Data <input type="date" data-f="date"></label><label>Ora locale <input type="time" step="1" data-f="time"></label></div>
  <div class="row" data-k="moment"><label>Data e ora <input type="datetime-local" step="1" data-f="dt"></label></div>
  <label class="city" data-k="natal moment"><span data-f="placelab">Luogo</span> <input data-f="place" autocomplete="off" placeholder="Cerca una località…"><div class="suggest" data-f="sug"></div></label>
  <div class="row" data-k="natal moment"><label>Lat. <input type="number" step="any" data-f="lat"></label><label>Long. <input type="number" step="any" data-f="lon"></label></div>
  <div class="row" data-k="natal moment"><label>Fuso <select data-f="tz"></select></label><label>Case <select data-f="hs"></select></label></div>
</div>`;

function setKind(slot, kind) {
  q(slot, "kind").value = kind;
  $$("[data-k]", slot).forEach(e => e.classList.toggle("hidden", !e.dataset.k.split(" ").includes(kind)));
  q(slot, "placelab").textContent = kind === "moment" ? "Luogo (facoltativo: serve solo per le case)" : "Luogo di nascita";
}
function fillSaved() {
  $$("#cmpSlots .slot").forEach(sl => { const sel = q(sl, "saved"), cur = sel.value;
    sel.innerHTML = U.SAVED.length ? U.SAVED.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join("") : "<option value=''>(nessun tema salvato)</option>"; sel.value = cur || (U.SAVED[0] ? U.SAVED[0].id : ""); });
}
function attachCity(slot) {
  const inp = q(slot, "place"), box = q(slot, "sug"); let t;
  inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(async () => {
    const s = inp.value.trim(); if (s.length < 2) { box.style.display = "none"; return; }
    const r = await api("/api/cities?q=" + encodeURIComponent(s)).catch(() => []);
    box.innerHTML = r.map((c, i) => `<div data-i="${i}">${esc(c.label)} <small>${esc(c.tz)}</small></div>`).join(""); box.style.display = r.length ? "block" : "none"; box._r = r; }, 180); });
  box.addEventListener("click", e => { const d = e.target.closest("div"); if (!d) return; const c = box._r[+d.dataset.i];
    inp.value = c.label; q(slot, "lat").value = c.lat; q(slot, "lon").value = c.lon; U.setTz(q(slot, "tz"), c.tz); box.style.display = "none"; });
}
const pad = n => String(n).padStart(2, "0");
const localIso = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:00`;
function addSlot(kind = "natal", vals = {}) {
  const box = $("#cmpSlots"), i = box.children.length; if (i >= MAXC) return null;
  box.insertAdjacentHTML("beforeend", slotHtml(i)); const sl = box.lastElementChild;
  q(sl, "tz").innerHTML = $("#tzGlobal").innerHTML; U.setTz(q(sl, "tz"), vals.tz || "Europe/Rome");
  q(sl, "hs").innerHTML = Object.entries(U.META.house_systems).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("");
  q(sl, "hs").value = vals.hs || "P";
  const set = (f, v) => { if (v !== undefined) q(sl, f).value = v; };
  set("name", vals.name); set("date", vals.date); set("time", vals.time); set("dt", vals.dt); set("place", vals.place); set("lat", vals.lat); set("lon", vals.lon);
  attachCity(sl); setKind(sl, kind); fillSaved();
  q(sl, "kind").onchange = e => setKind(sl, e.target.value);
  q(sl, "rm").onclick = () => { if ($("#cmpSlots").children.length > 2) { sl.remove(); renumber(); } else toast("Servono almeno 2 configurazioni"); };
  renumber(); return sl;
}
function renumber() { $$("#cmpSlots .slot").forEach((sl, i) => { sl.dataset.i = i; sl.querySelector(".chip").className = "chip c" + i; sl.querySelector(".chip").textContent = LET[i]; q(sl, "rm").style.visibility = i < 2 ? "hidden" : "visible"; });
  $("#cmpAdd").disabled = $("#cmpSlots").children.length >= MAXC; }
const sampleB = { name: "Persona B", date: "1990-03-15", time: "10:30:00", place: "Roma (RM), Italia", lat: 41.9028, lon: 12.4964, tz: "Europe/Rome", hs: "P" };
function preset(name) {
  $$(".presets button").forEach(b => b.classList.toggle("on", b.dataset.preset === name));
  $("#cmpSlots").innerHTML = ""; const now = new Date(), later = new Date(+now + 365 * 864e5);
  if (name === "syn") { addSlot("current"); addSlot("natal", sampleB); }
  else if (name === "tr") { addSlot("current"); addSlot("moment", { dt: localIso(now), place: "", tz: U.tzNow() }); }
  else if (name === "mom") { addSlot("moment", { dt: localIso(now), tz: U.tzNow() }); addSlot("moment", { dt: localIso(later), tz: U.tzNow() }); }
  else { addSlot("current"); addSlot("natal", sampleB); addSlot("moment", { dt: localIso(now), tz: U.tzNow() }); }
}
$$(".presets button").forEach(b => b.onclick = () => preset(b.dataset.preset));
$("#cmpAdd").onclick = () => { const sl = addSlot("moment", { dt: localIso(new Date()), tz: U.tzNow() }); if (!sl) toast("Massimo 4 configurazioni"); };

function slotRequest(sl) {
  const kind = q(sl, "kind").value, v = f => q(sl, f).value, num = f => v(f) === "" ? null : +v(f);
  if (kind === "saved") { if (!v("saved")) throw new Error("Nessun tema salvato da usare: salvane uno dalla scheda «Tema natale»."); return { kind: "natal", chart_id: +v("saved") }; }
  if (kind === "current") return { kind: "natal", chart: U.chartInput($("#natalForm")) };
  if (kind === "natal") {
    if (!v("date") || !v("time")) throw new Error("Inserisci data e ora di nascita per la configurazione " + LET[+sl.dataset.i]);
    if (num("lat") === null || num("lon") === null) throw new Error("Inserisci il luogo (o latitudine e longitudine) per la configurazione " + LET[+sl.dataset.i]);
    const [Y, M, D] = v("date").split("-").map(Number), [h, m, s] = v("time").split(":").map(Number);
    return { kind: "natal", chart: { name: v("name"), year: Y, month: M, day: D, hour: h, minute: m, second: s || 0, tz: v("tz"), utc_offset_hours: null,
      lat: num("lat"), lon: num("lon"), place: v("place"), house_system: v("hs") } };
  }
  if (!v("dt")) throw new Error("Inserisci data e ora del momento per la configurazione " + LET[+sl.dataset.i]);
  const dt = v("dt").length === 16 ? v("dt") + ":00" : v("dt"), has = num("lat") !== null && num("lon") !== null;
  return { kind: "moment", when: { datetime: dt, tz: v("tz") }, lat: has ? num("lat") : null, lon: has ? num("lon") : null, place: v("place"), house_system: v("hs") };
}

/* ---------------- richiesta ---------------- */
async function compute(keep) {
  const configs = $$("#cmpSlots .slot").map(slotRequest), allNatal = configs.every(c => c.kind === "natal");
  const sel = $("#cmpOrb").value, profile = sel === "auto" ? (allNatal ? "natal" : "transit") : sel;
  const body = { configs, zodiac: { sidereal: $("#cmpZod").value === "sid", ayanamsa: $("#ayaDefault").value }, orb_profile: profile,
    orbs: { ...U.ORBS[profile], enabled_aspects: U.META.aspects.map(a => a.key) } };
  const r = await api("/api/compare", body), first = $("#cmpOut").hidden;
  $("#cmpOut").hidden = false; ST.data = r; ST.req = configs; view.show(r, configs, keep);
  if (!keep || first || $("#cmpEvo").hidden) { ST.evo = null; setupEvo(); }
  setupTime(keep);
  if (!keep) toast(`${r.aspects.length} aspetti tra ${r.configs.length} configurazioni`);
}
$("#cmpGo").onclick = () => U.run($("#tab-compare"), () => compute(false));

/* ---------------- sposta nel tempo (data e ora di una configurazione) ---------------- */
const UNITS = { s: 1e3, min: 6e4, h: 36e5, d: 864e5, w: 6048e5 };
const parseDt = t => { const m = /^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)(?::(\d\d))?/.exec(t || ""); return m ? { y: +m[1], mo: +m[2], d: +m[3], h: +m[4], mi: +m[5], s: +(m[6] || 0) } : null; };
const fmtDt = o => `${String(o.y).padStart(4, "0")}-${pad(o.mo)}-${pad(o.d)}T${pad(o.h)}:${pad(o.mi)}:${pad(o.s)}`;
function shiftDt(t, n, unit) {            // aritmetica sull'orario locale (come lo scrivi): mesi e anni «a calendario», giorno limitato a fine mese
  const o = parseDt(t); if (!o) return null;
  if (unit === "mo" || unit === "y") {
    const tot = o.y * 12 + (o.mo - 1) + n * (unit === "y" ? 12 : 1), y = Math.floor(tot / 12), mo = tot - y * 12 + 1;
    const last = new Date(Date.UTC(y, mo, 0)).getUTCDate(); return fmtDt({ ...o, y, mo, d: Math.min(o.d, last) });
  }
  const d = new Date(Date.UTC(o.y, o.mo - 1, o.d, o.h, o.mi, o.s) + n * UNITS[unit]);
  return fmtDt({ y: d.getUTCFullYear(), mo: d.getUTCMonth() + 1, d: d.getUTCDate(), h: d.getUTCHours(), mi: d.getUTCMinutes(), s: d.getUTCSeconds() });
}
const slotsEls = () => $$("#cmpSlots .slot");
function slotDt(sl) { const k = q(sl, "kind").value; return k === "moment" ? q(sl, "dt").value : k === "natal" && q(sl, "date").value ? q(sl, "date").value + "T" + (q(sl, "time").value || "00:00") : ""; }
function setSlotDt(sl, t) { const k = q(sl, "kind").value; if (k === "moment") q(sl, "dt").value = t; else { q(sl, "date").value = t.slice(0, 10); q(sl, "time").value = t.slice(11, 19); } }
const tbIdx = () => +$("#tbCfg").value;
function setupTime(keep) {
  const sl = slotsEls(), ok = sl.map((e, i) => ["moment", "natal"].includes(q(e, "kind").value) && parseDt(slotDt(e)) ? i : -1).filter(i => i >= 0);
  $("#cmpTime").hidden = !ok.length; if (!ok.length) return;
  const cur = $("#tbCfg").value, defIdx = ok.find(i => q(sl[i], "kind").value === "moment") ?? ok[ok.length - 1];
  $("#tbCfg").innerHTML = ok.map(i => `<option value="${i}">${LET[i]} — ${esc(ST.data.configs[i] ? ST.data.configs[i].label : "")}</option>`).join("");
  $("#tbCfg").value = keep && ok.includes(+cur) ? cur : String(defIdx); showTbDt();
  $("#tbNote").textContent = ok.length < sl.length ? "Si possono spostare solo le configurazioni con data scritta a mano (momento o nuovo tema natale); il tema della scheda «Tema natale» e quelli salvati restano fissi." : "";
}
function showTbDt() { const e = slotsEls()[tbIdx()]; if (e) { const t = slotDt(e); $("#tbDt").value = t.length === 16 ? t + ":00" : t; } }
let tbBusy = false, tbAgain = false;
async function tbRun() {
  if (tbBusy) { tbAgain = true; return; }
  tbBusy = true;
  try { do { tbAgain = false; await U.run($("#tab-compare"), () => compute(true)); } while (tbAgain); } finally { tbBusy = false; }
}
function tbStep(dir) {
  const e = slotsEls()[tbIdx()]; if (!e) return;
  const n = Math.max(1, Math.round(+$("#tbN").value || 1)); $("#tbN").value = n;
  const t = shiftDt(slotDt(e), dir * n, $("#tbUnit").value);
  if (!t) return toast("Data non valida");
  const y = +t.slice(0, 4); if (y < 1000 || y > 3000) return toast("Data fuori dall'intervallo calcolabile (anni 1000–3000)");
  setSlotDt(e, t); showTbDt(); tbRun();
}
$("#tbBack").onclick = () => tbStep(-1); $("#tbFwd").onclick = () => tbStep(1);
$("#tbCfg").onchange = showTbDt;
$("#tbDt").onchange = () => { const e = slotsEls()[tbIdx()], t = $("#tbDt").value; if (!e || !parseDt(t)) return; setSlotDt(e, t.length === 16 ? t + ":00" : t); tbRun(); };
$("#tbN").addEventListener("keydown", ev => { if (ev.key === "Enter") ev.preventDefault(); });

/* ---------------- evoluzione nel tempo (tema natale + momento) ---------------- */
function setupEvo() {
  const D = ST.data, nat = D.configs.filter(c => c.kind === "natal"), mom = D.configs.find(c => c.kind === "moment"), box = $("#cmpEvo");
  box.hidden = !(nat.length && mom); if (box.hidden) return;
  $("#evoNatal").innerHTML = nat.map(c => `<option value="${c.id}">${c.id} — ${esc(c.label)}</option>`).join("");
  const mi = D.configs.indexOf(mom), d0 = ST.req[mi].when.datetime.slice(0, 10), d1 = new Date(Date.parse(d0) + 365 * 864e5).toISOString().slice(0, 10);
  $("#evoStart").value = d0; $("#evoEnd").value = d1; ["timeline", "calendar", "table"].forEach(k => $("#evo" + k[0].toUpperCase() + k.slice(1)).innerHTML = ""); evoState.month = null;
}
$("#evoGo").onclick = () => U.run($("#cmpEvo"), async () => {
  const D = ST.data, idx = D.configs.findIndex(c => c.id === $("#evoNatal").value), mom = D.configs.findIndex(c => c.kind === "moment"), rq = ST.req[idx];
  const base = U.META.default_bodies.slice(0, 10), set = $("#evoSet").value, tb = set === "slow" ? ["jupiter", "saturn", "uranus", "neptune", "pluto"] : set === "all" ? base.filter(b => b !== "moon") : base;
  const tz = U.tzNow(), r = await api("/api/transits", { ...(rq.chart_id ? { chart_id: rq.chart_id } : { chart: rq.chart }), range: { start: $("#evoStart").value, end: $("#evoEnd").value, tz }, transit_bodies: tb,
    orbs: U.ORBS.transit, ref: ST.req[mom].when });
  ST.evo = r; evoState.month = null; drawEvo(); toast(r.length + " transiti trovati");
});
function drawEvo() {
  const r = ST.evo || [], t0 = Date.parse($("#evoStart").value), t1 = Date.parse($("#evoEnd").value) + 864e5;
  U.timelineSvg($("#evoTimeline"), r, t0, t1); U.calendarView($("#evoCalendar"), r, t0, evoState, U.tzNow()); $("#evoTable").innerHTML = U.trTableHtml(r);
}
$("#evoSw").onclick = e => { const b = e.target.closest("button"); if (!b) return; $$("#evoSw button").forEach(x => x.classList.toggle("on", x === b));
  ["timeline", "calendar", "table"].forEach(k => $("#evo" + k[0].toUpperCase() + k.slice(1)).classList.toggle("on", b.dataset.v === k)); if (ST.evo) drawEvo(); };

document.querySelector('#tabs [data-tab=compare]').addEventListener("click", fillSaved);
preset("syn");
});
