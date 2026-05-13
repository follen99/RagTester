# modifiche

## runs.js

### ui
- in "test runs" la colonna "Evaluated" non si aggiorna man mano che gli elementi vengono valutati. la colonna "Avg Score" non mostra mai alcun valore, va fixato.
- deve essere possibile modificare le informazioni di ogni run (nome, modello etc), va aggiunto un tasto per modificare la run affianco al tasto "view" e prima di quello per eliminarla
- vanno rimossi i tasti "ask" e "evaluate", sono presenti all'interno della vista "view" di ogni run.
- scrolling, click, aperture di menu etc è molto lento e scattoso, può essere ottimizzato?

### logica
- durante l'evaluation, se una domanda appena valutata ha score "sospetti" (come ad esempio tutti 1, o tutti zero, etc), eseguire nuovamente la valutazione e utilizzare quindi il secondo valore come quello definitivo. questo perche potrebbe accadere che l'llm ritorna un formato non riconosciuto delle metriche di valutazione.