"""LETTURA DEI SINGOLI CORPI — ogni pianeta (e Ascendente, Medio Cielo, nodi, Chirone, Lilith, asteroidi)
letto da solo: nel suo segno, nella sua casa, con dignità, grado, retrogradazione e, per Ascendente e
Medio Cielo, il reggente. Non calcola nulla: riceve il tema già calcolato da chart.compute_chart.

Testi originali, scritti per questo programma. Sono letture tradizionali/psicologiche: descrivono
tendenze e temi di lavoro, non fatti né previsioni.
"""
from __future__ import annotations

SIGN_NAMES = ["Ariete", "Toro", "Gemelli", "Cancro", "Leone", "Vergine", "Bilancia", "Scorpione",
              "Sagittario", "Capricorno", "Acquario", "Pesci"]

# ----------------------------------------------------------------------------------------------
# I 10 pianeti nei 12 segni: un testo per ciascuna combinazione (continua «Pianeta in Segno: …»)
# ----------------------------------------------------------------------------------------------
PLANET_SIGN: dict[str, list[str]] = {
    "sun": [
        "ti senti pienamente in vita quando parti per primo: la tua identità è fatta di coraggio, franchezza e voglia di aprire strade, con il rischio di bruciare le tappe.",
        "la tua identità poggia su ciò che è stabile e concreto: pazienza, gusto per il bello e fedeltà ai tuoi tempi, anche quando gli altri ti spingono ad accelerare.",
        "ti definisci attraverso curiosità, parole e scambi: hai versatilità e rapidità, e la sfida è restare su un'idea abbastanza a lungo da portarla a termine.",
        "il tuo centro è emotivo e protettivo: ti riconosci nel prenderti cura, nella memoria e nel senso di casa, e cresci quando impari a non ritirarti nel guscio.",
        "hai bisogno di brillare e di essere riconosciuto: generosità, calore e creatività sono la tua firma, finché l'orgoglio non prende il posto dell'autenticità.",
        "ti realizzi nel fare bene le cose: attenzione, utilità e spirito di servizio ti definiscono, mentre il perfezionismo è il freno da addolcire.",
        "ti riconosci nelle relazioni e nell'equilibrio: gusto, diplomazia e senso di giustizia ti guidano, purché tu non rimandi le scelte per non scontentare nessuno.",
        "vivi con intensità e profondità: non ti accontenti della superficie, cerchi verità e trasformazione, e la tua forza sta nel rinascere dopo le crisi.",
        "ti definisce la ricerca di senso e di orizzonti ampi: ottimismo, franchezza e bisogno di libertà ti portano lontano, purché tu non fugga dagli impegni.",
        "la tua identità si costruisce con ambizione e perseveranza: responsabilità, metodo e visione a lungo termine, con il compito di concederti anche leggerezza.",
        "ti riconosci in te quando sei originale: indipendenza, idee d'avanguardia e senso del collettivo ti guidano, con il rischio di un eccesso di distacco.",
        "il tuo centro è fluido e sensibile: empatia, immaginazione e intuito ti rendono permeabile al mondo, e hai bisogno di confini per non disperderti.",
    ],
    "moon": [
        "le emozioni arrivano subito e forti, e trovi sicurezza quando puoi agire: reagisci d'istinto, ti passa in fretta, ma hai bisogno di spazio per sfogarti.",
        "cerchi sicurezza nel corpo, nella routine e nelle cose che puoi toccare: ti calmano il cibo, la natura, la stabilità, mentre i cambiamenti improvvisi ti destabilizzano.",
        "elabori ciò che senti parlandone e scrivendone: hai bisogno di stimoli e di compagnia mentale, e l'umore cambia facilmente, come il tempo.",
        "hai grande sensibilità e ricettività: la Luna è nel suo segno, quindi memoria, famiglia e protezione contano moltissimo, con umori a onde che seguono le fasi.",
        "hai bisogno di sentirti visto e apprezzato per stare bene: le tue emozioni sono calde, teatrali e generose, e soffrono quando manca il riconoscimento.",
        "trovi sicurezza quando hai ordine e qualcosa di utile da fare: tendi a analizzare le emozioni invece di viverle, e l'ansia si calma con piccoli gesti concreti.",
        "stai bene quando c'è armonia: eviti i conflitti, cerchi compagnia e bellezza, e hai bisogno dell'altro per capire che cosa provi davvero.",
        "le emozioni sono profonde, riservate e tenaci: ami e soffri senza mezze misure, ricordi tutto, e ti serve fiducia prima di aprirti.",
        "il tuo bisogno emotivo è la libertà: ti ossigenano viaggi, idee e ottimismo, mentre ti pesa ogni vincolo che sa di gabbia.",
        "mostri poco ciò che senti e ti proteggi con il controllo: fin dall'infanzia hai imparato a cavartela da solo, e oggi la sicurezza viene dal lavoro e dalla serietà.",
        "ti proteggi con un certo distacco: hai bisogno di spazio, di amicizie libere e di sentirti diverso, e fai fatica con le emozioni troppo possessive.",
        "assorbi gli stati d'animo di chi ti sta intorno: hai empatia e immaginazione, a volte con un po' di confusione, e ti servono momenti di solitudine e di silenzio per ricaricarti.",
    ],
    "mercury": [
        "pensi e parli in modo diretto, veloce e impaziente: ami le idee nuove e le discussioni accese, e rischi di rispondere prima di aver ascoltato.",
        "ragioni con calma e concretezza: la mente è lenta a convincersi ma salda una volta decisa, con un buon senso pratico e una certa ostinazione.",
        "la mente è agile e curiosa, quasi a casa propria: impari in fretta, colleghi tutto con tutto e ti annoi se non c'è varietà.",
        "pensi attraverso le emozioni e la memoria: comunichi con tatto e ricordi ciò che conta per te, ma ti ferisci per una parola detta male.",
        "comunichi con sicurezza e un po' di scena: parli per convincere, ami le idee grandi e creative, e vuoi essere ascoltato con attenzione.",
        "hai una mente analitica e precisa, nel suo segno: noti i dettagli, organizzi e correggi, e puoi diventare troppo critico verso te stesso e gli altri.",
        "valuti sempre i due lati di una questione: hai diplomazia, ami il confronto elegante e fatichi a decidere quando troppe opinioni sono valide.",
        "la tua mente è investigativa: vai a fondo, intuisci ciò che non viene detto e custodisci i segreti, con una certa tendenza al sospetto.",
        "pensi in grande, per principi e visioni: hai franchezza, amore per lo studio e per i viaggi, con il rischio di essere troppo categorico o poco attento ai particolari.",
        "ragioni con metodo e prudenza: parli poco, pianifichi a lungo termine e dai peso all'esperienza, con un umorismo asciutto.",
        "hai una mente originale e anticonformista: idee in anticipo sui tempi, amore per la logica e per i gruppi di pensiero, ma anche rigidità sulle proprie convinzioni.",
        "pensi per immagini e intuizioni più che per schemi: hai ricettività, poesia e creatività, e puoi faticare con i dettagli e le scadenze.",
    ],
    "venus": [
        "ami con slancio e senza giri di parole: ti attrae la conquista, e l'entusiasmo iniziale va tenuto vivo oltre la prima fiammata.",
        "Venere è nel suo segno: cerchi affetti stabili, piacere dei sensi e bellezza concreta, porti fedeltà e generosità, e fatichi a lasciare andare ciò che ami.",
        "ti innamori delle persone con cui puoi parlare: leggerezza, ironia e varietà sono il tuo modo di amare, con la sfida di non disperdere i legami.",
        "ami proteggendo e nutrendo: cerchi intimità e un senso di famiglia, porti tenerezza ma anche sensibilità al rifiuto, e dai molto valore ai ricordi.",
        "ami in grande, con calore e generosità: ti piacciono i gesti belli, il corteggiamento e il piacere condiviso, e vuoi sentirti scelto con orgoglio.",
        "esprimi l'affetto con gesti utili e attenzioni concrete: porti discrezione e selettività, e fai fatica a credere di meritare un amore senza difetti.",
        "Venere è a casa: cerchi armonia, bellezza e relazioni equilibrate, e il tuo stile è raffinato; la difficoltà è farti rispettare senza evitare i conflitti.",
        "ami con totalità e passione: cerchi legami profondi, intensi e fedeli, con una vena possessiva o gelosa da riconoscere.",
        "cerchi un amore che sia anche un'avventura: ti attira chi allarga i tuoi orizzonti, e ami la libertà quanto l'intimità.",
        "ami con serietà e lentezza: costruisci i legami nel tempo, scegli con prudenza e dai valore alla lealtà più che alle emozioni vistose.",
        "ami in modo libero e originale: l'amicizia è la base di ogni legame, e hai bisogno di spazio e di una certa stranezza condivisa.",
        "ami con dedizione e romanticismo: sei compassionevole, sognatore e capace di sacrificio, con il rischio di idealizzare e di perderti nell'altro.",
    ],
    "mars": [
        "Marte è nel suo segno: agisci subito, con coraggio e istinto competitivo, e la sfida è canalizzare la fretta e l'irritabilità.",
        "agisci con lentezza ma con grande tenacia: poche scintille, molta resistenza, e quando ti arrabbi ci mette tempo a passarti.",
        "l'energia va in mille direzioni: hai rapidità, gusto per il dibattito e per il multitasking, e fai fatica a portare a termine un solo obiettivo per volta.",
        "agisci con cautela e per vie indirette: ti muovi per proteggere ciò che ami, e la rabbia si esprime con silenzi, suscettibilità e ritiro.",
        "agisci con fierezza, determinazione e voglia di essere al centro: trascini gli altri con generosità, e la sfida è non ferirti nell'orgoglio.",
        "l'energia va nel lavoro ben fatto: hai metodo e instancabilità nei dettagli, e puoi consumarti con la critica e con l'ansia di prestazione.",
        "agisci con garbo, e ti è difficile prendere posizione da solo: combatti per la giustizia ma eviti lo scontro diretto, finché non esplodi.",
        "Marte è molto potente: energia profonda, strategica e tenace, senza paura di andare fino in fondo, con un lato di rancore da non coltivare.",
        "agisci con entusiasmo e voglia di libertà: hai spirito sportivo, schiettezza e coraggio, ma tendi a esagerare e a promettere più di quanto mantieni.",
        "Marte è in esaltazione: energia disciplinata, ambizione costante e capacità di sacrificio, con una grande resistenza alla fatica.",
        "agisci in modo originale e imprevedibile: ti batti per le cause collettive e per l'indipendenza, con una certa ribellione verso le regole altrui.",
        "agisci per ispirazione più che per piano: l'energia è fluida, a volte indiretta o poco costante, e rende meglio quando serve un ideale o una persona da aiutare.",
    ],
    "jupiter": [
        "fiducia, ottimismo e spirito d'iniziativa: la fortuna arriva quando osi per primo, mentre il pericolo è sopravvalutare le tue forze.",
        "crescita lenta e solida: prosperità, gusto per il piacere e per i beni materiali, con il rischio di eccedere nel comfort e di diventare troppo possessivo.",
        "espansione attraverso studio, contatti e curiosità: ti arricchiscono le conoscenze e le conversazioni, ma c'è il rischio di disperdere l'attenzione.",
        "Giove è in esaltazione: generosità, senso della famiglia e della protezione, con una fortuna che passa dagli affetti e da un ambiente accogliente.",
        "crescita nell'espressione di sé: ti espandi con creatività, fiducia e magnanimità, e ti serve guardare che il desiderio di applausi non diventi vanità.",
        "migliori attraverso servizio, competenza e cura dei dettagli: l'abbondanza arriva dal lavoro fatto bene, mentre il perfezionismo limita la fiducia.",
        "fortuna nelle relazioni e nei patti: cerchi giustizia, equilibrio e collaborazione, e cresci attraverso le persone con cui ti allei.",
        "crescita attraverso crisi, risorse condivise e trasformazione: fiducia profonda e magnetica, con il rischio di eccessi o di ossessione per il controllo.",
        "Giove è a casa: ottimismo, ricerca di senso, viaggi e fede nel futuro, con un'espansione che chiede responsabilità per non diventare dispersione.",
        "crescita attraverso disciplina, pazienza e impegno: la fortuna premia gli sforzi costanti, e il pericolo è un'ambizione troppo rigida o pessimista.",
        "crescita attraverso idee innovative, gruppi e progetti sociali: hai apertura e tolleranza, e la fortuna arriva quando condividi una visione.",
        "Giove è nel suo segno: compassione, spiritualità e fede nell'invisibile, con una generosità che può diventare confusione o difficoltà a porre limiti.",
    ],
    "saturn": [
        "la maturità passa dall'imparare a guidarti da solo: prove su autonomia e iniziativa, con pazienza da sviluppare dove tendi a essere impulsivo.",
        "le lezioni riguardano sicurezza, valore e risorse: costruisci con lentezza qualcosa che dura, e superi la paura di perdere ciò che hai.",
        "le prove riguardano il pensiero e la comunicazione: parli con cautela, impari a concentrarti e a fidarti del tuo modo di studiare e di esprimerti.",
        "le sfide riguardano famiglia, emozioni e protezione: puoi aver sentito mancanza di calore, e il compito è diventare tu stesso una base sicura.",
        "le prove riguardano autostima ed espressione di sé: ti pesa mostrarti, e la maturità arriva quando ti permetti di brillare senza bisogno di conferme.",
        "serietà e senso del dovere nel lavoro: Saturno è a suo agio, ma l'autocritica può diventare ansia, e il compito è accettare l'imperfezione.",
        "Saturno è in esaltazione: dai importanza a impegno, lealtà e giustizia nelle relazioni, e impari a costruire patti equilibrati con maturità.",
        "le prove riguardano fiducia, controllo e legami profondi: impari a lasciar andare ciò che non puoi dominare, e a trasformare la paura in forza.",
        "le lezioni riguardano fede, studi e senso della vita: dubiti delle certezze facili, e costruisci una filosofia personale con il tempo.",
        "Saturno è nel suo segno: ambizione, disciplina e senso della responsabilità, con la sfida di non lavorare solo per dovere né di ritenerti sempre insufficiente.",
        "Saturno è a casa: dai struttura alle idee e alle cause collettive, e le prove riguardano libertà e appartenenza, tra regole e originalità.",
        "le sfide riguardano limiti, confini e fiducia nell'invisibile: impari a dare forma ai sogni, e a sostenere sensibilità e compassione senza sacrificarti.",
    ],
    "uranus": [
        "generazione di pionieri: impulso a rompere gli schemi, a inventare e a ribellarsi con forza; personalmente chiede il coraggio di essere diverso.",
        "cambiamenti che toccano denaro, terra e valori: la voglia di libertà si scontra con il bisogno di sicurezza, e porta a nuovi modi di possedere.",
        "generazione dell'informazione e delle idee nuove: mente brillante, curiosità e comunicazione non convenzionale, con una certa irrequietezza di pensiero.",
        "svolte che riguardano famiglia, casa e appartenenza: porta a ridefinire che cosa sia un nido, e a cercare la sicurezza interiore più che quella ereditata.",
        "originalità nell'espressione di sé: creatività non convenzionale, forte bisogno di essere unico, con un carattere ribelle e magnetico.",
        "innovazione nel lavoro, nella salute e nei metodi: porta a nuove tecniche e a una mente analitica ma indipendente, con un rapporto speciale con le regole del quotidiano.",
        "ridefinisce relazioni e patti: cerchi legami liberi e paritari, con scelte improvvise in amore e il compito di unire indipendenza e impegno.",
        "trasformazioni intense e improvvise su temi profondi: sessualità, potere, risorse condivise; generazione dai forti scossoni e dall'insofferenza al controllo.",
        "apertura a idee, culture e filosofie nuove: ribellione a dogmi e convenzioni, con spirito pionieristico e bisogno di verità personale.",
        "cambiamenti nelle strutture, nelle istituzioni e nel lavoro: porta a ristrutturare ciò che è rigido, con una spinta a innovare dall'interno.",
        "Urano è nel suo segno: visione umanitaria, tecnologia e originalità, con una forte spinta verso il futuro e la libertà di pensiero.",
        "intuizioni improvvise e sensibilità fuori dagli schemi: porta a nuove forme di spiritualità e immaginazione, con rischio di dispersione e di evasione.",
    ],
    "neptune": [
        "ideali di pionieri e visioni di nuovi inizi: sogni di eroismo e di rinascita, con un'ispirazione che chiede di diventare azione concreta.",
        "sensibilità per la natura, il corpo e il valore delle cose: ideali di bellezza e sicurezza, con il rischio di illusioni su denaro e possesso.",
        "immaginazione nel pensiero e nella parola: idee, immagini e media che sfumano il confine tra vero e verosimile, con un'intuizione che chiede chiarezza.",
        "ideali di famiglia, di patria e di accoglienza: forte sensibilità emotiva e nostalgia, con la tentazione di idealizzare le origini.",
        "sogni di gloria e creatività teatrale: ispirazione artistica e fascino, con un'immagine di sé che può essere idealizzata o disperdersi.",
        "ideali di servizio e di guarigione: sensibilità per ciò che è utile e puro, con il rischio di confusione sul lavoro e sulla salute.",
        "ideali di armonia e di amore perfetto: sensibilità estetica e relazionale, con il pericolo di idealizzare l'altro e di evitare i conflitti.",
        "intuizione profonda e fascino per il mistero: sensibilità psichica, desiderio di fusione, e tendenza a nascondere ciò che si sente davvero.",
        "ideali di fede, viaggio e ricerca spirituale: visioni ampie e utopie, con il pericolo di credere troppo e senza verificare.",
        "sogni che prendono forma nelle strutture: ideali messi alla prova dalla realtà, con il compito di dare concretezza all'ispirazione.",
        "ideali collettivi e sogni di fraternità: sensibilità verso la comunità e la tecnologia, con il rischio di perdersi in utopie astratte.",
        "Nettuno è nel suo segno: intuizione, compassione e spiritualità molto forti, ma anche confusione, dissolvenza dei confini e bisogno di radicamento.",
    ],
    "pluto": [
        "generazione di rinnovamento radicale e di spinte di pioniere: il potere personale nasce dal coraggio di ricominciare da zero.",
        "trasformazioni profonde su denaro, possesso e valori: il potere passa dalle risorse concrete e dal rapporto con ciò che si vuole trattenere.",
        "cambiamenti che toccano mente, linguaggio e informazione: spinta a scavare nella verità delle parole e a trasformare il modo di pensare.",
        "trasformazione nei legami familiari e nelle radici: forti emozioni di appartenenza, e il compito di rigenerare il concetto di casa e di protezione.",
        "spinta intensa all'espressione di sé e alla creatività: il potere personale passa dalla volontà e dal riconoscimento, con il rischio di orgoglio.",
        "trasformazione del lavoro, della salute e delle abitudini: il potere nasce dalla competenza, e spinge a purificare e perfezionare.",
        "ridefinizione dei legami e dei patti: il potere passa nelle relazioni, con il compito di bilanciare controllo e fiducia nell'altro.",
        "Plutone è nel suo segno: forza psicologica profonda, capacità di rinascita e di rigenerazione, con un rapporto intenso con potere e crisi.",
        "trasformazione di credenze, fede e visioni del mondo: il potere nasce dalla verità personale, con rischio di fanatismo o dogmatismo.",
        "trasformazione di istituzioni, ruoli e strutture di potere: il potere passa dalla responsabilità e dalla capacità di ricostruire.",
        "trasformazioni collettive e tecnologiche: il potere sta nei gruppi e nelle idee, con il compito di unire individualità e comunità.",
        "dissoluzione e rinascita su piani spirituali e collettivi: potere nascosto nell'empatia e nell'intuizione, con il rischio di perdita dei confini.",
    ],
}

