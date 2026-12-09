import os
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
METRICS_JSON = os.path.join(BASE_DIR, "models", "eval_metrics.json")
PROCESSED_CSV = os.path.join(BASE_DIR, "goto_pulse_processed.csv")
FIG_DIR = os.path.join(BASE_DIR, "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# Konfigurasi tipografi publikasi ilmiah (high-contrast, 300 DPI, jelas di cetak hitam-putih)
plt.rcParams.update({
    "font.family": "DejaVu Serif",
    "font.size": 9,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "axes.edgecolor": "#334155",
    "axes.linewidth": 0.9,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def make_fig1_architecture(metrics: dict):
    """Fig. 1: End-to-End GoTo Pulse Hybrid NLP & Dual Database (SQL + Firebase RTDB) Architecture."""
    s1 = metrics["stage1_full_corpus_audit"]
    s2 = metrics["stage2_preprocessing"]
    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 48)
    ax.axis("off")

    def box(x, y, w, h, title, body, fc, ec, title_c="#0F172A"):
        rect = patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.45,rounding_size=1.0",
            facecolor=fc, edgecolor=ec, linewidth=1.5
        )
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 2.0, title, ha="center", va="top", fontsize=7.6, fontweight="bold", color=title_c)
        ax.text(x + w / 2, y + h - 5.2, body, ha="center", va="top", fontsize=7.0, color="#1E293B", linespacing=1.35)

    # Layer 1: Raw CSV Data
    box(
        1.0, 13.5, 20.5, 23,
        "1. RAW CSV CORPUS",
        f"Gojek Play Store:\n{s1['gojek_raw_rows']:,} rows (469.8 MB)\nTokopedia Reviews:\n{s1['tokopedia_raw_rows']:,} rows (11.0 MB)\nTotal: {s1['total_raw_rows']:,} rows\n527 Gojek Versions",
        "#F1F5F9", "#334155"
    )

    # Layer 2: NLP Preprocessing & Deduplication
    box(
        24.5, 13.5, 21.5, 23,
        "2. PREPROCESSING",
        f"Streaming Audit:\n{s1['streaming_throughput_rows_per_sec']:,} rows/sec\nNull Version Guard:\nNo Fake Imputation\nSlang Fixed: {s2['total_slang_replacements']:,}\nUnique Clean: {s2['final_clean_rows']:,}",
        "#ECFDF5", "#047857", "#065F46"
    )

    # Layer 3: Hybrid NLP & Prediction Models
    box(
        49.0, 26.5, 23.5, 17.5,
        "3A. SUPERVISED MODELS",
        "Multi-Aspect Triage (4-Class)\nHybrid IndoBERT+TF-IDF & LR\nChurn Predictor (5-Fold OOF)\nS_churn = 0.60P + 0.25I + 0.15R",
        "#EFF6FF", "#1D4ED8", "#1E3A8A"
    )
    box(
        49.0, 5.5, 23.5, 17.5,
        "3B. TOPIC & BUG RADAR",
        "IndoBERT (768-D) Embeddings\nSVD + K-Means (K=5) + c-TF-IDF\nCoherence C_NPMI vs LDA\nAuthentic Gojek Z-Score Radar",
        "#FEF3C7", "#B45309", "#78350F"
    )

    # Layer 4: Dual Database (SQL + NoSQL Firebase)
    box(
        75.5, 26.5, 23.5, 17.5,
        "4A. SQL DB (SQLite3)",
        "goto_pulse_sql.db (6 Tables)\n4 B-Tree Indexes (ACID)\nreviews, app_versions,\nbenchmarks, clusters, logs",
        "#F8FAFC", "#0F172A", "#0F172A"
    )
    box(
        75.5, 5.5, 23.5, 17.5,
        "4B. NoSQL REALTIME DB",
        "Cloud Firebase RTDB + Mirror\n/figma_navigation_menus\n/realtime_dashboard_summary\n/critical_alerts & /live_stream",
        "#FEF2F2", "#B91C1C", "#7F1D1D"
    )

    # Arrows
    arrow_kw = dict(arrowstyle="-|>,head_width=0.32,head_length=0.5", color="#334155", lw=1.35)
    ax.annotate("", xy=(24.2, 25), xytext=(21.8, 25), arrowprops=arrow_kw)
    ax.annotate("", xy=(48.7, 34.5), xytext=(46.3, 28), arrowprops=arrow_kw)
    ax.annotate("", xy=(48.7, 14.5), xytext=(46.3, 21), arrowprops=arrow_kw)
    ax.annotate("", xy=(75.2, 35.2), xytext=(72.8, 35.2), arrowprops=arrow_kw)
    ax.annotate("", xy=(75.2, 14.2), xytext=(72.8, 14.2), arrowprops=arrow_kw)
    ax.annotate("", xy=(75.2, 16.5), xytext=(72.8, 32.0), arrowprops=dict(arrowstyle="-|>,head_width=0.28,head_length=0.45", color="#64748B", lw=1.0, ls="--"))
    ax.annotate("", xy=(75.2, 32.0), xytext=(72.8, 16.5), arrowprops=dict(arrowstyle="-|>,head_width=0.28,head_length=0.45", color="#64748B", lw=1.0, ls="--"))

    # Bottom banner for Figma + Streamlit
    banner = patches.FancyBboxPatch(
        (1.0, 0.5), 98.0, 3.2, boxstyle="round,pad=0.25,rounding_size=0.6",
        facecolor="#0F172A", edgecolor="#0F172A", linewidth=1.0
    )
    ax.add_patch(banner)
    ax.text(
        50, 2.1,
        "5. PRESENTATION: Figma 5-Frame UI (1440x1024) -> Streamlit App (Menus & KPIs from Firebase RTDB; Tables from SQLite3)",
        ha="center", va="center", fontsize=7.0, color="#FFFFFF", fontweight="bold"
    )

    ax.set_title("GoTo Pulse End-to-End Hybrid NLP and Dual-Database Architecture", pad=8)
    out = os.path.join(FIG_DIR, "fig1_system_architecture.png")
    fig.savefig(out)
    plt.close(fig)
    print("Saved", out)


