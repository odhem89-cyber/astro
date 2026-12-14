"use strict";
/* Vista di un confronto (ruota a più anelli, filtri, tabella, case incrociate, aspetti interni, interpretazione).
   Riutilizzata dalle schede Confronto, Rivoluzioni, Progressioni e Composito: `CompView.create(host)` ->
   { show(data, req), ST }. Nessun calcolo astronomico: mostra il risultato di /api/compare. */
window.CompView = (() => {
const U = AstroUI, { $: _$, esc, fmtDeg, SIGNG } = U;
const LET = "ABCD";
const ASPCOL = { conjunction: "#d9a400", opposition: "#8b2fc9", trine: "#2c6fd6", square: "#d6402b", sextile: "#1b9bb8", quincunx: "#6f8f1f",
  semisquare: "#e07b39", sesquisquare: "#b4577f", semisextile: "#8b919a", quintile: "#16a085", biquintile: "#5865d8" };
const chip = id => `<span class="chip c${LET.indexOf(id)}">${esc(id)}</span>`;
const stateTxt = a => a.applying === true ? "applicante" : a.applying === false ? "separante" : "—";
const G = s => document.querySelector(s);
const TEMPLATE = `
  <div class="cmpgrid">
    <div class="panel"><h3>Ruota <small data-r="wheelnote"></small></h3>
      <svg data-r="wheel" class="cmpWheel" viewBox="0 0 720 720" role="img" aria-label="Ruota di confronto a più anelli"></svg>
      <div class="ringlist" data-r="rings"></div></div>
    <div class="panel"><h3>Filtri <small>(valgono per tabella e linee della ruota)</small></h3>
      <div class="chips" data-r="types"></div>
      <div class="filters">
        <label>Pianeta <select data-r="body"></select></label>
        <label>Carta <select data-r="cfg"></select></label>
        <label>Coppia <select data-r="pair"></select></label>
        <label>Orbo massimo (°) <input data-r="maxorb" type="number" min="0" step="0.25" placeholder="nessun limite"></label>
        <label>Aspetti <select data-r="kind"><option value="all">Tutti</option><option value="major">Solo maggiori</option><option value="minor">Solo minori</option></select></label>
        <label class="chk"><input data-r="ang" type="checkbox" checked> Includi DC e IC</label>
        <label>Orientamento ruota <select data-r="orient"><option value="asc">Ascendente a sinistra</option><option value="fixed">Ariete a sinistra</option></select></label>
        <label>Case mostrate di <select data-r="houses"></select></label>
      </div>
      <p class="meta" data-r="count" style="text-align:left"></p>
      <p class="hint" data-r="basis"></p>
      <p class="hint">Clicca su un pianeta o su una linea della ruota per i dettagli.</p></div>
  </div>
  <div class="panel"><h3>Tabella degli aspetti tra le carte</h3><div class="scroll"><table class="tbl sortable" data-r="table"></table></div></div>
  <div class="cols" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr);margin-top:16px">
    <div class="panel"><h3>Case incrociate e angoli</h3><div data-r="overlay"></div></div>
    <div class="panel interp"><h3>Interpretazione <small>(testo generato separatamente dai calcoli)</small></h3><div data-r="interp"></div></div>
  </div>
  <div class="panel" style="margin-top:16px"><h3>Ogni carta: segni, case e aspetti interni</h3><div data-r="internal"></div></div>`;

function create(host) {
host.innerHTML = TEMPLATE;
const $ = s => s.startsWith("#") ? host.querySelector(`[data-r="${s.slice(1).replace(/^cmp/, "").toLowerCase()}"]`) : host.querySelector(s);
const ST = { data: null, req: null, types: new Set(), sort: { key: "orb", dir: 1 }, orient: "asc", housesOf: "", showAll: false };
/* ---------------- filtri e vista (unica fonte per tabella, linee e testo) ---------------- */
const SORT = { aspect: a => a.aspect_name, a: a => a.a_set + a.a_name, b: a => a.b_set + a.b_name, angle: a => a.angle, separation: a => a.separation,
  orb: a => a.orb, state: a => a.applying === true ? 0 : a.applying === false ? 1 : 2, nature: a => a.nature };
function view() {
  const D = ST.data, g = id => $(id).value, body = g("#cmpBody"), cfg = g("#cmpCfg"), pair = g("#cmpPair"), mo = g("#cmpMaxOrb"), kind = g("#cmpKind"), ang = $("#cmpAng").checked;
  const v = D.aspects.filter(a => ST.types.has(a.aspect) && (!body || a.a === body || a.b === body) && (!cfg || a.a_set === cfg || a.b_set === cfg) && (!pair || a.pair === pair)
    && (mo === "" || a.orb <= +mo) && (kind === "all" || (kind === "major") === a.major) && (ang || !(["dc", "ic"].includes(a.a) || ["dc", "ic"].includes(a.b))));
  const f = SORT[ST.sort.key], d = ST.sort.dir;
  return v.sort((x, y) => { const p = f(x), r = f(y); const c = typeof p === "string" ? p.localeCompare(r, "it") : p - r; return (c || x.orb - y.orb || (x.id < y.id ? -1 : 1)) * d; });
}
function setupFilters() {
  const D = ST.data, keys = new Map();
  D.configs.forEach(c => c.points.concat(c.angles).forEach(p => { if (!keys.has(p.key)) keys.set(p.key, `${p.glyph} ${p.name}`); }));
  $("#cmpBody").innerHTML = '<option value="">Tutti</option>' + [...keys].map(([k, n]) => `<option value="${esc(k)}">${esc(n)}</option>`).join("");
  $("#cmpCfg").innerHTML = '<option value="">Tutti</option>' + D.configs.map(c => `<option value="${c.id}">${c.id} — ${esc(c.label)}</option>`).join("");
  $("#cmpPair").innerHTML = '<option value="">Tutte</option>' + D.pairs.map(p => `<option value="${p.key}">${p.a} – ${p.b}</option>`).join("");
  const hc = D.configs.filter(c => c.has_houses);
  $("#cmpHouses").innerHTML = '<option value="">Nessuna</option>' + hc.map(c => `<option value="${c.id}">${c.id} — ${esc(c.label)}</option>`).join("");
  ST.housesOf = hc[0] ? hc[0].id : ""; $("#cmpHouses").value = ST.housesOf;
  $("#cmpBody").value = $("#cmpCfg").value = $("#cmpPair").value = $("#cmpMaxOrb").value = ""; $("#cmpKind").value = "all"; $("#cmpAng").checked = true;
  $("#cmpRings").innerHTML = D.configs.map((c, i) => `<div>${chip(c.id)} ${i === 0 ? "anello interno" : i === D.configs.length - 1 ? "anello esterno" : "anello " + (i + 1)} — <b>${esc(c.label)}</b> · ${esc(c.note || (c.time.utc.slice(0, 16).replace("T", " ") + " UTC"))}${c.has_houses ? " · " + esc(c.house_system_name) : " · senza case (nessun luogo)"}</div>`).join("");
  $("#cmpBasis").textContent = D.pairs.map(p => `${p.a}–${p.b}: ${p.applying_basis}`).join("  ");
}
["#cmpBody", "#cmpCfg", "#cmpPair", "#cmpMaxOrb", "#cmpKind", "#cmpAng"].forEach(s => $(s).addEventListener("input", () => ST.data && render()));
$("#cmpOrient").onchange = e => { ST.orient = e.target.value; ST.data && drawWheel(view()); };
$("#cmpHouses").onchange = e => { ST.housesOf = e.target.value; ST.data && drawWheel(view()); };

function render() {
  const v = view(), D = ST.data;
  $("#cmpCount").textContent = `${v.length} aspetti su ${D.aspects.length} — la tabella e le linee della ruota mostrano esattamente lo stesso insieme.`;
  const cnt = {}; D.aspects.forEach(a => cnt[a.aspect] = (cnt[a.aspect] || 0) + 1);
  $("#cmpTypes").innerHTML = U.META.aspects.map(a => `<button type="button" class="tchip ${ST.types.has(a.key) ? "" : "off"}" data-t="${esc(a.key)}"><span class="dot" style="background:${ASPCOL[a.key]}"></span>${esc(a.glyph)} ${esc(a.name)} <small>${cnt[a.key] || 0}</small></button>`).join("");
  drawTable(v); drawWheel(v); drawOverlay(); drawInterp(v); drawInternal();
}
$("#cmpTypes").addEventListener("click", e => { const b = e.target.closest("[data-t]"); if (!b) return; const k = b.dataset.t; ST.types.has(k) ? ST.types.delete(k) : ST.types.add(k); render(); });

/* ---------------- tabella ---------------- */
const cell = (a, s) => `${chip(a[s + "_set"])} <span class=g>${esc(a[s + "_glyph"])}</span> ${esc(a[s + "_name"])}<br><small>${esc(a[s + "_formatted"])}${a[s + "_retro"] ? " ℞" : ""}</small>`;
function drawTable(v) {
  const H = [["aspect", "Aspetto"], ["a", "Corpo 1"], ["b", "Corpo 2"], ["angle", "Angolo esatto"], ["separation", "Distanza effettiva"], ["orb", "Orbo"], ["state", "Stato"], ["nature", "Natura"]];
  $("#cmpTable").innerHTML = "<thead><tr>" + H.map(([k, n]) => `<th data-s="${k}" class="${ST.sort.key === k ? "s" : ""}" data-arrow="${ST.sort.dir > 0 ? " ▲" : " ▼"}">${n}</th>`).join("") + "</tr></thead><tbody>" +
    (v.map(a => `<tr class="cl" data-aid="${esc(a.id)}"><td><span class=dot style="background:${ASPCOL[a.aspect]}"></span> ${esc(a.glyph)} ${esc(a.aspect_name)}</td><td>${cell(a, "a")}</td><td>${cell(a, "b")}</td>
      <td class=n>${a.angle}°</td><td class=n>${fmtDeg(a.separation, false)}</td><td class=n>${fmtDeg(a.orb, false)}</td><td>${stateTxt(a)}</td><td class="${esc(a.nature)}">${esc(a.nature)}</td></tr>`).join("") || "<tr><td colspan=8>Nessun aspetto con i filtri attuali.</td></tr>") + "</tbody>";
}
$("#cmpTable").addEventListener("click", e => {
  const th = e.target.closest("th[data-s]"); if (th) { const k = th.dataset.s; ST.sort = { key: k, dir: ST.sort.key === k ? -ST.sort.dir : 1 }; render(); return; }
  const tr = e.target.closest("tr[data-aid]"); if (tr) aspectDialog(tr.dataset.aid);
});

/* ---------------- ruota a più anelli ---------------- */
function spread(items, minDeg) {
  const a = items.map(p => ({ p, d: p.lon })).sort((x, y) => x.d - y.d), n = a.length;
  for (let it = 0; it < 300 && n > 1; it++) { let moved = false;
    for (let k = 0; k < n; k++) { const nx = a[(k + 1) % n], gap = (((nx.d - a[k].d) % 360) + 360) % 360;
      if (gap < minDeg) { const push = (minDeg - gap) / 2 + 0.01; a[k].d -= push; nx.d += push; moved = true; } }
    if (!moved) break; }
  return a;
}
function drawWheel(v) {
  const D = ST.data, cfgs = D.configs, n = cfgs.length, CX = 360, CY = 360, RZ_OUT = 334, RZ_IN = 298, RING_TOP = 292, R_LINES = 152, RING_BOT = R_LINES + 24, bw = (RING_TOP - RING_BOT) / n;
  const ref = ST.orient === "asc" ? cfgs.find(c => c.has_houses) : null, asc = ref ? ref.houses.asc : 0;
  $("#cmpWheelNote").textContent = ref ? `Ascendente di ${ref.id} a sinistra` : "Ariete a sinistra";
  const ang = lon => (180 + (lon - asc)) * Math.PI / 180, pt = (lon, r) => [CX + r * Math.cos(ang(lon)), CY - r * Math.sin(ang(lon))];
  const arc = (a, b, r1, r2) => { const [x1, y1] = pt(a, r2), [x2, y2] = pt(b, r2), [x3, y3] = pt(b, r1), [x4, y4] = pt(a, r1); return `M${x1} ${y1}A${r2} ${r2} 0 0 0 ${x2} ${y2}L${x3} ${y3}A${r1} ${r1} 0 0 1 ${x4} ${y4}Z`; };
  let s = `<circle cx=${CX} cy=${CY} r=${RZ_OUT} fill="var(--paper)" stroke="var(--ink)"/>`;
  for (let i = 0; i < 12; i++) { const [gx, gy] = pt(i * 30 + 15, (RZ_OUT + RZ_IN) / 2);
    s += `<path d="${arc(i * 30, i * 30 + 30, RZ_IN, RZ_OUT)}" fill="${U.ELCOL[i % 4]}" fill-opacity=".16" stroke="var(--line)"/><text x=${gx} y=${gy} text-anchor=middle dominant-baseline=central font-size=20 fill="${U.ELCOL[i % 4]}">${SIGNG[i]}</text>`; }
  for (let i = n - 1; i >= 0; i--) s += `<circle cx=${CX} cy=${CY} r=${RING_BOT + (i + 1) * bw} fill="color-mix(in srgb, var(--c${i}) 9%, var(--paper))" stroke="var(--line)"/>`;
  s += `<circle cx=${CX} cy=${CY} r=${RING_BOT} fill="var(--paper)" stroke="var(--ink)"/><circle cx=${CX} cy=${CY} r=${R_LINES} fill="none" stroke="var(--line)"/>`;
  for (let d = 0; d < 360; d += 5) { const [x1, y1] = pt(d, RZ_IN), [x2, y2] = pt(d, RZ_IN - (d % 10 ? 4 : 8)); s += `<line x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke="var(--mute)" stroke-width=.6 />`; }
  const hc = cfgs.find(c => c.id === ST.housesOf && c.has_houses);
  if (hc) { const cu = hc.houses.cusps;
    cu.forEach((x, i) => { const [x1, y1] = pt(x, R_LINES), [x2, y2] = pt(x, RING_TOP), m = i % 3 === 0; s += `<line x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke="${m ? "var(--ink)" : "var(--mute)"}" stroke-width=${m ? 1.4 : .6} opacity=${m ? .8 : .55} />`;
      const nx = cu[(i + 1) % 12], mid = x + (((nx - x) % 360 + 360) % 360) / 2, [tx, ty] = pt(mid, R_LINES + 12); s += `<text x=${tx} y=${ty} text-anchor=middle dominant-baseline=central font-size=10 fill="var(--mute)">${i + 1}</text>`; });
    [["AC", hc.houses.asc], ["DC", (hc.houses.asc + 180) % 360], ["MC", hc.houses.mc], ["IC", (hc.houses.mc + 180) % 360]].forEach(([nm, l]) => { const [x, y] = pt(l, RZ_OUT + 13); s += `<text x=${x} y=${y} text-anchor=middle dominant-baseline=central font-size=11 font-weight=700 fill="var(--red)">${nm}</text>`; }); }
  // linee degli aspetti (le stesse righe della tabella)
  const inv = new Set(); let lines = "";
  v.forEach(a => { inv.add(a.a_ref); inv.add(a.b_ref); const [x1, y1] = pt(a.a_lon, R_LINES), [x2, y2] = pt(a.b_lon, R_LINES), col = ASPCOL[a.aspect],
      op = (.35 + .6 * Math.max(0, 1 - a.orb / a.orb_allowed)).toFixed(2);
    lines += `<g class="al" data-aid="${esc(a.id)}"><line x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke=transparent stroke-width=12 /><line class=aln x1=${x1} y1=${y1} x2=${x2} y2=${y2} stroke="${col}" stroke-width=${a.major ? 2.2 : 1.4} opacity=${op} ${a.major ? "" : 'stroke-dasharray="5 4"'}><title>${esc(a.a_name)} (${a.a_set}) ${esc(a.glyph)} ${esc(a.b_name)} (${a.b_set}) — ${esc(a.aspect_name)}, orbo ${a.orb.toFixed(2)}°</title></line></g>`; });
  s += lines;
  // pianeti sugli anelli
  cfgs.forEach((c, i) => { const rin = RING_BOT + i * bw, rout = rin + bw, rg = bw >= 50 ? rin + bw * .62 : rin + bw * .5, rd = rin + bw * .22, fs = bw >= 50 ? 17 : bw >= 35 ? 14 : 12,
      pts = c.points.concat(c.angles.filter(p => p.key === "asc" || p.key === "mc")), min = Math.min(11, (fs * 1.25 / rg) * 57.3);
    spread(pts, min).forEach(({ p, d }) => { const [gx, gy] = pt(d, rg), [t1x, t1y] = pt(p.lon, rout), [t2x, t2y] = pt(p.lon, rout - 6), [dx, dy] = pt(d, rd), on = inv.has(p.ref);
      s += `<g class="pl" data-ref="${esc(p.ref)}"><title>${esc(p.name)} di ${esc(c.label)} (${c.id}) — ${esc(p.formatted)}${p.house ? ", casa " + p.house : ""}</title><circle class=hit cx=${gx} cy=${gy} r=${fs * .62} fill=transparent />
        <line x1=${t1x} y1=${t1y} x2=${t2x} y2=${t2y} stroke="var(--c${i})" stroke-width=2 /><text x=${gx} y=${gy} text-anchor=middle dominant-baseline=central font-size=${fs} fill="${on ? "var(--ink)" : "var(--mute)"}" font-weight=${on ? 700 : 400}>${esc(p.glyph)}</text>
        ${bw >= 50 ? `<text x=${dx} y=${dy} text-anchor=middle dominant-baseline=central font-size=9 fill="var(--mute)">${Math.floor(p.deg_in_sign)}°${p.retrograde && !/node/.test(p.key) ? "℞" : ""}</text>` : ""}</g>`;
      const [px, py] = pt(p.lon, R_LINES); s += `<circle cx=${px} cy=${py} r=${on ? 3 : 1.6} fill="var(--c${i})" />`; }); });
  $("#cmpWheel").innerHTML = s;
}
$("#cmpWheel").addEventListener("click", e => { const g = e.target.closest("[data-aid]"); if (g) return aspectDialog(g.dataset.aid); const p = e.target.closest("[data-ref]"); if (p) planetDialog(p.dataset.ref); });

/* ---------------- finestre di dettaglio ---------------- */
const dlg = G("#dlg"); G("#dlgClose").onclick = () => dlg.close(); dlg.onclick = e => { if (e.target === dlg) dlg.close(); };

const open = html => { G("#dlgBody").innerHTML = `<div class=dlg>${html}</div>`; G("#dlgBody").onclick = e => { const r = e.target.closest("[data-aid]"); if (r) aspectDialog(r.dataset.aid); }; if (!dlg.open) dlg.showModal(); };
const cfgOf = id => ST.data.configs.find(c => c.id === id), ptOf = ref => { const c = cfgOf(ref.split(":")[0]); return c.points.concat(c.angles).find(p => p.ref === ref); };
function ptDl(p, c) { return `<dl><dt>Tema</dt><dd>${chip(c.id)} ${esc(c.label)}</dd><dt>Posizione</dt><dd>${esc(p.formatted)}${p.retrograde && !/node/.test(p.key) ? " ℞" : ""} (longitudine ${p.lon.toFixed(4)}°)</dd>
  <dt>Elemento · modalità</dt><dd>${esc(p.element)} · ${esc(p.modality)}</dd><dt>Casa nel proprio tema</dt><dd>${p.house ?? "—"}</dd>${p.speed != null ? `<dt>Velocità</dt><dd>${p.speed.toFixed(4)}°/giorno</dd>` : ""}</dl>`; }
function aspectDialog(id) {
  const a = ST.data.aspects.find(x => x.id === id); if (!a) return; const I = ST.data.interpretation && ST.data.interpretation.aspects[id], A = cfgOf(a.a_set), B = cfgOf(a.b_set), pa = ptOf(a.a_ref), pb = ptOf(a.b_ref);
  const pair = ST.data.pairs.find(p => p.key === a.pair);
  open(`<h3>${chip(a.a_set)} ${esc(a.a_glyph)} ${esc(a.a_name)} ${esc(a.glyph)} ${esc(a.aspect_name)} ${chip(a.b_set)} ${esc(a.b_glyph)} ${esc(a.b_name)}</h3>
   <dl><dt>Angolo esatto</dt><dd>${a.angle}°</dd><dt>Distanza effettiva</dt><dd>${fmtDeg(a.separation)} (${a.separation.toFixed(4)}°)</dd><dt>Orbo</dt><dd>${fmtDeg(a.orb)} su ${a.orb_allowed.toFixed(2)}° ammessi</dd>
   <dt>Stato</dt><dd>${stateTxt(a)} <small>${esc(pair.applying_basis)}</small></dd><dt>Natura</dt><dd class="${esc(a.nature)}">${esc(a.nature)} · ${a.major ? "aspetto maggiore" : "aspetto minore"}</dd></dl>
   <div class=sub>Primo corpo</div>${ptDl(pa, A)}${a.a_house_in_other ? `<p class=hint>Cade nella casa ${a.a_house_in_other} del tema ${esc(B.label)} (${esc(B.house_system_name)}).</p>` : ""}
   <div class=sub>Secondo corpo</div>${ptDl(pb, B)}${a.b_house_in_other ? `<p class=hint>Cade nella casa ${a.b_house_in_other} del tema ${esc(A.label)} (${esc(A.house_system_name)}).</p>` : ""}
   ${I ? `${AstroUI.readingHtml(I)}<div class=sub>Spiegazione</div><div class=tx><p><b>${esc(I.lead)}</b></p><p>${esc(I.general)}</p><p>${esc(I.planets)}</p><p>${esc(I.signs)}</p>${I.houses ? `<p>${esc(I.houses)}</p>` : ""}${I.pair_note ? `<p>${esc(I.pair_note)}</p>` : ""}<p>${esc(I.dynamics)}</p><p class=hint>Precisione: ${esc(I.precision)}. ${esc(ST.data.interpretation.disclaimer)}</p></div>` : ""}`);
}
function planetDialog(ref) {
  const p = ptOf(ref), c = cfgOf(ref.split(":")[0]), asp = ST.data.aspects.filter(a => a.a_ref === ref || a.b_ref === ref).sort((x, y) => x.orb - y.orb), inH = [];
  ST.data.pairs.forEach(pr => [pr.overlay_a_in_b, pr.overlay_b_in_a].forEach(o => { if (o && o.from === c.id) { const r = o.planets.concat(o.angles).find(x => x.ref === ref); if (r) inH.push(`casa ${r.house} di ${cfgOf(o.into).label} (${o.into}, ${esc(o.system_name)})`); } }));
  const PL = ST.data.interpretation && (ST.data.interpretation.placements || {})[c.id], P = PL && PL.find(x => x.key === p.key), CH = (ST.data.interpretation && (ST.data.interpretation.cross_houses || {})[ref]) || [];
  open(`<h3>${chip(c.id)} ${esc(p.glyph)} ${esc(p.name)}</h3>${ptDl(p, c)}${inH.length ? `<p>Nelle altre configurazioni cade in: ${inH.join("; ")}.</p>` : ""}
   ${CH.length ? `<div class=sub>Nelle case degli altri temi: che cosa significa</div>${CH.map(x => `<div class=tx><p><b>${chip(x.into)} ${esc(x.into_label)} — casa ${x.house}</b></p>${x.text.map(t => `<p>${esc(t)}</p>`).join("")}</div>`).join("")}` : ""}
   ${P ? `<h4 class=plh>Interpretazione: ${esc(P.title)}</h4>${AstroUI.placementBody(P)}` : ""}
   <div class=sub>Aspetti con questo corpo (${asp.length})</div><table class="tbl small">${asp.map(a => { const o = a.a_ref === ref ? "b" : "a"; return `<tr class="cl" data-aid="${esc(a.id)}"><td><span class=dot style="background:${ASPCOL[a.aspect]}"></span> ${esc(a.glyph)} ${esc(a.aspect_name)}</td><td>${chip(a[o + "_set"])} ${esc(a[o + "_glyph"])} ${esc(a[o + "_name"])}</td><td class=n>${fmtDeg(a.orb, false)}</td></tr>`; }).join("") || "<tr><td>Nessun aspetto entro gli orbi.</td></tr>"}</table>`);
}

/* ---------------- case incrociate e angoli ---------------- */
function drawOverlay() {
  const D = ST.data; let h = "";
  D.pairs.forEach(pr => [["a_in_b", pr.overlay_a_in_b], ["b_in_a", pr.overlay_b_in_a]].forEach(([k, o]) => {
    const from = k === "a_in_b" ? pr.a : pr.b, into = k === "a_in_b" ? pr.b : pr.a;
    h += `<div class=sub>${chip(from)} ${esc(cfgOf(from).label)} nelle case di ${chip(into)} ${esc(cfgOf(into).label)}${o ? ` <small>(${esc(o.system_name)})</small>` : ""}</div>`;
    if (!o) { h += `<p class=hint>«${esc(cfgOf(into).label)}» non ha le case (nessun luogo indicato).</p>`; return; }
    h += `<div class=hgrid>` + Object.entries(o.by_house).map(([n, refs]) => `<div class=hcell title="Casa ${n}"><b>${n}</b>${refs.map(r => { const p = ptOf(r); return `<span title="${esc(p.name)}">${esc(p.glyph)}</span>`; }).join("") || "<small>—</small>"}</div>`).join("") + "</div>";
    h += `<p class=hint>${o.angles.map(x => `<span title="${esc(x.name)}">${esc(x.glyph || x.key.toUpperCase())}</span> → ${x.house}`).join(" · ")}</p>`; }));
  const ang = D.pairs.filter(p => p.angles);
  if (ang.length) h += `<div class=sub>Sovrapposizione degli angoli</div><table class="tbl small"><tr><th>Coppia</th><th class=n>AC–AC</th><th class=n>MC–MC</th><th>AC nell'altro tema</th><th>MC nell'altro tema</th></tr>` + ang.map(p => `<tr><td>${chip(p.a)} – ${chip(p.b)}</td><td class=n>${fmtDeg(p.angles.asc_asc, false)}</td><td class=n>${fmtDeg(p.angles.mc_mc, false)}</td><td>${p.a} in casa ${p.angles.asc_of_a_in_b} di ${p.b}; ${p.b} in casa ${p.angles.asc_of_b_in_a} di ${p.a}</td><td>${p.a} in casa ${p.angles.mc_of_a_in_b} di ${p.b}; ${p.b} in casa ${p.angles.mc_of_b_in_a} di ${p.a}</td></tr>`).join("") + "</table>";
  $("#cmpOverlay").innerHTML = h || "<p class=hint>Le case sono disponibili solo per configurazioni con un luogo.</p>";
}

/* ---------------- ogni carta: segni, case e aspetti interni ---------------- */
function drawInternal() {
  const D = ST.data, ptName = (c, k) => { const p = c.points.concat(c.angles).find(x => x.key === k); return p ? `${p.glyph} ${p.name}` : k; };
  $("#cmpInternal").innerHTML = D.configs.map(c => {
    const dist = c.distribution || {}, sg = Object.entries(dist.signs || {}).filter(([, v]) => v.length), hs = Object.entries(dist.houses || {}).filter(([, v]) => v.length);
    const g = k => { const p = c.points.find(x => x.key === k); return p ? p.glyph : k; };
    return `<div class=sub>${chip(c.id)} ${esc(c.label)} <small>${esc(c.note || "")}</small></div>
      <p class=hint><b>Segni:</b> ${sg.map(([s, v]) => `${esc(s)} ${v.map(g).join("")}`).join(" · ") || "—"}</p>
      <p class=hint><b>Case:</b> ${c.has_houses ? hs.map(([h, v]) => `${h}: ${v.map(g).join("")}`).join(" · ") || "—" : "non disponibili (nessun luogo)"}${c.has_houses ? ` <span>(${esc(c.house_system_name)})</span>` : ""}</p>
      <details><summary>${(c.aspects || []).length} aspetti interni (pianeti e angoli di ${esc(c.label)})</summary><div class=scroll><table class="tbl small"><tr><th>Aspetto</th><th>Corpo 1</th><th>Corpo 2</th><th class=n>Orbo</th><th>Natura</th></tr>${(c.aspects || []).map(a => `<tr><td><span class=dot style="background:${ASPCOL[a.aspect]}"></span> ${esc(a.glyph)} ${esc(a.aspect_name)}</td><td>${esc(ptName(c, a.a))}</td><td>${esc(ptName(c, a.b))}</td><td class=n>${fmtDeg(a.orb, false)}</td><td class="${esc(a.nature)}">${esc(a.nature)}</td></tr>`).join("")}</table></div></details>`;
  }).join("");
}

/* ---------------- interpretazione ---------------- */

function drawInterp(v) {
  const I = ST.data.interpretation, el = $("#cmpInterp"); if (!I) { el.innerHTML = ""; return; }
  const list = ST.showAll ? v : v.slice(0, 12);
  el.innerHTML = I.summary.map(t => `<p>${esc(t)}</p>`).join("") + `<h4>Aspetti (dal più preciso)</h4>` + (list.map(a => { const t = I.aspects[a.id]; return `<details><summary>${chip(a.a_set)} ${esc(a.a_glyph)} ${esc(a.a_name)} ${esc(a.glyph)} ${chip(a.b_set)} ${esc(a.b_glyph)} ${esc(a.b_name)} <small>— ${esc(a.aspect_name)}, orbo ${a.orb.toFixed(2)}°</small></summary>
    <p>${esc(t.lead)}</p>${(t.reading || []).map(x => `<p><b>${esc(x)}</b></p>`).join("")}<p>${esc(t.general)}</p><p>${esc(t.planets)}</p><p>${esc(t.signs)}</p>${t.houses ? `<p>${esc(t.houses)}</p>` : ""}${t.pair_note ? `<p>${esc(t.pair_note)}</p>` : ""}<p>${esc(t.dynamics)}</p></details>`; }).join("") || "<p>Nessun aspetto con i filtri attuali.</p>") +
    (v.length > 12 ? `<p><button type="button" data-r="more">${ST.showAll ? "Mostra solo i primi 12" : `Mostra tutti (${v.length})`}</button></p>` : "") + `<p class=hint>${esc(I.disclaimer)}</p>`;
  const b = $("#cmpMore"); if (b) b.onclick = () => { ST.showAll = !ST.showAll; drawInterp(view()); };
}


function show(data, req, keep) {            // keep = true: aggiornamento (es. spostamento nel tempo) senza perdere filtri e vista
  const saved = keep ? { f: ["#cmpBody", "#cmpCfg", "#cmpPair", "#cmpMaxOrb", "#cmpKind", "#cmpOrient"].map(s => [s, $(s).value]), ang: $("#cmpAng").checked, types: new Set(ST.types), houses: ST.housesOf } : null;
  ST.data = data; ST.req = req; ST.types = new Set(U.META.aspects.map(a => a.key)); ST.showAll = false;
  setupFilters();
  if (saved) {
    saved.f.forEach(([s, v]) => { const el = $(s); if ([...el.options || []].some(o => o.value === v) || el.tagName === "INPUT") el.value = v; });
    $("#cmpAng").checked = saved.ang; ST.types = saved.types; ST.orient = $("#cmpOrient").value;
    if ([...$("#cmpHouses").options].some(o => o.value === saved.houses)) { ST.housesOf = saved.houses; $("#cmpHouses").value = saved.houses; }
  }
  render();
}
return { show, ST, view, aspectDialog, planetDialog };
}
return { create, ASPCOL, chip };
})();
