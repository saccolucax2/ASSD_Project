# Green AI & SCI Telemetry System — Nodo HPE DL380A

Progetto per il corso di **Architetture e Sistemi Software Distribuiti** (Università degli Studi del Sannio).  
Questo repository raccoglie l'infrastruttura di osservabilità, il middleware REST e gli script sperimentali per il monitoraggio energetico, computazionale e termico e il calcolo dello score **Software Carbon Intensity (SCI, ISO/IEC 21031:2024)** applicato a carichi di lavoro NLP e LLM sul nodo hardware **HPE ProLiant DL380A**.

---

## Architettura del Sistema e Componenti

L'infrastruttura è containerizzata tramite Docker Compose con **persistenza dei dati tramite Docker Volumes** (`grafana-data` e `prometheus-data`) e si compone di tre layer principali:

1. **Prometheus (Time-Series Database):** esegue lo scraping periodico (passo fisso a **15 secondi**) delle metriche hardware iLO del server (`http://192.168.240.225:1880/metrics`), delle sonde termiche ($\Delta T$) e dell'unità di raffreddamento a liquido (LCP).
2. **Grafana (Visualization Layer):** dashboard real-time per potenza totale del server (W), energia cumulativa (Wh), scomposizione CPU vs Resto del Server, saturazione CPU e Memory Bus, frequenza media DVFS, gradiente termico ($\Delta T$) e **potenza del compressore LCP convertita in Watt** (`LCP_compressor_current * 380`).
3. **Telemetry REST API (FastAPI Middleware — `main.py`):** astrae Prometheus esponendo metriche aggregate, serie storiche CSV/JSON, calcolo della potenza/energia LCP a $380	ext{ V}$ e score **SCI** normalizzato per token ($R$) sia in modalità **Solo Server** (`server_only`, misura diretta iLO) sia nello scenario **Server + LCP**.

---

## Endpoint API REST (`http://localhost:8000/docs`)

- **`GET /api/v1/telemetry/summary`**
  - Riceve `start`, `end` (timestamp UNIX), `functional_units` ($R$, in token) e `carbon_intensity_g_kwh` ($I$, default Italia `250.0` gCO2eq/kWh).
  - Restituisce energia e potenza media del server, CPU, Resto del Server, potenza/energia LCP ($I_{	ext{LCP}} 	imes 380	ext{ V}$), utilizzo CPU/Memory Bus, DVFS, $\Delta T$ e score SCI sia `server_only` sia `server_plus_lcp`.
- **`GET /api/v1/telemetry/timeseries`**
  - Estrae le serie temporali allineate a passo 15 s in formato `json` oppure `csv` per analisi statistiche e grafici.

---

## Suite di Script Sperimentali (Prove del 30/11/2026)

| Script | Ambiente | Ruolo |
|---|---|---|
| `run_base.py` | PC locale | Registra la baseline idle (300 s) e salva `summary_idle.json` e `timeseries_idle.csv` |
| `infer_lingua.py` | VM (`172.31.2.150`) | Sentiment analysis su **SST-2** (`nyu-mll/glue`, 872 frasi) con DistilBERT e RoBERTa-large |
| `infer_qwen.py` | VM (`172.31.2.150`) | Domande di matematica a scelta multipla su **SuperGPQA Mathematics** (100 domande, seed 42) con Qwen2.5-0.5B e Qwen2.5-1.5B |
| `run_test.py` | PC locale | Legge `RISULTATO_VM` dalla VM, scarica `summary` e `timeseries`, calcola J/query, J/token, SCI e netto vs idle salvando `result_<test>.json` |
| `confronta.py` | PC locale | Aggrega tutte le coppie `result_*.json` + `summary_*.json`, calcola i rapporti intra-famiglia ed esporta `confronto.csv` |

---

## Guida Rapida all'Esecuzione

### 1. Avvio dello Stack (PC Locale, con VPN UniSannio attiva)
Dalla cartella `docker/` eseguire:

    docker compose up -d --build

Servizi attivi:
- **Prometheus:** `http://localhost:9090`
- **Grafana:** `http://localhost:3000`
- **API Middleware:** `http://localhost:8000/docs`

### 2. Acquisizione Baseline e Run AI
Tutte le prove sulla VM vengono eseguite su **CPU (4 thread PyTorch, singola richiesta, GPU esclusa)** per finestre di ~300 s.

1. **Baseline Idle (PC locale):** `python run_base.py`
2. **Test sulla VM (un modello alla volta, premendo INVIO al prompt `PRONTO`):**
   - DistilBERT (SST-2): `python -u infer_lingua.py distilbert-base-uncased-finetuned-sst-2-english 300 generico`
   - RoBERTa-large (SST-2): `python -u infer_lingua.py siebert/sentiment-roberta-large-english 300 generico`
   - Qwen2.5-0.5B (SuperGPQA Math): `python -u infer_qwen.py Qwen/Qwen2.5-0.5B-Instruct 300 supergpqa`
   - Qwen2.5-1.5B (SuperGPQA Math): `python -u infer_qwen.py Qwen/Qwen2.5-1.5B-Instruct 300 supergpqa`
3. **Raccolta telemetria dopo ogni modello (PC locale, incollando `RISULTATO_VM`):**
   - `python run_test.py ai_distilbert_sst2 summary_idle.json`
   - `python run_test.py ai_roberta_sst2 summary_idle.json`
   - `python run_test.py ai_qwen05_supergpqa summary_idle.json`
   - `python run_test.py ai_qwen15_supergpqa summary_idle.json`
4. **Confronto finale ed export CSV (PC locale):** `python confronta.py`

---

## Sintesi dei Risultati (30/11/2026 — Solo Server, Baseline 306,45 W)

| Famiglia | Modello | Query | Token ($R$) | Potenza (W) | Extra (W) | J/query (Netto) | J/token | SCI Solo Server (mgCO2eq/tok) | Accuratezza |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Sentiment (SST-2) | DistilBERT | 9.505 | 239.096 | 330,05 | +23,60 | 10,42 (0,745) | 0,414 | 0,0288 | 91,03% |
| Sentiment (SST-2) | RoBERTa-large | 1.289 | 32.108 | 330,30 | +23,85 | 76,87 (5,55) | 3,086 | 0,2143 | 92,47% |
| Matematica (SuperGPQA) | Qwen2.5-0.5B | 159 | 649 | 333,00 | +26,55 | 628,30 (50,09) | 153,93 | 10,69 | 15/100 |
| Matematica (SuperGPQA) | Qwen2.5-1.5B | 50 | 177 | 333,14 | +26,69 | 2098,80 (168,15) | 592,88 | 41,17 | 20/100* |

*\* Valutata in prova separata sulle 100 domande SuperGPQA. Nello scenario comprensivo di raffreddamento LCP ($P_{	ext{LCP}} = I_{	ext{LCP}} 	imes 380	ext{ V} pprox 1525	ext{--}1539	ext{ W}$), l'energia e lo SCI risultano circa $5,6	imes$ superiori.*
