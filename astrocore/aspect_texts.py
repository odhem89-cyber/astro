"""INTERPRETAZIONI DEGLI ASPETTI — testi originali, separati dal calcolo.

Struttura (come nella pratica astrologica tradizionale e moderna):
  · ogni coppia di pianeti ha un testo per la congiunzione, uno per gli aspetti «facili» (sestile, trigono)
    e uno per quelli «tesi» (quadratura, opposizione);
  · una sfumatura per ciascun tipo di aspetto (es. l'opposizione tende a essere vissuta nelle relazioni);
  · una nota sulla forza (orbo stretto = più marcato), sul moto retrogrado e sul ruolo dei pianeti lenti;
  · una indicazione su come lavorare con l'aspetto.
I testi descrivono tendenze simboliche della tradizione astrologica: non sono previsioni né diagnosi.
Per coppie con punti non planetari (angoli, nodi, Chirone, Lilith, asteroidi) il testo è composto dai
significati dei due punti.
"""
from __future__ import annotations

ORDER = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]
PERSONAL = {"sun", "moon", "mercury", "venus", "mars"}
SLOW = {"saturn", "uranus", "neptune", "pluto"}
GENERATIONAL = {frozenset(p) for p in (("uranus", "neptune"), ("uranus", "pluto"), ("neptune", "pluto"))}

GEN_TXT = ("Aspetto tra pianeti lentissimi, condiviso da un'intera generazione: descrive il clima collettivo "
           "del tempo in cui sei nato più che un tratto personale. Conta soprattutto se tocca altri punti del "
           "tema (Sole, Luna, angoli) e in quale casa cade.")