# ----------------------------------------------------------------------------------------------
# Angoli: Ascendente e Medio Cielo per segno
# ----------------------------------------------------------------------------------------------
ASC_SIGN = [
    "ti presenti in modo diretto e vivace: gli altri ti vedono coraggioso, impaziente e pronto a muoverti per primo, e il primo impatto è energico.",
    "dai un'impressione di calma, solidità e affidabilità: ti muovi con lentezza, curi il corpo e la presenza, e gli altri percepiscono sicurezza.",
    "dai un'impressione di curiosità, comunicazione e vivacità: parli volentieri, ti muovi e ti adatti con facilità, e il tuo primo tratto è la leggerezza e l'intelligenza pronta.",
    "dai un'impressione di sensibilità, accoglienza e un po' di riservatezza: ti si nota per un lato protettivo, con la tendenza a leggere l'ambiente prima di esporti.",
    "hai una presenza che si nota: sicurezza, calore e un modo teatrale di entrare in scena, con il desiderio di essere visto e riconosciuto.",
    "dai un'impressione di ordine, attenzione e discrezione: dai un'impressione di competenza e di praticità, con uno sguardo analitico e un certo pudore.",
    "dai un'impressione di cortesia, eleganza e diplomazia: ti presenti con garbo e cerchi subito il contatto, con il desiderio di piacere e di mantenere l'armonia.",
    "hai una presenza intensa e magnetica: sguardo penetrante, riservatezza e un'aria di mistero, e gli altri percepiscono una forza trattenuta.",
    "dai un'impressione di apertura, entusiasmo e schiettezza: ti presenti con ottimismo e franchezza, con un'aria da viaggiatore e un po' di irrequietezza.",
    "dai un'impressione di serietà, compostezza e responsabilità: con un tratto di maturità, con un fare prudente che a volte nasconde timidezza.",
    "dai un'impressione di originalità, indipendenza e un po' di distacco: ti si nota per una certa diversità, con un modo amichevole ma poco convenzionale.",
    "dai un'impressione di dolcezza, sfuggevolezza e ricettività: ti adatti all'ambiente, hai uno sguardo sognante, e la tua immagine cambia facilmente con il contesto.",
]
MC_SIGN = [
    "cerchi una carriera in cui poter iniziare, guidare e fare da pioniere: ti realizzi con autonomia, iniziativa e obiettivi personali chiari.",
    "vuoi una carriera stabile, che produca risultati concreti: ti realizzi con costanza, qualità, bellezza e sicurezza materiale.",
    "ti realizzi in lavori di comunicazione, di scambio e di varietà: l'immagine pubblica è quella di una persona curiosa, informata e versatile.",
    "ti realizzi in ruoli di cura, protezione e accoglienza: l'immagine pubblica è sensibile e familiare, e il successo passa dal sostenere gli altri.",
    "ti realizzi nei ruoli visibili e creativi: vuoi lasciare un segno personale, essere riconosciuto e guidare con generosità.",
    "ti realizzi con competenza, metodo e utilità: l'immagine pubblica è quella di un professionista affidabile e attento ai dettagli.",
    "ti realizzi nelle relazioni, nella diplomazia e nelle professioni che richiedono gusto e giustizia: l'immagine pubblica è armoniosa e collaborativa.",
    "ti realizzi in ruoli che richiedono profondità, ricerca e trasformazione: l'immagine pubblica ha forza, riservatezza e un certo potere.",
    "ti realizzi in ambiti di visione, insegnamento, viaggio e filosofia: l'immagine pubblica è ottimista, aperta e orientata al significato.",
    "Il Medio Cielo è nel suo segno: ti realizzi con ambizione, disciplina e responsabilità, e l'immagine pubblica è seria e autorevole.",
    "ti realizzi in campi innovativi, collettivi o fuori dagli schemi: l'immagine pubblica è originale, indipendente e rivolta al futuro.",
    "ti realizzi in ruoli di ispirazione, di aiuto e di creatività: l'immagine pubblica è sensibile e sfumata, con una vocazione non sempre lineare.",
]

