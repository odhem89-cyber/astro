"use strict";
{
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const SIGNG = ["♈","♉","♊","♋","♌","♍","♎","♏","♐","♑","♒","♓"].map(g => g + "\uFE0E");
const ELCOL = ["var(--fire)","var(--earth)","var(--air)","var(--water)"];
let META = null, LAST = null, ORBS = { natal: null, transit: null }, SAVED = [];

const toast = m => { const t = $("#toast"); t.textContent = m; t.style.display = "block"; clearTimeout(toast.h); toast.h = setTimeout(() => t.style.display = "none", 4500); };
const API_BASE = ((window.ASTRO_CONFIG || {}).apiBase || "").replace(/\/$/, "");   // vuoto = stessa origine
const LASTREQ = {};   // ultima richiesta riuscita per endpoint (serve a «Salva nell'archivio»)
async function api(path, body, method) {
  const headers = { "Content-Type": "application/json" };
  const t = window.AstroAuth && await AstroAuth.token();
  if (t) headers.Authorization = "Bearer " + t;
  const r = await fetch(API_BASE + path, { method: method || (body ? "POST" : "GET"), headers, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 && window.AstroAuth && AstroAuth.enabled) { AstroAuth.expired(); throw new Error("Sessione scaduta: accedi di nuovo."); }
  if (r.status === 429) throw new Error("Troppe richieste: attendi qualche secondo e riprova.");
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail || j));
  if (body && method !== "DELETE") LASTREQ[path] = body;
  return j;
}
const run = async (form, fn) => { form.classList.add("busy"); try { await fn(); } catch (e) { toast("Errore: " + e.message); } finally { form.classList.remove("busy"); } };
const fmtDeg = (d, s = true) => { const x = Math.floor(d), m = Math.floor((d - x) * 60), sec = Math.round(((d - x) * 60 - m) * 60); return `${String(x).padStart(2,"0")}°${String(m).padStart(2,"0")}'` + (s ? String(sec % 60).padStart(2,"0") + '"' : ""); };
const fmtIso = iso => iso ? iso.replace("T", " ").replace("Z", " UTC").slice(0, 20) : "—";
const fmtLocal = (iso, tz) => { if (!iso) return "—"; try { return new Date(iso).toLocaleString("it-IT", { timeZone: tz || "Europe/Rome", dateStyle: "short", timeStyle: "short" }); } catch { return fmtIso(iso); } };
const dur = d => d == null ? "—" : d >= 365 ? (d / 365.25).toFixed(1) + " anni" : d >= 2 ? d.toFixed(1) + " giorni" : (d * 24).toFixed(1) + " ore";
const bodyName = k => (META.bodies.find(b => b.key === k) || META.angles.find(b => b.key === k) || { name: k }).name;
const bodyGlyph = k => (META.bodies.find(b => b.key === k) || {}).glyph || ({ asc: "AC", mc: "MC", dc: "DC", ic: "IC" })[k] || "";
const tzNow = () => $("#tzGlobal").value || "Europe/Rome";

/* ---------------- schede ---------------- */
$("#tabs").addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  $$("#tabs button").forEach(x => x.classList.toggle("on", x === b));
  $$(".tab").forEach(t => t.classList.toggle("on", t.id === "tab-" + b.dataset.tab));
});

/* ---------------- avvio ---------------- */
/* ---------------- fusi orari (menu a tendina) ---------------- */
let TZLIST = [];
function setTz(sel, val) {
  if (!val) return;
  if (![...sel.options].some(o => o.value === val)) sel.insertAdjacentHTML("afterbegin", `<option value="${esc(val)}">${esc(val)}</option>`);
  sel.value = val;
}
async function initTimezones() {
  const r = await api("/api/timezones");
  TZLIST = r.zones;
  const groups = {};
  r.zones.forEach(z => { const g = z.includes("/") ? z.split("/")[0] : "Altro"; (groups[g] = groups[g] || []).push(z); });
  const html = Object.entries(groups).map(([g, zs]) => `<optgroup label="${esc(g)}">${zs.map(z => `<option value="${esc(z)}">${esc(z.slice(g.length + 1) || z)}</option>`).join("")}</optgroup>`).join("");
  $$(".tzSel").forEach(sel => { sel.innerHTML = html; });
  let saved = null; try { saved = localStorage.getItem("tz"); } catch {}
  const def = saved || r.default;
  $$(".tzSel").forEach(sel => setTz(sel, def === r.default || sel.id !== "tzGlobal" ? r.default : def));
  setTz($("#tzGlobal"), def);
  $("#tzGlobal").onchange = e => { try { localStorage.setItem("tz", e.target.value); } catch {} setTz($("#skyForm [name=tz]"), e.target.value); };
  if (!r.ok) { const b = $("#tzBanner"); b.textContent = r.error; b.hidden = false; }
}

async function init() {
  await initTimezones();
  META = await api("/api/meta");
  ORBS.natal = structuredClone(META.orbs_natal); ORBS.transit = structuredClone(META.orbs_transit);
  $("#libinfo").textContent = "Swiss Ephemeris " + META.library.version;
  $("#libJson").textContent = JSON.stringify(META.library, null, 1);
  $("#houseSel").innerHTML = Object.entries(META.house_systems).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("");
  $("#ayaSel").innerHTML = $("#ayaDefault").innerHTML = META.ayanamsas.map(a => `<option>${esc(a)}</option>`).join("");
  $("#bodyChecks").innerHTML = META.bodies.map(b => `<label><input type="checkbox" value="${esc(b.key)}" ${META.default_bodies.includes(b.key) ? "checked" : ""}>${esc(b.glyph)} ${esc(b.name)}</label>`).join("");
  const opts = META.bodies.map(b => `<option value="${esc(b.key)}">${esc(b.glyph)} ${esc(b.name)}</option>`).join("");
  $$(".bodySel").forEach(s => s.innerHTML = opts);
  $$(".bodySel").forEach((s, i) => s.selectedIndex = i === 0 ? 6 : 4);
  $("#srSign").insertAdjacentHTML("beforeend", META.signs.map((s, i) => `<option value="${i}">${SIGNG[i]} ${esc(s)}</option>`).join(""));
  $("#srAspect").insertAdjacentHTML("beforeend", META.aspects.map(a => `<option value="${esc(a.key)}">${esc(a.glyph)} ${esc(a.name)}</option>`).join(""));
  renderOrbs();
  const today = new Date().toISOString().slice(0, 10);
  $("#horoForm [name=date]").value = today;
  $("#trForm [name=start]").value = today; $("#trForm [name=end]").value = new Date(Date.now() + 365 * 864e5).toISOString().slice(0, 10);
  nowSky();
  await loadSaved();
  $("#natalForm").requestSubmit();
}