def make_fig2_triage_distribution(metrics: dict):
    """Fig. 2: Cross-Platform Multi-Aspect Issue Triage Distribution (Gojek vs Tokopedia)."""
    rows = metrics["platform_class_summary"]
    labels = ["Class 0:\nIT & Payment Bug", "Class 1:\nField Operations", "Class 2:\nAccount & Promo", "Class 3:\nPositive / Normal"]
    gojek_vals = [r["gojek_count"] for r in rows]
    tokped_vals = [r["tokopedia_count"] for r in rows]
    gojek_churn = [r["gojek_avg_churn"] for r in rows]
    tokped_churn = [r["tokopedia_avg_churn"] for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    x = np.arange(len(labels))
    w = 0.36

    b1 = ax1.bar(x - w / 2, gojek_vals, width=w, label="Gojek", color="#00AA13", edgecolor="#0F172A", linewidth=0.7)
    b2 = ax1.bar(x + w / 2, tokped_vals, width=w, label="Tokopedia", color="#1D4ED8", edgecolor="#0F172A", linewidth=0.7, hatch="//")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.3)
    ax1.set_ylabel("Number of Clean Unique Reviews")
    ax1.set_title("(a) Multi-Aspect Review Volume by Platform")
    ax1.legend(frameon=True, fontsize=8.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 250, f"{int(h):,}", ha="center", va="bottom", fontsize=7.5)

    c1 = ax2.bar(x - w / 2, gojek_churn, width=w, label="Gojek Avg S_churn (%)", color="#DC2626", edgecolor="#0F172A", linewidth=0.7)
    c2 = ax2.bar(x + w / 2, tokped_churn, width=w, label="Tokopedia Avg S_churn (%)", color="#D97706", edgecolor="#0F172A", linewidth=0.7, hatch="..")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.3)
    ax2.set_ylabel("Mean Churn Risk Score (%)")
    ax2.set_title("(b) Mean Churn Risk Score by Triage Class")
    ax2.legend(frameon=True, fontsize=8.5)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.set_ylim(0, max(max(gojek_churn), max(tokped_churn)) * 1.25)
    for bar in list(c1) + list(c2):
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.5)

    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig2_triage_distribution.png")
    fig.savefig(out)
    plt.close(fig)
    print("Saved", out)