# ----------------------------------------------------------------------------------------------
# Nodi, Chirone, Lilith per segno
# ----------------------------------------------------------------------------------------------
NODE_N = [  # il Nodo Nord invita a sviluppare…
    "autonomia, coraggio e iniziativa personale", "calma, concretezza e fiducia nelle proprie risorse",
    "curiosità, ascolto e comunicazione leggera", "cura di sé, radici ed emozioni espresse",
    "creatività, cuore e fiducia nel mostrarti", "praticità, metodo e servizio concreto",
    "cooperazione, ascolto dell'altro e equilibrio", "profondità emotiva e capacità di fidarti e trasformarti",
    "fede, visione ampia e ricerca di significato", "responsabilità, maturità e costruzione a lungo termine",
    "partecipazione al gruppo e originalità condivisa", "compassione, intuizione e affidamento",
]
NODE_S = [  # il Nodo Sud porta con sé…
    "l'abitudine a fare da solo e a combattere per tutto", "l'attaccamento a comodità, possesso e sicurezza",
    "il vizio di restare in superficie e di disperdersi in mille cose", "il rifugio nel passato, nella famiglia e nelle emozioni conosciute",
    "il bisogno di essere al centro e di piacere", "l'iper-controllo, la critica e il senso del dovere",
    "la tendenza a dipendere dagli altri e a evitare il conflitto", "il controllo, la gelosia e l'intensità emotiva",
    "la fuga verso mete lontane e le prediche", "il peso del dovere e la rigidità",
    "il distacco e il bisogno di appartenere a un gruppo", "la dispersione, l'evasione e il vittimismo",
]
CHIRON_SIGN = [
    "la ferita riguarda il diritto di esistere e di affermarti: hai dubitato di poter agire per te stesso, e guarisci insegnando agli altri il coraggio.",
    "la ferita riguarda il valore personale e la sicurezza materiale: il lavoro è sentirti degno senza dover possedere, e poi dare stabilità a chi ne ha bisogno.",
    "la ferita riguarda la parola e il sentirsi capiti: hai vissuto un blocco nell'espressione, e guarisci aiutando gli altri a trovare le parole.",
    "la ferita riguarda la famiglia e il senso di appartenenza: hai sentito mancanza di nido, e guarisci creando un luogo accogliente per te e per gli altri.",
    "la ferita riguarda l'espressione di sé e il riconoscimento: hai temuto di non essere visto, e guarisci permettendo agli altri di brillare.",
    "la ferita riguarda il sentirsi abbastanza e il perfezionismo: hai vissuto la critica, e guarisci con accettazione e cura pratica.",
    "la ferita riguarda le relazioni e il sentirti scelto: hai sofferto per l'equilibrio nei legami, e guarisci aiutando gli altri a incontrarsi.",
    "la ferita riguarda fiducia, potere e intimità: hai conosciuto tradimenti o perdite, e guarisci accompagnando gli altri nelle loro crisi.",
    "la ferita riguarda il senso e la fede: hai vissuto un'idea di verità che ti ha deluso, e guarisci aiutando gli altri a ritrovare la direzione.",
    "la ferita riguarda autorità e successo: hai sentito di non essere mai abbastanza, e guarisci dando struttura e guida con umanità.",
    "la ferita riguarda l'appartenenza e il sentirti diverso: hai vissuto esclusione, e guarisci creando spazi in cui ognuno può essere sé stesso.",
    "la ferita riguarda i confini e la sensibilità: hai assorbito il dolore degli altri, e guarisci con compassione e radicamento.",
]
LILITH_SIGN = [
    "l'istinto represso è la rabbia e il bisogno di indipendenza: rivendichi il diritto di dire no e di agire senza chiedere permesso.",
    "l'istinto represso riguarda il corpo, il piacere e il possesso: rivendichi il diritto di desiderare e di prenderti il tempo che ti serve.",
    "l'istinto represso riguarda la parola e la curiosità: rivendichi il diritto di dire ciò che pensi, anche quando è scomodo.",
    "l'istinto represso riguarda le emozioni e i bisogni di cura: rivendichi il diritto di sentire, di proteggerti e di non dover accudire sempre.",
    "l'istinto represso riguarda l'orgoglio e il desiderio di essere visto: rivendichi il diritto di brillare senza scuse.",
    "l'istinto represso riguarda il senso critico e il bisogno di ordine: rivendichi il diritto di essere imperfetto e di rifiutare il dovere di servire sempre.",
    "l'istinto represso riguarda il conflitto e la verità nei legami: rivendichi il diritto di essere onesto anche a costo dell'armonia.",
    "l'istinto represso è quello più profondo, intenso e sessuale: rivendichi il diritto a emozioni potenti e a una verità senza maschere.",
    "l'istinto represso riguarda la libertà e le convinzioni: rivendichi il diritto di cercare e di dire ciò che per te è vero, senza dogmi.",
    "l'istinto represso riguarda il potere e le regole: rivendichi il diritto di non rispettare strutture che non ti rappresentano.",
    "l'istinto represso riguarda la diversità e l'indipendenza: rivendichi il diritto di non conformarti e di essere eccentrico.",
    "l'istinto represso riguarda la fantasia, la fusione e la fuga: rivendichi il diritto di sognare e di ritirarti senza giustificazioni.",
]