/* ---------------- città ---------------- */
{
  const inp = $("#natalForm [name=place]"), box = $("#citySuggest"); let t;
  inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(async () => {
    const q = inp.value.trim(); if (q.length < 2) { box.style.display = "none"; return; }
    const r = await api("/api/cities?q=" + encodeURIComponent(q)).catch(() => []);
    box.innerHTML = r.map((c, i) => `<div data-i="${i}">${esc(c.label)} <small>${esc(c.tz)}${c.pop ? " · " + c.pop.toLocaleString("it-IT") + " ab." : ""}</small></div>`).join("");
    box.style.display = r.length ? "block" : "none"; box._r = r;
  }, 180); });
  box.addEventListener("click", e => { const d = e.target.closest("div"); if (!d) return; const c = box._r[+d.dataset.i];
    const f = $("#natalForm"); f.place.value = c.label; f.lat.value = c.lat; f.lon.value = c.lon; setTz(f.tz, c.tz); box.style.display = "none"; });
  document.addEventListener("click", e => { if (!e.target.closest(".city")) box.style.display = "none"; });
}
$("#natalForm [name=zodiac]").addEventListener("change", e => $("#natalForm").classList.toggle("sid", e.target.value === "sid"));

/* ---------------- tema natale ---------------- */
function chartInput(f) {
  const [Y, M, D] = f.date.value.split("-").map(Number); const [h, m, s] = f.time.value.split(":").map(Number);
  return { name: f.name.value, year: Y, month: M, day: D, hour: h, minute: m, second: s || 0, tz: f.offset.value ? null : f.tz.value,
    utc_offset_hours: f.offset.value ? +f.offset.value : null, lat: +f.lat.value, lon: +f.lon.value, place: f.place.value,
    house_system: f.house_system.value, sidereal: f.zodiac.value === "sid", ayanamsa: f.ayanamsa.value,
    bodies: $$("#bodyChecks input:checked").map(i => i.value) };
}
$("#natalForm").addEventListener("submit", e => { e.preventDefault(); const f = e.target; run(f, async () => {
  const ci = chartInput(f);
  const r = await api("/api/chart", { chart: ci, orbs: ORBS.natal });
  LAST = { input: ci, chart: r.chart, interp: r.interpretation }; renderNatal(r);
  $("#natalWarn").textContent = (r.chart.time.warnings || []).concat(r.chart.houses?.fallback ? ["Sistema di case non definito a questa latitudine: usato Porfirio."] : []).join(" ");
}); });

function renderNatal({ chart: c, interpretation: it }) {
  drawWheel(c);
  const t = c.time;
  $("#natalMeta").textContent = `UTC ${t.utc.replace("T", " ").replace("Z", "")} · JD(UT) ${t.jd_ut.toFixed(5)} · offset ${t.utc_offset_hours >= 0 ? "+" : ""}${t.utc_offset_hours} h · ${c.houses?.system_name || "eliocentrico"}` + (c.zodiac.sidereal ? ` · siderale ${c.zodiac.ayanamsa} (${fmtDeg(c.zodiac.ayanamsa_value)})` : " · tropicale");
  const rows = c.points.concat(c.angles);
  $("#planetTable").innerHTML = "<tr><th></th><th>Corpo</th><th>Posizione</th><th class=n>Vel. °/g</th><th>Casa</th></tr>" + rows.map(p =>
    `<tr class=cl data-bid="${esc(p.key)}" title="Clicca per l'interpretazione"><td class=g>${esc(p.glyph)}</td><td>${esc(p.name)}</td><td>${fmtDeg(p.deg_in_sign)} <span class=g>${SIGNG[p.sign]}</span>${p.retrograde ? ' <span class=R title="retrogrado">℞</span>' : ""}</td><td class=n>${p.speed == null ? "" : p.speed.toFixed(4)}</td><td class=n>${p.house ?? ""}</td></tr>`).join("");
  $("#houseTable").innerHTML = c.houses ? "<tr><th>Casa</th><th>Cuspide</th></tr>" + c.houses.cusps.map((x, i) => { const s = Math.floor(x / 30); return `<tr><td>${i + 1}</td><td>${fmtDeg(x - s * 30)} <span class=g>${SIGNG[s]}</span> ${esc(META.signs[s])}</td></tr>`; }).join("") : "<tr><td>Non disponibili (modo eliocentrico)</td></tr>";
  const d = c.distribution, bar = (lab, n, col, max) => `<div class=bar><span>${esc(lab)}</span><i style="width:${Math.max(2, 140 * n / max)}px;background:${col}"></i><b>${n}</b></div>`;
  const em = Math.max(...Object.values(d.elements_weighted), 1), mm = Math.max(...Object.values(d.modalities_weighted), 1);
  $("#balance").innerHTML = Object.entries(d.elements_weighted).map(([k, v], i) => bar(k, v, ELCOL[i], em)).join("") + "<hr>" +
    Object.entries(d.modalities_weighted).map(([k, v]) => bar(k, v, "var(--mute)", mm)).join("") +
    `<p class=hint>Sole e Luna e Ascendente contano doppio. Emisferi: ${Object.entries(d.hemispheres).map(([k, v]) => `${esc(k)} ${v}`).join(" · ")}</p>`;
  const keys = rows.map(p => p.key), idx = Object.fromEntries(keys.map((k, i) => [k, i]));
  const grid = {}; c.aspects.forEach(a => { grid[idx[a.a] + "," + idx[a.b]] = a; });
  let g = "<tr><td class=h></td>" + keys.slice(0, -1).map(k => `<td class=h>${esc(bodyGlyph(k))}</td>`).join("") + "</tr>";
  for (let i = 1; i < keys.length; i++) { g += `<tr><td class=h>${esc(bodyGlyph(keys[i]))}</td>`; for (let j = 0; j < keys.length - 1; j++) {
    if (j >= i) { g += "<td></td>"; continue; } const a = grid[j + "," + i]; g += a ? `<td class="${a.nature} cl" data-aid="${esc(aid(a))}" title="${esc(a.aspect_name)} ${a.orb.toFixed(2)}°">${esc(a.glyph)}</td>` : "<td></td>"; } g += "</tr>"; }
  $("#aspectGrid").innerHTML = g;
  $("#aspectTable").innerHTML = "<tr><th>Aspetto</th><th class=n>Orbo</th><th></th></tr>" + c.aspects.map(a =>
    `<tr class="cl" data-aid="${esc(aid(a))}"><td class=${a.nature}>${esc(bodyGlyph(a.a))} ${esc(a.glyph)} ${esc(bodyGlyph(a.b))} <small>${esc(bodyName(a.a))} – ${esc(a.aspect_name)} – ${esc(bodyName(a.b))}</small></td><td class=n>${fmtDeg(a.orb, false)}</td><td>${a.applying === true ? "applicante" : a.applying === false ? "separante" : ""}</td></tr>`).join("");
  $("#natalInterp").innerHTML = it ? `<h4>Il nucleo</h4>${it.core.map(x => `<p>${esc(x)}</p>`).join("")}<p><em>${esc(it.balance)}</em></p>${placementsHtml(it)}<h4>Aspetti principali</h4>${it.aspects.map(x => `<p>${esc(x)}</p>`).join("")}` : "<p>Interpretazione non disponibile senza case (modo eliocentrico).</p>";
  fillNatalSelectors();
}