def make_fig3_benchmark_and_cm(metrics: dict):
    """Fig. 3: Real Head-to-Head Model Benchmark & Confusion Matrix."""
    s3 = metrics["stage3_supervised_benchmarks"]
    b_models = s3["indobert_benchmark_split"]["models"]
    f_models = s3["full_corpus_split"]["models"]

    short_names = [
        "Hybrid IndoBERT\n+ TF-IDF + SVM\n(6K Bench)",
        "TF-IDF +\nLinearSVC\n(6K Bench)",
        "TF-IDF +\nLogReg (L2)\n(6K Bench)",
        "IndoBERT 768D\n+ Neural MLP\n(6K Bench)",
        "TF-IDF +\nLinearSVC\n(Full 54.8K)",
        "TF-IDF +\nLogReg (L2)\n(Full 54.8K)",
    ]
    ordered_dicts = [
        b_models["Hybrid IndoBERT (768-D) + TF-IDF + Calibrated LinearSVC"],
        b_models["TF-IDF (25K, n-gram 1-2) + Calibrated LinearSVC"],
        b_models["TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)"],
        b_models["IndoBERT (indobenchmark/indobert-base-p1, 768-D) + Neural MLP"],
        f_models["TF-IDF (25K, n-gram 1-2) + Calibrated LinearSVC"],
        f_models["TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)"],
    ]

    acc_vals = [d["accuracy_pct"] for d in ordered_dicts]
    mf1_vals = [d["macro_f1_pct"] for d in ordered_dicts]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.3), gridspec_kw={"width_ratios": [1.35, 1.0]})
    x = np.arange(len(short_names))
    w = 0.36
    b1 = ax1.bar(x - w / 2, acc_vals, width=w, label="Accuracy (%)", color="#1D4ED8", edgecolor="#0F172A", linewidth=0.7)
    b2 = ax1.bar(x + w / 2, mf1_vals, width=w, label="Macro F1-Score (%)", color="#059669", edgecolor="#0F172A", linewidth=0.7, hatch="//")
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, fontsize=7.6)
    ax1.set_ylabel("Score (%)")
    ax1.set_ylim(60, 108)
    ax1.set_title("(a) Holdout Classification Benchmark Comparison")
    ax1.legend(loc="upper left", ncol=2, fontsize=8.0, frameon=True)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for bar in list(b1) + list(b2):
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.6, f"{h:.1f}", ha="center", va="bottom", fontsize=7.2)

    # Panel B: Confusion matrix of Full Operational Best Model (TF-IDF + Logistic Regression L2)
    cm = np.array(f_models["TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)"]["confusion_matrix"])
    im = ax2.imshow(cm, cmap="Blues", aspect="auto")
    cls_lbls = ["C0\nIT Bug", "C1\nField Ops", "C2\nPromo", "C3\nPositive"]
    ax2.set_xticks(range(4))
    ax2.set_yticks(range(4))
    ax2.set_xticklabels(cls_lbls, fontsize=8)
    ax2.set_yticklabels(cls_lbls, fontsize=8)
    ax2.set_xlabel("Predicted Class")
    ax2.set_ylabel("Reference Class")
    ax2.set_title(f"(b) Best Model CM: LogReg (n={s3['full_corpus_split']['test_size']:,})")
    thresh = cm.max() * 0.55
    for i in range(4):
        for j in range(4):
            ax2.text(
                j, i, f"{cm[i, j]:,}", ha="center", va="center",
                color="white" if cm[i, j] > thresh else "#0F172A", fontsize=8.5, fontweight="bold"
            )

    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig3_model_benchmark_cm.png")
    fig.savefig(out)
    plt.close(fig)
    print("Saved", out)