# ----------------------------------------------------------------------------------------------
# Asteroidi: tema + (per segno) la sfumatura dallo stile del segno
# ----------------------------------------------------------------------------------------------
ASTEROID_THEME = {
    "ceres": "il modo di nutrire e di sentirsi nutriti (cibo, cura, cicli di perdita e ritorno)",
    "pallas": "il modo di usare strategia, disegno e senso di giustizia",
    "juno": "il modo di vivere l'impegno, il patto e la fedeltà",
    "vesta": "il modo di dedicarti e di concentrarti su ciò che consideri sacro",
}
SIGN_STYLE = ["con slancio e impulsività", "con concretezza e lentezza", "con curiosità e leggerezza",
              "con sensibilità e protezione", "con generosità e orgoglio", "con precisione e senso critico",
              "con diplomazia e ricerca di equilibrio", "con intensità e profondità",
              "con ottimismo e desiderio di libertà", "con disciplina e ambizione",
              "con originalità e distacco", "con empatia e fantasia"]

# ----------------------------------------------------------------------------------------------
# Case
# ----------------------------------------------------------------------------------------------
HOUSE_AREA = ["persona, aspetto e iniziativa", "denaro, risorse e valori personali",
              "comunicazione, studio e ambiente vicino", "casa, famiglia e radici",
              "creatività, amore e piacere", "lavoro quotidiano e salute",
              "partner e contratti", "crisi, beni condivisi e sessualità",
              "viaggi, studi superiori e convinzioni", "carriera e reputazione",
              "amici, gruppi e progetti", "interiorità, ritiro e ciò che è nascosto"]
