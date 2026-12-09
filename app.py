import os
import json
import joblib
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import plotly.express as px
import plotly.graph_objects as go
from scipy import sparse

import nlp_core as nc
import database_manager as dbm

# ==============================================================================
# KONFIGURASI HALAMAN UTAMA STREAMLIT (GOTO PULSE)
# ==============================================================================
st.set_page_config(
    page_title="GoTo Pulse - Enterprise Auto-Bug Triage & Churn Radar (SQL + Firebase RTDB)",
    page_icon="🚀",
    layout="wide",
)

# Proteksi React DOM dari modifikasi ekstensi browser (Google Translate)
st.html(
    """
    <div class="notranslate" translate="no" style="display:none;"></div>
    <meta name="google" content="notranslate">
    """
)
components.html(
    """
    <script>
        try {
            if (window.parent && window.parent.document && window.parent.document.documentElement) {
                window.parent.document.documentElement.setAttribute('translate', 'no');
                window.parent.document.documentElement.classList.add('notranslate');
            }
        } catch (e) {}
    </script>
    """,
    height=0,
    width=0,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in locals() else "."
PROCESSED_CSV_PATH = os.path.join(BASE_DIR, "goto_pulse_processed.csv")
MODELS_DIR = os.path.join(BASE_DIR, "models")


@st.cache_resource
def load_trained_models() -> dict:
    """Memuat artefak model terlatih riil agar Live Demo konsisten 100% dengan batch scoring."""
    bundle = {}
    for key, fname in [
        ("issue", "issue_classifier.joblib"),
        ("churn", "churn_predictor.joblib"),
        ("topic", "bug_topic_model.joblib"),
    ]:
        fpath = os.path.join(MODELS_DIR, fname)
        if os.path.exists(fpath):
            try:
                bundle[key] = joblib.load(fpath)
            except Exception:
                bundle[key] = None
        else:
            bundle[key] = None
    return bundle


@st.cache_data
def get_cached_data():
    """Memuat ulasan terolah dari SQL Database (migrasi otomatis dari CSV jika perlu)."""
    if os.path.exists(PROCESSED_CSV_PATH):
        csv_df = pd.read_csv(PROCESSED_CSV_PATH, low_memory=False)
        csv_df["clean_text"] = csv_df["clean_text"].fillna("").astype(str)
        csv_df["content"] = csv_df["content"].fillna("").astype(str)
        dbm.migrate_csv_to_sql_and_nosql(csv_df, force_recreate=False)
        sql_df = dbm.query_sql_dataframe("SELECT * FROM reviews_processed")
        if len(sql_df) > 0:
            sql_df["clean_text"] = sql_df["clean_text"].fillna("").astype(str)
            sql_df["content"] = sql_df["content"].fillna("").astype(str)
            return sql_df, f"Dual DB Aktif: SQLite3 + Cloud Firebase RTDB ({len(sql_df):,} Baris)"
        return csv_df, f"CSV Terolah Lokal ({len(csv_df):,} Baris)"
    return pd.DataFrame(), "Data belum diproses — jalankan train_pipeline.py"


def predict_live_review(raw_text: str, rating: int, platform: str, models_bundle: dict) -> dict:
    """Inferensi konsisten berbasis model terlatih untuk Modul 4 (Live Demo Predictor)."""
    clean_res, slang_changes = nc.normalize_indonesian_text(raw_text)

    # 1. Prediksi Kategori Masalah (Y1) menggunakan model terlatih riil
    issue_art = models_bundle.get("issue")
    if issue_art is not None and len(clean_res.strip()) > 0:
        x_txt = issue_art["vectorizer"].transform([clean_res])
        x_meta = sparse.csr_matrix([[(float(rating) - 1.0) / 4.0, 1.0 if platform == "Gojek" else 0.0]])
        x_in = sparse.hstack([x_txt, x_meta]).tocsr()
        probs = issue_art["classifier"].predict_proba(x_in)[0]
        pred_class = int(np.argmax(probs))
        class_probs = [round(float(p) * 100.0, 2) for p in probs]
        inference_engine = issue_art.get("model_label", "TF-IDF (25K) + Logistic Regression (L2)")
    else:
        pred_class = nc.classify_issue_rule(clean_res, rating, platform, raw_text)
        class_probs = [0.0, 0.0, 0.0, 0.0]
        class_probs[pred_class] = 100.0
        inference_engine = "Rule-Based Fallback"

    # 2. Prediksi Klaster Topik Bug (Y2) menggunakan router klaster IndoBERT + c-TF-IDF
    topic_art = models_bundle.get("topic")
    if pred_class == 0 and topic_art is not None and len(clean_res.strip()) > 0:
        x_top = topic_art["vectorizer"].transform([clean_res])
        cid = int(topic_art["classifier"].predict(x_top)[0])
        pred_topic = topic_art["id_to_name"].get(cid, f"Topik {cid}")
    elif pred_class == 0:
        pred_topic = "Topik Bug Teknis IT Umum"
    else:
        pred_topic = "Bukan Insiden Bug Teknis IT (Non-Bug)"

    # 3. Prediksi Probabilitas Churn (P_model_churn) menggunakan model terlatih yang IDENTIK dengan batch!
    i_lex = nc.compute_lexical_index(clean_res)
    churn_art = models_bundle.get("churn")
    if churn_art is not None and len(clean_res.strip()) > 0:
        x_ch = churn_art["vectorizer"].transform([clean_res])
        p_model_churn = round(float(churn_art["classifier"].predict_proba(x_ch)[0, 1]), 4)
    else:
        p_model_churn = round(float(np.clip(0.35 * (1.0 if pred_class in [0, 1] else 0.1) + 0.50 * i_lex, 0.02, 0.98)), 4)

    r_pen, s_churn, churn_zone, urgency = nc.compute_churn_score(p_model_churn, i_lex, rating)

    return {
        "clean_text": clean_res,
        "slang_changes": slang_changes,
        "label_issue": pred_class,
        "issue_name": nc.CLASS_MAPPING[pred_class],
        "division": nc.DIVISION_ROUTING[pred_class],
        "class_probs_pct": class_probs,
        "bug_topic": pred_topic,
        "I_lex": i_lex,
        "R_pen": r_pen,
        "P_model_churn": p_model_churn,
        "S_churn": s_churn,
        "churn_zone": churn_zone,
        "urgency": urgency,
        "inference_engine": inference_engine,
    }


# ==============================================================================
# LOAD DATA, MODELS & REALTIME DB METADATA
# ==============================================================================
models_bundle = load_trained_models()
eval_metrics = dbm.load_eval_metrics()

st.sidebar.title("🚀 GoTo Pulse")
st.sidebar.caption("Enterprise Auto-Bug Triage, Version Regression & Customer Churn Radar PT GoTo Gojek Tokopedia Tbk")

if st.sidebar.button("🔄 Sinkronkan Ulang SQL + Cloud Firebase RTDB"):
    with st.spinner("Menyinkronkan ulang SQLite3 & Cloud Firebase Realtime Database..."):
        st.cache_data.clear()
        if os.path.exists(PROCESSED_CSV_PATH):
            tmp_df = pd.read_csv(PROCESSED_CSV_PATH, low_memory=False)
            tmp_df["clean_text"] = tmp_df["clean_text"].fillna("").astype(str)
            tmp_df["content"] = tmp_df["content"].fillna("").astype(str)
            dbm.migrate_csv_to_sql_and_nosql(tmp_df, force_recreate=True)
    st.sidebar.success("Berhasil menyinkronkan SQLite3 & Cloud Firebase RTDB!")

df_data, data_source_info = get_cached_data()

if len(df_data) == 0:
    st.error("Dataset terolah belum tersedia. Jalankan `python train_pipeline.py` terlebih dahulu.")
    st.stop()

# Ambil dokumen Realtime Database (NoSQL) & daftar Menu Navigasi Figma dari NoSQL
nosql_realtime_doc = dbm.load_nosql_realtime_data()
figma_menus = dbm.get_figma_menus_from_nosql()
menu_options = [m["menu_key"] for m in figma_menus]
menu_meta_map = {m["menu_key"]: m for m in figma_menus}

st.sidebar.markdown("---")
menu = st.sidebar.radio("📌 Menu Aplikasi (Dari NoSQL / Figma Spec):", menu_options)

active_menu_meta = menu_meta_map.get(menu, {})
if active_menu_meta:
    st.sidebar.caption(
        f"**Figma Frame:** `{active_menu_meta.get('figma_frame_id', '-')}`\n\n"
        f"**NoSQL Node:** `{', '.join(active_menu_meta.get('nosql_source_nodes', []))}`\n\n"
        f"**SQL Tables:** `{', '.join(active_menu_meta.get('sql_source_tables', []))}`"
    )

st.sidebar.markdown("---")
db_diag = dbm.get_database_diagnostics()
sql_icon = "🟢" if db_diag["sql_connected"] else "🔴"
nosql_icon = "🟢" if db_diag["nosql_connected"] else "🔴"
fb_cfg = db_diag["firebase_cloud_config"]
cloud_badge = "Cloud Firebase RTDB + Mirror Lokal" if fb_cfg.get("use_cloud_firebase") else "Local JSON Tree"

st.sidebar.success(
    f"**Status Dual Database Aktif:**\n"
    f"- {sql_icon} **SQL (SQLite3):** `{db_diag['sql_file_size_mb']} MB` ({len(db_diag['sql_tables'])} Tabel, `{db_diag['sql_tables'].get('reviews_processed', 0):,}` Baris)\n"
    f"- {nosql_icon} **NoSQL Realtime DB:** `{db_diag['nosql_file_size_kb']} KB` ({cloud_badge})\n"
    f"- 🎨 **UI Spec:** Figma Terhubung ke `/figma_navigation_menus`"
)

with st.sidebar.expander("🔗 Koneksi Cloud Firebase RTDB", expanded=False):
    fb_url_input = st.text_input(
        "Firebase Realtime DB URL:",
        value=fb_cfg.get("firebase_realtime_db_url", ""),
        placeholder="https://gotopluse-default-rtdb.asia-southeast1.firebasedatabase.app",
    )
    if st.button("💾 Simpan & Sinkronkan ke Cloud Firebase"):
        dbm.save_firebase_config(fb_url_input)
        dbm.migrate_csv_to_sql_and_nosql(df_data, force_recreate=True)
        st.cache_data.clear()
        st.rerun()

st.sidebar.caption("Program Studi S1 Teknik Informatika - Fakultas Teknik UNESA (2026)")

# Ekstrak summary dari NoSQL Realtime Database
rt_summary = nosql_realtime_doc.get("realtime_dashboard_summary", {})
rt_audit = rt_summary.get("full_corpus_audit", {})
rt_triage = rt_summary.get("issue_triage_summary", {})
rt_ver = rt_summary.get("version_regression_summary", {})
rt_churn = rt_summary.get("churn_risk_summary", {})


# ==============================================================================
# MODUL 1: MULTI-ASPECT ISSUE CLASSIFIER (AUTO-BUG TRIAGE)
# ==============================================================================
if menu == "1. Multi-Aspect Issue Classifier":
    st.title("🛠️ Modul 1: Multi-Aspect Issue Classifier (Auto-Bug Triage)")
    st.markdown(
        "Memisahkan secara otomatis keluhan **Operasional Lapangan (Mitra Driver Gojek / Kurir & Produk Tokopedia)** "
        "dari laporan **Bug Teknis Sistem IT & Pembayaran (Force Close / GoPay / OTP / GPS)** menggunakan model NLP terlatih."
    )
    st.info(
        "📡 **Sumber Data Tampilan Modul 1:** Metrik Ringkasan (Summary KPI) & Distribusi Kelas diambil dari "
        "**NoSQL Realtime Database (`/realtime_dashboard_summary/issue_triage_summary`)**, sedangkan Tabel Benchmarking Riil "
        "dan Rute Tiket Komplain diambil dari **Database SQL (`model_benchmarks` & `reviews_processed`)**."
    )

    with st.expander("📊 Bukti Audit Korpus Skala Besar (1,76 Juta Baris Mentah) & Prapemrosesan", expanded=False):
        s1 = eval_metrics.get("stage1_full_corpus_audit", {})
        s2 = eval_metrics.get("stage2_preprocessing", {})
        b1, b2, b3, b4 = st.columns(4)
        b1.metric(
            "Total Korpus Mentah Diaudit",
            f"{s1.get('total_raw_rows', rt_audit.get('total_raw_rows', 0)):,} Baris",
            f"Gojek {s1.get('gojek_raw_rows', 0):,} + Tokped {s1.get('tokopedia_raw_rows', 0):,}",
        )
        b2.metric(
            "Throughput Ingesti Streaming",
            f"{s1.get('streaming_throughput_rows_per_sec', 0):,} Baris/Detik",
            f"{s1.get('streaming_ingestion_seconds', 0)} detik (CSV 504 MB)",
        )
        b3.metric(
            "Audit Versi Asli Gojek",
            f"{s1.get('gojek_unique_versions', 0)} Versi Unik",
            f"{s1.get('gojek_null_appVersion_pct', 0)}% appVersion kosong terdeteksi",
        )
        b4.metric(
            "Deduplikasi & Normalisasi Slang",
            f"{s2.get('total_slang_replacements', 0):,} Kata Slang",
            f"{s2.get('clean_text_duplicates_removed', 0):,} duplikat pasca-normalisasi dibuang",
        )

    total_rev_rt = rt_summary.get("total_reviews_analyzed", len(df_data))
    c0_rt = rt_triage.get("class_0_it_bug_count", int((df_data["label_issue"] == 0).sum()))
    c1_rt = rt_triage.get("class_1_field_ops_count", int((df_data["label_issue"] == 1).sum()))
    c2_rt = rt_triage.get("class_2_promo_policy_count", int((df_data["label_issue"] == 2).sum()))

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Ulasan Unik Dianalisis (Realtime DB)", f"{total_rev_rt:,}")
    col2.metric("Tiket Bug Teknis IT (Kelas 0)", f"{c0_rt:,}")
    col3.metric("Tiket Operasional Lapangan (Kelas 1)", f"{c1_rt:,}")
    col4.metric("Akun, Promo & Kebijakan (Kelas 2)", f"{c2_rt:,}")

    c_left, c_right = st.columns([1, 1.25])
    with c_left:
        dist_dict = rt_triage.get("distribution_by_name", {})
        if dist_dict:
            dist_df = pd.DataFrame(list(dist_dict.items()), columns=["Kategori Masalah (Y1)", "Jumlah Ulasan"])
        else:
            dist_df = df_data["issue_name"].value_counts().reset_index()
            dist_df.columns = ["Kategori Masalah (Y1)", "Jumlah Ulasan"]
        fig_pie = px.pie(
            dist_df,
            names="Kategori Masalah (Y1)",
            values="Jumlah Ulasan",
            hole=0.42,
            title="Summary Distribusi Triase Masalah (Dari NoSQL Realtime DB)",
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    with c_right:
        st.subheader("Tabel Benchmarking Model Riil (Dari Tabel SQL `model_benchmarks`)")
        scope_choice = st.radio(
            "Cakupan Evaluasi Holdout Test (Bebas Data Leakage):",
            [
                "Stratified Benchmark (IndoBERT vs Klasik)",
                "Full Operational Corpus (10% Holdout Test)",
            ],
            horizontal=True,
        )
        bench_sql_df = dbm.query_sql_dataframe(
            "SELECT model_name AS 'Model Algoritma', test_size AS 'N Uji', "
            "accuracy AS 'Accuracy (%)', macro_precision AS 'Macro Prec (%)', "
            "macro_recall AS 'Macro Rec (%)', macro_f1 AS 'Macro F1 (%)', "
            "weighted_f1 AS 'Weighted F1 (%)', train_seconds AS 'Latih (dtk)' "
            "FROM model_benchmarks WHERE eval_scope = ? ORDER BY macro_f1 DESC",
            params=(scope_choice,),
        )
        st.dataframe(bench_sql_df, use_container_width=True, hide_index=True)

        s3 = eval_metrics.get("stage3_supervised_benchmarks", {})
        if scope_choice.startswith("Stratified"):
            mc_lr = s3.get("indobert_benchmark_split", {}).get("mcnemar_hybrid_vs_lr", {})
            mc_svm = s3.get("indobert_benchmark_split", {}).get("mcnemar_hybrid_vs_svm", {})
            if mc_lr:
                st.success(
                    f"**Uji Signifikansi Statistik McNemar (Holdout Test n={s3.get('indobert_benchmark_split', {}).get('test_size', 0)}):** "
                    f"Hybrid IndoBERT + TF-IDF vs Logistic Regression: χ² = `{mc_lr.get('chi2', 0)}`, "
                    f"p = `{mc_lr.get('p_value', 1)}` ({'Signifikan p < 0.05' if mc_lr.get('significant_005') else 'Tidak signifikan pada α=0.05'}). "
                    f"vs LinearSVC: χ² = `{mc_svm.get('chi2', 0)}`, p = `{mc_svm.get('p_value', 1)}`."
                )
        else:
            mc_full = s3.get("full_corpus_split", {}).get("mcnemar_svm_vs_lr", {})
            if mc_full:
                st.success(
                    f"**Uji Signifikansi Statistik McNemar (Full Test n={s3.get('full_corpus_split', {}).get('test_size', 0):,}):** "
                    f"Calibrated LinearSVC vs Logistic Regression: χ² = `{mc_full.get('chi2', 0)}`, "
                    f"p = `{mc_full.get('p_value', 1)}` ({'Signifikan p < 0.05' if mc_full.get('significant_005') else 'Setara'})."
                )

    st.markdown("---")
    cm_col1, cm_col2 = st.columns([1.1, 1])
    s3 = eval_metrics.get("stage3_supervised_benchmarks", {})
    active_split_key = "indobert_benchmark_split" if scope_choice.startswith("Stratified") else "full_corpus_split"
    models_eval_map = s3.get(active_split_key, {}).get("models", {})

    with cm_col1:
        st.subheader("Matriks Konfusi Riil pada Data Uji Holdout (10% Split)")
        if models_eval_map:
            selected_cm_model = st.selectbox("Pilih Model Terlatih untuk Inspeksi Confusion Matrix:", list(models_eval_map.keys()))
            m_data = models_eval_map[selected_cm_model]
            cm_matrix = np.array(m_data["confusion_matrix"])
            fig_cm = px.imshow(
                cm_matrix,
                x=nc.CLASS_SHORT_LABELS,
                y=nc.CLASS_SHORT_LABELS,
                text_auto=True,
                color_continuous_scale="Blues",
                labels=dict(x="Prediksi Model (Predicted)", y="Label Referensi (Actual)", color="Jumlah"),
                title=f"Confusion Matrix Riil — {selected_cm_model}",
            )
            st.plotly_chart(fig_cm, use_container_width=True)

    with cm_col2:
        st.subheader("Performa per Kelas & Evaluasi Model Prediksi Churn")
        if models_eval_map:
            per_cls_rows = [
                {
                    "Kelas Target": r["class_name"],
                    "Precision (%)": r["precision_pct"],
                    "Recall (%)": r["recall_pct"],
                    "F1-Score (%)": r["f1_pct"],
                    "Support": r["support"],
                }
                for r in models_eval_map[selected_cm_model]["per_class"]
            ]
            ch_eval = s3.get("churn_classifier_eval", {})
            if ch_eval:
                per_cls_rows.append({
                    "Kelas Target": "Target Biner: Prediksi Sinyal Churn (Holdout Test)",
                    "Precision (%)": ch_eval.get("precision_pct", 0.0),
                    "Recall (%)": ch_eval.get("recall_pct", 0.0),
                    "F1-Score (%)": ch_eval.get("f1_pct", 0.0),
                    "Support": ch_eval.get("positive_test_cases", 0),
                })
            st.dataframe(pd.DataFrame(per_cls_rows), use_container_width=True, hide_index=True)
            if ch_eval:
                st.info(
                    f"**Evaluasi Independen Model Prediksi Churn (`churn_predictor.joblib` pada {ch_eval.get('test_support', 0):,} data uji):** "
                    f"Accuracy = `{ch_eval.get('accuracy_pct')}%`, F1 = `{ch_eval.get('f1_pct')}%`, ROC-AUC = `{ch_eval.get('roc_auc_pct')}%`."
                )

    st.subheader("Daftar Rute Distribusi Tiket Komplain Otomatis (Dari Tabel SQL `reviews_processed`)")
    f_col1, f_col2 = st.columns(2)
    with f_col1:
        filter_plat = st.multiselect(
            "Filter Platform:", options=df_data["platform"].unique().tolist(), default=df_data["platform"].unique().tolist()
        )
    with f_col2:
        filter_div = st.multiselect(
            "Filter Divisi Tujuan:", options=df_data["division"].unique().tolist(), default=df_data["division"].unique().tolist()
        )
    df_filtered_m1 = df_data[df_data["platform"].isin(filter_plat) & df_data["division"].isin(filter_div)]
    st.dataframe(
        df_filtered_m1[["platform", "appVersion", "rating", "content", "clean_text", "issue_name", "division"]].head(100),
        use_container_width=True,
    )


# ==============================================================================
# MODUL 2: APP VERSION BUG RADAR (INDOBERT + c-TF-IDF & AUTHENTIC VERSIONS)
# ==============================================================================
elif menu == "2. App Version Bug Radar (BERTopic)":
    st.title("📡 Modul 2: App Version Bug Radar (IndoBERT + c-TF-IDF Topic Clustering)")
    st.markdown(
        "Mendeteksi klaster topik bug teknis IT menggunakan **IndoBERT (`indobenchmark/indobert-base-p1`) Embeddings + "
        "TruncatedSVD + K-Means + Class-based TF-IDF (c-TF-IDF)** dan memetakan anomali regresi pada **metadata versi asli Gojek (`appVersion`)**."
    )
    st.info(
        "🛡️ **Integritas Metadata Versi:** Ulasan Gojek dengan `appVersion` kosong ditandai jujur sebagai "
        "`Unknown / Tidak Tercatat` (tidak diimputasi paksa) dan ulasan produk Tokopedia (`N/A`) dikecualikan dari "
        "peringkat regresi versi agar tidak memunculkan lonjakan palsu."
    )

    df_gojek_known_bugs = df_data[
        (df_data["platform"] == "Gojek")
        & (df_data["label_issue"] == 0)
        & (df_data["appVersion"] != nc.UNKNOWN_VERSION_LABEL)
    ].copy()

    ver_sql_df = dbm.query_sql_dataframe(
        "SELECT appVersion AS 'Versi Asli Gojek', total_reviews AS 'Total Ulasan', "
        "it_bug_count AS 'Jumlah Bug IT', it_bug_rate_pct AS 'Proporsi Bug (%)', "
        "avg_rating AS 'Avg Rating', version_bug_zscore AS 'Z-Score Jumlah', "
        "version_rate_zscore AS 'Z-Score Proporsi (n≥30)', regression_status AS 'Status Regresi' "
        "FROM app_versions WHERE platform = 'Gojek' AND appVersion != ? "
        "ORDER BY version_bug_zscore DESC, it_bug_rate_pct DESC",
        params=(nc.UNKNOWN_VERSION_LABEL,),
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Bug Teknis IT Gojek (Versi Asli)", f"{len(df_gojek_known_bugs):,}", f"Dikecualikan Unknown: {rt_ver.get('unknown_version_rows_excluded', 0):,} baris")
    m2.metric("Versi Rilis Gojek Terpantau", f"{rt_ver.get('monitored_versions_count', len(ver_sql_df))} Versi")
    n_npmi = rt_ver.get("neural_topic_coherence_npmi", 0.0)
    l_npmi = rt_ver.get("lda_baseline_coherence_npmi", 0.0)
    m3.metric("Topic Coherence (C_NPMI Riil)", f"{n_npmi:.4f}", f"{n_npmi - l_npmi:+.4f} vs LDA ({l_npmi:.4f})")
    m4.metric(
        "Anomali Tertinggi (Jumlah / Proporsi)",
        f"v{rt_ver.get('top_anomaly_version', '-')} (Z={rt_ver.get('top_anomaly_zscore', 0)})",
        f"Proporsi Tertinggi: v{rt_ver.get('top_bug_rate_version_min30', '-')} ({rt_ver.get('top_bug_rate_pct_min30', 0)}%)",
    )

    if len(df_gojek_known_bugs) > 0:
        top_versions = df_gojek_known_bugs["appVersion"].value_counts().head(12).index
        df_bugs_top = df_gojek_known_bugs[df_gojek_known_bugs["appVersion"].isin(top_versions)]
        pivot_heat = pd.crosstab(df_bugs_top["bug_topic"], df_bugs_top["appVersion"])
        fig_heat = px.imshow(
            pivot_heat,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="Reds",
            title="Heatmap Regresi Versi Asli Gojek: Klaster Topik Bug (IndoBERT + c-TF-IDF) × Top 12 appVersion",
        )
        st.plotly_chart(fig_heat, use_container_width=True)

    col_t1, col_t2 = st.columns([1.15, 1.15])
    with col_t1:
        st.subheader("Klaster Topik Bug Riil c-TF-IDF (Tabel SQL `bertopic_clusters`)")
        bertopic_sql_df = dbm.query_sql_dataframe(
            "SELECT cluster_code AS 'ID', topic_name AS 'Nama Klaster Topik Bug', "
            "doc_count AS 'Dokumen', top_keywords_ctfidf AS 'Kata Kunci Teratas (c-TF-IDF)', "
            "coherence_score_cv AS 'Coherence (C_NPMI)' "
            "FROM bertopic_clusters ORDER BY cluster_code"
        )
        st.dataframe(bertopic_sql_df, use_container_width=True, hide_index=True)

    with col_t2:
        st.subheader("Peringkat Regresi Versi Asli Gojek (Tabel SQL `app_versions`)")
        sort_mode = st.radio(
            "Urutkan berdasarkan:", ["Jumlah Bug IT (Z-Score)", "Proporsi Bug % (Minimal 30 Ulasan)"], horizontal=True
        )
        if sort_mode.startswith("Proporsi"):
            show_ver = ver_sql_df[ver_sql_df["Total Ulasan"] >= 30].sort_values(by="Proporsi Bug (%)", ascending=False)
        else:
            show_ver = ver_sql_df
        st.dataframe(show_ver.head(30), use_container_width=True, hide_index=True)

    if len(df_gojek_known_bugs) > 0:
        df_gojek_known_bugs["at_month"] = df_gojek_known_bugs["at"].astype(str).str.slice(0, 7)
        valid_ts = df_gojek_known_bugs[df_gojek_known_bugs["at_month"].str.match(r"^\d{4}-\d{2}$")]
        if len(valid_ts) > 0:
            ts_df = valid_ts.groupby(["at_month", "bug_topic"]).size().reset_index(name="Jumlah_Keluhan")
            fig_ts = px.line(
                ts_df,
                x="at_month",
                y="Jumlah_Keluhan",
                color="bug_topic",
                markers=True,
                title="Dinamika Bulanan Klaster Bug Teknis IT Gojek (Berdasarkan Stempel Waktu Asli `at`)",
            )
            st.plotly_chart(fig_ts, use_container_width=True)


# ==============================================================================
# MODUL 3: CUSTOMER CHURN RISK RADAR (0-100%)
# ==============================================================================
elif menu == "3. Customer Churn Risk Radar (0-100%)":
    st.title("⚠️ Modul 3: Customer Churn Risk Radar (0-100%)")
    st.markdown("Mengkuantifikasi probabilitas risiko perpindahan pelanggan melalui persamaan gabungan tertimbang:")
    st.latex(r"S_{\text{churn}} = \min\!\left(100,\; \text{round}\!\left(\left(0.60 \times P_{\text{model\_churn}} + 0.25 \times I_{\text{lex}} + 0.15 \times R_{\text{pen}}\right) \times 100,\; 2\right)\right)")
    st.info(
        "📡 **Sumber Data Tampilan Modul 3:** Ringkasan KPI, Zona Risiko, Pemicu Churn, Sinyal Kompetitor, dan Top 15 Critical Alerts "
        "dibaca langsung dari **NoSQL Realtime Database (`/realtime_dashboard_summary/churn_risk_summary` & `/realtime_critical_alerts`)**, "
        "dengan probabilitas $P_{\\text{model\\_churn}}$ dihasilkan secara *out-of-fold* (5-fold CV) agar bebas *overfitting*."
    )

    high_risk_cnt = rt_churn.get("high_risk_count", int((df_data["S_churn"] >= 70.0).sum()))
    mod_risk_cnt = rt_churn.get("moderate_risk_count", int(((df_data["S_churn"] >= 35.0) & (df_data["S_churn"] < 70.0)).sum()))
    avg_churn_rt = rt_churn.get("avg_churn_score_pct", float(df_data["S_churn"].mean()))
    explicit_cnt = rt_churn.get("explicit_uninstall_threat_count", int((df_data["I_lex"] == 1.0).sum()))

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("🔴 High Churn Risk (70-100%)", f"{high_risk_cnt:,} Pelanggan")
    k2.metric("🟡 Moderate At-Risk (35-69%)", f"{mod_risk_cnt:,} Pelanggan")
    k3.metric("Rata-Rata Skor Risiko Churn", f"{avg_churn_rt:.2f}%")
    k4.metric("Sinyal Eksplisit Uninstall/Pindah", f"{explicit_cnt:,} Ulasan")

    c1, c2 = st.columns(2)
    with c1:
        fig_hist = px.histogram(
            df_data,
            x="S_churn",
            color="churn_zone",
            nbins=20,
            color_discrete_map={
                "Low Risk (0-34%)": "#2ecc71",
                "Moderate At-Risk (35-69%)": "#f1c40f",
                "High Churn Risk (70-100%)": "#e74c3c",
            },
            title="Distribusi Skor Probabilitas Risiko Churn Pelanggan (0-100%)",
        )
        st.plotly_chart(fig_hist, use_container_width=True)

    with c2:
        zone_dict = rt_churn.get("zone_distribution", {})
        if zone_dict:
            zone_counts = pd.DataFrame(list(zone_dict.items()), columns=["Zona Risiko Churn", "Jumlah Pelanggan"])
        else:
            zone_counts = df_data["churn_zone"].value_counts().reset_index()
            zone_counts.columns = ["Zona Risiko Churn", "Jumlah Pelanggan"]
        fig_zone = px.bar(
            zone_counts,
            x="Zona Risiko Churn",
            y="Jumlah Pelanggan",
            color="Zona Risiko Churn",
            color_discrete_map={
                "Low Risk (0-34%)": "#2ecc71",
                "Moderate At-Risk (35-69%)": "#f1c40f",
                "High Churn Risk (70-100%)": "#e74c3c",
            },
            title="Summary Pelanggan per Zona Peringatan Churn (Dari NoSQL Realtime DB)",
        )
        st.plotly_chart(fig_zone, use_container_width=True)

    st.markdown("---")
    st.subheader("Ringkasan Faktor Pemicu Utama Churn & Analisis Kompetitor Tujuan (Summary NoSQL Realtime DB)")
    trig_col1, trig_col2 = st.columns(2)
    with trig_col1:
        trig_dict = rt_churn.get("top_churn_triggers", {})
        trig_counts = pd.DataFrame(list(trig_dict.items()), columns=["Faktor Pemicu Utama", "Jumlah Kasus"])
        if len(trig_counts) > 0:
            fig_trig = px.bar(
                trig_counts,
                x="Jumlah Kasus",
                y="Faktor Pemicu Utama",
                orientation="h",
                color="Jumlah Kasus",
                color_continuous_scale="OrRd",
                title="Akar Masalah Pemicu Pelanggan Berisiko Churn (S_churn ≥ 35%)",
            )
            fig_trig.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig_trig, use_container_width=True)

    with trig_col2:
        comp_dict = rt_churn.get("competitor_mentions", {})
        comp_counts = pd.DataFrame(list(comp_dict.items()), columns=["Sinyal Ancaman / Kompetitor", "Jumlah Ulasan"])
        if len(comp_counts) > 0:
            fig_comp = px.pie(
                comp_counts,
                names="Sinyal Ancaman / Kompetitor",
                values="Jumlah Ulasan",
                hole=0.4,
                title="Proporsi Sinyal Ancaman Uninstall & Kompetitor Tujuan Pindah",
            )
            st.plotly_chart(fig_comp, use_container_width=True)

    st.subheader("Daftar Pelanggan Berisiko Tinggi — Prioritas Intervensi Retensi (SQL + Realtime Alerts)")
    st.dataframe(
        df_data.sort_values(by="S_churn", ascending=False)[
            ["platform", "appVersion", "rating", "S_churn", "churn_zone", "churn_trigger", "competitor_signal", "content", "division"]
        ].head(50),
        use_container_width=True,
    )


# ==============================================================================
# MODUL 4: LIVE DEMO PREDICTOR (REAL-TIME MODEL INFERENCE + DUAL-WRITE)
# ==============================================================================
elif menu == "4. Live Demo Predictor (Real-Time)":
    st.title("⚡ Modul 4: Live Demo Predictor (Real-Time Prediction & Dual-Write Sync)")
    st.markdown(
        "Uji kalimat komplain baru secara langsung menggunakan **model ML terlatih riil** (`issue_classifier.joblib`, "
        "`churn_predictor.joblib`, & `bug_topic_model.joblib` — **100% konsisten dengan jalur batch**). "
        "Setiap prediksi dicatat serentak ke **SQLite3 (`live_predictions_log`, ACID)** dan **Cloud Firebase RTDB (`/live_prediction_stream`)**."
    )

    PRESET_SCENARIOS = {
        "Skenario 1: Bug Saldo GoPay Terpotong & Ancaman Pindah ke Grab (Kelas 0 - High Churn)": {
            "text": "Habis apdet aplikasi Gojek ke versi 5.70.1 malah sering fc sendiri pas mau bayar pake GoPay, saldo udh kepotong tp transaksi gagal! Kalo gk bener juga sy uninstal pindah ke Grab aja.",
            "rating": 1,
            "platform": "Gojek",
            "version": "5.70.1",
        },
        "Skenario 2: Keluhan Kurir Logistik Tokopedia Lambat & Paket Nyangkut (Kelas 1 - High Churn)": {
            "text": "Kurirnya Tokopedia lelet bgt paket udh 5 hari nyangkut di gudang ga diantar, penjual juga slow respon. Kecewa parah kapok mau pindah ke Shopee aja.",
            "rating": 1,
            "platform": "Tokopedia",
            "version": nc.TOKOPEDIA_NA_VERSION_LABEL,
        },
        "Skenario 3: Bug Titik Peta GPS & OTP Login Gagal (Kelas 0 - Bug Teknis IT)": {
            "text": "Titik gps maps ngaco terus habis updet versi baru, ditambah kode otp sms ga masuk waktu mau login ulang. Tolong tim IT segera perbaiki bug ini.",
            "rating": 2,
            "platform": "Gojek",
            "version": "5.61.1",
        },
        "Skenario 4: Komplain Tarif Ongkir Mahal & Voucher Promo (Kelas 2 - Kebijakan & Promo)": {
            "text": "Biaya admin dan ongkirnya sekarang makin mahal bgt, voucher promo diskon juga jarang bisa dipakai.",
            "rating": 2,
            "platform": "Tokopedia",
            "version": nc.TOKOPEDIA_NA_VERSION_LABEL,
        },
        "Skenario 5: Apresiasi Positif Layanan Cepat & Ramah (Kelas 3 - Low Risk)": {
            "text": "Mantap aplikasi sangat membantu kebutuhan harian, driver ramah dan pengiriman barang cepat sampai dengan selamat.",
            "rating": 5,
            "platform": "Gojek",
            "version": "5.52.1",
        },
    }

    selected_preset = st.selectbox("🎯 Pilih Skenario Contoh Uji Cepat:", list(PRESET_SCENARIOS.keys()))
    preset_val = PRESET_SCENARIOS[selected_preset]

    with st.form("live_demo_form"):
        input_text = st.text_area("Masukkan Teks Ulasan / Komplain Pelanggan:", value=preset_val["text"], height=100)
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            input_rating = st.slider("Skor Bintang Ulasan (Rating 1-5):", 1, 5, preset_val["rating"])
        with col_b:
            plat_idx = 0 if preset_val["platform"] == "Gojek" else 1
            input_platform = st.selectbox("Pilih Platform Ekosistem GoTo:", ["Gojek", "Tokopedia"], index=plat_idx)
        with col_c:
            input_version = st.text_input("Metadata Versi Aplikasi (appVersion):", value=preset_val["version"])
        submitted = st.form_submit_button("🔍 Jalankan Prediksi Riil & Simpan ke SQL + Firebase RTDB")

    if submitted:
        res = predict_live_review(input_text, input_rating, input_platform, models_bundle)
        sync_res = dbm.record_live_prediction_to_databases({
            "platform": input_platform,
            "appVersion": input_version,
            "rating": input_rating,
            "raw_text": input_text,
            "clean_text": res["clean_text"],
            "label_issue": res["label_issue"],
            "issue_name": res["issue_name"],
            "division": res["division"],
            "bug_topic": res["bug_topic"],
            "S_churn": res["S_churn"],
            "churn_zone": res["churn_zone"],
            "urgency": res["urgency"],
        })
        saved_entry = sync_res["entry"]
        st.success(
            f"✅ **Tersimpan Dual-Write!** ID Unik `{saved_entry['stream_id']}` (SQLite ACID → Firebase RTDB) tercatat pada "
            f"`{saved_entry['timestamp']}` — Status Cloud: **{sync_res['cloud_sync_message']}**."
        )

        st.markdown("---")
        g_col, info_col = st.columns([1, 1.35])
        gauge_color = "#e74c3c" if res["S_churn"] >= 70.0 else ("#f1c40f" if res["S_churn"] >= 35.0 else "#2ecc71")

        with g_col:
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number",
                value=res["S_churn"],
                number={"suffix": "%"},
                title={"text": "Customer Churn Risk Score (0-100%)"},
                gauge={
                    "axis": {"range": [0, 100]},
                    "bar": {"color": gauge_color},
                    "steps": [
                        {"range": [0, 34], "color": "#d5f5e3"},
                        {"range": [35, 69], "color": "#fcf3cf"},
                        {"range": [70, 100], "color": "#fadbd8"},
                    ],
                },
            ))
            st.plotly_chart(fig_gauge, use_container_width=True)

            prob_df = pd.DataFrame({
                "Kelas Masalah (Y1)": list(nc.CLASS_MAPPING.values()),
                "Probabilitas Model (%)": res["class_probs_pct"],
            })
            fig_prob = px.bar(
                prob_df,
                x="Probabilitas Model (%)",
                y="Kelas Masalah (Y1)",
                orientation="h",
                text_auto=True,
                color="Probabilitas Model (%)",
                color_continuous_scale="Blues",
                title=f"Probabilitas Kalibrasi Model Riil ({res['inference_engine']})",
            )
            st.plotly_chart(fig_prob, use_container_width=True)

        with info_col:
            st.subheader("Hasil Inferensi Real-Time GoTo Pulse:")
            slang_badge = ", ".join(res["slang_changes"]) if res["slang_changes"] else "Tidak ada kata slang yang diganti"
            st.write(f"**1. Normalisasi Teks & Slang:**\n`{res['clean_text']}`")
            st.caption(f"Transformasi Kamus Slang: `{slang_badge}`")
            st.write(f"**2. Prediksi Kategori Masalah ($Y_1$):**\n**{res['issue_name']}**")
            st.write(f"**3. Rekomendasi Rute Divisi Tujuan:**\n🎯 **{res['division']}**")
            st.write(f"**4. Klaster Topik Bug ($Y_2$) pada `{input_platform}` Versi `{input_version}`:**\n📌 {res['bug_topic']}")
            st.write(
                f"**5. Rincian Parameter Skor Churn ($Y_3$ — Konsisten Batch & Live):**\n"
                f"- $P_{{\\text{{model\\_churn}}}}$ = `{res['P_model_churn']:.4f}` (Bobot 0,60 → Kontribusi `{0.60 * res['P_model_churn'] * 100:.2f}%`)\n"
                f"- $I_{{\\text{{lex}}}}$ = `{res['I_lex']:.2f}` (Bobot 0,25 → Kontribusi `{0.25 * res['I_lex'] * 100:.2f}%`)\n"
                f"- $R_{{\\text{{pen}}}}$ = `{res['R_pen']:.2f}` (Bobot 0,15 → Kontribusi `{0.15 * res['R_pen'] * 100:.2f}%`)\n"
                f"- **Total $S_{{\\text{{churn}}}}$** = **`{res['S_churn']:.2f}%`**"
            )
            st.write(f"**6. Tingkat Urgensi Penanganan Tiket:**\n**{res['urgency']}**")

    st.markdown("---")
    st.subheader("📡 Live Stream Riwayat Prediksi Real-Time (Dari NoSQL `/live_prediction_stream`)")
    latest_nosql = dbm.load_nosql_realtime_data()
    stream_items = latest_nosql.get("live_prediction_stream", [])
    if len(stream_items) > 0:
        stream_df = pd.DataFrame(stream_items)[
            ["stream_id", "timestamp", "platform", "appVersion", "rating", "S_churn", "churn_zone", "issue_name", "division", "raw_text"]
        ]
        st.dataframe(stream_df, use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada riwayat prediksi live. Jalankan skenario di atas untuk menguji dual-write SQL + Firebase RTDB.")


# ==============================================================================
# MODUL 5: ARSITEKTUR DUAL DATABASE (SQL & NOSQL REALTIME) + FIGMA PREVIEW
# ==============================================================================
elif menu == "5. Arsitektur Dual Database (SQL & NoSQL) + Figma":
    st.title("🗄️ Modul 5: Inspeksi Arsitektur Dual Database (SQL & NoSQL Realtime) + Desain Figma")
    st.markdown(
        "Panel pembuktian implementasi **Database SQL Relasional (SQLite3)**, **Database NoSQL Cloud Realtime (Firebase RTDB)**, "
        "dan **Rancangan UI Figma & Struktur Data Menu NoSQL**."
    )

    tab_sql, tab_nosql, tab_figma = st.tabs([
        "1️⃣ Database SQL Relasional (SQLite3)",
        "2️⃣ Database NoSQL / Cloud Firebase Realtime Database",
        "3️⃣ Desain UI Figma & Struktur Data Menu NoSQL",
    ])

    with tab_sql:
        st.subheader("Inspeksi Tabel Database SQL (`goto_pulse_sql.db`)")
        sql_cols = st.columns(6)
        for idx, (tname, tcount) in enumerate(db_diag["sql_tables"].items()):
            sql_cols[idx % 6].metric(f"Tabel `{tname}`", f"{tcount:,} Baris")

        selected_sql_table = st.selectbox(
            "Pilih Tabel SQL untuk Diinspeksi:",
            ["reviews_processed", "app_versions", "platforms", "model_benchmarks", "bertopic_clusters", "live_predictions_log"],
        )
        preview_sql_df = dbm.query_sql_dataframe(f"SELECT * FROM {selected_sql_table} LIMIT 50")
        st.dataframe(preview_sql_df, use_container_width=True, hide_index=True)

        st.markdown("#### 💻 Uji Eksekusi Kueri SQL Interaktif (Live SELECT Runner)")
        default_query = (
            "SELECT platform, issue_name, COUNT(*) AS total_ulasan, "
            "ROUND(AVG(rating), 2) AS avg_rating, ROUND(AVG(S_churn), 2) AS rata_rata_risiko_churn "
            "FROM reviews_processed GROUP BY platform, issue_name ORDER BY total_ulasan DESC;"
        )
        custom_sql = st.text_area("Masukkan Kueri SELECT SQL:", value=default_query, height=85)
        if st.button("▶️ Jalankan Kueri SQL"):
            if not custom_sql.strip().lower().startswith("select"):
                st.warning("Hanya kueri SELECT (read-only) yang diizinkan pada Live SQL Runner.")
            else:
                try:
                    res_q = dbm.query_sql_dataframe(custom_sql)
                    st.dataframe(res_q, use_container_width=True, hide_index=True)
                except Exception as e:
                    st.error(f"Kesalahan sintaks SQL: {e}")

    with tab_nosql:
        st.subheader("Inspeksi Cloud Firebase Realtime Database & Mirror JSON Lokal")
        c_fb1, c_fb2 = st.columns([2, 1])
        with c_fb1:
            st.code(f"Cloud Firebase RTDB Endpoint:\n{fb_cfg.get('firebase_realtime_db_url', 'Belum diset')}", language="text")
        with c_fb2:
            if st.button("🌐 Uji Koneksi Live Firebase RTDB"):
                fb_test = dbm.test_firebase_connection()
                if fb_test["connected"]:
                    st.success(f"🟢 {fb_test['message']}")
                    st.json(fb_test.get("remote_metadata", {}))
                else:
                    st.error(f"🔴 {fb_test['message']}")

        nosql_node_choice = st.selectbox(
            "Pilih Node Dokumen NoSQL Realtime Database:",
            [
                "figma_navigation_menus (Data Menu Aplikasi dari Rancangan Figma)",
                "realtime_dashboard_summary (Summary Hasil Pengolahan Data & Indikator Prediksi)",
                "realtime_critical_alerts (Top 15 Peringatan Pelanggan Risiko Churn Tertinggi)",
                "live_prediction_stream (Aliran Hasil Prediksi Real-Time Modul 4)",
                "database_metadata (Metadata Sinkronisasi NoSQL)",
            ],
        )
        node_key = nosql_node_choice.split(" ")[0]
        st.json(nosql_realtime_doc.get(node_key, {}))

    with tab_figma:
        st.subheader("🎨 Blueprint Visual Desain Antarmuka Figma & Pemetaan Menu NoSQL")
        st.markdown(
            "Menunjukkan korespondensi langsung antara **5 Frame Desain Figma (`1440×1024 px`)**, "
            "**Token Warna Ekosistem GoTo**, dan **Node Data Menu NoSQL (`/figma_navigation_menus`)**."
        )
        st.html(
            """
            <div style="font-family: Inter, Segoe UI, sans-serif; background:#0F172A; color:#F8FAFC; padding:18px; border-radius:12px; margin-bottom:14px;">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; flex-wrap:wrap; gap:8px;">
                <div>
                  <div style="font-size:11px; letter-spacing:1.2px; color:#38BDF8; font-weight:700;">FIGMA DESIGN SYSTEM — GOTO PULSE (1440 × 1024 PX · 12-COL GRID)</div>
                  <div style="font-size:17px; font-weight:700; margin-top:2px;">5 Frame Modul Utama → Sinkron Dinamis dari NoSQL <code>/figma_navigation_menus</code></div>
                </div>
                <div style="display:flex; gap:6px; align-items:center; font-size:11px;">
                  <span style="background:#00AA13; padding:4px 8px; border-radius:6px; font-weight:600;">Gojek #00AA13</span>
                  <span style="background:#42B549; padding:4px 8px; border-radius:6px; font-weight:600;">Tokped #42B549</span>
                  <span style="background:#00AED6; padding:4px 8px; border-radius:6px; font-weight:600;">GoPay #00AED6</span>
                  <span style="background:#E74C3C; padding:4px 8px; border-radius:6px; font-weight:600;">High Risk #E74C3C</span>
                </div>
              </div>
              <div style="display:grid; grid-template-columns:repeat(5, 1fr); gap:10px;">
                <div style="background:#1E293B; border:1px solid #334155; border-top:4px solid #00AA13; border-radius:8px; padding:10px;">
                  <div style="font-size:10px; color:#94A3B8;">M01 · Frame-101</div>
                  <div style="font-size:13px; font-weight:700; margin:4px 0;">Auto-Bug Triage</div>
                  <div style="height:28px; background:#0F172A; border-radius:4px; margin:6px 0; display:flex; align-items:center; justify-content:center; font-size:10px; color:#2ECC71;">4 KPI + Pie + Benchmark</div>
                  <div style="font-size:10px; color:#CBD5E1;">NoSQL: <code>/issue_triage_summary</code><br>SQL: <code>model_benchmarks</code></div>
                </div>
                <div style="background:#1E293B; border:1px solid #334155; border-top:4px solid #00AED6; border-radius:8px; padding:10px;">
                  <div style="font-size:10px; color:#94A3B8;">M02 · Frame-102</div>
                  <div style="font-size:13px; font-weight:700; margin:4px 0;">Version Bug Radar</div>
                  <div style="height:28px; background:#0F172A; border-radius:4px; margin:6px 0; display:flex; align-items:center; justify-content:center; font-size:10px; color:#38BDF8;">Heatmap × appVersion</div>
                  <div style="font-size:10px; color:#CBD5E1;">NoSQL: <code>/version_regression</code><br>SQL: <code>app_versions</code></div>
                </div>
                <div style="background:#1E293B; border:1px solid #334155; border-top:4px solid #E74C3C; border-radius:8px; padding:10px;">
                  <div style="font-size:10px; color:#94A3B8;">M03 · Frame-103</div>
                  <div style="font-size:13px; font-weight:700; margin:4px 0;">Churn Risk Radar</div>
                  <div style="height:28px; background:#0F172A; border-radius:4px; margin:6px 0; display:flex; align-items:center; justify-content:center; font-size:10px; color:#F87171;">0-100% + Alerts</div>
                  <div style="font-size:10px; color:#CBD5E1;">NoSQL: <code>/critical_alerts</code><br>SQL: <code>reviews_processed</code></div>
                </div>
                <div style="background:#1E293B; border:1px solid #334155; border-top:4px solid #F1C40F; border-radius:8px; padding:10px;">
                  <div style="font-size:10px; color:#94A3B8;">M04 · Frame-104</div>
                  <div style="font-size:13px; font-weight:700; margin:4px 0;">Live Demo Predictor</div>
                  <div style="height:28px; background:#0F172A; border-radius:4px; margin:6px 0; display:flex; align-items:center; justify-content:center; font-size:10px; color:#FACC15;">Gauge + Live Stream</div>
                  <div style="font-size:10px; color:#CBD5E1;">NoSQL: <code>/live_prediction_stream</code><br>SQL: <code>live_predictions_log</code></div>
                </div>
                <div style="background:#1E293B; border:1px solid #334155; border-top:4px solid #42B549; border-radius:8px; padding:10px;">
                  <div style="font-size:10px; color:#94A3B8;">M05 · Frame-105</div>
                  <div style="font-size:13px; font-weight:700; margin:4px 0;">Dual DB Inspector</div>
                  <div style="height:28px; background:#0F172A; border-radius:4px; margin:6px 0; display:flex; align-items:center; justify-content:center; font-size:10px; color:#4ADE80;">SQL + Firebase + Figma</div>
                  <div style="font-size:10px; color:#CBD5E1;">NoSQL: <code>5 Root Nodes</code><br>SQL: <code>6 Indexed Tables</code></div>
                </div>
              </div>
            </div>
            """
        )
        figma_df = pd.DataFrame(figma_menus)[
            ["menu_id", "figma_frame_id", "menu_key", "short_title", "nosql_source_nodes", "sql_source_tables"]
        ]
        st.dataframe(figma_df, use_container_width=True, hide_index=True)
        st.success(
            "📄 Blueprint lengkap desain Figma (`1440×1024 px`), color tokens, wireframe, dan kontrak JSON menu NoSQL "
            "tersimpan di `FIGMA_UI_DAN_NOSQL_MENU_SPEC.md`."
        )