/* ---------------- ruota ---------------- */


/* ---------------- lettura di ogni singolo corpo (segno, casa, dignità…) ---------------- */
const placementBody = P => `<p class=hint>${esc(P.position)}${P.essence ? " · " + esc(P.essence) : ""}</p>`
  + (P.sign ? `<div class=sub>Nel segno: ${esc(P.sign_title.replace(/^.* in /, ""))}</div><div class=tx><p>${esc(P.sign)}</p></div>` : "")
  + (P.house && P.house.length ? `<div class=sub>${esc(P.house_title)}</div><div class=tx>${P.house.map(t => `<p>${esc(t)}</p>`).join("")}</div>` : "")
  + (P.extra && P.extra.length ? `<div class=sub>${P.key === "asc" || P.key === "mc" ? "Il reggente" : "Condizioni del corpo"}</div><div class=tx>${P.extra.map(t => `<p>${esc(t)}</p>`).join("")}</div>` : "")
  + (P.tip ? `<div class=sub>Come lavorarci</div><div class=tx><p>${esc(P.tip)}</p></div>` : "");
function placementsHtml(it) {
  const L = it && it.placements; if (!L || !L.length) return "";
  return `<h4>Ogni corpo, uno per uno <small class=hint>(segno, casa, dignità, grado, reggente)</small></h4>
    <p class=hint><a href="#" id="plOpen">apri tutti</a> · <a href="#" id="plClose">chiudi tutti</a> · puoi anche cliccare un corpo nella tabella o sulla ruota.</p>
    ${L.map(P => `<details class=pl data-bid="${esc(P.key)}"><summary><span class=g>${esc(P.glyph)}</span> <b>${esc(P.title)}</b></summary>${placementBody(P)}</details>`).join("")}`;
}
function bodyDialog(key) {
  const it = LAST && LAST.interp, P = it && it.placements && it.placements.find(x => x.key === key); if (!P) return;
  const c = LAST.chart, asp = c.aspects.filter(a => a.a === key || a.b === key).sort((x, y) => x.orb - y.orb).slice(0, 10);
  $("#dlgBody").innerHTML = `<div class=dlg><h3><span class=g>${esc(P.glyph)}</span> ${esc(P.title)}</h3>${placementBody(P)}
    ${asp.length ? `<div class=sub>Aspetti principali (clicca per la spiegazione)</div><div class=achips>${asp.map(a => { const o = a.a === key ? a.b : a.a;
      return `<button type=button class="${esc(a.nature)}" data-aid="${esc(aid(a))}" title="${esc(a.aspect_name)}, orbo ${a.orb.toFixed(2)}°"><span class=g>${esc(a.glyph)}</span> ${esc(bodyGlyph(o))} ${esc(bodyName(o))}</button>`; }).join("")}</div>` : ""}</div>`;
  const dlg = $("#dlg"); if (!dlg.open) dlg.showModal();
}

/* ---------------- spiegazione di un aspetto (finestra al clic) ---------------- */
const aid = a => `${a.a}|${a.b}|${a.aspect}`;
const readingHtml = D => D && D.reading && D.reading.length ? `<div class=sub>Interpretazione</div><div class=tx>${D.reading.map(t => `<p>${esc(t)}</p>`).join("")}${D.integration ? `<p class=hint>${esc(D.integration)}</p>` : ""}</div>` : "";
function aspectDialog(c, it, id) {
  const a = c.aspects.find(x => aid(x) === id); if (!a) return;
  const all = c.points.concat(c.angles), A = all.find(p => p.key === a.a), B = all.find(p => p.key === a.b), D = it && it.aspect_details && it.aspect_details[id];
  const pd = p => `<dd>${esc(p.formatted)}${p.retrograde && !/node/.test(p.key) ? " ℞" : ""}${p.house && !["asc", "mc", "dc", "ic"].includes(p.key) ? ` — casa ${p.house}` : ""} · ${esc(p.element)} ${esc(p.modality)}</dd>`;
  const st = a.applying === true ? "applicante (si sta stringendo)" : a.applying === false ? "separante (si sta allargando)" : "non definito (carta statica)";
  $("#dlgBody").innerHTML = `<div class=dlg><h3>${esc(bodyGlyph(a.a))} ${esc(A.name)} ${esc(a.glyph)} ${esc(a.aspect_name)} ${esc(bodyGlyph(a.b))} ${esc(B.name)}</h3>
    <dl><dt>Angolo esatto</dt><dd>${a.angle}°</dd><dt>Distanza effettiva</dt><dd>${fmtDeg(a.separation)} (${a.separation.toFixed(4)}°)</dd>
    <dt>Orbo</dt><dd>${fmtDeg(a.orb)} su ${a.orb_allowed.toFixed(2)}° ammessi</dd><dt>Stato</dt><dd>${st}</dd>
    <dt>Natura</dt><dd class="${esc(a.nature)}">${esc(a.nature)} · ${a.major ? "aspetto maggiore" : "aspetto minore"}</dd>
    <dt>${esc(A.name)}</dt>${pd(A)}<dt>${esc(B.name)}</dt>${pd(B)}</dl>
    ${D ? `${readingHtml(D)}<div class=sub>Spiegazione</div><div class=tx><p><b>${esc(D.lead)}</b></p><p>${esc(D.general)}</p><p>${esc(D.planets)}</p><p>${esc(D.signs)}</p>${D.houses ? `<p>${esc(D.houses)}</p>` : ""}${D.pair_note ? `<p>${esc(D.pair_note)}</p>` : ""}<p>${esc(D.dynamics)}</p><p class=hint>Precisione: ${esc(D.precision)}. ${esc((it && it.disclaimer) || "")}</p></div>` : "<p class=hint>Spiegazione non disponibile.</p>"}</div>`;
  const dlg = $("#dlg"); if (!dlg.open) dlg.showModal();
}
function bindAspects(sel, get) {
  $(sel).addEventListener("click", e => { const t = e.target.closest("[data-aid]"), L = get(); if (t && L) aspectDialog(L.chart, L.interp, t.dataset.aid); });
}