HOUSE_EXP = [
    "È la casa di come ti presenti e di come inizi le cose: ciò che qui si trova segna il tuo primo impatto e il tuo stile personale.",
    "È la casa di ciò che possiedi, guadagni e consideri prezioso: qui si vede il tuo rapporto con il denaro e con il valore di te stesso.",
    "È la casa della mente quotidiana: parole, spostamenti brevi, fratelli e vicini, e il modo in cui impari e racconti.",
    "È la casa delle radici: la famiglia, la casa, il passato e il bisogno profondo di sentirsi al sicuro.",
    "È la casa del piacere e della creatività: amore, figli, gioco, hobby e tutto ciò che ti fa sentire vivo.",
    "È la casa del lavoro concreto e della salute: le abitudini, i compiti e il modo in cui ti prendi cura di corpo e routine.",
    "È la casa dell'altro: partner, soci, avversari dichiarati e i patti che stringi.",
    "È la casa delle trasformazioni: crisi, eredità, intimità profonda, debiti, ciò che si condivide e ciò che si lascia morire.",
    "È la casa dell'orizzonte: viaggi, studi, fede, filosofia e il bisogno di dare un senso a ciò che vivi.",
    "È la casa del ruolo pubblico: carriera, obiettivi, responsabilità e il modo in cui sei visto dal mondo.",
    "È la casa della collettività: amicizie, gruppi, speranze e progetti per il futuro.",
    "È la casa dell'invisibile: solitudine, sogni, inconscio, ritiri e cose che resti a lungo senza dire.",
]
HOUSE_KIND = {
    "angolare": "Casa angolare: l'effetto è evidente e si nota subito dall'esterno, spesso è un tema centrale della tua vita.",
    "succedente": "Casa succedente: l'energia si consolida e produce risultati nel tempo, con tendenza a trattenere e costruire.",
    "cadente": "Casa cadente: l'energia lavora in modo più interno e adattivo, meno visibile ma importante per la crescita.",
}
def _kind(h: int) -> str:
    return "angolare" if h in (1, 4, 7, 10) else "succedente" if h in (2, 5, 8, 11) else "cadente"

