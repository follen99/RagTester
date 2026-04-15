# ToDos
- Fare in modo che nella schermata "runs", per ogni test run si controlli se tutte le domande del golden dataset sono state già fatte al rag. in caso contrario mostrare uno stato diverso da "completed" nella card della run, facendo capire che non tutte le domande sono state poste al rag.

---

### 1. Dashboard di Comparazione (Analisi Comparativa)
Il cuore scientifico non è la singola esecuzione, ma il confronto.
* **Obiettivo:** Creare una tab "Compare" per confrontare due o più Run (es. *Llama 3 vs Mistral* o *Top-K=3 vs Top-K=10*).
* **Output:** Generazione automatica di **Radar Charts** per le metriche e tabelle di **Win Rate** (Modello A vs Modello B). È il materiale visivo fondamentale per i risultati della tesi.

### 2. Red Teaming & Security (Il "Gancio" Pubblicazione)
La sicurezza dei RAG è un tema caldissimo e meno inflazionato della semplice accuratezza.
* **Obiettivo:** Inserire test per **Prompt Injection** (istruzioni malevole nella query) e **Context Poisoning** (dati corrotti nel database).
* **Valore:** Trasforma il tool in un framework di *Security Assessment*, aumentando drasticamente le chance di pubblicazione in ambito IEEE/ACM.

### 3. Meta-Evaluation (Validazione del Giudice)
Devi dimostrare scientificamente che il tuo "LLM-as-a-judge" è affidabile.
* **Obiettivo:** Implementare una modalità **Human-in-the-loop** dove l'utente valida o corregge il voto dell'IA.
* **Metrica:** Calcolare il **Coefficiente Kappa di Cohen** per misurare l'allineamento tra umano e IA. Senza questo dato, la metodologia della tesi è attaccabile.

### 4. Green AI & Efficienza Ingegneristica
Aggiungi una dimensione di sostenibilità e costi all'analisi.
* **Obiettivo:** Sfruttare i dati hardware per calcolare il **consumo energetico (Watt/ora)** e il **costo per 1k token**.
* **Analisi:** Studiare il trade-off: *"Vale la pena consumare il 400% di energia in più per un incremento di accuratezza del 5%?"*

### 5. RAG Multi-Turn (Sessioni Conversazionali)
Passa dal test a domanda singola alla valutazione della memoria.
* **Obiettivo:** Testare la capacità del sistema di gestire **coreferenze** (es. "Chi è il suo CEO?" riferito a un'azienda citata prima).
* **Valore:** Analizzare la degradazione del contesto nel tempo, un aspetto critico nei chatbot reali spesso ignorato dai benchmark standard.
