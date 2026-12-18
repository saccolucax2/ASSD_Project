import json
import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Uso:
#   python3 genera_grafici.py [cartella_risultati] [cartella_output]
#
# Se eseguito dentro tests/ senza argomenti, legge automaticamente da tests/risultati/
# Se eseguito dentro tests/risultati/ senza argomenti, legge dalla cartella corrente.

if len(sys.argv) > 1:
    DATA_DIR = sys.argv[1]
elif os.path.isdir("risultati"):
    DATA_DIR = "risultati"
elif os.path.isdir(os.path.join("tests", "risultati")):
    DATA_DIR = os.path.join("tests", "risultati")
else:
    DATA_DIR = "."

OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else "."
os.makedirs(OUT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.edgecolor": "#334155",
    "axes.linewidth": 0.8,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})

TESTS = [
    ("idle", "Idle", "Idle"),
    ("ai_distilbert_sst2", "DistilBERT\n(SST-2)", "DistilBERT"),
    ("ai_roberta_sst2", "RoBERTa-large\n(SST-2)", "RoBERTa-large"),
    ("ai_qwen05_supergpqa", "Qwen2.5-0.5B\n(Math)", "Qwen 0.5B"),
    ("ai_qwen15_supergpqa", "Qwen2.5-1.5B\n(Math)", "Qwen 1.5B"),
]

COLORS = ["#64748b", "#16a34a", "#0284c7", "#d97706", "#dc2626"]


def load_json(filename):
    with open(os.path.join(DATA_DIR, filename), encoding="utf-8-sig") as f:
        return json.load(f)


# 1. Caricamento dinamico di tutti i JSON e CSV
summaries = [load_json(f"summary_{key}.json") for key, _, _ in TESTS]
dfs = [pd.read_csv(os.path.join(DATA_DIR, f"timeseries_{key}.csv")) for key, _, _ in TESTS]
results = [load_json(f"result_{key}.json") for key, _, _ in TESTS[1:]]

labels = [lbl for _, lbl, _ in TESTS]
short_labels = [slbl for _, _, slbl in TESTS]
x = np.arange(len(labels))

# Calcolo metriche per query e per token allineato a confronta.py (durata integrata dall'API)
idle_power_w = summaries[0]["energy_and_power"]["server_avg_power_w"]
jq_tot, jq_net = [], []
sci_tok_srv, sci_tok_sys = [], []

for summ, res in zip(summaries[1:], results):
    ep = summ["energy_and_power"]
    sf = summ["sci_framework"]
    q = res["workload"]["queries"]
    tok = res["workload"]["tokens_R"]

    wh = ep["server_total_energy_wh"]
    durata_int = wh * 3600.0 / ep["server_avg_power_w"]
    netto_j = wh * 3600.0 - idle_power_w * durata_int

    jq_tot.append(wh * 3600.0 / q)
    jq_net.append(netto_j / q)

    # SCI in mgCO2eq / token
    o_srv = sf["server_only"]["operational_emissions_g_co2eq_O"]
    o_sys = sf["operational_emissions_g_co2eq_O"]
    sci_tok_srv.append((o_srv / tok) * 1000.0)
    sci_tok_sys.append((o_sys / tok) * 1000.0)

ratio_sst2 = jq_tot[1] / jq_tot[0]
ratio_math = jq_tot[3] / jq_tot[2]

# ==========================================
# FIGURA 1: analisi_comparativa.png (2x2)
# ==========================================
fig, axes = plt.subplots(2, 2, figsize=(14, 9.5), dpi=300)
fig.patch.set_facecolor("white")

# Pannello 1: Profilo temporale potenza server
ax = axes[0, 0]
for df, name, col in zip(dfs, short_labels, COLORS):
    t_rel = df["timestamp"] - df["timestamp"].iloc[0]
    ls = "--" if name == "Idle" else "-"
    lw = 2.2 if name == "Idle" else 1.8
    ax.plot(t_rel, df["server_power_w"], label=name, color=col,
            linestyle=ls, linewidth=lw, marker="o", markersize=3)
ax.set_title("(1) Profilo Temporale Potenza Server (iLO PSU)")
ax.set_xlabel("Tempo dall'inizio della run [s]")
ax.set_ylabel("Potenza Totale Server [W]")
ax.set_ylim(295, 352)
ax.grid(True)
ax.legend(loc="lower right", ncol=2, fontsize=8.5, frameon=True)