# come ciascun corpo «abita» una casa ({a} = ambito della casa)
HOUSE_FRAME = {
    "sun": "identità e vitalità cercano qui il loro terreno di espressione",
    "moon": "il bisogno di sicurezza emotiva passa da questo settore della vita",
    "mercury": "la mente si attiva e si esprime soprattutto su questi temi",
    "venus": "cerchi armonia, piacere e valore in questo settore",
    "mars": "energia e iniziativa si concentrano su questi temi",
    "jupiter": "fiducia, crescita e buona sorte si manifestano attraverso questo settore",
    "saturn": "responsabilità, prove e maturità ti accompagnano su questi temi",
    "uranus": "in questo settore arrivano scosse, libertà e novità",
    "neptune": "ideali, intuizione e a volte confusione toccano questo settore",
    "pluto": "trasformazione profonda e temi di potere riguardano questo settore",
    "true_node": "la direzione di crescita si gioca in questo settore", "mean_node": "la direzione di crescita si gioca in questo settore",
    "true_south_node": "talenti e abitudini già acquisiti si concentrano in questo settore", "mean_south_node": "talenti e abitudini già acquisiti si concentrano in questo settore",
    "chiron": "la ferita e la capacità di guarire toccano questo settore",
    "mean_lilith": "l'istinto represso o ribelle emerge in questo settore",
    "ceres": "il bisogno di nutrire e di essere nutrito passa da questo settore",
    "pallas": "intelligenza strategica e creativa si applicano a questo settore",
    "juno": "patti, impegno e fedeltà si giocano in questo settore",
    "vesta": "dedizione e concentrazione si rivolgono a questo settore",
}

