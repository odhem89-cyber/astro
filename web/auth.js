"use strict";
/* Accesso con Google (Supabase Auth). Nessun segreto qui: l'URL del progetto e la chiave «anon» sono pubblici
   e arrivano da /api/config. Gli unici permessi richiesti a Google sono: openid, email, profilo base. */
(() => {
  const $ = s => document.querySelector(s);
  let client = null, session = null, cfg = { auth: "off" };
  const MSG = {
    access_denied: "Accesso annullato o negato. Per usare Astro devi consentire l'accesso con Google.",
    server_error: "Il servizio di accesso ha avuto un problema. Riprova tra poco.",
    temporarily_unavailable: "Il servizio di accesso non è al momento disponibile. Riprova tra poco.",
  };

  function showLogin(message) {
    const box = $("#loginGate"); if (!box) return;
    $("#loginMsg").textContent = message || "";
    box.hidden = false; document.body.classList.add("locked");
  }
  function hideLogin() { const b = $("#loginGate"); if (b) b.hidden = true; document.body.classList.remove("locked"); }

  function urlError() {
    const q = new URLSearchParams(location.search), h = new URLSearchParams(location.hash.replace(/^#/, ""));
    const code = q.get("error_code") || q.get("error") || h.get("error_code") || h.get("error");
    if (!code) return "";
    const desc = q.get("error_description") || h.get("error_description") || "";
    history.replaceState(null, "", location.pathname);              // toglie l'errore dall'indirizzo
    return MSG[q.get("error") || h.get("error")] || ("Accesso non riuscito" + (desc ? ": " + desc.replace(/\+/g, " ").slice(0, 160) : "."));
  }

  async function signIn() {
    $("#loginMsg").textContent = "";
    const { error } = await client.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: location.origin + "/", queryParams: { prompt: "select_account" } },
    });
    if (error) $("#loginMsg").textContent = "Impossibile avviare l'accesso: " + error.message;
  }
  async function signOut(message) {
    try { if (client) await client.auth.signOut(); } catch { /* sessione già invalida */ }
    session = null; showLogin(message || "Sei uscito dall'account.");
  }

  function paintUser() {
    const u = session?.user, chip = $("#userChip");
    if (!chip) return;
    chip.hidden = !u;
    if (u) {
      const m = u.user_metadata || {};
      $("#userName").textContent = m.full_name || m.name || u.email || "";
      $("#userName").title = u.email || "";
    }
  }

  const ready = (async () => {
    const sc = window.ASTRO_CONFIG || {};
    if (sc.supabaseUrl) cfg = { auth: "supabase", supabase_url: sc.supabaseUrl, supabase_anon_key: sc.supabaseAnonKey, source_url: sc.sourceUrl || "" };
    else try { cfg = await (await fetch((sc.apiBase || "") + "/api/config")).json(); } catch { cfg = { auth: "off" }; }
    if (cfg.auth !== "supabase") { paintFooter(); return; }
    if (!window.supabase) { showLogin("Impossibile caricare il modulo di accesso."); return new Promise(() => {}); }
    client = window.supabase.createClient(cfg.supabase_url, cfg.supabase_anon_key,
      { auth: { flowType: "pkce", persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } });
    const err = urlError();
    const { data } = await client.auth.getSession();
    session = data.session;
    client.auth.onAuthStateChange((ev, s) => {
      session = s; paintUser();
      if (ev === "SIGNED_OUT") showLogin("Sessione terminata.");
    });
    paintFooter();
    if (!session) {
      showLogin(err);
      $("#loginBtn").onclick = signIn;
      return new Promise(() => {});                                  // l'app parte solo dopo l'accesso
    }
    hideLogin(); paintUser();
  })();

  function paintFooter() {
    const f = $("#legalLinks"); if (!f) return;
    if (cfg.source_url) f.innerHTML = `Software libero (AGPL‑3.0) · <a href="${cfg.source_url}" target="_blank" rel="noopener">codice sorgente</a> · Swiss Ephemeris © Astrodienst AG`;
    else f.textContent = "Software libero (AGPL‑3.0) · Swiss Ephemeris © Astrodienst AG";
  }

  document.addEventListener("click", e => {
    if (e.target.closest("#logoutBtn")) signOut();
  });

  window.AstroAuth = {
    ready,
    get enabled() { return cfg.auth === "supabase"; },
    async token() {
      if (!client) return null;
      const { data } = await client.auth.getSession();        // rinnova il token se in scadenza
      session = data.session; return session?.access_token || null;
    },
    expired() { return signOut("Sessione scaduta: accedi di nuovo."); },
  };
})();