def make_fig4_version_radar_and_topics(metrics: dict):
    """Fig. 4: Authentic Gojek Version Regression Radar & Real Topic Modeling Coherence."""
    s4 = metrics["stage4_topic_and_version_radar"]
    top_v = s4["top_versions_by_count"][:8]
    vers = [f"v{r['appVersion']}" for r in top_v]
    bugs = [r["it_bug_count"] for r in top_v]
    rates = [r["it_bug_rate_pct"] for r in top_v]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.2))
    x = np.arange(len(vers))
    bars = ax1.bar(x, bugs, color="#DC2626", edgecolor="#0F172A", linewidth=0.7, alpha=0.88, label="IT Bug Reports (Count)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(vers, rotation=28, ha="right", fontsize=8.2)
    ax1.set_ylabel("IT Bug Count", color="#991B1B")
    ax1.set_ylim(0, max(bugs) * 1.18)
    ax1.set_title("(a) Top Authentic Gojek Versions (No Imputed Nulls)")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    for bar, b in zip(bars, bugs):
        ax1.text(bar.get_x() + bar.get_width() / 2, b + 2.5, str(b), ha="center", va="bottom", fontsize=7.5, color="#991B1B", fontweight="bold")

    ax1_r = ax1.twinx()
    ax1_r.plot(x, rates, color="#1D4ED8", marker="o", linewidth=1.8, markersize=5, label="IT Bug Rate (%)")
    ax1_r.set_ylabel("IT Bug Proportion (%)", color="#1D4ED8")
    ax1_r.set_ylim(0, max(rates) * 1.32)
    for xi, rt in zip(x, rates):
        ax1_r.text(
            xi, rt + 0.9, f"{rt:.1f}%", ha="center", va="bottom", fontsize=7.0,
            color="#1D4ED8", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.85)
        )

    # Panel B: 5 Discovered IndoBERT+c-TF-IDF Bug Clusters & NPMI vs LDA
    clusters = s4["clusters"]
    c_labels = [f"{c['cluster_code']}\n({', '.join(c['top_words'][:2])})" for c in clusters]
    c_docs = [c["doc_count"] for c in clusters]
    c_npmi = [c["coherence_npmi"] for c in clusters]

    y_pos = np.arange(len(c_labels))
    hb = ax2.barh(y_pos, c_docs, color="#0284C7", edgecolor="#0F172A", linewidth=0.7)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(c_labels, fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlabel("Assigned IT Bug Reviews")
    ax2.set_title(
        f"(b) IndoBERT+c-TF-IDF Clusters\n(Mean C_NPMI={s4['neural_coherence_npmi']:.4f} vs LDA={s4['lda_baseline_coherence_npmi']:.4f})"
    )
    ax2.grid(axis="x", linestyle="--", alpha=0.35)
    for bar, d_cnt, np_val in zip(hb, c_docs, c_npmi):
        ax2.text(d_cnt + 12, bar.get_y() + bar.get_height() / 2, f"n={d_cnt} (NPMI={np_val:.3f})", va="center", fontsize=7.4)
    ax2.set_xlim(0, max(c_docs) * 1.42)

    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig4_version_regression_radar.png")
    fig.savefig(out)
    plt.close(fig)
    print("Saved", out)


def make_fig5_churn_radar(metrics: dict, df: pd.DataFrame):
    """Fig. 5: Customer Churn Risk Distribution & Root-Cause Triggers."""
    ch = metrics["churn_zone_summary"]
    triggers = list(ch["triggers"].items())[:7]
    en_map = {
        "Pembatalan Order Mitra Driver & Masalah Titik GPS": "Driver Cancellations & GPS Errors",
        "Keterlambatan Ekspedisi Kurir & Paket Nyangkut": "Courier Delays & Stuck Parcels",
        "Ketidakpuasan Layanan Umum": "General Service Dissatisfaction",
        "Ketidaksesuaian Kualitas Barang / Penjual Tokopedia": "Product Quality & Seller Mismatch",
        "Insiden Saldo GoPay Terpotong / Gagal Bayar": "GoPay Balance Deduction / Payment Fail",
        "Kegagalan Login OTP & Akses Akun": "OTP Login & Account Access Failure",
        "Kenaikan Biaya Layanan / Ongkir & Ketiadaan Promo": "Service Fees, Shipping & Promo Issues",
    }
    trig_labels = [en_map.get(k, k[:36]) for k, _ in triggers]
    trig_vals = [v for _, v in triggers]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.1), gridspec_kw={"width_ratios": [1.0, 1.25]})

    # Panel A: Churn Risk Score Histogram with Zone Thresholds
    ax1.hist(df["S_churn"], bins=25, color="#0F766E", edgecolor="#0F172A", linewidth=0.5, alpha=0.85)
    ax1.axvline(35.0, color="#D97706", linestyle="--", linewidth=1.5, label="Moderate Threshold (35%)")
    ax1.axvline(70.0, color="#DC2626", linestyle="-.", linewidth=1.5, label="High Risk Threshold (70%)")
    ax1.set_xlabel("Customer Churn Risk Score S_churn (%)")
    ax1.set_ylabel("Number of Reviews (Log Scale)")
    ax1.set_yscale("log")
    ax1.set_title(f"(a) Churn Score Distribution (Mean = {ch['avg_churn_score_pct']}%)")
    ax1.legend(fontsize=7.8)
    ax1.grid(axis="y", linestyle="--", alpha=0.35)

    # Panel B: Top Churn Triggers (S_churn >= 35%)
    y_pos = np.arange(len(trig_labels))
    bars = ax2.barh(y_pos, trig_vals, color="#B91C1C", edgecolor="#0F172A", linewidth=0.7, alpha=0.85)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(trig_labels, fontsize=7.8)
    ax2.invert_yaxis()
    ax2.set_xlabel("At-Risk & High-Risk Cases (S_churn ≥ 35%)")
    ax2.set_title(f"(b) Dominant Churn Triggers (Total At-Risk n={ch['at_risk_total']:,})")
    ax2.grid(axis="x", linestyle="--", alpha=0.35)
    for bar, v in zip(bars, trig_vals):
        ax2.text(v + max(trig_vals) * 0.015, bar.get_y() + bar.get_height() / 2, f"{v:,}", va="center", fontsize=7.6)
    ax2.set_xlim(0, max(trig_vals) * 1.18)

    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig5_churn_radar_analysis.png")
    fig.savefig(out)
    plt.close(fig)
    print("Saved", out)