# Pannello 2: Scomposizione potenza media CPU vs Resto Server
ax = axes[0, 1]
cpu_p = [s["energy_and_power"]["cpu_avg_power_w"] for s in summaries]
oth_p = [s["energy_and_power"]["other_components_avg_power_w"] for s in summaries]
tot_p = [s["energy_and_power"]["server_avg_power_w"] for s in summaries]

ax.bar(x, cpu_p, width=0.55, label="Potenza CPU (iLO)", color="#166534")
ax.bar(x, oth_p, width=0.55, bottom=cpu_p, label="Resto del Server (RAM, PSU, I/O)",
       color="#cbd5e1", edgecolor="#475569", linewidth=0.7)
for i, (tot, c) in enumerate(zip(tot_p, cpu_p)):
    delta_str = f"\n(+{tot - tot_p[0]:.1f} W)" if i > 0 else "\n(Baseline)"
    ax.text(i, tot + 4, f"{tot:.1f} W{delta_str}", ha="center", va="bottom",
            fontsize=8.2, fontweight="bold", color="#1e293b")
    ax.text(i, c / 2, f"{c:.1f} W", ha="center", va="center",
            fontsize=8, color="white", fontweight="bold")
ax.set_title("(2) Scomposizione Potenza Media: CPU vs Resto Server")
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=8.5)
ax.set_ylabel("Potenza Media [W]")
ax.set_ylim(0, 445)
ax.grid(True, axis="y")
ax.legend(loc="upper right", ncol=2, fontsize=8.2, frameon=True)

# Pannello 3: Saturazione CPU, Memory Bus e Frequenza DVFS
ax = axes[1, 0]
cpu_u = [s["compute_and_memory"]["avg_cpu_utilization_pct"] for s in summaries]
mem_u = [s["compute_and_memory"]["avg_memory_bus_utilization_pct"] for s in summaries]
freq = [s["compute_and_memory"]["avg_cpu_frequency_mhz"] for s in summaries]
w = 0.34
ax.bar(x - w / 2, cpu_u, width=w, label="Utilizzo Medio CPU [%]", color="#0284c7")
ax.bar(x + w / 2, mem_u, width=w, label="Utilizzo Memory Bus [%]", color="#f59e0b")
ax.set_ylabel("Utilizzo Risorse [%]")
ax.set_ylim(0, 31)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=8.5)
ax.grid(True, axis="y")

ax2 = ax.twinx()
ax2.plot(x, freq, color="#dc2626", marker="D", linewidth=2, markersize=6,
         label="Frequenza Media CPU [MHz]")
ax2.set_ylabel("Frequenza Media CPU [MHz]", color="#dc2626")
ax2.tick_params(axis="y", labelcolor="#dc2626")
ax2.set_ylim(350, 760)
ax.set_title("(3) Saturazione CPU, Memory Bus e Frequenza DVFS")
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8, frameon=True)

# Pannello 4: Energia per Query (Totale vs Netta, Solo Server)
ax = axes[1, 1]
m_labels = labels[1:]
xm = np.arange(len(m_labels))
w = 0.35
ax.bar(xm - w / 2, jq_tot, width=w, label="Energia Totale Server [J/query]", color="#1e3a8a")
ax.bar(xm + w / 2, jq_net, width=w, label="Energia Netta vs Idle [J/query]", color="#16a34a")
ax.set_yscale("log")
ax.set_ylim(0.3, 35000)
ax.set_ylabel("Energia per Query [J] (scala log)")
ax.set_xticks(xm)
ax.set_xticklabels(m_labels, fontsize=8.5)
ax.grid(True, axis="y", which="both")
for i, (jt, jn) in enumerate(zip(jq_tot, jq_net)):
    ax.text(i - w / 2, jt * 1.18, f"{jt:.1f}", ha="center", va="bottom",
            fontsize=7.8, fontweight="bold", color="#1e3a8a")
    ax.text(i + w / 2, jn * 1.18, f"{jn:.2f}" if jn < 10 else f"{jn:.1f}",
            ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#166534")
ax.axvline(1.5, color="#94a3b8", linestyle=":", linewidth=1.5)
ax.text(0.5, 22000, f"Sentiment SST-2\n(RoBERTa = {ratio_sst2:.1f}x DistilBERT)".replace(".", ","),
        ha="center", va="top", fontsize=8,
        bbox=dict(boxstyle="round,pad=0.35", fc="#f1f5f9", ec="#cbd5e1"))
ax.text(2.5, 22000, f"SuperGPQA Math\n(Qwen 1.5B = {ratio_math:.1f}x Qwen 0.5B)".replace(".", ","),
        ha="center", va="top", fontsize=8,
        bbox=dict(boxstyle="round,pad=0.35", fc="#fef3c7", ec="#fcd34d"))
ax.set_title("(4) Energia per Query (Totale vs Netta, Solo Server)")
ax.legend(loc="lower right", fontsize=8, frameon=True)

plt.tight_layout(pad=2.0)
out1 = os.path.join(OUT_DIR, "analisi_comparativa.png")
plt.savefig(out1, dpi=300, bbox_inches="tight")
plt.close()

# ==========================================
# FIGURA 2: analisi_lcp_token.png (1x2)
# ==========================================
fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.9), dpi=300)
fig.patch.set_facecolor("white")