# ----------------------------------------------------------------------------------------------
# Natura del corpo, retrogradazione, come lavorarci
# ----------------------------------------------------------------------------------------------
ESSENCE = {
    "sun": "identità, volontà e vitalità", "moon": "emozioni, bisogni e memoria", "mercury": "pensiero, parola e apprendimento",
    "venus": "affetti, piacere e valori", "mars": "azione, desiderio e aggressività sana", "jupiter": "fiducia, crescita e senso",
    "saturn": "limiti, struttura e maturità", "uranus": "libertà, cambiamento e originalità", "neptune": "intuizione, ideali e dissoluzione dei confini",
    "pluto": "trasformazione, potere e rigenerazione", "true_node": "direzione evolutiva", "mean_node": "direzione evolutiva",
    "true_south_node": "bagaglio del passato", "mean_south_node": "bagaglio del passato", "chiron": "ferita e guarigione",
    "mean_lilith": "istinto e parte rifiutata", "ceres": "nutrimento e cura", "pallas": "strategia e giustizia",
    "juno": "impegno e fedeltà", "vesta": "dedizione e focus", "asc": "presentazione e primo impatto", "mc": "vocazione e ruolo pubblico",
}
TIP = {
    "sun": "Chiediti dove ti senti più te stesso e dove invece reciti una parte: scegli ogni settimana un'azione che sia davvero tua.",
    "moon": "Impara a riconoscere i bisogni emotivi prima che diventino umore: una routine di cura (sonno, pasti, silenzio) è la tua base.",
    "mercury": "Scrivi ciò che pensi prima di dirlo e verifica che l'altro abbia capito: la chiarezza è il tuo strumento di lavoro.",
    "venus": "Nomina ciò che apprezzi e ciò che non sopporti nei legami: i tuoi valori vanno detti, non solo sentiti.",
    "mars": "Dai all'energia uno sfogo regolare (sport, progetti) e ai conflitti un linguaggio chiaro: né fuga né esplosione.",
    "jupiter": "Fissa un limite alla fiducia: promettere meno e mantenere di più rende l'espansione duratura.",
    "saturn": "Trasforma la paura in piccoli impegni misurabili: la maturità arriva con la costanza, non con la perfezione.",
    "uranus": "Concediti spazi regolari di novità e indipendenza, così non devi farli esplodere nei momenti sbagliati.",
    "neptune": "Dai forma all'ispirazione (arte, meditazione, volontariato) e verifica i fatti prima di fidarti di un'idealizzazione.",
    "pluto": "Guarda in faccia ciò che vuoi controllare o che temi di perdere: lasciar andare è il punto di svolta, non una sconfitta.",
    "true_node": "Scegli ogni tanto l'azione meno comoda ma coerente con questa direzione: la crescita passa dallo sforzo.",
    "mean_node": "Scegli ogni tanto l'azione meno comoda ma coerente con questa direzione: la crescita passa dallo sforzo.",
    "true_south_node": "Riconosci il talento che già possiedi senza farne un rifugio: usalo come base, non come gabbia.",
    "mean_south_node": "Riconosci il talento che già possiedi senza farne un rifugio: usalo come base, non come gabbia.",
    "chiron": "Non cercare di eliminare la ferita: usa ciò che hai imparato per sostenere chi ci passa, e chiedi aiuto quando serve.",
    "mean_lilith": "Dai voce a ciò che reprimi in modo sicuro (scrittura, arte, confronto franco), senza distruggere ciò che ti è caro.",
    "ceres": "Controlla se dai e ricevi cura in modo equilibrato: nutrire gli altri senza dimenticarti di te.",
    "pallas": "Metti per iscritto una strategia e un principio di giustizia in cui credi: la lucidità funziona meglio con un piano.",
    "juno": "Chiarisci che cosa significano per te fedeltà e impegno, e parlane apertamente nei legami importanti.",
    "vesta": "Proteggi ogni giorno un piccolo spazio di concentrazione: ciò che curi con costanza diventa la tua forza.",
    "asc": "Osserva come ti vedono gli altri e confrontalo con come ti senti: l'Ascendente è una porta, non una maschera.",
    "mc": "Scrivi che cosa vuoi che resti del tuo lavoro: la direzione pubblica diventa chiara quando è una scelta consapevole.",
}
RETRO_INNER = ("Retrogrado: l'energia si rivolge verso l'interno. Tende a esprimersi con più riflessione e meno immediatezza, "
               "e spesso matura rivedendo e riprendendo in mano ciò che ha già vissuto.")
RETRO_OUTER = ("Retrogrado (come accade ai pianeti lenti per una parte dell'anno): il tema opera in profondità, "
               "è meno esteriore e chiede un lavoro personale di consapevolezza.")

# Dignità tradizionali (+ i tre pianeti moderni nei segni che gli si associano)
DOMICILE = {"sun": [4], "moon": [3], "mercury": [2, 5], "venus": [1, 6], "mars": [0, 7], "jupiter": [8, 11], "saturn": [9, 10],
            "uranus": [10], "neptune": [11], "pluto": [7]}
EXALT = {"sun": 0, "moon": 1, "mercury": 5, "venus": 11, "mars": 9, "jupiter": 3, "saturn": 6}
DETRIMENT = {k: [(s + 6) % 12 for s in v] for k, v in DOMICILE.items()}
FALL = {k: (s + 6) % 12 for k, s in EXALT.items()}
RULER_MODERN = ["mars", "venus", "mercury", "moon", "sun", "mercury", "venus", "pluto", "jupiter", "saturn", "uranus", "neptune"]
RULER_TRAD = ["mars", "venus", "mercury", "moon", "sun", "mercury", "venus", "mars", "jupiter", "saturn", "saturn", "jupiter"]


def _dignity(key: str, sign: int) -> str | None:
    if sign in DOMICILE.get(key, []):
        return "domicilio"
    if EXALT.get(key) == sign:
        return "esaltazione"
    if sign in DETRIMENT.get(key, []):
        return "esilio"
    if FALL.get(key) == sign:
        return "caduta"
    return None


