# RagTester — Documento di Riferimento Accademico

**Strumento:** Piattaforma per benchmarking di sistemi RAG (Retrieval-Augmented Generation)  
**Contesto:** Tesi magistrale — riferimenti tecnici e letteratura rilevante

---

## 1. Definizione del Problema e Contesto Scientifico

RagTester affronta la **valutazione sistematica di sistemi RAG**, un problema aperto nella letteratura su NLP e Information Retrieval. Il tool implementa un pipeline di benchmark end-to-end che collega tre aree di ricerca distinte:

| Area | Problema affrontato | Letteratura chiave |
|------|---------------------|-------------------|
| **RAG Evaluation** | Mancanza di metriche standardizzate per valutare qualità di retrieval e generazione | Es et al. (2023) "RAG-Flow", Gao et al. (2023) "Retrieval-Augmented Generation for Large Language Models: A Survey" |
| **LLM-as-a-Judge** | Costi e bias della valutazione umana; necessità di evaluatori automatici | Zheng et al. (2023) "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena"; Li et al. (2023) "Auto-J" |
| **Synthetic Data Generation** | Creazione scalabile di golden dataset per testare RAG su domini specifici | Yu et al. (2023) "Large Language Model as Attributed Training Data Generator"; Gunasekar et al. (2023) |

Il tool si posiziona nella tradizione dei **benchmark framework** come:
- **RAGAS** (Es et al., 2023): metriche faithfulness, answer relevance, context precision — RagTester implementa metriche analoghe (correctness, context relevance, faithfulness, answer relevance).
- **ARES** (Saad-Falcon et al., 2023): framework di valutazione RAG con LLM judge.
- **TruLens** (TruEra): piattaforma di valutazione RAG con feedback loop.

---

## 2. Architettura e Decisioni di Design Rilevanti

### 2.1 Metriche di Valutazione (4 dimensioni, scala 0-100)

RagTester adotta un framework di valutazione **multidimensionale** tipico della letteratura RAG:

| Metrica | Definizione | Riferimento letterario |
|---------|-------------|------------------------|
| **Answer Correctness** | Allineamento fattuale con risposta attesa | Derivata da "Answer Semantic Similarity" in RAGAS |
| **Context Relevance** | Utilità dei contesti recuperati per rispondere alla query | "Context Precision" in RAGAS; "Retrieval Accuracy" in BEIR |
| **Faithfulness** | Grounding della risposta nei contesti forniti (anti-allucinazione) | "Faithfulness" in RAGAS; "FactScore" (Min et al., 2023) |
| **Answer Relevance** | Pertinenza diretta della risposta alla query utente | "Answer Relevancy" in RAGAS |

**Rilevanza per la tesi:** Queste metriche riflettono il consenso emergente nella community RAG (cfr. survey di Gao et al., 2023) sulla necessità di valutare separatamente **retrieval quality** e **generation quality**, evitando metriche aggregate che mascherino failure modes.

### 2.2 LLM-as-a-Judge: Implementazione e Limiti

Il sistema utilizza un LLM esterno come giudice (configurabile: Ollama locale o Google Gemini). Questo approccio presenta trade-off documentati in letteratura:

- **Vantaggi:** Scalabilità, costo ridotto rispetto a valutazione umana, consistenza inter-rater (Zheng et al., 2023).
- **Limiti:** Positional bias (preferenza per risposte più lunghe), self-enhancement bias (LLM preferisce proprio stile), inconsistenza su scale numeriche (Wang et al., 2023 "Large Language Models are not Fair Evaluators").

**Mitigazioni implementate:**
- Prompt strutturato con definizioni esplicite delle metriche.
- Range vincolato 0-100 con clamping.
- Temperature bassa (0.2) per ridurre varianza.

**Riferimenti per la tesi:** 
- Zheng et al. (2023) per MT-Bench methodology.
- Wang et al. (2023) per critiche all'approccio LLM judge.
- Liu et al. (2023) "What Makes Good Data for Alignment?" per best practices nel prompt engineering di valutazione.