# (congiunzione, aspetto facile [sestile/trigono], aspetto teso [quadratura/opposizione])
PAIRS: dict[str, tuple[str, str, str]] = {
    "sun|moon": (
        "Volontà e bisogni emotivi puntano nella stessa direzione: di solito si agisce come ci si sente, con un'identità coerente e immediata, ma con meno capacità di guardarsi dall'esterno.",
        "Identità ed emozioni collaborano: c'è un buon accordo tra ciò che vuoi e ciò che senti, e questo dà equilibrio, serenità e naturalezza nelle scelte.",
        "Ciò che vuoi e ciò che senti tirano in direzioni diverse: le scelte che appagano la testa lasciano scontento il cuore, o viceversa. È un attrito tipico di chi cresce imparando a far dialogare le due parti."),
    "sun|mercury": (
        "Il pensiero si identifica con l'io: ti esprimi con convinzione e vedi il mondo dal tuo punto di vista, con difficoltà a prendere distanza dalle tue idee.",) * 3,
    "sun|venus": (
        "Il bisogno di piacere, di armonia e di essere apprezzati fa parte dell'identità: fascino, gusto e socievolezza, con la tendenza a cercare approvazione.",) * 3,
    "sun|mars": (
        "Volontà e azione sono un'unica spinta: determinazione, energia fisica e coraggio, ma anche impazienza e tendenza a imporsi.",
        "L'energia si mette al servizio dell'identità con naturalezza: iniziativa, vitalità e capacità di portare avanti ciò che vuoi senza troppi scontri.",
        "La spinta ad agire e il senso di sé si scontrano: competizione, rabbia, bisogno di dimostrare. Incanalata dà grinta e coraggio; altrimenti scatti e conflitti."),
    "sun|jupiter": (
        "Fiducia in sé, ottimismo e voglia di espansione: generosità e ampiezza di vedute, con il rischio di esagerare o di promettere più di quanto si mantenga.",
        "Fiducia e ottimismo scorrono facilmente: tendi a vedere opportunità, a essere generoso e ad attirare sostegno.",
        "Grandi ambizioni e tendenza a esagerare: sopravvalutare le proprie forze, sprecare, voler tutto subito. La lezione è dare misura all'entusiasmo."),
    "sun|saturn": (
        "Senso del dovere, serietà e autodisciplina molto marcati: maturità precoce, e talvolta dubbi su di sé o severità verso se stessi.",
        "Disciplina e identità collaborano: costanza, responsabilità e capacità di costruire con pazienza senza perdere di vista chi sei.",
        "Critica interiore e senso di limite o di non essere abbastanza, spesso vissuto come pressione di figure autorevoli. Con il tempo diventa rigore e solidità conquistata."),
    "sun|uranus": (
        "Identità originale e indipendente: bisogno di libertà, anticonformismo e scatti improvvisi di cambiamento.",
        "Originalità e libertà si esprimono con naturalezza: intuizioni brillanti, apertura alle novità, capacità di reinventarsi senza strappi.",
        "Insofferenza verso regole e legami, scelte improvvise e rotture: la tensione tra appartenenza e libertà va riconosciuta, altrimenti si vive a strappi."),
    "sun|neptune": (
        "Sensibilità, immaginazione e idealismo: un'identità sfumata, difficile da definire, che tende ad adattarsi a ciò che gli altri vedono in te.",
        "Intuizione e ispirazione sostengono l'identità: empatia, creatività e sensibilità artistica o spirituale senza perdere troppo contatto con la realtà.",
        "Confusione su chi sei e su cosa vuoi, tendenza a idealizzare o a eludere; i confini si fanno incerti. Serve concretezza per dare forma all'immaginazione."),
    "sun|pluto": (
        "Intensità e determinazione profonde: un'identità che si rinnova attraverso crisi e rinascite, con bisogno di controllo e di andare a fondo.",
        "Forza interiore e capacità di trasformarti sostengono la volontà: resistenza, concentrazione e capacità di rigenerarti dopo i cambiamenti.",
        "Lotte di potere, controllo o sensazione di essere sotto pressione; momenti in cui qualcosa deve finire perché ne cominci altro. Grande potenziale di crescita se la forza non diventa dominio."),
    "moon|mercury": (
        "Pensieri ed emozioni si mescolano: parli di ciò che senti, ricordi per associazione emotiva e fai fatica a separare logica e sentimento.",
        "Mente ed emozioni si capiscono: facilità a dire ciò che si sente, buona memoria e sensibilità nel comunicare.",
        "Il sentire e il ragionare non vanno d'accordo: si pensa una cosa e se ne sente un'altra, o si dice d'impulso ciò che si prova. Mente agitata nei momenti di stress."),
    "moon|venus": (
        "Bisogno di affetto, dolcezza e armonia: sensibilità, gusto e talento per la tenerezza, con tendenza a cercare comfort e a evitare i conflitti.",
        "Cordialità, grazia e facilità a dare e ricevere affetto: relazioni emotivamente serene.",
        "Il desiderio di affetto e comodità è in tensione con altri bisogni: possessività, pigrizia, bisogno di conferme o scelte affettive dettate dalla ricerca di sicurezza."),
    "moon|mars": (
        "Reazioni emotive rapide e forti: coraggio, passione e istinto di difesa, ma anche irritabilità e impulsività.",
        "Emozioni e azione collaborano: una reattività sana, capacità di difendere i propri bisogni e di agire quando senti qualcosa.",
        "Irritabilità, scatti d'ira o d'impazienza; emozioni che spingono ad agire d'impulso. Si impara a mettere una pausa tra l'impulso e la reazione."),
    "moon|jupiter": (
        "Generosità emotiva, ottimismo e bisogno di abbondanza: calore e fiducia, e a volte eccesso (cibo, spese, promesse).",
        "Fiducia e benevolenza: senso di protezione, ottimismo emotivo e capacità di accogliere gli altri.",
        "Emozioni amplificate, tendenza a esagerare o a pretendere troppo da sé e dagli altri; promesse e spese fatte sull'onda del momento."),
    "moon|saturn": (
        "Emozioni controllate e serie: senso di responsabilità precoce, difficoltà a mostrarsi vulnerabili, bisogno di sicurezza e di struttura.",
        "Equilibrio emotivo e affidabilità: capacità di restare saldi e di prendersi cura con costanza.",
        "Freddezza o paura di non essere accolti, malinconia, sensazione di dover essere sempre forti; spesso legata a un affetto vissuto come misurato. Con il tempo diventa maturità e resilienza."),
    "moon|uranus": (
        "Emozioni imprevedibili, bisogno di spazio e di novità: reazioni improvvise e originalità nel modo di sentire.",
        "Flessibilità emotiva e apertura al nuovo: adattamento rapido, intuizioni e libertà nel vivere i sentimenti.",
        "Umore instabile e bisogno di libertà che confligge con quello di sicurezza; relazioni o ambienti domestici che cambiano all'improvviso."),
    "moon|neptune": (
        "Sensibilità fortissima, empatia e immaginazione: assorbi gli stati d'animo altrui, con confini incerti e talvolta fughe nella fantasia.",
        "Intuito, compassione e ricchezza interiore: sensibilità artistica e capacità di sentire gli altri.",
        "Confusione emotiva, tendenza a farsi influenzare, a idealizzare o a evadere; difficoltà a distinguere i propri sentimenti da quelli altrui."),
    "moon|pluto": (
        "Emozioni intense e profonde: legami totalizzanti, bisogno di controllo o di fusione e grande capacità di rigenerazione emotiva.",
        "Profondità emotiva e resilienza: capacità di trasformare le crisi e di vivere legami autentici e intensi.",
        "Gelosia, possessività e crisi emotive che chiedono di lasciar andare; paure profonde che emergono nei legami. Alto potenziale di guarigione."),
    "mercury|venus": (
        "Parola gradevole, gusto per la bellezza e le relazioni: diplomazia, tatto e talento per l'espressione artistica o per persuadere.",
        "Garbo e armonia nella comunicazione: facilità a farsi capire con gentilezza.",
        "Garbo e armonia nella comunicazione, con qualche tendenza a dire ciò che piace più di ciò che è vero."),
    "mercury|mars": (
        "Mente veloce, pronta alla battuta e all'azione: diretta, combattiva, talvolta impaziente o polemica.",
        "Pensiero e iniziativa collaborano: decisione, prontezza e capacità di sostenere le proprie idee.",
        "Discussioni, parole affilate, impazienza o impulsività nel parlare: la mente corre più veloce della prudenza. Dà grinta nei dibattiti se è controllata."),
    "mercury|jupiter": (
        "Mente ampia e ottimista, voglia di conoscere e insegnare; rischio di superficialità, di generalizzare o di promettere troppo.",
        "Pensiero aperto e fiducioso: facilità nello studio, buon senso e comunicazione generosa.",
        "Esagerazioni, dispersione o presunzione nel giudizio: troppi progetti mentali rispetto al tempo reale. Serve attenzione ai dettagli."),
    "mercury|saturn": (
        "Pensiero metodico, prudente e serio: concentrazione e rigore, ma anche dubbi, pessimismo o parole misurate.",
        "Mente ordinata e affidabile: capacità di pianificare, studiare con costanza e comunicare in modo preciso.",
        "Autocritica, blocchi nell'esprimersi, paura di sbagliare o di essere giudicati; pensiero rigido o pessimista. Con l'impegno diventa precisione."),
    "mercury|uranus": (
        "Mente brillante e originale, con intuizioni improvvise: idee fuori dagli schemi, ma anche nervosismo e difficoltà a concentrarsi a lungo.",
        "Inventiva e apertura mentale: capacità di vedere soluzioni nuove e di imparare in fretta.",
        "Mente irrequieta, opinioni radicali o provocatorie, distrazioni e agitazione nervosa; bisogno di contraddire."),
    "mercury|neptune": (
        "Mente immaginativa e intuitiva: poesia, ispirazione e ascolto empatico, ma anche confusione, distrazione e imprecisione.",
        "Intuito e immaginazione aiutano il pensiero: sensibilità e creatività nella parola.",
        "Confusione, dimenticanze, tendenza a fraintendere o a non dire tutto con chiarezza; attenzione a illusioni e ambiguità."),
    "mercury|pluto": (
        "Mente penetrante, investigativa e persuasiva: va in profondità e può risultare ossessiva o riservata.",
        "Capacità di analisi profonda e di concentrazione: arrivi al nocciolo delle questioni.",
        "Pensieri ossessivi, diffidenza, parole che feriscono o bisogno di avere l'ultima parola; attrazione per le verità scomode."),
    "venus|mars": (
        "Desiderio e affetto si fondono: forte magnetismo, passione e bisogno di conquistare e di piacere.",
        "Attrazione e affetto in armonia: sensualità, calore e capacità di esprimere il desiderio con naturalezza.",
        "Attrazione intensa ma agitata: passione che oscilla tra tenerezza e conflitto, con gelosia o impulsività nei sentimenti."),
    "venus|jupiter": (
        "Generosità, calore e amore per il piacere: fortuna sociale, con il rischio di eccedere in lussi o indulgenza.",
        "Benevolenza, fascino e facilità nelle relazioni; spesso sostegno e piacere nella vita sociale.",
        "Eccessi di indulgenza, di spese o di promesse affettive fatte troppo facilmente; difficoltà a porre limiti al piacere."),
    "venus|saturn": (
        "Affetti seri e fedeli, ma anche timore di non essere amati; gusto sobrio e relazioni che maturano nel tempo.",
        "Lealtà e costanza negli affetti e senso pratico del valore: legami solidi e duraturi.",
        "Freddezza o paura del rifiuto, relazioni segnate da dovere o distanza, senso di non meritare. Il valore dell'affetto si costruisce con il tempo."),
    "venus|uranus": (
        "Attrazioni improvvise e bisogno di libertà nei sentimenti: gusti originali e relazioni non convenzionali.",
        "Originalità e freschezza nelle relazioni: incontri stimolanti e apertura a modi nuovi di amare.",
        "Instabilità sentimentale, innamoramenti e rotture improvvise, paura di sentirsi legati: il conflitto è tra intimità e libertà."),
    "venus|neptune": (
        "Amore idealizzato, romantico e compassionevole: sensibilità artistica, con il rischio di illusioni e di confondere amore e salvataggio.",
        "Dolcezza, romanticismo e ispirazione artistica: empatia nei legami.",
        "Idealizzazioni e delusioni, tendenza a sacrificarsi o a non vedere la realtà in amore; confini poco chiari."),
    "venus|pluto": (
        "Sentimenti intensi e totalizzanti: attrazione magnetica, bisogno di fusione, gelosia e potere nelle relazioni.",
        "Profondità e passione nei legami: capacità di rinnovare l'amore e di andare oltre la superficie.",
        "Ossessione, gelosia, controllo o dipendenza; legami che costringono a trasformarsi. Potenziale di relazioni molto profonde se si lavora sulla fiducia."),
    "mars|jupiter": (
        "Energia ampia, coraggiosa e ottimista: iniziativa e voglia di osare, con il rischio di esagerare o di agire senza misura.",
        "Entusiasmo e azione in sintonia: iniziativa fortunata e capacità di realizzare grandi progetti.",
        "Eccesso di sicurezza o di zelo: sforzi dispersi, impazienza e voglia di lottare per grandi cause. Serve misura nelle forze."),
    "mars|saturn": (
        "Energia controllata e tenace: resistenza, disciplina e capacità di lavorare duro; rabbia repressa o frustrazione quando si sente bloccata.",
        "Costanza e autocontrollo: energia ben dosata, perseveranza e capacità di lavorare con metodo.",
        "Frustrazione, rabbia trattenuta, senso di ostacolo ai propri impulsi; periodi di stallo e di sforzo. Quando matura diventa tenacia e resistenza."),
    "mars|uranus": (
        "Energia esplosiva, indipendente e imprevedibile: coraggio, scatti e bisogno di libertà d'azione, con rischio di incidenti e di impulsi.",
        "Prontezza e originalità nell'azione: reazioni rapide e capacità di agire in modo innovativo.",
        "Impulsività, insofferenza verso i limiti, scatti e ribellione; attenzione alla fretta e agli incidenti."),
    "mars|neptune": (
        "Azione guidata da ideali o da intuizione: energia sensibile ma talvolta dispersa, con poca direzione o determinazione.",
        "Azione ispirata: capacità di agire con compassione, fantasia o grazia.",
        "Energia che si disperde, incertezza nelle scelte, azioni indirette o passivo-aggressive; difficoltà a dirigere la grinta."),
    "mars|pluto": (
        "Forza intensa e determinata: potere, resistenza e volontà di ferro, con il rischio di ossessione o di violenza se non viene incanalata.",
        "Energia profonda e controllata: resistenza, capacità di concentrarsi e di portare a termine imprese difficili.",
        "Lotte di potere, rabbia profonda, impulso a dominare o a opporsi; grande potenziale di forza se usata con consapevolezza."),
    "jupiter|saturn": (
        "Espansione e limite si incontrano: ambizione realistica e capacità di costruire con pazienza, oppure alternanza tra fiducia e prudenza.",
        "Equilibrio tra ottimismo e prudenza: capacità di far crescere i progetti in modo solido e duraturo.",
        "Oscillazione tra eccesso di fiducia e paura: crescita ostacolata o rimandata, dubbi sulle opportunità. La lezione è dare forma concreta alla fiducia."),
    "jupiter|uranus": (
        "Spirito di libertà e di novità: ottimismo, opportunità improvvise e voglia di cambiare orizzonti.",
        "Opportunità che arrivano all'improvviso e fiducia nel cambiamento: apertura mentale e fortuna nei momenti di svolta.",
        "Rischi eccessivi, instabilità e voglia di rotture troppo rapide; tentazione di esagerare con i cambiamenti."),
    "jupiter|neptune": (
        "Fede, ideali e immaginazione ampi: compassione e spiritualità, con il rischio di illusioni e di sopravvalutare.",
        "Ispirazione, generosità e fiducia nell'invisibile: sensibilità spirituale e artistica.",
        "Illusioni, promesse eccessive e fughe nell'ideale; difficoltà a distinguere i sogni dalle possibilità reali."),
    "jupiter|pluto": (
        "Ambizione e senso del potere su larga scala: forza di rigenerazione, capacità di trasformare e di ottenere risorse.",
        "Opportunità di crescita profonda: fiducia, risorse e capacità di trasformare le situazioni.",
        "Eccessi di ambizione e di controllo, tendenza al «tutto o niente»; attenzione a fanatismi e abusi di potere."),
    "saturn|uranus": (
        "Tradizione e innovazione si fondono o si contrastano: strutture che devono rinnovarsi, rigore e originalità.",
        "Equilibrio tra regole e novità: capacità di innovare con metodo e di costruire cambiamenti duraturi.",
        "Tensione tra conservazione e cambiamento: blocchi seguiti da rotture. Si tratta di riformare senza distruggere."),
    "saturn|neptune": (
        "Realismo e idealismo si incontrano: capacità di dare forma ai sogni, oppure disillusione e senso di vuoto.",
        "Capacità di concretizzare ideali e visioni: la disciplina al servizio dell'ispirazione.",
        "Disillusione, paure vaghe e senso di perdita di struttura: i sogni si scontrano con i limiti. Serve concretezza."),
    "saturn|pluto": (
        "Forza ostinata e resistenza: capacità di affrontare prove dure, controllo e senso del dovere, con il rischio di rigidità.",
        "Perseveranza e capacità di trasformare in profondità: costruire su basi solide dopo le crisi.",
        "Pressione, prove dure e sensazione di dover lottare contro gli ostacoli; rischio di rigidità o durezza. Dà notevole resistenza nel tempo."),
    "uranus|neptune": (GEN_TXT,) * 3,
    "uranus|pluto": (GEN_TXT,) * 3,
    "neptune|pluto": (GEN_TXT,) * 3,
}

