# 🌿 Green AI & SCI Telemetry System — Nodo HPE DL380A

Progetto per il corso di **Architetture e Sistemi Software Distribuiti**. 
Questo repository raccoglie l'infrastruttura di osservabilità e il middleware per il monitoraggio energetico, computazionale e termico, finalizzato al calcolo dello score **Software Carbon Intensity (SCI)** secondo le specifiche della *Green Software Foundation*, applicato a carichi di lavoro AI sul nodo hardware HPE ProLiant DL380A.

---

## 🏗️ Architettura del Sistema e Componenti

L'infrastruttura è containerizzata tramite Docker Compose e si compone di tre layer principali:

1. **Prometheus (Time-Series Database):** 
   Esegue lo scraping periodico (con intervallo fisso a **15 secondi**) delle metriche esposte dai sensori hardware iLO del server, dalle sonde ambientali e dall'unità di raffreddamento a liquido (LCP).
2. **Grafana (Visualization Layer):** 
   Piattaforma di dashboarding per l'analisi in tempo reale del consumo energetico (Potenza istantanea in W, Energia cumulativa in Wh), del carico di CPU e Memory Bus, della frequenza operativa (DVFS) e del gradiente termico ($\Delta T$).
3. **Telemetry REST API (FastAPI Middleware):** 
   Un microservizio sviluppato in Python che astrae la complessità di Prometheus. Agisce da livello di transazione esponendo endpoint REST per calcolare l'energia consumata e le emissioni operative in base a finestre temporali personalizzate, esportando dataset puliti in formato JSON o CSV.

---

## 🔌 Come è fatta l'API REST

L'API è esposta sulla porta `8000` (documentazione interattiva Swagger disponibile su `http://localhost:8000/docs`). 

Espone principalmente due endpoint:

* **`GET /api/v1/telemetry/summary`**
  * **Cosa fa:** Riceve un intervallo temporale (`start` ed `end` in timestamp UNIX), calcola l'energia totale del server ($E$ in Wh) e della CPU tramite integrazione discreta sui campionamenti a 15s, estrae le medie di utilizzo e temperatura, e calcola lo score **SCI** normalizzato rispetto alle unità funzionali $R$ fornite ($SCI = \frac{E \times I}{R}$).
  * **Parametri principali:** `start`, `end`, `functional_units` ($R$), `carbon_intensity_g_kwh` ($I$, default Italia ~250 gCO2eq/kWh).

* **`GET /api/v1/telemetry/timeseries`**
  * **Cosa fa:** Estrae le serie storiche allineate a passo 15s di tutte le metriche della dashboard.
  * **Parametri principali:** `start`, `end`, `format` (impostabile su `json` oppure `csv`). Restituisce un dataset tabellare pronto per essere importato in script R o Python per analisi statistiche, matrici di correlazione o PCA.

---

## 🚀 Guida Rapida

Assicuratevi di essere connessi alla VPN universitaria UniSannio (per raggiungere i sensori hardware) e di avere Docker attivo. Nella cartella `docker/` eseguite:

```bash
docker compose up -d --build
```

Servizi attivi:
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (Importate il file dashboard_grafana.json per visualizzare la dashboard configurata).
- API Middleware: http://localhost:8000/docs.
```