function drawWheel(c, svgEl) {
  const svg = svgEl || $("#wheel"), CX = 300, CY = 300, R0 = 274, R1 = 238, R2 = 200, R3 = 120;
  // Orientamento tradizionale: Ascendente a sinistra (9 in punto) e longitudine crescente in senso ANTIORARIO
  // (case 1-6 sotto l'orizzonte, MC in alto, IC in basso). Modo «fisso»: 0° Ariete a sinistra.
  const fixedMode = $("#wheelMode") && $("#wheelMode").value === "fixed";
  const asc = (c.houses && !fixedMode) ? c.houses.asc : 0;
  const ang = lon => (180 + (lon - asc)) * Math.PI / 180;
  const pt = (lon, r) => [CX + r * Math.cos(ang(lon)), CY - r * Math.sin(ang(lon))];
  const arc = (a, b, r1, r2) => { const [x1, y1] = pt(a, r2), [x2, y2] = pt(b, r2), [x3, y3] = pt(b, r1), [x4, y4] = pt(a, r1);
    return `M${x1} ${y1}A${r2} ${r2} 0 0 0 ${x2} ${y2}L${x3} ${y3}A${r1} ${r1} 0 0 1 ${x4} ${y4}Z`; };
  let s = `<circle cx=${CX} cy=${CY} r=${R0} fill="var(--paper)" stroke="var(--ink)"/>`;
  for (let i = 0; i < 12; i++) { const a = i * 30, b = a + 30, [gx, gy] = pt(a + 15, (R0 + R1) / 2);
    s += `<path d="${arc(a, b, R1, R0)}" fill="${ELCOL[i % 4]}" fill-opacity=".16" stroke="var(--line)"/><text x=${gx} y=${gy} text-anchor=middle dominant-baseline=central font-size=20 fill="${ELCOL[i % 4]}">${SIGNG[i]}</text>`; }
  s += `<circle cx=${CX} cy=${CY} r=${R1} fill=none stroke="var(--ink)"/><circle cx=${CX} cy=${CY} r=${R3} fill=var(--bg) stroke="var(--line)"/>`;
  for (let d = 0; d < 360; d += 5) { const [x1, y1] = pt(d, R1), [x2, y2] = pt(d, R1 + (d % 10 ? 5 : 9)); s += `<line x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke="var(--mute)" stroke-width=.7 />`; }
  if (c.houses) { c.houses.cusps.forEach((x, i) => { const [x1, y1] = pt(x, R3), [x2, y2] = pt(x, R1), main = i % 3 === 0;
      s += `<line x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke="${main ? "var(--ink)" : "var(--mute)"}" stroke-width=${main ? 1.6 : .8} />`;
      const nx = c.houses.cusps[(i + 1) % 12], mid = x + ((nx - x + 360) % 360) / 2, [tx, ty] = pt(mid, R3 + 16); s += `<text x=${tx} y=${ty} text-anchor=middle dominant-baseline=central font-size=11 fill="var(--mute)">${i + 1}</text>`; });
    [["AC", c.houses.asc], ["MC", c.houses.mc], ["DC", (c.houses.asc + 180) % 360], ["IC", (c.houses.mc + 180) % 360]].forEach(([n, l]) => { const [x, y] = pt(l, R0 + 14); s += `<text x=${x} y=${y} text-anchor=middle dominant-baseline=central font-size=12 font-weight=700 fill="var(--red)">${n}</text>`; }); }
  // aspetti
  const P = c.points;
  c.aspects.forEach(a => { const A = P.concat(c.angles).find(p => p.key === a.a), B = P.concat(c.angles).find(p => p.key === a.b); if (!A || !B) return;
    const [x1, y1] = pt(A.lon, R3 - 4), [x2, y2] = pt(B.lon, R3 - 4), col = a.nature === "armonico" ? "var(--blue)" : a.nature === "dinamico" ? "var(--red)" : "var(--green)";
    s += `<g class="al" data-aid="${esc(aid(a))}"><line x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke=transparent stroke-width=12 /><line class=aln x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke="${col}" stroke-width=${a.orb < 1 ? 1.6 : 1} opacity=${["semisquare","sesquisquare","quincunx"].includes(a.aspect) ? .4 : .8} stroke-dasharray="${a.aspect === "quincunx" ? "4 3" : ""}"><title>${esc(A.name)} ${esc(a.glyph)} ${esc(B.name)} — ${esc(a.aspect_name)}, orbo ${a.orb.toFixed(2)}° (clicca per la spiegazione)</title></line></g>`; });
  // pianeti con anti-sovrapposizione
  const pl = [...P].sort((a, b) => a.lon - b.lon), disp = {}; let prev = -999;
  pl.forEach(p => { let l = p.lon; if (l - prev < 7) l = prev + 7; disp[p.key] = l; prev = l; });
  // seconda passata per il giro
  const first = pl[0], last = pl[pl.length - 1]; if (first && disp[first.key] + 360 - disp[last.key] < 7) { /* accettato: piccolo accavallamento */ }
  pl.forEach(p => { const dl = disp[p.key], [x, y] = pt(dl, (R2 + R1) / 2 - 4), [tx, ty] = pt(p.lon, R1), [ix, iy] = pt(p.lon, R1 - 12);
    s += `<line x1=${tx} y1=${ty} x2=${ix} y2=${iy} stroke="var(--ink)" /><text class=bl data-bid="${esc(p.key)}" x=${x} y=${y} text-anchor=middle dominant-baseline=central font-size=19 fill="var(--ink)"><title>${esc(p.name)} ${esc(p.formatted)}</title>${esc(p.glyph)}</text>`;
    const [dx, dy] = pt(dl, R2 - 12); s += `<text x=${dx} y=${dy} text-anchor=middle dominant-baseline=central font-size=9 fill="var(--mute)">${Math.floor(p.deg_in_sign)}°${p.retrograde ? "℞" : ""}</text>`; });
  svg.innerHTML = s;
}

