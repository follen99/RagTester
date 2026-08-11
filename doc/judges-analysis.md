# Campagna giudici → cap. 8: guida operativa

Due sezioni, due destinatari:

- **[Sezione 1](#sezione-1--per-lutente-cosa-fare)** — la checklist per te: come
  produrre i file e cosa consegnare a una chat nuova.
- **[Sezione 2](#sezione-2--briefing-per-lagente-ai)** — il briefing da
  incollare (o far leggere) a un agente AI che parte da zero: cosa ha in mano,
  cosa deve notare, quali analisi fare e con quali soglie.

Fonte completa di metodologia, formule e trappole:
`~/Documents/uni-repos/tesi-magistrale/doc/passaggi-campagna-giudici.md`.
I riferimenti `§4.x` puntano al cap. 4 Parte II della tesi (`src/cap4.tex`),
che è metodologia dichiarata *ex ante* e **non va toccata**.

---

# Sezione 1 — per l'utente: cosa fare

## Passo 1 — genera i due file (5 minuti)

Avvia l'app (`python run.py`), poi:

```bash
# A) Digest L1-L4 dell'app — SEMPRE con campaign_id
curl -X POST localhost:5000/api/projects/7/judges/export-digest-md \
     -H 'Content-Type: application/json' -d '{"campaign_id": 2}' \
     -o doc/digest_campagna2.md

# B) Disaggregazioni §4.12 (non serve l'app avviata)
python scripts/analyze_campaign.py --campaign-id 2 --out doc/campagna2_412.md
```

In alternativa al punto A: tab **Giudici** → riquadro «Export per analisi
esterna» → selettore **Ambito** su «Campagna #2» → *Digest completo (.md)*.

> ⚠️ **Senza `campaign_id` gli export sono sbagliati** per questa analisi:
> includono 11 valutazioni estranee alla campagna e ne falsano ripetizioni,
> copertura e σ_agg. Il selettore Ambito su «Tutto il progetto» è il default
> ma **non** è ciò che serve qui.

Il digest impiega ~5 s (calcola anche 48 bootstrap). Sono ~57 KB + ~6 KB:
entrambi leggibili interamente da una chat.

## Passo 2 — cosa consegnare alla chat nuova

Tre file, in questo ordine:

1. `doc/judges-analysis.md` (questo file) — l'agente legge la **Sezione 2**;
2. `doc/digest_campagna2.md` — L1-L4;
3. `doc/campagna2_412.md` — disaggregazioni §4.12, collegio, costi.

Più, se la chat ha accesso al filesystem, il percorso della metodologia:
`~/Documents/uni-repos/tesi-magistrale/doc/passaggi-campagna-giudici.md`.

**Non allegare i CSV.** Lo `scores-csv` è ~67k righe / 12 MB: satura il
contesto senza aggiungere nulla che non sia già nei due digest.

Prompt di apertura suggerito:

> Devo scrivere il cap. 8 (risultati sperimentali) della mia tesi magistrale.
> Leggi la Sezione 2 di `doc/judges-analysis.md`, poi
> `doc/digest_campagna2.md` e `doc/campagna2_412.md`. Non leggere i CSV.
> Partiamo dalla struttura del capitolo e dal punto 8.1.

## Passo 3 — se servono numeri che non sono nei digest

L'app li calcola su richiesta (risposte da poche decine di numeri):

```bash
curl "localhost:5000/api/projects/7/judges/campaign/2/stats?metric=faithfulness&repetition=2"
curl "localhost:5000/api/projects/7/judges/campaign/2/noise-floor?judge_model=llama3.2:3b"
curl -X POST localhost:5000/api/projects/7/judges/campaign/2/bootstrap \
     -H 'Content-Type: application/json' \
     -d '{"judge_model":"gemma-4-31b-it","run_id_a":47,"run_id_b":95,"epsilon":0.56}'
```

## Passo 4 — prima di generare le tabelle definitive

- [ ] `runs.name` della run 98 porta ancora il prefisso `ollama/`
      (`rag_model` è già corretto). Comparirà così nelle tabelle di stabilità.
- [ ] Le due campagne si chiamano entrambe «Campagna senza nome»: rinominale
      dalla tab Giudici se ti servono nel testo.
- [ ] Le modifiche al codice (export scopati per campagna, CRUD campagne,
      `scripts/analyze_campaign.py`) **non sono committate**.

---

# Sezione 2 — briefing per l'agente AI

*Da qui in poi il destinatario è un agente che non ha mai visto questo
progetto. Leggi tutto prima di aprire i digest.*

## 2.1 Cosa è stato fatto e cosa devi fare

L'utente ha condotto una **campagna di meta-valutazione**: la domanda di
ricerca è *«un SLM locale può sostituire un LLM grande nel ruolo di giudice
(LLM-as-judge) per valutare sistemi RAG?»*. Otto modelli-giudice hanno
valutato le stesse risposte prodotte da sette configurazioni RAG, tre volte
ciascuno. Il tuo compito è **scrivere il cap. 8 (risultati sperimentali)**,
non rifare i calcoli: sono già fatti e sono nei due digest.

Vincolo forte: il cap. 4 dichiara la metodologia *ex ante* e non è
modificabile. Le soglie sono quelle, anche quando i dati non le rispettano —
è proprio la loro immutabilità a rendere il risultato non accomodante.

## 2.2 Il disegno sperimentale

**Campagna #2**, `project_id = 7`, **completa**: 8 giudici × 7 run × 3
ripetizioni = **168 celle**, substrato congelato di **700 item** (100 per run).
R=3 per tutti eccede il minimo di §4.9.3 (R≥2).

Le sette run sono sette **generatori** diversi; i giudici sono in gran parte
gli stessi modelli. Mappa indispensabile per leggere le tabelle:

| Run | Modello generatore | Il giudice omonimo esiste? |
|---|---|---|
| 47 | `qwen3.5:4b-q4_K_M` | sì → cella `self` |
| 48 | `llama3.2:3b` | sì → cella `self` |
| 50 | `llama3.2:1b` | sì → cella `self` |
| 51 | `phi3.5:3.8b` | sì → cella `self` |
| 53 | `qwen3.5:0.8b-q8_0` | sì → cella `self` |
| 95 | `gemma-4-31b-it` | sì → cella `self` |
| 98 | `tripolskypetr/gemma4-uncensored-aggressive:latest` | sì → cella `self` |

L'ottavo giudice, **`gemini-3.1-flash-lite-preview`**, non genera nulla: è il
valutatore **esterno** richiesto da §4.10.5, la sua riga è priva di diagonale
per costruzione e fornisce l'ancoraggio non contaminato dall'autovalutazione.

`affinity` classifica ogni cella: `self` (giudice = generatore), `family`
(stessa famiglia di modelli, es. `gemma-4-31b-it` sulla run 98) o `hetero`.

## 2.3 I quattro livelli, e perché l'ordine conta

I livelli sono **gerarchici**: il fallimento di uno rende i successivi privi
di significato. Un giudice che non produce giudizi validi non ha una
stabilità da misurare; un giudice instabile non ha un accordo interpretabile.
Scrivi il capitolo in quest'ordine.

| Livello | Cosa misura | Dove leggerlo |
|---|---|---|
| **L1** affidabilità operativa | il giudice produce un giudizio strutturato? copertura, φ, second opinion | digest §1 |
| **L2** pavimento di rumore | quanto varia rivalutando gli stessi item? σ_agg, MAE_intra → **ε** | digest §1-bis e §3.1 |
| **L3** concordanza | i giudici concordano fra loro? α, bias, MAE, ρ, **η** | digest §2, §3.2, §3.3 |
| **L4** invarianza | le conclusioni sul RAG cambiano cambiando giudice? β̂, τ, bootstrap, TOST | digest §3.4, §3.5 |

**L2 va scritto prima di L3/L4 anche se sembra un dettaglio tecnico**: è dove
il capitolo *fissa* ε (il margine di equivalenza), motivandolo dai dati invece
di stipularlo. Senza ε nessuno dei tre esiti di §4.11.2 è dichiarabile.

## 2.4 Cosa i dati dicono già — verifica ciascuna affermazione nei digest

Questi sono i risultati che saltano fuori; sono la spina dorsale del
capitolo, ma **ricontrollali sui digest** invece di citarli da qui.

**L1 — nessun giudice fallisce operativamente.** Copertura 100% per sette
giudici su otto; `gemma-4-31b-it` è al 99,8% (2096/2100). Zero sentinelle
`-1` residue. φ non discrimina: il livello L1 **non** cede, nemmeno sul
modello *uncensored aggressive* su cui §4.9.1 se lo aspettava. È un risultato
in sé e va detto.

Ma guarda i **second opinion** (rivalutazioni innescate da un giudizio
sospetto): `llama3.2:3b` ne ha 516 su 2100 (**24,6%**), contro 0-90 di tutti
gli altri. Un caso verificato a mano (`result_id = 3660`) mostra un
fallimento di giudizio **confermato da due chiamate indipendenti concordi**
(correttezza = 0 su una risposta corretta e ben ancorata al contesto).
Conclusione da scrivere esplicitamente: **l'accordo intra-giudice non implica
correttezza**, e un giudice può essere stabilmente sbagliato.

**L2 — il rumore è piccolo, quindi ε è stretto.** σ_agg va da 0,131
(gemma4-uncensored) a 0,822 (llama3.2:3b); ε = 2·σ_agg va da 0,26 a 1,64.
Nota la dissociazione: σ_agg (stabilità del **punteggio aggregato**) è piccola
anche per giudici il cui MAE_intra **per item** è grande (llama3.2:3b: σ_agg
0,822 ma MAE_intra 8,52). Un giudice può essere instabile sul singolo item e
stabile in media — sono due proprietà diverse e il capitolo deve distinguerle.

**L3 — l'accordo è basso ovunque e il disaccordo non è rumore.** α di
Krippendorff ≈ 0,24 su `avg_quality` (0,14-0,28 secondo la metrica), stabile
sulle tre ripetizioni. E soprattutto **η ≫ 1 per tutte le 28 coppie**
(da 2,3 a 38): il disaccordo fra due giudici è ovunque molto più grande del
rumore con cui ciascuno dissente da sé stesso. Nessun disaccordo è
archiviabile come variabilità di campionamento.

**Severità (α_j del modello additivo, `avg_quality`, rip. 1):** da −22,46
(`llama3.2:3b`, severissimo) a +14,31 (`gemma4-uncensored`, indulgente).
Il giudice esterno gemini sta a +3,61, la baseline grande gemma a +2,43.
La severità è **una costante additiva**, quindi da sola non compromette una
graduatoria: è questa la ragione per cui L4 può salvarsi mentre L3 fallisce.

**Self-enhancement — non dimostrato, a tutte e tre le ripetizioni.** |Δ_self|
(1,0-1,8) resta sotto la dispersione dei residui eterologhi (≈4,6). La
formulazione corretta è *«non si è dimostrato alcun self-enhancement»*, non
*«non c'è self-enhancement»*: è il controllo di falsificazione di §4.10.5 che
non scatta, e va scritto così. Δ_family è negativo (≈ −2,5): i giudici sono
semmai **più severi** verso i parenti.

**L4 — la graduatoria regge, l'equivalenza no.** τ fra graduatoria grezza e
corretta su β̂: 0,905-1,000 secondo la ripetizione. Ordine corretto:
`47 > 95 > 51 > 48 > 98 > 53 > 50`. Ma il **TOST non dichiara equivalenza in
nessuno dei 48 confronti** adiacenti: con ε ≤ 1,64 e margini fra generatori di
diversi punti, le configurazioni non sono intercambiabili sotto nessun giudice.
Attenzione a non confondere i due esiti: *«la graduatoria non cambia»* e
*«le configurazioni sono equivalenti»* sono affermazioni diverse, e qui la
prima è vera e la seconda falsa.

**Disaggregazioni (§4.12) — `negation` è dove tutto si rompe.** α = 0,020
contro 0,32-0,34 di factual/standard/reformulation, con **72 punti** di
escursione fra il giudice più severo (`llama3.2:3b`: 17,8) e il più indulgente
(`gemma4-uncensored`: 90,3). Sulla stessa categoria si concentra quasi tutta
la severità di llama3.2:3b. È il risultato più forte delle disaggregazioni e
merita una sottosezione propria: **la capacità di giudicare non è uniforme sul
tipo di domanda**, e una media complessiva la nasconde.

**Collegio (§4.12.1, esplorativa).** Mediana per item dei 6 giudici locali.
Riproduce la media del giudice esterno quasi esattamente (bias −0,02) ma
sbaglia gli item (MAE 19,4, ρ 0,43) e ricostruisce male la graduatoria
(τ = 0,619 contro il β̂ corretto). Da riportare come esplorativa dichiarando
che la regola di aggregazione non è stata ottimizzata sui dati.

**Costo (§4.12.2).** Mediana sec/item: gemini 2,0 · llama1b 5,0 · llama3b 7,0
· phi3.5 7,0 · qwen0.8b 9,0 · uncensored 13,0 · qwen4b 16,0 · gemma-31b 23,0.
Il giudice cloud piccolo è **il più veloce e fra i più affidabili**: è un
argomento contro la sostituzione con SLM locali che il capitolo deve
registrare.

## 2.5 Trappole di interpretazione — non negoziabili

- **⊥ non è 0.** Il punteggio `-1` è la sentinella di «nessun giudizio»; lo
  `0` è un giudizio («risposta del tutto errata»). Confonderli sottostima
  sistematicamente proprio i giudici meno capaci, cioè dove la misura deve
  discriminare (§4.8). Nei digest il filtro è già applicato.
- **Esclusione a coppie, per metrica**, mai a liste: un item entra nel
  confronto A-B su una metrica se e solo se *entrambi* i punteggi sono validi,
  e lo stesso item può essere ammissibile su una metrica e non su un'altra.
- **L3 esclude la diagonale.** Le celle `self` entrano nell'analisi del bias,
  non in quella della concordanza (§4.10.4). Nei digest è già così: la sezione
  η dichiara «N run 5» o «6» invece di 7 proprio per questo.
- **ρ e τ sono indefiniti, non nulli**, quando un giudice assegna lo stesso
  punteggio a tutti gli item. Va riportato come non calcolabile, mai
  convertito in zero (§4.9.3).
- **Riporta *n* accanto a ogni statistica** (§4.8). Non è uniforme: la rip. 1
  di `gemma-4-31b-it` ha 3 celle incomplete — run 47 (99/100), run 51 (98/100),
  run 98 (99/100), con `n_failed = 0`, quindi item **saltati**, non falliti.
- **I confronti *fra* giudici usano la ripetizione 1** per convenzione
  (§4.9.3); la variabilità fra ripetizioni è trattata separatamente in L2.
  Il digest segue già questa convenzione.

## 2.6 Struttura del capitolo

Il cap. 8 (`src/cap8.tex`, `cap:risultati_sperimentali`) segue il cap. 4 senza
riscriverlo:

1. **Disegno e substrato** — giudici, run, item congelati, ripetizioni; ogni
   deviazione dal protocollo dichiarata qui.
2. **L1 — affidabilità operativa.** Copertura e φ per giudice, φ presentato
   come risultato. Avvertenza §4.9.1: φ è confrontabile solo a parità di
   vincoli di decodifica, e i giudici serviti via Google non sono sotto lo
   stesso regime dei locali via Ollama.
3. **L2 — pavimento di rumore** e la **dichiarazione di ε** che ne discende.
4. **L3 — concordanza.** Matrice α, poi le statistiche a coppie (b, MAE, s_δ,
   limiti di accordo, ρ), poi η. Diagonale esclusa.
5. **Self-enhancement.** Δ_self e Δ_fam per metrica, e il controllo di
   falsificazione con la matrice completa dei residui.
6. **L4 — invarianza delle conclusioni.** Graduatoria grezza vs β̂, τ,
   inversioni con IC bootstrap, conservazione del segno, TOST entro ε.
7. **Disaggregazioni** (§4.12) e **collegio** (§4.12.1).
8. **Costo** per giudice (§4.12.2).
9. **Esito per ciascun candidato** secondo i tre casi di §4.11.2:
   *sostituibile* / *sostituibile previa ricalibrazione* / *non sostituibile*.
10. **Minacce alla validità** (§4.14): asimmetria dei vincoli di decodifica
    Google vs Ollama, molteplicità dei confronti (28 coppie × 5 metriche),
    numerosità disuguale sulle 3 celle incomplete.

**Provenienza del disegno.** `judge_campaigns.params` (campagna 2) registra
l'intera storia delle modifiche, ed è la fonte da citare nel punto 1:
`substrate_extensions` documenta che il substrato della run 95 è stato
completato il **2026-08-03** (+90 item, 6 celle riaperte) — cioè *prima* di
qualunque analisi, e che i 90 item aggiunti sono *i rimanenti*, non un
sottoinsieme scelto guardando i risultati. Ci sono anche `judges_added` (il
giudice esterno §4.10.5, aggiunto a campagna congelata) e
`repetitions_queued`. Leggilo con:
`sqlite3 data/rag_tester.db "SELECT params FROM judge_campaigns WHERE id=2"`.

**Regola di rendicontazione** (§4.11, §4.13, da `dodge2019showyourwork`):
riporta **tutti** i coefficienti calcolati, anche quelli sfavorevoli
all'ipotesi di sostituibilità, il numero di osservazioni per ciascuno, le
soglie dichiarate *ex ante* e le analisi previste ma non condotte.

## 2.7 Se ti serve un numero che non c'è

**Non leggere i CSV.** Lo `scores-csv` è ~67k righe / 12 MB e satura il
contesto senza aggiungere nulla. Chiedi all'utente di lanciare una di queste
(risposte JSON da poche decine di numeri):

- `GET  /api/projects/7/judges/campaign/2/stats?metric=<m>&repetition=<n>`
  — modello additivo, self-enhancement con matrice residui, graduatoria, α.
- `GET  /api/projects/7/judges/campaign/2/noise-floor?judge_model=<m>`
  — MAE_intra fra rip. 1 e 2.
- `POST /api/projects/7/judges/campaign/2/bootstrap`
  — body `{judge_model, run_id_a, run_id_b, metric?, repetition?, epsilon?}`.

Oppure di rigenerare i digest (vedi Sezione 1, passo 1). Se serve davvero il
dato grezzo, gli altri export sono in `app/routes/judges.py` sezione
`# ── Export (§7.5)` — tutti richiedono `campaign_id` per essere corretti:

| Export | Contenuto | Livello |
|---|---|---|
| `export-digest-md` | l'artefatto principale: L1-L4 completo | L1-L4 |
| `export-reliability-csv` | una riga per cella: copertura, falliti, second opinion, tentativi | L1 |
| `export-stability-csv` | test-retest per (giudice × run × metrica) + riga `__aggregate__` con σ_agg | L2 |
| `export-agreement-csv` | bias, MAE, s_δ, ρ per coppia × metrica × {overall, run, categoria} | L3 |
| `export-scores-csv` | long/tidy, una riga per (run, item, giudice, metrica) — **non leggerlo** | grezzo |

Nello `scores-csv` due colonne di ripetizione **non** coincidono: `repetition`
è l'ordine cronologico delle versioni, `campaign_repetition` è quella del
disegno. Per L2/L4 va usata la seconda (sfasate di +1 per `gemma-4-31b-it`
sulle run 53/95/98 e `phi3.5:3.8b` sulla run 48, dove esisteva una
valutazione anteriore alla campagna).

## 2.8 Nota tecnica: perché `campaign_id` è obbligatorio

Nel progetto 7 esistono 11 `evaluation_versions` estranee alla campagna #2
(7 baseline `models/gemini-3.1-flash-lite-preview`, 3 valutazioni manuali di
`gemma-4-31b-it`, 1 cella di Campagna #1 di `phi3.5:3.8b`). Fino ad agosto
2026 gli export erano project-wide e producevano tre errori:

1. **9 identità-giudice invece di 8** — `models/gemini-...` e `gemini-...`
   sono lo stesso modello con stringhe diverse, e venivano confrontati fra loro;
2. **il confronto non usava la ripetizione 1 della campagna** — le coppie si
   costruivano sulla versione cronologicamente più vecchia, che per gemma
   (run 53/95/98) e phi3.5 (run 48) è una valutazione fuori campagna: su
   run 95 significava gemma su **10** item contro gli altri su 100;
3. **σ_agg gonfiato** — le versioni estranee contavano come ripetizioni: gemma
   risultava con R=4 e σ_agg 0,587 invece di 0,280, quindi ε **doppio**.

Risolto alla fonte in `judge_agreement.list_campaign_judges`. I digest allegati
sono già generati con lo scoping corretto: se ne rigeneri uno, verifica che
l'intestazione dica «campagna #2» e non «progetto 7».