def make_fig6_figma_nosql_mapping():
    """Fig. 6: Figma 5-Frame UI Wireframe & NoSQL/SQL Data Binding Blueprint."""
    fig, ax = plt.subplots(figsize=(11.5, 4.5))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 44)
    ax.axis("off")

    # Outer desktop viewport mockup (1440 x 1024)
    outer = patches.FancyBboxPatch((0.8, 1.5), 98.4, 39.8, boxstyle="round,pad=0.3,rounding_size=1.0", facecolor="#F8FAFC", edgecolor="#0F172A", linewidth=1.5)
    ax.add_patch(outer)

    # Left Sidebar (Figma 300px -> bound to NoSQL /figma_navigation_menus)
    sb = patches.FancyBboxPatch((2.0, 3.0), 22.0, 36.8, boxstyle="round,pad=0.25,rounding_size=0.8", facecolor="#0F172A", edgecolor="#0F172A")
    ax.add_patch(sb)
    ax.text(13.0, 38.2, "FIGMA SIDEBAR (300 px)", ha="center", va="top", color="#38BDF8", fontsize=7.3, fontweight="bold")
    ax.text(13.0, 35.4, "Bound to NoSQL:\n/figma_navigation_menus", ha="center", va="top", color="#CBD5E1", fontsize=6.6)

    menu_items = [
        ("M01: Auto-Bug Triage", "#00AA13"),
        ("M02: Version Bug Radar", "#00AED6"),
        ("M03: Churn Risk Radar", "#E74C3C"),
        ("M04: Live Demo Predictor", "#F1C40F"),
        ("M05: Dual DB + Figma", "#42B549"),
    ]
    for i, (m_txt, col) in enumerate(menu_items):
        yy = 27.8 - i * 4.5
        pill = patches.FancyBboxPatch((3.2, yy), 19.6, 3.3, boxstyle="round,pad=0.18,rounding_size=0.5", facecolor="#1E293B", edgecolor=col, linewidth=1.2)
        ax.add_patch(pill)
        ax.text(4.0, yy + 1.65, m_txt, ha="left", va="center", color="#F8FAFC", fontsize=6.7, fontweight="bold")

    ax.text(13.0, 4.6, "SQLite3 + Firebase RTDB", ha="center", va="center", color="#4ADE80", fontsize=6.6, fontweight="bold")

    # Main Content Area (1140px · 12-Col Grid)
    ax.text(62, 38.8, "MAIN VIEWPORT (1140 px · 12-Column Grid — GoTo Color Tokens)", ha="center", va="top", color="#0F172A", fontsize=7.9, fontweight="bold")

    # 4 KPI Cards Row (from Firebase RTDB)
    kpis = [
        ("KPI 1: Total Reviews", "Firebase RTDB\n/realtime_summary", "#00AA13"),
        ("KPI 2: IT Bug Tickets", "Firebase RTDB\n/issue_triage", "#00AED6"),
        ("KPI 3: Top Bug Ver.", "Firebase RTDB\n/version_radar", "#D97706"),
        ("KPI 4: High Churn", "Firebase RTDB\n/churn_summary", "#DC2626"),
    ]
    for i, (kt, ks, kc) in enumerate(kpis):
        xx = 26.0 + i * 18.2
        card = patches.FancyBboxPatch((xx, 28.4), 17.0, 7.6, boxstyle="round,pad=0.2,rounding_size=0.6", facecolor="#FFFFFF", edgecolor=kc, linewidth=1.3)
        ax.add_patch(card)
        ax.text(xx + 8.5, 34.8, kt, ha="center", va="top", fontsize=6.8, fontweight="bold", color="#0F172A")
        ax.text(xx + 8.5, 31.8, ks, ha="center", va="top", fontsize=6.1, color="#475569")

    # Two middle panels: Left (NoSQL Summary Charts) & Right (SQL Analytical Tables)
    p_left = patches.FancyBboxPatch((26.0, 13.8), 34.8, 12.8, boxstyle="round,pad=0.25,rounding_size=0.6", facecolor="#EFF6FF", edgecolor="#1D4ED8", linewidth=1.2)
    ax.add_patch(p_left)
    ax.text(43.4, 25.2, "SUMMARY & CHARTS (NoSQL RTDB)", ha="center", va="top", fontsize=7.0, fontweight="bold", color="#1E3A8A")
    ax.text(43.4, 22.0, "• Triage Distribution Pie Chart\n• Version × Bug Cluster Heatmap\n• Churn Gauge (0–100%) & Top 15 Alerts", ha="center", va="top", fontsize=6.7, color="#1E293B", linespacing=1.45)

    p_right = patches.FancyBboxPatch((62.8, 13.8), 34.8, 12.8, boxstyle="round,pad=0.25,rounding_size=0.6", facecolor="#ECFDF5", edgecolor="#047857", linewidth=1.2)
    ax.add_patch(p_right)
    ax.text(80.2, 25.2, "ANALYTICAL TABLES (SQLite3 SQL)", ha="center", va="top", fontsize=7.0, fontweight="bold", color="#065F46")
    ax.text(80.2, 22.0, "• Real Model Benchmark & Confusion Matrix\n• Authentic Gojek Z-Score & c-TF-IDF Table\n• Indexed Interactive SQL SELECT Runner", ha="center", va="top", fontsize=6.7, color="#1E293B", linespacing=1.45)

    # Bottom panel: Dual-Write Live Stream
    p_bot = patches.FancyBboxPatch((26.0, 3.2), 71.6, 8.6, boxstyle="round,pad=0.25,rounding_size=0.6", facecolor="#FEF2F2", edgecolor="#B91C1C", linewidth=1.2)
    ax.add_patch(p_bot)
    ax.text(61.8, 10.6, "LIVE PREDICTION STREAM & AUDIT LOG (SQLite ACID -> Cloud Firebase RTDB)", ha="center", va="top", fontsize=7.0, fontweight="bold", color="#7F1D1D")
    ax.text(61.8, 7.6, "Live Demo Form -> Trained Classifiers -> Monotonic ID (RT-PRED-XXXX)\nDual-Write to /live_prediction_stream (NoSQL) + live_predictions_log (SQL)", ha="center", va="top", fontsize=6.5, color="#1E293B", linespacing=1.35)

    ax.set_title("Figma 5-Frame UI Layout (1440×1024 px) Mapped to Cloud Firebase RTDB and SQLite3", pad=6)
    out = os.path.join(FIG_DIR, "fig6_figma_dualdb_wireframe.png")
    fig.savefig(out)
    plt.close(fig)
    print("Saved", out)


def main():
    with open(METRICS_JSON, "r", encoding="utf-8") as f:
        metrics = json.load(f)
    df = pd.read_csv(PROCESSED_CSV, usecols=["S_churn", "churn_zone", "platform", "label_issue"])
    make_fig1_architecture(metrics)
    make_fig2_triage_distribution(metrics)
    make_fig3_benchmark_and_cm(metrics)
    make_fig4_version_radar_and_topics(metrics)
    make_fig5_churn_radar(metrics, df)
    make_fig6_figma_nosql_mapping()
    print("All 6 publication-grade 300 DPI figures generated successfully!")


if __name__ == "__main__":
    main()