# --- punti non planetari: significato breve per comporre i testi
ANGLE = {
    "asc": ("l'Ascendente", "il modo di presentarti, l'impatto che fai e il corpo"),
    "mc": ("il Medio Cielo", "la direzione pubblica, la vocazione e l'immagine sociale"),
    "dc": ("il Discendente", "le relazioni di coppia e di collaborazione e ciò che cerchi negli altri"),
    "ic": ("il Fondo Cielo", "le radici, la famiglia e la vita privata"),
}
TRAIT = {
    "sun": "l'identità", "moon": "il mondo emotivo", "mercury": "il modo di pensare e comunicare",
    "venus": "il bisogno di affetto e di piacere", "mars": "l'energia", "jupiter": "la fiducia",
    "saturn": "il senso del limite", "uranus": "il bisogno di libertà", "neptune": "l'intuizione",
    "pluto": "la forza di trasformazione",
    "true_node": "la direzione di crescita", "mean_node": "la direzione di crescita",
    "true_south_node": "il bagaglio di talenti e abitudini", "mean_south_node": "il bagaglio di talenti e abitudini",
    "chiron": "la ferita da guarire", "mean_lilith": "l'istinto represso",
    "ceres": "la cura", "pallas": "la strategia", "juno": "l'impegno di coppia", "vesta": "la dedizione",
}