["#wheel", "#aspectGrid", "#aspectTable"].forEach(sel => bindAspects(sel, () => LAST));
["#planetTable", "#wheel"].forEach(sel => $(sel).addEventListener("click", e => { const t = e.target.closest("[data-bid]"); if (t && LAST) bodyDialog(t.dataset.bid); }));
$("#dlgBody").addEventListener("click", e => { const t = e.target.closest("[data-aid]"); if (t && LAST) aspectDialog(LAST.chart, LAST.interp, t.dataset.aid); });
$("#natalInterp").addEventListener("click", e => { const a = e.target.closest("#plOpen,#plClose"); if (!a) return; e.preventDefault(); $$("#natalInterp details.pl").forEach(d => d.open = a.id === "plOpen"); });
$("#dlgClose").onclick = () => $("#dlg").close();
$("#wheelMode").onchange = () => { if (LAST) drawWheel(LAST.chart); try { localStorage.setItem("wheelMode", $("#wheelMode").value); } catch {} };
try { const m = localStorage.getItem("wheelMode"); if (m) $("#wheelMode").value = m; } catch {}

/* ---------------- salvataggio ---------------- */
async function loadSaved() {
  SAVED = await api("/api/charts");
  $("#savedSel").innerHTML = '<option value="">—</option>' + SAVED.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join("");
  const o = '<option value="">Tema nel modulo «Tema natale»</option>' + SAVED.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join("");
  $("#trChart").innerHTML = $("#srChart").innerHTML = o;
  $("#horoWho").innerHTML = '<option value="">Cielo generale</option>' + META.signs.map((s, i) => `<option value="s${i}">Segno: ${SIGNG[i]} ${esc(s)}</option>`).join("") + '<option value="c">Il tema natale corrente</option>' + SAVED.map(c => `<option value="c${c.id}">Tema: ${esc(c.name)}</option>`).join("");
}
$("#saveChart").onclick = () => run($("#natalForm"), async () => { const ci = chartInput($("#natalForm")); const cur = SAVED.find(c => c.id == $("#savedSel").value);
  await api("/api/charts", { chart: { ...ci, name: ci.name || "Senza nome" }, id: cur && cur.name === ci.name ? cur.id : null }); await loadSaved(); toast("Tema salvato"); });
$("#savedSel").onchange = e => { const c = SAVED.find(x => x.id == e.target.value); if (!c) return; const f = $("#natalForm"), i = c.input;
  f.name.value = i.name; f.date.value = `${String(i.year).padStart(4,"0")}-${String(i.month).padStart(2,"0")}-${String(i.day).padStart(2,"0")}`;
  f.time.value = `${String(i.hour).padStart(2,"0")}:${String(i.minute).padStart(2,"0")}:${String(Math.floor(i.second)).padStart(2,"0")}`; f.place.value = i.place; f.lat.value = i.lat; f.lon.value = i.lon;
  setTz(f.tz, i.tz || "Europe/Rome"); f.offset.value = i.utc_offset_hours ?? ""; f.house_system.value = i.house_system; f.zodiac.value = i.sidereal ? "sid" : "trop"; f.ayanamsa.value = i.ayanamsa;
  f.classList.toggle("sid", i.sidereal); f.requestSubmit(); };
$("#delChart").onclick = async () => { const id = $("#savedSel").value; if (!id || !confirm("Eliminare il tema salvato?")) return; await api("/api/charts/" + id, null, "DELETE"); await loadSaved(); };
const chartRef = sel => sel ? { chart_id: +sel } : { chart: chartInput($("#natalForm")) };
function fillNatalSelectors() { const pts = LAST ? LAST.chart.points.concat(LAST.chart.angles) : [];
  $("#srNatalPt").innerHTML = pts.map(p => `<option value="${esc(p.key)}">${esc(p.glyph)} ${esc(p.name)}</option>`).join(""); }

