# Astro ☉ — astrologia calcolata su Swiss Ephemeris

> **Questo progetto è stato creato con [Claude](https://claude.ai) di Anthropic**, in collaborazione con il suo autore: il codice, i test e la documentazione sono stati scritti da Claude (Claude Code) su indicazioni e verifiche della persona che lo ha richiesto.

Programma di astrologia i cui calcoli sono **verificabili**: posizioni dei corpi celesti da Swiss Ephemeris (precisione sub-arcsecondo, date dal 1200 al 2999), confrontate nei test con un'implementazione indipendente.

**Funzioni:** tema natale (ruota interattiva, aspetti cliccabili con interpretazione e spiegazione), cielo di una data, oroscopi, transiti, ingressi/stazioni/lunazioni, ricerca di eventi, zodiaco tropicale e siderale, orbi configurabili, atlante di circa 200.000 località con fusi orari, **confronto/sinastria** (2–4 temi), **rivoluzioni** solari e planetarie, **progressioni** (secondarie, terziarie, minori, arco solare, Naibod), **tema composito** e Davison.

## Scaricare e usare (consigliato)
1. Vai su **[Releases](../../releases/latest)** e scarica l'archivio per il tuo sistema: `Astro-Windows.zip`, `Astro-macOS.zip` o `Astro-Linux.zip`.
2. Estrai la cartella ed esegui **`Astro.exe`** (Windows) oppure `Astro` (macOS/Linux).
3. Si apre il browser su `http://127.0.0.1:8000/`. Chiudi la finestra nera per uscire.

Funziona **tutto sul tuo computer**, senza account né connessione: i temi salvati stanno in `%APPDATA%\Astro` (Windows), `~/Library/Application Support/Astro` (macOS) o `~/.local/share/Astro` (Linux).

*Avvisi del sistema:* l'eseguibile non è firmato digitalmente. Su Windows, SmartScreen può mostrare «Windows ha protetto il PC» → *Ulteriori informazioni* → *Esegui comunque*. Su macOS: tasto destro sull'app → *Apri*.

## Eseguire dal codice sorgente
```
pip install -r requirements.txt
python launcher.py                               # applicazione desktop
python -m uvicorn api.main:app --reload          # oppure solo il server
python -m pytest -q                              # 214 test
```
Costruire l'eseguibile: `pip install -r requirements-desktop.txt && python tools/build_exe.py`. Le release si costruiscono da sole su GitHub (`git tag v0.2.0 && git push --tags`).

## Versione online (facoltativa)
Il progetto include anche il necessario per un servizio web con accesso Google (Supabase) su Cloud Run + Firebase Hosting: vedi **[DEPLOY.md](DEPLOY.md)**.

## Licenza e crediti
- **AGPL‑3.0** (file [LICENSE](LICENSE)): il codice è libero; chi lo offre come servizio in rete deve rendere disponibile il sorgente.
- Calcoli: **Swiss Ephemeris** © Astrodienst AG (AGPL o licenza professionale).
- Località: [GeoNames](https://www.geonames.org) (CC BY 4.0). Accesso online: supabase-js (MIT).
- Realizzato con **Claude (Anthropic)**.
- Le interpretazioni testuali sono descrittive e a scopo culturale/ricreativo; non sono consulenza di alcun tipo.

---

# Astro — motore astrologico su Swiss Ephemeris

Prototipo funzionante: temi natali, effemeridi per qualsiasi data (1200–2999), oroscopi per periodo,
ingressi nei segni, aspetti con ingresso/esattezza/uscita, transiti sul tema natale, ricerca eventi.
Nessuna posizione è inventata o approssimata: tutte vengono da Swiss Ephemeris con i file `.se1` ufficiali
(il motore **rifiuta** il ripiego silenzioso su Moshier).

## Avvio
Richiede Python 3.10 o successivo. Esegui i comandi dalla cartella `astroapp` (quella che contiene `api/` e `astrocore/`).
```
python -m venv .venv
.venv\Scripts\activate           # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m uvicorn api.main:app  # poi apri http://127.0.0.1:8000   (API: /docs)
pytest                          # 132 test
```
I file di effemeridi (`ephe/`, 1200–3000) sono inclusi. Per altre epoche scarica altri `.se1` da
https://www.astro.com/ftp/swisseph/ephe/ e mettili in `ephe/` (poi aggiorna `JD_MIN/JD_MAX` in `ephemeris.py`).

## Architettura (separazione netta)
| Livello | Modulo | Responsabilità |
|---|---|---|
| Motore astronomico | `astrocore/ephemeris.py` | **Unica** fonte di posizioni, velocità, case, ayanamsa. Nessun altro modulo importa `swisseph` per calcolare posizioni (eccezione: `timeutil` per ΔT/UTC). |
| Tempo | `astrocore/timeutil.py` | ora locale + fuso IANA (ora legale storica, LMT), orari inesistenti/ambigui, calendario giuliano < 15/10/1582 → JD UT/ET |
| Motore astrologico | `astrocore/chart.py`, `orbs.py`, `angles.py` | segni, case occupate, aspetti (applicanti/separanti), elementi, modalità, orbi per aspetto/corpo/coppia |
| Ricerca eventi | `astrocore/search.py` | stazioni, ingressi (anche retrogradi), fasi degli aspetti, transiti sul natale, lunazioni — radici con metodo di Brent (~0,01 s) |
| Interpretazione | `astrocore/interpret.py`, `horoscope.py` | testi generati **dopo** i calcoli, da eventi già calcolati; non toccano mai le posizioni |
| Database | `astrocore/db.py` | SQLite: salva solo i *dati di input* dei temi e i profili di orbi; le posizioni si ricalcolano sempre |
| API | `api/main.py` | FastAPI, strato sottile |
| Interfaccia | `web/` | ruota SVG, tabelle, linea temporale, calendario |

### Come la ricerca garantisce di non perdere eventi
Per ogni coppia e aspetto si studia `h(t) = norm180(λA − λB − k)`; `h' = vA − vB`. Si campiona con passo inferiore
alla durata minima di un moto diretto/retrogrado, si trovano gli zeri di `h'` (stazioni relative) con Brent e,
in ogni tratto monotono, ogni livello (0, ±orbo) è attraversato al più una volta: un cambio di segno identifica
univocamente la radice, poi raffinata con Brent. I test confrontano il risultato con una scansione a forza bruta
ogni 10 minuti (stesso numero di ingressi in orbita e di esattezze).

## Verifica (`pytest`, 132 test)
- **Eventi pubblicati**: equinozi/solstizi 2024, grande congiunzione Giove–Saturno 21/12/2020 18:20 UTC,
  retrogradazioni di Mercurio 2024, ingressi di Plutone in Acquario con rientri (2023–24), Saturno e Nettuno in
  Ariete 2025, Luna nuova/eclissi 8/4/2024, congiunzione Saturno–Nettuno 20/2/2026.
- **Implementazione indipendente** (astronomy-engine, VSOP87/ELP): RA/Dec J2000 di 9 corpi in 7 date (1900–2050), scarto < 0,01°.
- **Formule indipendenti**: Ascendente e MC calcolati nel test da tempo siderale, obliquità e latitudine.
- **Forza bruta**: completezza di aspetti, ingressi e stazioni; esattezze verificate come radici (< 0,004″).
- Fusi/ora legale (Italia storica, LMT), calendario giuliano, orbi, applicante/separante, thread-safety.

## Atlante delle località
`data/places.sqlite3` (≈200.000 località, 11.700 in Italia, con fuso IANA, nomi alternativi come «Londra»/«Monaco di Baviera»
e ricerca senza accenti; si può precisare con la virgola: `Rovereto, TN`). Dati © GeoNames (https://www.geonames.org),
licenza **CC BY 4.0**: mantieni l'attribuzione se ridistribuisci l'app (è già nel piè di pagina dell'interfaccia).
Per aggiornarlo: scarica `cities500.zip` da https://download.geonames.org/export/dump/ ed esegui
`pip install pycountry && python tools/build_places.py cities500.txt`. Per includere anche i borghi minori usa `cities500` → `allCountries`
(modifica il filtro in `tools/build_places.py`).

## Licenza — da decidere prima di distribuire
Swiss Ephemeris è a **doppia licenza**: AGPL oppure Swiss Ephemeris Professional License (a pagamento, Astrodienst).
Chi usa la libreria deve scegliere *prima* di distribuire il software o di attivare un servizio pubblico.
- **AGPL**: tutto il progetto (e chi lo usa come servizio di rete) deve essere AGPL con sorgenti disponibili.
  Va bene per progetto open source o uso personale.
- **Professional**: necessaria per un'app chiusa/commerciale (app store, SaaS proprietario).
Anche `pyswisseph` (binding) è AGPL/Professional. Verifica i termini aggiornati su https://www.astro.com/swisseph/.
Uso strettamente privato sul proprio computer: nessun obbligo di distribuzione. (Non è consulenza legale.)

## Limiti noti / prossimi passi
- Atlante: ~200.000 località con almeno 500 abitanti (e capoluoghi di divisioni). Frazioni e borghi più piccoli possono mancare: in quel caso scegli il comune vicino oppure inserisci latitudine, longitudine e fuso a mano.
- Interpretazioni: sintetiche, basate su regole tradizionali; sostituibili con un tuo corpus testuale in `interpret.py`.
- Placidus/Koch non esistono oltre i circoli polari: si ripiega su Porfirio e viene dichiarato.
- Transiti con la Luna su intervalli lunghi sono lenti (molti passaggi): usa intervalli brevi.
- Non implementati: progressioni, direzioni, rivoluzione solare, sinastria, ricerca di eclissi.

## Confronto e sovrapposizione di temi (scheda «Confronto»)

Modalità: **sinastria** (due temi natali), **tema + oroscopo**, **due oroscopi**, **confronto multiplo** (2–4 configurazioni, ids A–D).
Endpoint: `POST /api/compare`. Nessun calcolo è duplicato: ogni configurazione è costruita con `compute_chart` e gli aspetti incrociati con `find_aspects`.

- **Aspetti**: i 5 maggiori + quincunx, semiquadrato, sesquiquadrato, **semisestile (30°)**, **quintile (72°)**, biquintile (144°); anche tra pianeti e angoli AC/DC/MC/IC (DC = AC+180°, IC = MC+180°). Gli altri schermi restano sugli 8 aspetti originali.
- **Tabella** ordinabile e filtrabile (tipo, pianeta, tema, coppia, orbo massimo, maggiori/minori), predefinita per orbo crescente. Tabella, linee della ruota e interpretazioni derivano dallo stesso elenco filtrato.
- **Ruota** a anelli concentrici (A interno … D esterno), linee per aspetto con colori e legenda cliccabile; click su pianeti/linee apre il dettaglio.
- **Case incrociate**: pianeti di ciascun tema nelle case dell'altro, con la domificazione propria di ciascun tema; sovrapposizione AC/MC.
- **Applicante/separante**: definito solo se almeno una configurazione scorre nel tempo (momento); tra due temi natali è «—». Il momento si muove, il tema natale è fermo; tra due momenti si muove il secondo.
- **Evoluzione nel tempo** (tema + momento): transiti sul tema in un intervallo (ingresso, esatti, uscita) con linea temporale, calendario e tabella.
- **Interpretazione** separata dai calcoli (`interpret_compare.py`): dinamiche armoniche/dinamiche/neutre, senza giudizi assoluti.
- Test: `tests/test_compare.py`.

## Rivoluzioni, progressioni e tema composito (schede «Rivoluzioni», «Progressioni», «Composito»)

Riutilizzano il motore esistente: ritorni e progressioni usano `ephemeris.position` e `search.*` (Brent), i confronti usano `compare.py`, la ruota a due anelli e la tabella degli aspetti sono quelle della scheda Confronto (`web/compview.js`).

**Rivoluzioni** (`astrocore/returns.py`, `POST /api/returns`, `/api/returns/archive`): istante astronomico esatto del ritorno del Sole (o di un altro corpo) alla longitudine natale — zodiaco tropicale o siderale. Il luogo scelto serve solo ad AC/MC/case, non sposta l'istante. I pianeti retrogradi possono avere 0, 1 o più ritorni in un anno. Doppio anello natale/rivoluzione, aspetti incrociati (anche con gli angoli), pianeti nelle case dell'altro tema, AC della rivoluzione nelle case natali. Cronologia per anni, archivio salvato (SQLite) e confronto di 2–4 rivoluzioni.

**Progressioni** (`astrocore/progressions.py`): tecniche in `TECHNIQUES`, ognuna con la propria regola dichiarata — secondarie (1 giorno = 1 anno), terziarie I/II, minori da effemeride (posizioni REALI del giorno simbolico, mai velocità medie; l'anno è configurabile: 365,2422 o 365,25), più arco solare e arco di Naibod (ad arco). Angoli/case con metodo configurabile: `ramc_naibod`, `ramc_solar`, `solar_arc`, `naibod`. Ricerca temporale per età o data: aspetti progresso–natale con ingresso in orbita/esatto/uscita (orbi stretti configurabili), ingressi nei segni, cambi di direzione (stazioni) e cambi di casa, evoluzione delle posizioni (Luna progredita evidenziata). Aggiungere una tecnica = una voce in `TECHNIQUES`.

**Tema composito** (`astrocore/composite.py`, `POST /api/composite`): punti medi sull'arco zodiacale più breve (0°/360° gestito; punti opposti segnalati come ambigui), media circolare per più di due persone, Nodo Sud come opposto del Nodo Nord composito. Il testo della specifica era troncato sul metodo degli angoli: sono selezionabili `armc_midpoint` (ARMC medio + latitudine media, predefinito), `mc_midpoint`, `angles_midpoint`; in più la carta di Davison (istante e luogo medi). Il composito si può sovrapporre alle persone.

Test: `tests/test_techniques.py` (ritorni verificati con astronomy-engine e per scansione, progressioni contro l'effemeride, istanti esatti degli eventi, punti medi, API).


## Pubblicazione online e accesso Google
Vedi **DEPLOY.md** (architettura Firebase Hosting → Cloud Run → Supabase, login Google, sicurezza, backup, ambienti dev/staging/prod).
Variabili d'ambiente: `.env.example`. Schema PostgreSQL: `supabase/schema.sql`. Licenza: AGPL‑3.0 (`LICENSE`).
