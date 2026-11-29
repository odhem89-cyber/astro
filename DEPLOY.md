# Pubblicazione di Astro — guida operativa

Architettura: **Firebase Hosting** (`astroapp.web.app`, sito statico gratuito) → chiamate HTTPS a **Cloud Run** (contenitore Docker con FastAPI + Swiss Ephemeris) → **Supabase** (login Google + PostgreSQL).
Il browser fa il login con Google tramite Supabase e invia il token a `/api/*`; il backend lo verifica e usa `sub` come identità dell'utente.

## 0. Sviluppo locale (nessun account necessario)
```
pip install -r requirements.txt
python -m uvicorn api.main:app --reload      # ASTRO_AUTH=off: nessun login, SQLite in data/
python -m pytest -q                          # 214 test (incluso PostgreSQL locale, se installato)
```
Il tuo `data/astro.sqlite3` esistente funziona senza modifiche (viene solo aggiunta la colonna `user_id`, valore `local`).

## 1. Account da creare (li crei tu)
1. **GitHub**: repository `astro` (pubblico: licenza AGPL). Imposta `ASTRO_SOURCE_URL` con il suo indirizzo.
2. **Google Cloud**: progetto `astroapp` con fatturazione attiva (la quota gratuita di Cloud Run copre il traffico iniziale). Abilita Cloud Run, Cloud Build, Artifact Registry, Secret Manager.
3. **Firebase**: aggiungi lo stesso progetto su console.firebase.google.com (Hosting). L'ID progetto `astroapp` deve essere libero: se non lo è, usa un altro ID e aggiorna `.firebaserc`; l'indirizzo sarà `<ID>.web.app`.
4. **Supabase**: due progetti, `astro-staging` e `astro-prod` (regione UE). Parti dal piano Free.

## 2. Login con Google (una volta per ambiente)
1. Google Cloud → *API e servizi → Schermata consenso OAuth*: tipo Esterno, nome app, e-mail di supporto, dominio `astroapp.web.app`; scope: solo `openid`, `.../userinfo.email`, `.../userinfo.profile` (nessuno scope sensibile → nessuna verifica lunga).
2. *Credenziali → ID client OAuth → Applicazione web*. URI di reindirizzamento autorizzato: `https://<ref-supabase>.supabase.co/auth/v1/callback`.
3. Supabase → *Authentication → Providers → Google*: incolla Client ID e Client secret.
4. Supabase → *Authentication → URL Configuration*: Site URL `https://astroapp.web.app`; Redirect URLs: `https://astroapp.web.app/**` (e `http://localhost:8000/**` solo per lo staging).
5. Disattiva gli altri provider e la registrazione con e‑mail/password.

## 3. Database (richiede la tua conferma esplicita: modifica un database remoto)
SQL Editor di Supabase → incolla `supabase/schema.sql` → Run. È idempotente, crea solo tabelle nuove, abilita Row Level Security e toglie ogni permesso a `anon`/`authenticated`.

## 4. Backend su Cloud Run
Segreti (mai nel repository):
```
printf '%s' 'postgresql://postgres.<ref>:<password>@<host>:6543/postgres' | gcloud secrets create astro-database-url --data-file=-
# solo se il progetto Supabase usa il segreto JWT HS256 legacy:
printf '%s' '<jwt secret>' | gcloud secrets create astro-jwt-secret --data-file=-
```
Deploy (dalla cartella del progetto):
```
gcloud run deploy astro --source . --region europe-west1 --allow-unauthenticated \
  --memory 1Gi --cpu 1 --concurrency 20 --min-instances 0 --max-instances 3 --timeout 60 \
  --set-env-vars ASTRO_AUTH=supabase,ASTRO_CORS_ORIGINS=https://astroapp.web.app,SUPABASE_URL=https://<ref>.supabase.co,SUPABASE_ANON_KEY=<anon>,ASTRO_SOURCE_URL=https://github.com/<utente>/astro \
  --set-secrets DATABASE_URL=astro-database-url:latest
```
`--allow-unauthenticated` è corretto: l'accesso è protetto dal token Google a livello applicativo. Staging: stesso comando con servizio `astro-staging` e il progetto Supabase di staging.
`--max-instances` limita il costo in caso di abusi; `--min-instances 1` elimina l'avvio a freddo (costo mensile in più).

## 5. Interfaccia su Firebase Hosting (gratuito, come narrica.web.app)
L'interfaccia è un sito statico su `astroapp.web.app`; chiama il backend su Cloud Run (CORS già previsto: imposta `ASTRO_CORS_ORIGINS=https://astroapp.web.app` sul servizio).
```
python tools/build_hosting.py --api https://<url-cloud-run> --supabase-url https://<ref>.supabase.co \
       --supabase-anon-key <anon> --source-url https://github.com/<utente>/astro
npm i -g firebase-tools && firebase login
firebase hosting:sites:create astroapp --project <ID-progetto>     # secondo sito: la tua app esistente non viene toccata
firebase deploy --only hosting --project <ID-progetto>
```
HTTPS e certificati sono automatici. Un dominio proprio si aggiunge poi da *Hosting → Aggiungi dominio personalizzato*; aggiorna `ASTRO_CORS_ORIGINS` e gli URL consentiti in Supabase.

## 6. GitHub, ambienti, aggiornamenti
- `develop` → staging, `main` → produzione (`.github/workflows/deploy.yml`, test prima di ogni deploy). Configura i segreti `GCP_WIF_PROVIDER` e `GCP_DEPLOY_SA` (Workload Identity Federation, senza chiavi JSON).
- Aggiornare: lavora su `develop`, apri una pull request verso `main`, merge → deploy automatico. Rollback: Cloud Run → Revisioni → sposta il traffico alla revisione precedente.
- Le modifiche allo schema vanno in `supabase/` come nuovi file SQL, applicati prima a staging.

## 7. Sicurezza — riepilogo
HTTPS e HSTS; token Google verificati lato server (firma, scadenza, issuer, audience; `alg=none` rifiutato); identità solo da `sub`; ogni query filtra per `user_id` (test dedicati su SQLite e PostgreSQL); RLS attiva senza policy per i ruoli pubblici; limite di richieste per utente e per IP; validazione pydantic con intervalli e lunghezze; limite di 256 KB sul corpo, 64 KB per elemento, 500 temi e 2000 elementi per utente; CSP, X‑Frame‑Options, nosniff; documentazione API disattivata in produzione; nessun segreto nel frontend (solo URL e chiave anon, pubbliche per progetto); utente non‑root nel contenitore.
**Backup**: Supabase Pro ha backup giornalieri (7 giorni). Col piano Free esegui `tools/backup_pg.sh` (cron o workflow settimanale) e controlla che il progetto non finisca in pausa per inattività.

## 8. Prima di aprire al pubblico
- Licenza: il progetto è AGPL‑3.0 (file `LICENSE`); il link al codice è nel piè di pagina (`ASTRO_SOURCE_URL`). Swiss Ephemeris © Astrodienst AG, GeoNames CC BY 4.0, supabase-js MIT.
- Pubblica una informativa privacy (dati trattati: e‑mail/nome dall'account Google, temi inseriti; esportazione e cancellazione sono già disponibili in *Impostazioni → Archivio personale*).
- Le istanze Cloud Run tengono i limiti di frequenza in memoria: sono per istanza (con `--max-instances 3` il limite effettivo può triplicare).
