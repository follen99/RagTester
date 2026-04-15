Il backend che abbiamo implementato nello step precedente è **già in grado** di gestire la riesecuzione, l'aggiunta o la sovrascrittura su run già completate. Il problema è puramente di frontend: l'interfaccia attuale nasconde il bottone "Run" / "Execute" appena la run passa allo stato "completed". 

Dobbiamo semplicemente sbloccare quei bottoni in modo che appaiano sempre (a meno che la run non stia attivamente girando).

Ecco le due modifiche al file **`app/static/js/views/runs.js`**:

### Modifica 1: Sbloccare il bottone nella lista delle run
Cerca la funzione `refreshRunsList`. Trova questa riga (circa a metà del map della tabella):

```javascript
// TROVA:
${r.status === "pending" ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${r.id})">Run</button>` : ""}
```

Sostituiscila in modo che il bottone appaia sempre se non è in esecuzione:
```javascript
// SOSTITUISCI CON:
${r.status !== "running" ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${r.id})">Run</button>` : ""}
```

### Modifica 2: Sbloccare il bottone nel dettaglio della run
Cerca la funzione `openRunDetail`. Trova la definizione della variabile `isRunning` e l'HTML del bottone:

```javascript
// TROVA:
  const isRunning = ["pending", "running"].includes(run.status);
  const isComplete = run.status === "completed";
  
  // ... (poco sotto nell'HTML) ...
  ${isRunning ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${rid})">▶ Execute</button>` : ""}
```

Cambia la logica per mostrare il bottone in qualsiasi stato diverso da "running":
```javascript
// SOSTITUISCI IL BLOCCO CON:
  const isRunning = run.status === "running";
  const isComplete = run.status === "completed";
  
  // ... (poco sotto nell'HTML, aggiorna la riga del bottone Execute) ...
  ${!isRunning ? `<button class="btn-primary btn-sm" onclick="executeRun(${pid}, ${rid})">▶ Execute</button>` : ""}
```

**Fatto.** Ora potrai cliccare "Run" anche sulle run già completate o in errore. Cliccandolo si aprirà la modale inserita nello step precedente, permettendoti di scegliere se fare *Resume* (ignora i completati, fa solo i pending/falliti), *Append* (aggiunge le nuove domande del dataset) o *Overwrite* (cancella i vecchi risultati e rifà tutto).

2