/* ---------------- cielo ---------------- */
const localNow = () => { const d = new Date(), p = n => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:00`; };
function nowSky() { $("#skyForm [name=dt]").value = localNow(); }
$("#skyNow").onclick = () => { nowSky(); $("#skyForm").requestSubmit(); };
const zodiacOf = v => ({ sidereal: v === "sid", ayanamsa: $("#ayaDefault").value });
$("#skyForm").addEventListener("submit", e => { e.preventDefault(); const f = e.target; run(f, async () => {
  const when = { datetime: f.dt.value.length === 16 ? f.dt.value + ":00" : f.dt.value, tz: f.tz.value }, z = zodiacOf(f.zodiac.value);
  const r = await api("/api/positions", { when, zodiac: z, heliocentric: f.helio.checked, bodies: META.default_bodies.concat(["mean_lilith", "ceres", "pallas", "juno", "vesta"]).filter(b => !f.helio.checked || META.bodies.find(x => x.key === b)) });
  $("#skyUtc").textContent = fmtIso(r.utc) + " · JD " + r.jd_ut.toFixed(5);
  $("#skyTable").innerHTML = "<tr><th></th><th>Corpo</th><th>Segno e grado</th><th class=n>Lat.</th><th class=n>Vel. °/g</th><th>Moto</th></tr>" + r.positions.map(p =>
    `<tr><td class=g>${esc(p.glyph)}</td><td>${esc(p.name)}</td><td>${fmtDeg(p.deg_in_sign)} <span class=g>${SIGNG[p.sign]}</span> ${esc(p.sign_name)}</td><td class=n>${p.lat.toFixed(3)}</td><td class=n>${p.speed.toFixed(4)}</td><td>${p.retrograde ? '<span class=R>retrogrado</span>' : "diretto"}</td></tr>`).join("");
  if (f.helio.checked) { $("#skyAspects").innerHTML = ""; return; }
  const a = await api("/api/active", { when, zodiac: z, bodies: META.default_bodies.slice(0, 10) });
  $("#skyAspects").innerHTML = "<tr><th>Aspetto</th><th class=n>Orbo</th><th>Stato</th><th>Esatto</th></tr>" + (a.aspects.map(x =>
    `<tr><td>${esc(bodyGlyph(x.a))} ${esc(x.glyph)} ${esc(bodyGlyph(x.b))} <small>${esc(x.aspect_name)}</small></td><td class=n>${fmtDeg(x.orb, false)}</td><td class="st-${esc(x.status)}">${esc(x.status || "")}</td><td>${x.exact && x.exact.length ? x.exact.map(t => fmtLocal(t.iso, f.tz.value)).join("<br>") : "—"}</td></tr>`).join("") || "<tr><td>Nessun aspetto in orbita</td></tr>");
}); });

/* ---------------- oroscopi ---------------- */
$("#horoForm").addEventListener("submit", e => { e.preventDefault(); const f = e.target; run(f, async () => {
  const who = f.who.value, body = { period: f.period.value, date: f.date.value, tz: tzNow(), zodiac: zodiacOf($("#natalForm [name=zodiac]").value) };
  if (who.startsWith("s")) body.sign = +who.slice(1);
  else if (who === "c") body.chart = chartInput($("#natalForm"));
  else if (who.startsWith("c")) body.chart_id = +who.slice(1);
  const r = await api("/api/horoscope", body), nm = { daily: "giornaliero", weekly: "settimanale", monthly: "mensile", yearly: "annuale" }[r.period];
  let h = `<p class=hint>Oroscopo ${nm}: dal ${esc(r.start)} al ${esc(r.end)}${r.sign_name ? " · " + esc(r.sign_name) : ""}</p>`;
  if (r.text.personal.length) h += "<h4>Per il tuo tema</h4>" + r.text.personal.map(t => `<p>${esc(t.text)} <span class=when>${t.exact.length ? "esatto: " + esc(t.exact.map(x => fmtLocal(x, body.tz)).join(", ")) : ""}</span></p>`).join("");
  if (r.text.positions.length) h += "<h4>Per il tuo segno</h4>" + r.text.positions.map(t => `<p>${esc(t)}</p>`).join("");
  h += "<h4>Il cielo del periodo</h4>" + (r.text.sky.map(t => `<p>${t.iso ? `<span class=when>${esc(fmtLocal(t.iso, body.tz))}</span> ` : ""}${esc(t.text)}</p>`).join("") || "<p>Nessun evento rilevante.</p>");
  $("#horoText").innerHTML = h + `<p class=hint>${esc(r.disclaimer)}</p>`;
  $("#horoEvents").innerHTML = "<tr><th>Quando</th><th>Evento</th></tr>" + r.events.map(x => `<tr><td class=n>${esc(fmtLocal(x.iso, body.tz))}</td><td>${esc(x.label)}</td></tr>`).join("");
}); });

/* ---------------- transiti ---------------- */
let TR = [];
$("#trForm").addEventListener("submit", e => { e.preventDefault(); const f = e.target; run(f, async () => {
  const set = f.set.value, base = META.default_bodies.slice(0, 10);
  const tb = set === "slow" ? ["jupiter", "saturn", "uranus", "neptune", "pluto"] : set === "all" ? base.filter(b => b !== "moon") : base;
  const r = await api("/api/transits", { ...chartRef(f.chart.value), range: { start: f.start.value, end: f.end.value, tz: tzNow() }, transit_bodies: tb, orbs: ORBS.transit, ref: { datetime: localNow(), tz: tzNow() } });
  TR = r; drawTimeline(); drawCalendar(); drawTrTable();
  toast(r.length + " transiti trovati");
}); });
$$(".viewsw button").forEach(b => b.onclick = () => { $$(".viewsw button").forEach(x => x.classList.toggle("on", x === b)); $("#trTimeline").classList.toggle("on", b.dataset.v === "timeline"); $("#trCalendar").classList.toggle("on", b.dataset.v === "calendar"); $("#trTable").classList.toggle("on", b.dataset.v === "table"); });
const jd2ms = jd => (jd - 2440587.5) * 864e5;
function trRange() { const f = $("#trForm"); return [Date.parse(f.start.value), Date.parse(f.end.value) + 864e5]; }
function timelineSvg(el, TR, t0, t1) {
  const W = Math.max(el.clientWidth, 600), rowH = 22, L = 190, items = TR.filter(t => (t.end_jd ?? 1e9) >= t0 / 864e5 + 2440587.5);
  if (!items.length) { el.innerHTML = "<p class=hint>Nessun transito nell'intervallo.</p>"; return; }
  const H = 36 + items.length * rowH, x = ms => L + (Math.min(Math.max(ms, t0), t1) - t0) / (t1 - t0) * (W - L - 10);
  let s = `<svg class=tl viewBox="0 0 ${W} ${H}" width=${W} height=${H}>`;
  const months = []; for (let d = new Date(t0); d <= t1; d = new Date(d.getFullYear(), d.getMonth() + 1, 1)) months.push(new Date(d.getFullYear(), d.getMonth(), 1));
  const step = Math.ceil(months.length / ((W - L) / 60)); months.filter(m => +m >= t0).forEach((m, i) => { const mx = x(+m); s += `<line x1=${mx} y1=26 x2=${mx} y2=${H} stroke="var(--line)"/>`; if (i % step === 0) s += `<text class=ax x=${mx + 3} y=18>${m.toLocaleDateString("it-IT", { month: "short", year: "2-digit" })}</text>`; });
  const nowx = x(Date.now()); s += `<line x1=${nowx} y1=22 x2=${nowx} y2=${H} stroke="var(--red)" stroke-dasharray="3 3"/>`;
  items.forEach((t, i) => { const y = 34 + i * rowH, a = x(t.start_jd != null ? jd2ms(t.start_jd) : t0), b = x(t.end_jd != null ? jd2ms(t.end_jd) : t1), col = t.nature === "armonico" ? "var(--blue)" : t.nature === "dinamico" ? "var(--red)" : "var(--green)";
    s += `<text x=4 y=${y + 4}>${esc(t.a_label)} ${esc(t.glyph)} ${esc(t.b_label)}</text><rect x=${a} y=${y - 6} width=${Math.max(3, b - a)} height=12 rx=3 fill="${col}" opacity=.35><title>${esc(t.aspect_name)}: ${esc(fmtIso(t.start))} → ${esc(fmtIso(t.end))}</title></rect>`;
    t.exact.forEach(ex => { const px = x(jd2ms(ex.jd)); s += `<path d="M${px} ${y - 8}l5 8-5 8-5-8z" fill="${col}"><title>Esatto: ${esc(fmtIso(ex.iso))}</title></path>`; }); });
  el.innerHTML = s + "</svg><p class=hint>Barra = permanenza in orbita · rombo = aspetto esatto · linea rossa = oggi.</p>";
}
function drawTimeline() { const [t0, t1] = trRange(); timelineSvg($("#trTimeline"), TR, t0, t1); }
/* calendario riusabile: `state.month` conserva il mese mostrato per ciascun contenitore */
function calendarView(el, TR, t0, state, tz) {
  if (!state.month) state.month = new Date(new Date(t0).getFullYear(), new Date(t0).getMonth(), 1);
  const cm = state.month, y = cm.getFullYear(), m = cm.getMonth(), first = new Date(y, m, 1), startDow = (first.getDay() + 6) % 7, days = new Date(y, m + 1, 0).getDate();
  const byDay = {}; TR.forEach(t => t.exact.forEach(ex => { const d = new Date(ex.iso); const k = d.getFullYear() + "-" + d.getMonth() + "-" + d.getDate(); (byDay[k] = byDay[k] || []).push({ t, ex }); }));
  let h = `<div class=calnav><button class=cp>‹</button><strong>${cm.toLocaleDateString("it-IT", { month: "long", year: "numeric" })}</strong><button class=cn>›</button></div><div class=cal>` + ["L","M","M","G","V","S","D"].map(d => `<div class=hd>${d}</div>`).join("");
  for (let i = 0; i < startDow; i++) h += "<div class='d out'></div>";
  for (let d = 1; d <= days; d++) { const ev = byDay[y + "-" + m + "-" + d] || [];
    h += `<div class=d><b>${d}</b>${ev.slice(0, 4).map(({ t, ex }) => `<span class="e ${esc(t.nature)}" title="${esc(t.a_label)} ${esc(t.aspect_name)} ${esc(t.b_label)} — ${esc(fmtLocal(ex.iso, tz))}">${esc(bodyGlyph(t.a))}${esc(t.glyph)}${esc(bodyGlyph(t.b))}</span>`).join("")}${ev.length > 4 ? `<span class=e>+${ev.length - 4}</span>` : ""}</div>`; }
  el.innerHTML = h + "</div><p class=hint>Sono mostrati i giorni in cui un transito è esatto (ora locale del fuso di visualizzazione).</p>";
  el.querySelector(".cp").onclick = () => { state.month = new Date(y, m - 1, 1); calendarView(el, TR, t0, state, tz); };
  el.querySelector(".cn").onclick = () => { state.month = new Date(y, m + 1, 1); calendarView(el, TR, t0, state, tz); };
}
const trCal = { month: null };
function drawCalendar() { calendarView($("#trCalendar"), TR, trRange()[0], trCal, tzNow()); }
function trTableHtml(TR) {
  return "<table class=tbl><tr><th>Transito</th><th>Ingresso in orbita</th><th>Esatto</th><th>Uscita</th><th>Durata</th><th>Stato</th></tr>" + TR.map(t =>
    `<tr title="${esc(t.text)}"><td class=${esc(t.nature)}>${esc(t.a_label)} ${esc(t.glyph)} ${esc(t.b_label)}<br><small>${esc(t.aspect_name)}</small></td><td class=n>${esc(fmtLocal(t.start, tzNow()))}</td><td class=n>${t.exact.map(x => esc(fmtLocal(x.iso, tzNow()))).join("<br>") || "—"}</td><td class=n>${esc(fmtLocal(t.end, tzNow()))}</td><td class=n>${dur(t.duration_days)}</td><td class="st-${esc(t.status)}">${esc(t.status)}${t.current_orb != null ? ` (${fmtDeg(t.current_orb, false)})` : ""}</td></tr>`).join("") + "</table>";
}
function drawTrTable() { $("#trTable").innerHTML = trTableHtml(TR); }
addEventListener("resize", () => { if (TR.length) drawTimeline(); });

/* ---------------- ricerca eventi ---------------- */
const srKinds = () => $$("#srForm [data-k]");
function srToggle() { const k = $("#srKind").value; srKinds().forEach(l => l.style.display = l.dataset.k.split(" ").includes(k) ? "" : "none"); }
$("#srKind").onchange = srToggle;
$("#srForm").addEventListener("submit", e => { e.preventDefault(); const f = e.target; run(f, async () => {
  const k = f.kind.value, range = { start: f.start.value, end: f.end.value, tz: tzNow() }, z = zodiacOf($("#natalForm [name=zodiac]").value), tz = tzNow();
  const out = $("#srOut"); let rows = "";
  const evTable = ev => "<table class=tbl><tr><th>Quando</th><th>Evento</th></tr>" + ev.map(x => `<tr><td class=n>${esc(fmtLocal(x.iso, tz))}</td><td>${esc(x.label)}</td></tr>`).join("") + "</table>";
  if (k === "ingress") { const ev = await api("/api/ingresses", { bodies: [f.a.value], range, zodiac: z, sign: f.sign.value === "" ? null : +f.sign.value }); out.innerHTML = ev.length ? evTable(ev) : "<p>Nessun ingresso trovato.</p>"; }
  else if (k === "sojourn") { const r = await api("/api/sojourns", { bodies: [f.a.value], range, zodiac: z });
    out.innerHTML = "<table class=tbl><tr><th>Segno</th><th>Entra</th><th>Esce</th><th>Durata</th></tr>" + r[f.a.value].map(s => `<tr><td>${SIGNG[s.sign]} ${esc(s.sign_name)}${s.entered_retrograde ? " ℞" : ""}</td><td class=n>${esc(fmtLocal(s.start, tz))}</td><td class=n>${esc(fmtLocal(s.end, tz))}</td><td class=n>${dur(s.duration_days)}</td></tr>`).join("") + "</table>"; }
  else if (k === "retro") { const r = await api("/api/retrogrades", { bodies: [f.a.value], range, zodiac: z });
    out.innerHTML = "<table class=tbl><tr><th>Inizio (stazione)</th><th>Fine (stazione)</th><th>Durata</th><th>Gradi</th></tr>" + r[f.a.value].map(s => `<tr><td class=n>${esc(fmtLocal(s.start, tz))}</td><td class=n>${esc(fmtLocal(s.end, tz))}</td><td class=n>${dur(s.duration_days)}</td><td>${fmtDeg(s.start_lon % 30, false)} → ${fmtDeg(s.end_lon % 30, false)}</td></tr>`).join("") + "</table>"; }
  else if (k === "lunation") { out.innerHTML = evTable(await api("/api/lunations", { bodies: [], range, zodiac: z })); }
  else if (k === "active") { const r = await api("/api/active", { when: { datetime: f.when.value.length === 16 ? f.when.value + ":00" : f.when.value, tz }, zodiac: z, orbs: ORBS.transit, ...(f.chart.value ? { chart_id: +f.chart.value } : {}) });
    out.innerHTML = `<p class=hint>Istante: ${esc(fmtIso(r.utc))}</p>` + aspectRows(r.aspects, tz); }
  else { const body = { a: f.a.value, aspects: f.aspect.value ? [f.aspect.value] : null, range, zodiac: z, orbs: ORBS.transit };
    if (k === "aspect") body.b = f.b.value; else { body.b = f.np.value; Object.assign(body, chartRef(f.chart.value)); }
    const r = await api("/api/aspects/search", body); out.innerHTML = r.length ? passRows(r, tz) : "<p>Nessun aspetto trovato nell'intervallo.</p>"; }
}); });
function passRows(r, tz) { return "<table class=tbl><tr><th>Aspetto</th><th>Ingresso in orbita</th><th>Esatto</th><th>Uscita</th><th>Durata</th><th>Fasi</th></tr>" + r.map(p =>
  `<tr><td class=${esc(p.nature)}>${esc(p.a_label)} ${esc(p.glyph)} ${esc(p.b_label)}<br><small>${esc(p.aspect_name)}, orbo ${p.orb}°</small></td><td class=n>${esc(fmtLocal(p.start, tz))}</td><td class=n>${p.exact.map(x => esc(fmtLocal(x.iso, tz))).join("<br>") || (p.closest ? "mai esatto<br><small>min. " + fmtDeg(p.closest.orb, false) + "</small>" : "—")}</td><td class=n>${esc(fmtLocal(p.end, tz))}</td><td class=n>${dur(p.duration_days)}</td><td>${p.phases.map(x => `<span class="st-${esc(x.state)}">${esc(x.state)}</span>`).join(" → ")}</td></tr>`).join("") + "</table>"; }
function aspectRows(a, tz) { return "<table class=tbl><tr><th>Aspetto</th><th>Orbo</th><th>Stato</th><th>Ingresso</th><th>Esatto</th><th>Uscita</th></tr>" + a.map(x =>
  `<tr><td class=${esc(x.nature || "")}>${esc(x.a_label)} ${esc(x.glyph)} ${esc(x.b_label)}</td><td class=n>${fmtDeg(x.orb, false)}</td><td class="st-${esc(x.status)}">${esc(x.status || "")}</td><td class=n>${esc(fmtLocal(x.start, tz))}</td><td class=n>${(x.exact || []).map(t => esc(fmtLocal(t.iso, tz))).join("<br>") || "—"}</td><td class=n>${esc(fmtLocal(x.end, tz))}</td></tr>`).join("") + "</table>"; }

/* ---------------- orbi ---------------- */
function renderOrbs() {
  $("#orbTable").innerHTML = "<tr><th>Aspetto</th><th>Tema natale °</th><th>Transiti °</th></tr>" + META.aspects.map(a =>
    `<tr><td>${esc(a.glyph)} ${esc(a.name)} (${a.angle}°)</td><td><input type=number step=.25 min=0 data-k=natal data-a="${esc(a.key)}" value="${ORBS.natal.aspect_orbs[a.key]}"></td><td><input type=number step=.25 min=0 data-k=transit data-a="${esc(a.key)}" value="${ORBS.transit.aspect_orbs[a.key]}"></td></tr>`).join("");
  $("#factorsJson").value = JSON.stringify({ natal: ORBS.natal.body_factors, transit: ORBS.transit.body_factors }, null, 1);
  $("#pairsJson").value = JSON.stringify({ natal: ORBS.natal.pair_overrides, transit: ORBS.transit.pair_overrides }, null, 1);
}
$("#saveOrbs").onclick = () => { try {
  $$("#orbTable input").forEach(i => ORBS[i.dataset.k].aspect_orbs[i.dataset.a] = +i.value);
  const f = JSON.parse($("#factorsJson").value), p = JSON.parse($("#pairsJson").value);
  ORBS.natal.body_factors = f.natal || {}; ORBS.transit.body_factors = f.transit || {}; ORBS.natal.pair_overrides = p.natal || {}; ORBS.transit.pair_overrides = p.transit || {};
  $("#orbMsg").textContent = ""; toast("Orbi applicati: usati dal prossimo calcolo"); } catch (e) { $("#orbMsg").textContent = "JSON non valido: " + e.message; } };
$("#resetOrbs").onclick = () => { ORBS.natal = structuredClone(META.orbs_natal); ORBS.transit = structuredClone(META.orbs_transit); renderOrbs(); };
$("#ayaDefault").onchange = e => { $("#ayaSel").value = e.target.value; };

srToggle();
/* API interna per i moduli aggiuntivi (compare.js): stesse funzioni, nessuna duplicazione */
window.AstroUI = { placementBody, $, $$, esc, api, run, toast, fmtDeg, fmtIso, fmtLocal, dur, bodyName, bodyGlyph, SIGNG, ELCOL, setTz,
  readingHtml, chartInput, tzNow, localNow, zodiacOf, timelineSvg, calendarView, trTableHtml, drawWheel, aspectDialog,
  get META() { return META; }, get SAVED() { return SAVED; }, get ORBS() { return ORBS; }, get TZLIST() { return TZLIST; },
  ready: (window.AstroAuth ? AstroAuth.ready : Promise.resolve()).then(init).catch(e => toast("Impossibile avviare: " + e.message)),
  LASTREQ };
}
