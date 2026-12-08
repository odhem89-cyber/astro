/* Avviso «server in risveglio»: sul piano gratuito il server si addormenta dopo 15 minuti
   di inattività e la prima richiesta può impiegare 30-60 secondi. Se una richiesta all'API
   resta senza risposta per più di 4 secondi, mostra un messaggio fino all'arrivo della risposta. */
(function () {
  const base = ((window.ASTRO_CONFIG || {}).apiBase || "").replace(/\/$/, "");
  if (!base) return;                         // stessa origine (app locale): niente da segnalare
  const orig = window.fetch.bind(window);
  let pending = 0, timer = null, box = null;
  function show() {
    if (box || !pending) return;
    box = document.createElement("div");
    box.id = "wakeNotice"; box.setAttribute("role", "status");
    box.innerHTML = "<b>Il server si sta svegliando…</b> Dopo un po' di inattività la prima richiesta può richiedere 30-60 secondi. Resta su questa pagina: poi sarà veloce.";
    document.body.appendChild(box);
  }
  function done() {
    if (--pending > 0) return;
    pending = 0; clearTimeout(timer); timer = null;
    if (box) { box.remove(); box = null; }
  }
  window.fetch = function (input, init) {
    const url = typeof input === "string" ? input : (input && input.url) || "";
    if (url.indexOf(base) !== 0) return orig(input, init);
    pending++;
    if (!timer) timer = setTimeout(show, 4000);
    return orig(input, init).finally(done);
  };
})();