NUANCE = {
    "conjunction": "Nella congiunzione le due funzioni agiscono come una sola: è difficile usare l'una senza l'altra, e quella più forte tende a colorare l'altra.",
    "sextile": "Il sestile offre un'opportunità: la collaborazione tra le due funzioni è possibile, ma di solito richiede di essere attivata con un gesto volontario.",
    "trine": "Il trigono dà facilità e talento naturale; il rischio è darlo per scontato e non svilupparlo, perché non crea l'urgenza che spinge a coltivarlo.",
    "square": "La quadratura crea un attrito interno che spinge ad agire: è un aspetto che costringe a cercare soluzioni e per questo spesso diventa una fonte di energia e di risultati.",
    "opposition": "L'opposizione mette le due funzioni una di fronte all'altra: si tende a vivere una delle due attraverso gli altri (o a oscillare tra l'una e l'altra) finché non si trova un equilibrio.",
    "quincunx": "Il quinconce unisce funzioni che non hanno nulla in comune: chiede aggiustamenti continui e un po' di flessibilità, senza una soluzione definitiva.",
    "semisextile": "Il semisestile è un legame sottile tra funzioni vicine ma diverse: si nota poco, ma può rendere sensibili al tema.",
    "semisquare": "La semiquadratura è una piccola irritazione di fondo: poco evidente da sola, diventa più rilevante se tocca altri punti del tema.",
    "sesquisquare": "Il sesquiquadrato è una tensione che si accumula e chiede di scaricarsi: spinge a correggere la rotta.",
    "quintile": "Il quintile è associato a creatività e a un modo personale di combinare le due funzioni: un talento specifico più che un tratto generale.",
    "biquintile": "Il biquintile è una variante del quintile: abilità creativa nel mettere in relazione le due funzioni.",
}
INTEGRATION = {
    "fusion": "Come lavorarci: riconosci quale delle due funzioni prevale e dai spazio anche all'altra; quando agiscono insieme sono molto efficaci, ma una sola voce può coprire l'altra.",
    "easy": "Come lavorarci: coltiva il talento in modo intenzionale: ciò che viene facile ha bisogno di pratica e di una direzione per diventare un punto di forza.",
    "tense": "Come lavorarci: dai spazio a entrambe le esigenze invece di scegliere una sola; l'attrito diventa risorsa quando smetti di sentirlo come un nemico e lo usi come motore.",
    "minor": "Come lavorarci: non trattarlo come un destino: guarda se altri elementi del tema lo rafforzano.",
}