DIGNITY_TXT = {
    "domicilio": "è nel proprio segno (domicilio): si esprime in modo naturale, diretto e coerente con la sua natura.",
    "esaltazione": "è in esaltazione: viene valorizzato e trova più facilmente le occasioni per mostrare il meglio di sé.",
    "esilio": "è in esilio, cioè in un segno opposto al proprio: lavora con più fatica e richiede consapevolezza e adattamento.",
    "caduta": "è in caduta: cerca la sua misura con più insicurezza, ma da questo può maturare qualità profonde.",
}


def _degree_note(deg: float) -> str | None:
    if deg >= 29:
        return "Si trova all'ultimo grado del segno (grado anaretico): c'è urgenza di concludere e di portare a compimento ciò che questo tema rappresenta."
    if deg < 1:
        return "Si trova al primissimo grado del segno: l'espressione è pura, appena iniziata, e chiede di essere messa alla prova."
    return None


# ----------------------------------------------------------------------------------------------
def _sign_text(p: dict) -> str | None:
    k, s = p["key"], p["sign"]
    if k in PLANET_SIGN:
        return PLANET_SIGN[k][s]
    if k == "asc":
        return ASC_SIGN[s]
    if k == "mc":
        return MC_SIGN[s]
    if k in ("true_node", "mean_node"):
        return f"la direzione di crescita passa per {NODE_N[s]}."
    if k in ("true_south_node", "mean_south_node"):
        return f"il bagaglio che porti con te comprende {NODE_S[s]}."
    if k == "chiron":
        return CHIRON_SIGN[s]
    if k == "mean_lilith":
        return LILITH_SIGN[s]
    if k in ASTEROID_THEME:
        return f"{ASTEROID_THEME[k]} si esprime {SIGN_STYLE[s]}."
    return None


def _house_texts(p: dict) -> list[str]:
    h = p.get("house")
    if not h or p["key"] in ("asc", "mc"):
        return []
    frame = HOUSE_FRAME.get(p["key"])
    if not frame:
        return []
    return [f"Casa {h} ({HOUSE_AREA[h - 1]}): {frame}.", HOUSE_EXP[h - 1], HOUSE_KIND[_kind(h)]]


def body_reading(p: dict, by_key: dict) -> dict:
    """Lettura di un singolo corpo. `by_key` = tutti i punti e gli angoli del tema, per i reggenti."""
    k, s = p["key"], p["sign"]
    sign_name = SIGN_NAMES[s]
    out_sign = _sign_text(p)
    extra: list[str] = []
    dg = _dignity(k, s) if k in DOMICILE or k in EXALT else None
    if dg:
        extra.append(f"{p['name']} {DIGNITY_TXT[dg]}")
    dn = _degree_note(p["deg_in_sign"])
    if dn:
        extra.append(dn)
    if p.get("retrograde") and "node" not in k and k not in ("asc", "mc"):
        extra.append(RETRO_OUTER if k in ("uranus", "neptune", "pluto", "chiron", "saturn", "jupiter") else RETRO_INNER)
    if k in ("asc", "mc"):
        for rk, tag in ((RULER_MODERN[s], "reggente"), (RULER_TRAD[s], "reggente tradizionale")):
            r = by_key.get(rk)
            if not r or (tag == "reggente tradizionale" and RULER_TRAD[s] == RULER_MODERN[s]):
                continue
            hh = f", in casa {r['house']}" if r.get("house") else ""
            tgt = "al tuo modo di presentarti" if k == "asc" else "alla tua direzione pubblica"
            extra.append(f"Il {tag} è {r['name']}, in {SIGN_NAMES[r['sign']]}{hh}: {ESSENCE.get(rk, '')} diventano il filo conduttore di questo punto "
                         f"e danno {tgt} una tinta {SIGN_STYLE[r['sign']].replace('con ', 'di ', 1)}.")
    return {"key": k, "name": p["name"], "glyph": p["glyph"], "position": p["formatted"],
            "title": f"{p['name']} in {sign_name}" + (f", casa {p['house']}" if p.get("house") and k not in ("asc", "mc") else ""),
            "essence": ESSENCE.get(k, ""), "sign_title": f"{p['name']} in {sign_name}",
            "sign": (out_sign[:1].upper() + out_sign[1:]) if out_sign else None, "house_title": f"{p['name']} in casa {p['house']}" if p.get("house") and k not in ("asc", "mc") else None,
            "house": _house_texts(p), "extra": extra, "tip": TIP.get(k, "")}


def placements(chart: dict) -> list[dict]:
    pts = chart["points"] + chart["angles"]
    by = {p["key"]: p for p in pts}
    order = ["asc", "mc"]
    seq = [p for p in chart["angles"] if p["key"] in order] + chart["points"]
    return [body_reading(p, by) for p in seq]


ANGLE_FRAME = {"asc": "il tuo modo di presentarti entra in contatto con questo settore",
               "mc": "la tua direzione pubblica incrocia questo settore",
               "dc": "ciò che cerchi negli altri passa da questo settore", "ic": "le tue radici profonde toccano questo settore"}


def cross_house_text(key: str, name: str, house: int, owner: str, into: str, owner_kind: str, mode: str) -> list[str]:
    """Interpretazione di un corpo di una configurazione che cade in una casa di un'altra (case incrociate)."""
    frame = HOUSE_FRAME.get(key) or ANGLE_FRAME.get(key, "questa energia si manifesta in questo settore")
    if owner_kind == "moment":
        note = "Poiché si tratta di un momento nel tempo, indica il settore del tema in cui questa energia è attiva ora."
    elif mode == "synastry":
        note = ("In una relazione indica il terreno in cui questa energia viene sentita, stimolata o messa alla prova dall'altra persona: "
                "è un tema di scambio, non un destino.")
    else:
        note = "Indica il settore dell'altro tema in cui questa energia entra in gioco."
    return [f"{name} ({owner}) cade nella casa {house} di {into} ({HOUSE_AREA[house - 1]}): {frame}.",
            HOUSE_EXP[house - 1], note]
