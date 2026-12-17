# 🌿 Green AI & SCI Telemetry System — Nodo HPE DL380A

Progetto per il corso di **Architetture e Sistemi Software Distribuiti**.  
Questo repository raccoglie l'infrastruttura di osservabilità e il middleware per il monitoraggio energetico, computazionale e termico, finalizzato al calcolo dello score **Software Carbon Intensity (SCI)** secondo le specifiche della *Green Software Foundation* (ISO/IEC 21031:2024), applicato a carichi di lavoro NLP/AI sul nodo hardware HPE ProLiant DL380A.

---

## 🏗️ Architettura del Sistema e Componenti

L'infrastruttura è containerizzata tramite Docker Compose con **persistenza dei dati tramite Docker Volumes** (`grafana-data` e `prometheus-data`) e si compone di tre layer principali:

1. **Prometheus (Time-Series Database):**  
   Esegue lo scraping periodico (con intervallo fisso a **15 secondi**) delle metriche esposte dai sensori hardware iLO del server, dalle sonde ambientali e dall'unità di raffreddamento a liquido (LCP).
2. **Grafana (Visualization Layer):**  
   Piattaforma di dashboarding per l'analisi in tempo reale del consumo energetico (Potenza istantanea in W, Energia cumulativa in Wh), del carico di CPU e Memory Bus, della frequenza operativa (DVFS), del gradiente termico ($\Delta T$) e della **potenza del sistema di raffreddamento LCP** convertita in Watt ($I_{\text{LCP}} \times 380\text{ V}$).
3. **Telemetry REST API (FastAPI Middleware — `main.py`):**  
   Microservizio sviluppato in Python che astrae la complessità di Prometheus. Calcola l'energia totale di sistema sommando l'energia del server e l'energia dell'impianto di raffreddamento LCP (alimentazione industriale trifase a $380\text{ V}$), restituendo lo score SCI normalizzato sui Token elaborati ed esportando dataset puliti in formato JSON o CSV.

---

## 🔌 Come è fatta l'API REST

L'API è esposta sulla porta `8000` (documentazione interattiva Swagger disponibile su `http://localhost:8000/docs`).

Espone due endpoint principali:

- **`GET /api/v1/telemetry/summary`**
  - **Cosa fa:** Riceve un intervallo temporale (`start` ed `end` in timestamp UNIX), calcola l'energia del server ($E_{\text{server}}$) e l'energia del raffreddamento LCP ($E_{\text{LCP}}$ a $380\text{ V}$) tramite integrazione discreta sui campionamenti a 15s, ricava l'energia totale di sistema ($E_{\text{tot}} = E_{\text{server}} + E_{\text{LCP}}$) e calcola lo score **SCI** normalizzato rispetto ai **Token Totali** ($R$): $SCI = \frac{E_{\text{tot}} \times I}{R}$.
  - **Parametri principali:** `start`, `end`, `functional_units` ($R$, espresso in Token processati), `carbon_intensity_g_kwh` ($I$, default Italia $\sim 250\text{ gCO}_2\text{eq/kWh}$).

- **`GET /api/v1/telemetry/timeseries`**
  - **Cosa fa:** Estrae le serie storiche allineate a passo 15s di tutte le metriche della dashboard.
  - **Parametri principali:** `start`, `end`, `format` (`json` oppure `csv`). Restituisce un dataset tabellare pronto per analisi statistiche in Python o R.

---

## 🚀 Guida Rapida (Setup e Esecuzione Test)

### 1. Avvio dell'Infrastruttura (PC Locale)
Assicuratevi di essere connessi alla VPN universitaria **UniSannio** (per raggiungere i sensori hardware e la VM) e di avere Docker attivo. Nella cartella `docker/` eseguite:

    docker compose up -d --build

Servizi attivi:
- **Prometheus:** `http://localhost:9090`
- **Grafana:** `http://localhost:3000` (dashboard persistente; datasource Prometheus configurato su `http://prometheus:9090`).
- **API Middleware:** `http://localhost:8000/docs`

### 2. Workload AI e Dataset (Virtual Machine)
I modelli della famiglia BERT (`distilbert-base-uncased`, `bert-base-uncased`, `roberta-large`) vengono testati su finestre fisse di **300 secondi** tramite pipeline `fill-mask` (`The answer is [MASK].`) su due dataset Hugging Face:
- **Matematico (Accuratezza e Ragionamento):** `MathArena/aime_2025` (30 problemi).
- **Generico (Linguaggio e Token Usage):** `fedric95/AIME2025-Multilingual` (180 problemi).

Comandi di avvio sulla VM:
- Test matematico (es. RoBERTa-large): `python infer_bert_workload.py roberta-large 300 matematico`
- Test generico (es. DistilBERT): `python infer_bert_workload.py distilbert-base-uncased 300 generico`

### 3. Raccolta Dati e Calcolo Metriche (PC Locale)
- **Baseline Idle (5 minuti a riposo):** `python run_base_2.py`
- **Test AI sincronizzato con la VM:** `python runtest2_2.py ai_roberta_math`

Al termine dei 300 secondi, `runtest2_2.py` richiede in input i valori stampati dalla VM (**Token totali**, **Query elaborate**, **Latenza media in s/query**) per salvare i file `summary_*.json`, `timeseries_*.csv` e stampare a video lo **SCI per Token**, i **Joule per Query** e i **Joule per Token**.