def _cap(x: str) -> str:
    return x[:1].upper() + x[1:]


def _cls(aspect: str) -> str:
    if aspect == "conjunction":
        return "fusion"
    if aspect in ("sextile", "trine"):
        return "easy"
    if aspect in ("square", "opposition"):
        return "tense"
    return "minor"


def _nm(key: str, names: dict | None) -> str:
    if names and key in names:
        return names[key]
    return {"sun": "il Sole", "moon": "la Luna", "mercury": "Mercurio", "venus": "Venere", "mars": "Marte"}.get(key, key)


def _pair_text(a: str, b: str, cls: str, na: str, nb: str) -> str | None:
    if a in ORDER and b in ORDER:
        i, j = sorted((ORDER.index(a), ORDER.index(b)))
        t = PAIRS.get(f"{ORDER[i]}|{ORDER[j]}")
        if t is None:
            return None
        return t[{"fusion": 0, "easy": 1, "tense": 2}[cls]]
    # almeno un punto non planetario → composizione dai due significati
    ang = a if a in ANGLE else b if b in ANGLE else None
    if ang:
        other = b if ang == a else a
        an, theme = ANGLE[ang]
        who = TRAIT.get(other, "questa funzione")
        nm = nb if ang == a else na
        if cls == "fusion":
            return f"{_cap(nm)} è sull'asse di {an}: {who} si vede subito e colora {theme}."
        if cls == "easy":
            return f"{_cap(nm)} sostiene {an}: {who} trova modo di esprimersi con naturalezza e favorisce {theme}."
        if cls == "tense":
            return f"{_cap(nm)} mette sotto pressione {an}: {who} chiede attenzione e mette alla prova {theme}, finché non trova un modo di esprimersi."
        return f"{_cap(nm)} tocca {an} in modo indiretto: {who} ha un effetto sottile su {theme}."
    ta, tb = TRAIT.get(a, "questa funzione"), TRAIT.get(b, "questa funzione")
    if cls == "fusion":
        return f"{_cap(na)} e {nb} si fondono: {ta} e {tb} si colorano a vicenda e si vivono come un tema unico."
    if cls == "easy":
        return f"{_cap(na)} e {nb} collaborano senza sforzo: {ta} sostiene {tb}."
    if cls == "tense":
        return f"{_cap(na)} e {nb} sono in attrito: {ta} e {tb} chiedono di essere conciliati, e il loro contrasto spinge a crescere."
    return f"{_cap(na)} e {nb} sono in contatto indiretto: {ta} e {tb} si influenzano in modo sottile."