### 2.3 Generazione Sintetica di Golden Dataset

Il modulo `question_gen.py` implementa **synthetic QA generation** da documenti, una tecnica discussa in:

- **Yu et al. (2023):** "Large Language Model as Attributed Training Data Generator" — LLM come generatore di dati supervisionati.
- **Menick et al. (2022):** "Teaching Language Models to Self-Improve" — generazione di domande per evaluation.
- **Wei et al. (2022):** "Chain-of-Thought Prompting" — il sistema usa prompt strutturati per variare complessità (fattuali, inferenziali, comparative).

**Caratteristiche rilevanti:**
- **Deduplication:** Tracciamento di `existing_queries` per evitare ripetizioni (problema noto in synthetic data: "mode collapse" verso domande frequenti).
- **Categorizzazione:** 4 categorie built-in (standard, edge_case, adversarial, factual) che riflettono la tassonomia di robustness testing in NLP (cfr. Ribeiro et al., 2020 "Beyond Accuracy: Behavioral Testing of NLP Models").

### 2.4 Confronto Multi-Run e Visualizzazione

Il report comparativo HTML con Chart.js implementa pratiche di **reproducible benchmarking**:

- **Best-value highlighting:** Evidenziazione del miglior valore per colonna, facilitando l'analisi di trade-off (accuracy vs. latency).
- **Per-question analysis:** Drill-down a livello di singola query, essenziale per error analysis (cfr. "error analysis" in Rajpurkar et al., 2016 SQuAD).
- **Category breakdown:** Analisi stratificata per tipo di domanda, rilevante per studiare bias del sistema verso certe tipologie di query.

**Riferimenti:** 
- Dodge et al. (2019) "Show Your Work: Improved Reporting of Experimental Results" — best practices per reporting di esperimenti NLP.
- Ethayarajh et al. (2022) "Understanding Dataset Difficulty with V-Usable Information" — importanza dell'analisi per-istanza.

---

## 3. Stack Tecnologico e Scelte Implementative

| Componente | Tecnologia | Giustificazione accademica |
|------------|-----------|---------------------------|
| **Backend** | Flask + SQLite | Lightweight, reproducible, single-tenant. Confronta con framework più pesanti (Django, FastAPI) per deployment in ambienti di ricerca. |
| **Async Execution** | Threading + SQLite WAL | Modello cooperativo di cancellazione. Alternativa: Celery/RabbitMQ (più scalabile ma più complesso). Rilevante per discussione su trade-off semplicità/scalabilità. |
| **Protocolli RAG** | OpenAI API + Custom `/api/chat` | Supporto dual-stack riflette la frammentazione attuale dell'ecosistema RAG (nessuno standard dominante). |
| **Valutazione** | LLM esterno via API | Decoupling tra sistema testato e sistema valutatore, critico per evitare bias di self-evaluation. |
| **Frontend** | Vanilla JS | Minimal overhead, nessuna dipendenza da framework in rapida evoluzione. |

---

## 4. Riferimenti Bibliografici Organizzati per Tema

### 4.1 Survey e Framework RAG
1. **Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., ... & Wang, H.** (2023). Retrieval-Augmented Generation for Large Language Models: A Survey. *arXiv preprint arXiv:2312.10997*.
2. **Es, S., James, J., Espinosa-Anke, L., & Schockaert, S.** (2023). RAGAS: Automated Evaluation of Retrieval Augmented Generation. *arXiv preprint arXiv:2309.15217*.
3. **Saad-Falcon, J., Khattab, O., Potts, C., & Zaharia, M.** (2023). ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems. *arXiv preprint arXiv:2311.09476*.