# Pannello (a): Bilancio potenza Server vs LCP (380 V)
ax = axes[0]
lcp_p = [s["energy_and_power"]["lcp_cooling_avg_power_w"] for s in summaries]
ax.bar(x, tot_p, width=0.52, label="Potenza Server DL380A (iLO PSU)", color="#1e3a8a")
ax.bar(x, lcp_p, width=0.52, bottom=tot_p, label="Potenza Raffreddamento LCP (I × 380 V)",
       color="#38bdf8", edgecolor="#0284c7", linewidth=0.7)
for i, (ps, pl) in enumerate(zip(tot_p, lcp_p)):
    ax.text(i, ps / 2, f"{ps:.0f} W", ha="center", va="center",
            color="white", fontsize=8.5, fontweight="bold")
    ax.text(i, ps + pl / 2, f"{pl:.0f} W", ha="center", va="center",
            color="#0c4a6e", fontsize=8.5, fontweight="bold")
    ax.text(i, ps + pl + 38, f"Tot: {ps + pl:.0f} W", ha="center", va="bottom",
            fontsize=8.3, fontweight="bold", color="#0f172a")
ax.set_title("(a) Bilancio Potenza di Sistema: Server vs LCP (380 V)")
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=8.5)
ax.set_ylabel("Potenza Media [W]")
ax.set_ylim(0, 2450)
ax.grid(True, axis="y")
ax.legend(loc="upper center", ncol=2, fontsize=8.2, frameon=True)

# Pannello (b): Impronta Carbonica per Token (Solo Server vs +LCP)
ax = axes[1]
ax.bar(xm - w / 2, sci_tok_srv, width=w,
       label="SCI Solo Server [mgCO₂eq / token]", color="#166534")
ax.bar(xm + w / 2, sci_tok_sys, width=w,
       label="SCI Server + LCP 380 V [mgCO₂eq / token]", color="#0284c7")
ax.set_yscale("log")
ax.set_ylim(0.01, 1500)
ax.set_xticks(xm)
ax.set_xticklabels([
    "DistilBERT\n(tok. input)",
    "RoBERTa-large\n(tok. input)",
    "Qwen2.5-0.5B\n(tok. output)",
    "Qwen2.5-1.5B\n(tok. output)",
], fontsize=8.5)
ax.set_ylabel("SCI [mgCO₂eq / token] (scala log)")
ax.grid(True, axis="y", which="both")
for i, (s1, s2) in enumerate(zip(sci_tok_srv, sci_tok_sys)):
    ax.text(i - w / 2, s1 * 1.18, f"{s1:.3f}" if s1 < 1 else f"{s1:.1f}",
            ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#166534")
    ax.text(i + w / 2, s2 * 1.18, f"{s2:.2f}" if s2 < 10 else f"{s2:.1f}",
            ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0369a1")
ax.axvline(1.5, color="#94a3b8", linestyle=":", linewidth=1.5)
ax.set_title("(b) Impronta Carbonica per Token (Solo Server vs +LCP)")
ax.legend(loc="upper left", fontsize=8.2, frameon=True)

plt.tight_layout(pad=2.0)
out2 = os.path.join(OUT_DIR, "analisi_lcp_token.png")
plt.savefig(out2, dpi=300, bbox_inches="tight")
plt.close()

print(f"[+] Grafici salvati in:\n    - {out1}\n    - {out2}")