def aspect_reading(a: str, b: str, aspect: str, orb: float | None = None, orb_allowed: float | None = None,
                   applying: bool | None = None, a_retro: bool = False, b_retro: bool = False,
                   names: dict | None = None, mode: str = "natal") -> dict:
    """Interpretazione di un aspetto. Restituisce {'reading': [paragrafi], 'integration': testo}."""
    cls = _cls(aspect)
    na, nb = _nm(a, names), _nm(b, names)
    out: list[str] = []
    if cls == "minor":     # aspetto minore: stesso tema della coppia, in forma attenuata
        base = "tense" if aspect in ("semisquare", "sesquisquare", "quincunx") else "easy"
        t = _pair_text(a, b, base, na, nb)
        if t and frozenset([a, b]) not in GENERATIONAL and a in ORDER and b in ORDER:
            t = "In forma più lieve, perché è un aspetto minore: " + t[0].lower() + t[1:]
    else:
        t = _pair_text(a, b, cls, na, nb)
    if t:
        out.append(t)
    if frozenset([a, b]) not in GENERATIONAL:
        out.append(NUANCE.get(aspect, ""))
    # forza dell'aspetto
    if orb is not None and orb_allowed:
        r = orb / orb_allowed if orb_allowed else 1
        if orb < 1 / 60:
            out.append("L'aspetto è praticamente esatto: è tra i temi più forti e riconoscibili della carta.")
        elif r <= 0.33 or orb <= 1.0:
            out.append("L'orbo è stretto: l'aspetto è marcato e si fa sentire in modo chiaro.")
        elif r >= 0.75:
            out.append("L'orbo è ampio, vicino al limite: l'aspetto è più sullo sfondo e conta soprattutto se altri elementi lo confermano.")
    if applying is True and mode != "natal":
        out.append("L'aspetto si sta stringendo (applicante): il tema è in costruzione e tende ad aumentare d'intensità.")
    elif applying is False and mode != "natal":
        out.append("L'aspetto si sta allargando (separante): il tema ha già dato il suo effetto più forte e si va attenuando.")
    # moto retrogrado e pianeti lenti
    retro = [n for n, r in ((na, a_retro), (nb, b_retro)) if r and "nodo" not in n.lower()]
    if retro:
        out.append(f"{' e '.join(_cap(x) for x in retro)} {'è retrogrado' if len(retro) == 1 else 'sono retrogradi'}: "
                   "la funzione tende a essere vissuta in modo più interiore, rivista e rielaborata prima di venire espressa.")
    if frozenset([a, b]) not in GENERATIONAL:
        if a in SLOW and b in PERSONAL:
            out.append(f"{_cap(na)} è un pianeta lento: tende a «colorare» {nb} con la sua energia, in modo profondo e duraturo.")
        elif b in SLOW and a in PERSONAL:
            out.append(f"{_cap(nb)} è un pianeta lento: tende a «colorare» {na} con la sua energia, in modo profondo e duraturo.")
    return {"reading": [x for x in out if x], "integration": INTEGRATION[cls]}