### 4.2 LLM-as-a-Judge
4. **Zheng, L., Chiang, W. L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., ... & Stoica, I.** (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *NeurIPS 2023*.
5. **Wang, P., Li, L., Chen, L., Zhu, D., Lin, B., Cao, Y., ... & Sui, Z.** (2023). Large Language Models are not Fair Evaluators. *ACL 2024*.
6. **Li, M., Song, L., Mihaylov, T., & Stoyanov, V.** (2023). Auto-J: Automated Judge with Feedback. *arXiv preprint arXiv:2310.01271*.

### 4.3 Synthetic Data Generation
7. **Yu, L., Simig, D., Flaherty, C., Aghajanyan, A., Zettlemoyer, L., & Lewis, M.** (2023). Large Language Model as Attributed Training Data Generator. *ACL 2024*.
8. **Gunasekar, S., Zhang, Y., Aneja, J., Mendes, C. C. T., Del Giorno, A., Gopi, S., ... & Yang, Y.** (2023). Textbooks Are All You Need. *arXiv preprint arXiv:2306.11644*.

### 4.4 Valutazione e Metriche NLP
9. **Min, S., Krishna, K., Lyu, X., Lewis, M., Yih, W. T., Koh, P. W., ... & Hajishirzi, H.** (2023). FactScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation. *EMNLP 2023*.
10. **Rajpurkar, P., Zhang, J., Lopyrev, K., & Liang, P.** (2016). SQuAD: 100,000+ Questions for Machine Comprehension of Text. *EMNLP 2016*.
11. **Ribeiro, M. T., Wu, T., Guestrin, C., & Singh, S.** (2020). Beyond Accuracy: Behavioral Testing of NLP Models with CheckList. *ACL 2020*.

### 4.5 Benchmarking e Reproducibilità
12. **Dodge, J., Ilharco, G., Schwartz, R., Farhadi, A., Hajishirzi, H., & Smith, N.** (2019). Show Your Work: Improved Reporting of Experimental Results. *EMNLP 2019*.
13. **Ethayarajh, K., Xu, N., Muennighoff, N., Jurafsky, D., & Kiela, D.** (2022). KNN-LM Does Not Improve Open-Domain Question Answering. *arXiv preprint* — esempio di analisi per-istanza.

---

## 5. Contributi Originali del Tool (per la tesi)

| Aspetto | Descrizione | Rilevanza accademica |
|---------|-------------|----------------------|
| **Pipeline integrata** | Unifica ingestion, generazione, esecuzione, valutazione, reporting in un unico tool open-source | Molti framework (RAGAS, TruLens) sono librerie, non applicazioni end-to-end |
| **Cancellazione cooperativa** | Implementa graceful shutdown di job asincroni | Rilevante per deployment in ambienti con risorse limitate |
| **Selezione per-question** | `is_selected` flag permette subset evaluation | Supporta ablation studies e analisi di sottoinsiemi |
| **Report self-contained** | HTML singolo con embedded data e Chart.js | Facilita reproducibility e condivisione di risultati |
| **Supporto multi-endpoint** | Protocollo dual-stack (OpenAI + custom) | Riflette eterogeneità dell'ecosistema RAG attuale |

---

## 6. Limiti e Direzioni Future (discussione tesi)

| Limite | Riferimento letterario | Possibile estensione |
|--------|------------------------|----------------------|
| Token count approssimato (word split) | Usare tokenizer ufficiale del modello (Hugging Face `AutoTokenizer`) | Integrazione con `tiktoken` o tokenizer specifici |
| Valutazione su scala 0-100 senza calibrazione | Wang et al. (2023) mostrano instabilità di scale numeriche LLM | Implementare ranking pairwise (Elo rating) o Likert calibrato |
| Single-tenant, no multi-user | — | Estensione a deployment multi-utente con auth |
| No persistenza di log LLM (prompt/response) | Rilevante per audit e reproducibility | Aggiungere tabella `llm_logs` con full prompt e raw response |
| Metriche limitate a 4 dimensioni | RAGAS ne definisce 5+ (incl. context recall) | Estendere con "Context Recall" e "Answer Semantic Similarity" |

---

*Documento preparato per supporto alla stesura di tesi magistrale. I riferimenti bibliografici sono indicativi e devono essere verificati per completezza e formato di citazione richiesto dall'ateneo.*