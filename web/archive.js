"use strict";
/* Archivio personale: salva i parametri dell'ultima elaborazione, elenca, elimina, esporta, cancella i dati. */
AstroUI.ready.then(() => {
  const { $, esc, api, run, toast } = AstroUI;
  const KINDS = [
    ["synastry", "Sinastria / confronto", "/api/compare"],
    ["progression", "Progressioni (eventi)", "/api/progressions/events"],
    ["composite", "Tema composito / Davison", "/api/composite"],
    ["return", "Rivoluzioni (elenco)", "/api/returns"],
    ["search", "Ricerca di aspetti", "/api/aspects/search"],
  ];
  const label = k => (KINDS.find(x => x[0] === k) || [k, k])[1];
  $("#arcKind").innerHTML = KINDS.map(([k, l]) => `<option value="${k}">${l}</option>`).join("");

  async function refresh() {
    const rows = await api("/api/items");
    $("#arcList").innerHTML = rows.length ? `<table class="tbl"><tr><th>Nome</th><th>Tipo</th><th>Data</th><th></th></tr>` +
      rows.map(r => `<tr><td>${esc(r.name)}</td><td>${esc(label(r.kind))}</td><td>${esc(r.created_at.slice(0, 10))}</td>
        <td><button type="button" data-del="${r.id}" class="ghost" title="Elimina">✕</button></td></tr>`).join("") + "</table>"
      : '<p class="hint">Nessuna elaborazione salvata.</p>';
  }
  $("#arcSave").onclick = () => run($("#archivePanel"), async () => {
    const kind = $("#arcKind").value, path = KINDS.find(x => x[0] === kind)[2], body = AstroUI.LASTREQ[path];
    if (!body) { $("#arcMsg").textContent = "Esegui prima un'elaborazione di questo tipo."; return; }
    await api("/api/items", { kind, name: $("#arcName").value || label(kind), data: { endpoint: path, request: body } });
    $("#arcName").value = ""; $("#arcMsg").textContent = "Salvato."; await refresh();
  });
  $("#arcList").addEventListener("click", e => {
    const b = e.target.closest("[data-del]"); if (!b) return;
    run($("#archivePanel"), async () => { await api("/api/items/" + b.dataset.del, null, "DELETE"); await refresh(); });
  });
  $("#arcExport").onclick = () => run($("#archivePanel"), async () => {
    const data = await api("/api/account/export");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    a.download = "astro-i-miei-dati.json"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  $("#arcWipe").onclick = () => run($("#archivePanel"), async () => {
    if (!confirm("Eliminare TUTTI i tuoi temi, archivi e preferenze? L'operazione è irreversibile.")) return;
    await api("/api/account/data", null, "DELETE"); toast("Dati eliminati."); location.reload();
  });
  refresh().catch(() => {});
});
