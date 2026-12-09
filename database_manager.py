import os
import time
import json
import sqlite3
import urllib.request
import urllib.error
from datetime import datetime
import numpy as np
import pandas as pd

import nlp_core as nc

BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in locals() else "."
PROCESSED_CSV_PATH = os.path.join(BASE_DIR, "goto_pulse_processed.csv")
SQL_DB_PATH = os.path.join(BASE_DIR, "goto_pulse_sql.db")
NOSQL_JSON_PATH = os.path.join(BASE_DIR, "goto_pulse_nosql_realtime.json")
FIREBASE_CONFIG_PATH = os.path.join(BASE_DIR, "firebase_config.json")
METRICS_JSON_PATH = os.path.join(BASE_DIR, "models", "eval_metrics.json")


def load_eval_metrics() -> dict:
    """Membaca hasil evaluasi model riil dari models/eval_metrics.json (tanpa angka hardcoded)."""
    if os.path.exists(METRICS_JSON_PATH):
        try:
            with open(METRICS_JSON_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def get_firebase_config() -> dict:
    """Membaca konfigurasi URL Firebase Realtime Database."""
    default_cfg = {
        "firebase_realtime_db_url": os.environ.get("FIREBASE_REALTIME_DB_URL", "").strip(),
        "use_cloud_firebase": False,
        "project_name": "goto-pulse-unesa-rtdb",
    }
    if os.path.exists(FIREBASE_CONFIG_PATH):
        try:
            with open(FIREBASE_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                default_cfg.update(loaded)
        except Exception:
            pass
    url = default_cfg.get("firebase_realtime_db_url", "").strip().rstrip("/")
    default_cfg["firebase_realtime_db_url"] = url
    default_cfg["use_cloud_firebase"] = bool(url and url.startswith("https://"))
    return default_cfg


def save_firebase_config(firebase_url: str) -> dict:
    """Menyimpan URL Firebase Realtime Database ke firebase_config.json."""
    clean_url = (firebase_url or "").strip().rstrip("/")
    cfg = {
        "firebase_realtime_db_url": clean_url,
        "use_cloud_firebase": bool(clean_url and clean_url.startswith("https://")),
        "project_name": "goto-pulse-unesa-rtdb",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(FIREBASE_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return cfg


def sanitize_firebase_keys(obj):
    """Membersihkan karakter terlarang Firebase Realtime DB (/, ., $, #, [, ]) dari key dict."""
    if isinstance(obj, dict):
        new_d = {}
        for k, v in obj.items():
            clean_k = (
                str(k)
                .replace("/", " - ")
                .replace(".", "_")
                .replace("#", "")
                .replace("$", "")
                .replace("[", "(")
                .replace("]", ")")
            )
            new_d[clean_k] = sanitize_firebase_keys(v)
        return new_d
    elif isinstance(obj, list):
        return [sanitize_firebase_keys(item) for item in obj]
    return obj


def _firebase_rest_request(node_path: str, method: str = "GET", payload=None, timeout: int = 10):
    """Sinkronisasi langsung ke Firebase Realtime Database Cloud melalui REST API (.json)."""
    cfg = get_firebase_config()
    if not cfg.get("use_cloud_firebase"):
        return None, "Mode Lokal Aktif (Cloud URL belum diisi)"
    base_url = cfg["firebase_realtime_db_url"]
    clean_node = node_path.strip("/")
    target_url = f"{base_url}/{clean_node}.json" if clean_node else f"{base_url}/.json"
    try:
        data_bytes = None
        headers = {"Content-Type": "application/json"}
        if payload is not None:
            sanitized_payload = sanitize_firebase_keys(payload)
            data_bytes = json.dumps(sanitized_payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(target_url, data=data_bytes, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_body = resp.read().decode("utf-8")
            return json.loads(resp_body) if resp_body else {}, "Tersinkronisasi dengan Cloud Firebase RTDB"
    except Exception as e:
        return None, f"Fallback ke Local Realtime DB ({str(e)[:80]})"


def test_firebase_connection() -> dict:
    """Menguji koneksi & latensi langsung ke Cloud Firebase Realtime Database."""
    cfg = get_firebase_config()
    if not cfg.get("use_cloud_firebase"):
        return {"connected": False, "latency_ms": None, "message": "URL Firebase RTDB belum diset."}
    t0 = time.time()
    data, msg = _firebase_rest_request("database_metadata", method="GET", timeout=10)
    latency_ms = round((time.time() - t0) * 1000.0, 1)
    if isinstance(data, dict) and len(data) > 0:
        return {
            "connected": True,
            "latency_ms": latency_ms,
            "url": cfg["firebase_realtime_db_url"],
            "remote_metadata": data,
            "message": f"Terhubung ke Cloud Firebase RTDB ({latency_ms} ms)",
        }
    return {"connected": False, "latency_ms": latency_ms, "url": cfg["firebase_realtime_db_url"], "message": msg}


def get_default_figma_menus() -> list:
    """Struktur Data Menu Navigasi hasil desain Figma yang disimpan pada node NoSQL /figma_navigation_menus."""
    return [
        {
            "menu_id": "M01",
            "menu_key": "1. Multi-Aspect Issue Classifier",
            "short_title": "Auto-Bug Triage",
            "icon": "🛠️",
            "figma_frame_id": "Frame-101:MultiAspectClassifier",
            "subtitle": "Pemisahan otomatis keluhan Operasional Lapangan vs Bug Teknis IT & Pembayaran",
            "nosql_source_nodes": ["/figma_navigation_menus/M01", "/realtime_dashboard_summary/issue_triage_summary"],
            "sql_source_tables": ["reviews_processed", "model_benchmarks", "platforms"],
            "order": 1,
            "enabled": True,
        },
        {
            "menu_id": "M02",
            "menu_key": "2. App Version Bug Radar (BERTopic)",
            "short_title": "Version Bug Radar",
            "icon": "📡",
            "figma_frame_id": "Frame-102:VersionBugRadar",
            "subtitle": "Deteksi regresi versi rilis asli Gojek (appVersion) & klaster topik bug IndoBERT + c-TF-IDF",
            "nosql_source_nodes": ["/figma_navigation_menus/M02", "/realtime_dashboard_summary/version_regression_summary"],
            "sql_source_tables": ["app_versions", "bertopic_clusters", "reviews_processed"],
            "order": 2,
            "enabled": True,
        },
        {
            "menu_id": "M03",
            "menu_key": "3. Customer Churn Risk Radar (0-100%)",
            "short_title": "Churn Risk Radar",
            "icon": "⚠️",
            "figma_frame_id": "Frame-103:ChurnRiskRadar",
            "subtitle": "Kuantifikasi probabilitas risiko churn pelanggan (0-100%) & sinyal kompetitor",
            "nosql_source_nodes": [
                "/figma_navigation_menus/M03",
                "/realtime_dashboard_summary/churn_risk_summary",
                "/realtime_critical_alerts",
            ],
            "sql_source_tables": ["reviews_processed"],
            "order": 3,
            "enabled": True,
        },
        {
            "menu_id": "M04",
            "menu_key": "4. Live Demo Predictor (Real-Time)",
            "short_title": "Live Demo Predictor",
            "icon": "⚡",
            "figma_frame_id": "Frame-104:LiveDemoPredictor",
            "subtitle": "Simulasi uji kalimat komplain real-time berbasis model terlatih + dual-write SQL & Realtime DB",
            "nosql_source_nodes": ["/figma_navigation_menus/M04", "/live_prediction_stream"],
            "sql_source_tables": ["live_predictions_log"],
            "order": 4,
            "enabled": True,
        },
        {
            "menu_id": "M05",
            "menu_key": "5. Arsitektur Dual Database (SQL & NoSQL) + Figma",
            "short_title": "Inspeksi SQL, NoSQL & Figma",
            "icon": "🗄️",
            "figma_frame_id": "Frame-105:DualDatabaseInspector",
            "subtitle": "Panel pembuktian implementasi SQL SQLite3, NoSQL Cloud Firebase RTDB, & Desain UI Figma",
            "nosql_source_nodes": [
                "/figma_navigation_menus",
                "/realtime_dashboard_summary",
                "/realtime_critical_alerts",
                "/live_prediction_stream",
            ],
            "sql_source_tables": [
                "platforms",
                "app_versions",
                "reviews_processed",
                "model_benchmarks",
                "bertopic_clusters",
                "live_predictions_log",
            ],
            "order": 5,
            "enabled": True,
        },
    ]


def build_nosql_document_from_df(df: pd.DataFrame, existing_stream: list = None, eval_metrics: dict = None) -> dict:
    """Membangun struktur JSON pohon NoSQL Realtime Database secara 100% dari data riil & eval_metrics."""
    if eval_metrics is None:
        eval_metrics = load_eval_metrics()

    total_rows = int(len(df))
    class_counts = df["label_issue"].value_counts().to_dict()
    issue_name_counts = df["issue_name"].value_counts().to_dict()
    platform_counts = df["platform"].value_counts().to_dict()
    zone_counts = df["churn_zone"].value_counts().to_dict()

    # Analisis Bug & Versi ASLI Gojek (kecualikan Unknown & Tokopedia N/A!)
    df_bugs = df[df["label_issue"] == 0]
    gojek_known_bugs = df_bugs[
        (df_bugs["platform"] == "Gojek") & (df_bugs["appVersion"] != nc.UNKNOWN_VERSION_LABEL)
    ]
    gojek_known_all = df[
        (df["platform"] == "Gojek") & (df["appVersion"] != nc.UNKNOWN_VERSION_LABEL)
    ]

    ver_grp = gojek_known_all.groupby("appVersion").agg(
        total_reviews=("content", "count"),
        it_bug_count=("label_issue", lambda s: int((s == 0).sum())),
    ).reset_index()
    ver_grp["it_bug_rate_pct"] = (ver_grp["it_bug_count"] / ver_grp["total_reviews"] * 100.0).round(2)
    if len(ver_grp) > 1 and ver_grp["it_bug_count"].std() > 0:
        ver_grp["z_score_count"] = (
            (ver_grp["it_bug_count"] - ver_grp["it_bug_count"].mean()) / ver_grp["it_bug_count"].std()
        ).round(2)
    else:
        ver_grp["z_score_count"] = 0.0
    ver_grp = ver_grp.sort_values(by=["z_score_count", "it_bug_rate_pct"], ascending=False)

    top_ver = str(ver_grp.iloc[0]["appVersion"]) if len(ver_grp) > 0 else "-"
    top_z = float(ver_grp.iloc[0]["z_score_count"]) if len(ver_grp) > 0 else 0.0
    eligible_rate = ver_grp[ver_grp["total_reviews"] >= 30].sort_values(by="it_bug_rate_pct", ascending=False)
    top_rate_ver = str(eligible_rate.iloc[0]["appVersion"]) if len(eligible_rate) > 0 else top_ver
    top_rate_pct = float(eligible_rate.iloc[0]["it_bug_rate_pct"]) if len(eligible_rate) > 0 else 0.0

    # Ambil real coherence dari eval_metrics
    topic_meta = eval_metrics.get("stage4_topic_and_version_radar", {})
    neural_npmi = float(topic_meta.get("neural_coherence_npmi", 0.0))
    lda_npmi = float(topic_meta.get("lda_baseline_coherence_npmi", 0.0))

    # Analisis Churn (Modul 3)
    at_risk_df = df[df["S_churn"] >= 35.0]
    if len(at_risk_df) == 0:
        at_risk_df = df
    trigger_counts = {str(k): int(v) for k, v in at_risk_df["churn_trigger"].value_counts().items()}
    competitor_counts = {str(k): int(v) for k, v in at_risk_df["competitor_signal"].value_counts().items()}

    # Top 15 Critical Alerts untuk tampilan real-time
    top_critical_df = df.sort_values(by="S_churn", ascending=False).head(15)
    critical_alerts = []
    for idx, row in top_critical_df.iterrows():
        critical_alerts.append({
            "alert_id": f"ALT-{int(idx):05d}",
            "platform": str(row.get("platform", "Gojek")),
            "appVersion": str(row.get("appVersion", nc.UNKNOWN_VERSION_LABEL)),
            "rating": int(row.get("rating", 1)),
            "S_churn": float(row.get("S_churn", 0.0)),
            "churn_zone": str(row.get("churn_zone", "")),
            "churn_trigger": str(row.get("churn_trigger", "-")),
            "competitor_signal": str(row.get("competitor_signal", "-")),
            "division": str(row.get("division", "-")),
            "content_preview": str(row.get("content", ""))[:180],
        })

    if not existing_stream:
        existing_stream = []

    menus_list = get_default_figma_menus()
    menus_dict = {m["menu_id"]: m for m in menus_list}

    stage1 = eval_metrics.get("stage1_full_corpus_audit", {})
    stage2 = eval_metrics.get("stage2_preprocessing", {})
    bench_meta = eval_metrics.get("stage3_supervised_benchmarks", {})

    return {
        "database_metadata": {
            "db_type": "NoSQL Document & Realtime Database (Cloud Firebase RTDB + Local JSON Mirror)",
            "project_id": "goto-pulse-unesa-2026",
            "schema_version": "3.0.0",
            "last_synced_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source_csv": "goto_pulse_processed.csv",
            "total_records_synced": total_rows,
            "raw_corpus_audited_rows": int(stage1.get("total_raw_rows", total_rows)),
        },
        "figma_navigation_menus": menus_dict,
        "realtime_dashboard_summary": {
            "total_reviews_analyzed": total_rows,
            "platform_breakdown": {str(k): int(v) for k, v in platform_counts.items()},
            "full_corpus_audit": {
                "total_raw_rows": int(stage1.get("total_raw_rows", 0)),
                "gojek_raw_rows": int(stage1.get("gojek_raw_rows", 0)),
                "tokopedia_raw_rows": int(stage1.get("tokopedia_raw_rows", 0)),
                "gojek_unique_versions": int(stage1.get("gojek_unique_versions", 0)),
                "gojek_null_version_pct": float(stage1.get("gojek_null_appVersion_pct", 0.0)),
                "streaming_throughput_rows_per_sec": int(stage1.get("streaming_throughput_rows_per_sec", 0)),
                "clean_text_duplicates_removed": int(stage2.get("clean_text_duplicates_removed", 0)),
                "total_slang_replacements": int(stage2.get("total_slang_replacements", 0)),
            },
            "issue_triage_summary": {
                "class_0_it_bug_count": int(class_counts.get(0, 0)),
                "class_1_field_ops_count": int(class_counts.get(1, 0)),
                "class_2_promo_policy_count": int(class_counts.get(2, 0)),
                "class_3_positive_count": int(class_counts.get(3, 0)),
                "distribution_by_name": {str(k): int(v) for k, v in issue_name_counts.items()},
                "churn_classifier_eval": bench_meta.get("churn_classifier_eval", {}),
            },
            "version_regression_summary": {
                "total_it_bug_reports": int(len(df_bugs)),
                "authentic_gojek_it_bugs": int(len(gojek_known_bugs)),
                "monitored_versions_count": int(len(ver_grp)),
                "unknown_version_rows_excluded": int(
                    ((df["platform"] == "Gojek") & (df["appVersion"] == nc.UNKNOWN_VERSION_LABEL)).sum()
                ),
                "neural_topic_coherence_npmi": neural_npmi,
                "lda_baseline_coherence_npmi": lda_npmi,
                "top_anomaly_version": top_ver,
                "top_anomaly_zscore": top_z,
                "top_bug_rate_version_min30": top_rate_ver,
                "top_bug_rate_pct_min30": top_rate_pct,
            },
            "churn_risk_summary": {
                "high_risk_count": int((df["S_churn"] >= 70.0).sum()),
                "moderate_risk_count": int(((df["S_churn"] >= 35.0) & (df["S_churn"] < 70.0)).sum()),
                "low_risk_count": int((df["S_churn"] < 35.0).sum()),
                "avg_churn_score_pct": round(float(df["S_churn"].mean()), 2) if total_rows > 0 else 0.0,
                "explicit_uninstall_threat_count": int((df["I_lex"] == 1.0).sum()),
                "zone_distribution": {str(k): int(v) for k, v in zone_counts.items()},
                "top_churn_triggers": trigger_counts,
                "competitor_mentions": competitor_counts,
            },
        },
        "realtime_critical_alerts": critical_alerts,
        "live_prediction_stream": existing_stream,
    }


def migrate_csv_to_sql_and_nosql(df: pd.DataFrame, force_recreate: bool = False) -> dict:
    """
    Memigrasikan dataset terolah ke DUA jenis database berbeda secara konsisten:
      1. Database SQL Relasional (SQLite3: goto_pulse_sql.db — 6 tabel terindeks)
      2. Database NoSQL Realtime (Cloud Firebase RTDB + local mirror goto_pulse_nosql_realtime.json)
    """
    eval_metrics = load_eval_metrics()
    sql_exists = os.path.exists(SQL_DB_PATH)
    nosql_exists = os.path.exists(NOSQL_JSON_PATH)

    if sql_exists and nosql_exists and not force_recreate:
        try:
            with sqlite3.connect(SQL_DB_PATH) as conn:
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM reviews_processed")
                row_count = cur.fetchone()[0]
                cur.execute("PRAGMA table_info(app_versions)")
                av_cols = {r[1] for r in cur.fetchall()}
            if row_count == len(df) and "it_bug_rate_pct" in av_cols:
                return {
                    "status": "cached",
                    "sql_rows": row_count,
                    "sql_path": SQL_DB_PATH,
                    "nosql_path": NOSQL_JSON_PATH,
                }
        except Exception:
            pass

    # ==========================================================================
    # 1. MIGRASI KE DATABASE SQL RELASIONAL (goto_pulse_sql.db)
    # ==========================================================================
    with sqlite3.connect(SQL_DB_PATH) as conn:
        cur = conn.cursor()

        # Tabel 1: platforms
        cur.execute("""
            CREATE TABLE IF NOT EXISTS platforms (
                platform_id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform_name TEXT UNIQUE NOT NULL,
                ecosystem_entity TEXT NOT NULL,
                service_domain TEXT NOT NULL
            )
        """)
        cur.execute("DELETE FROM platforms")
        cur.executemany(
            "INSERT INTO platforms (platform_name, ecosystem_entity, service_domain) VALUES (?, ?, ?)",
            [
                ("Gojek", "PT Aplikasi Karya Anak Bangsa (GoTo On-Demand)", "Ride-Hailing, GoFood, & GoPay FinTech"),
                ("Tokopedia", "PT Tokopedia (GoTo E-Commerce)", "Marketplace, Seller & Kurir Logistik"),
            ],
        )

        # Tabel 2: app_versions (memuat jumlah bug, proporsi bug %, Z-Score count, & Z-Score rate)
        cur.execute("DROP TABLE IF EXISTS app_versions")
        cur.execute("""
            CREATE TABLE app_versions (
                version_id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                appVersion TEXT NOT NULL,
                total_reviews INTEGER NOT NULL,
                it_bug_count INTEGER NOT NULL,
                it_bug_rate_pct REAL NOT NULL,
                avg_rating REAL NOT NULL,
                avg_churn_score REAL NOT NULL,
                version_bug_zscore REAL NOT NULL,
                version_rate_zscore REAL NOT NULL,
                regression_status TEXT NOT NULL
            )
        """)

        gojek_known = df[(df["platform"] == "Gojek") & (df["appVersion"] != nc.UNKNOWN_VERSION_LABEL)]
        ver_grp = gojek_known.groupby("appVersion").agg(
            total_reviews=("content", "count"),
            it_bug_count=("label_issue", lambda s: int((s == 0).sum())),
            avg_rating=("rating", "mean"),
            avg_churn_score=("S_churn", "mean"),
        ).reset_index()
        ver_grp["it_bug_rate_pct"] = (ver_grp["it_bug_count"] / ver_grp["total_reviews"] * 100.0).round(2)
        if len(ver_grp) > 1 and ver_grp["it_bug_count"].std() > 0:
            ver_grp["z_count"] = ((ver_grp["it_bug_count"] - ver_grp["it_bug_count"].mean()) / ver_grp["it_bug_count"].std()).round(2)
        else:
            ver_grp["z_count"] = 0.0
        elig = ver_grp["total_reviews"] >= 30
        ver_grp["z_rate"] = 0.0
        if elig.sum() > 1 and ver_grp.loc[elig, "it_bug_rate_pct"].std() > 0:
            ver_grp.loc[elig, "z_rate"] = (
                (ver_grp.loc[elig, "it_bug_rate_pct"] - ver_grp.loc[elig, "it_bug_rate_pct"].mean())
                / ver_grp.loc[elig, "it_bug_rate_pct"].std()
            ).round(2)

        ver_records = []
        for _, r in ver_grp.iterrows():
            zc = float(r["z_count"])
            zr = float(r["z_rate"])
            status = (
                "Anomali Regresi Kritis (Z >= 1.5)"
                if zc >= 1.5 or zr >= 1.5
                else ("Waspada Regresi (0.5 <= Z < 1.5)" if zc >= 0.5 or zr >= 0.5 else "Normal / Stabil (Z < 0.5)")
            )
            ver_records.append((
                "Gojek",
                str(r["appVersion"]),
                int(r["total_reviews"]),
                int(r["it_bug_count"]),
                round(float(r["it_bug_rate_pct"]), 2),
                round(float(r["avg_rating"]), 2),
                round(float(r["avg_churn_score"]), 2),
                round(zc, 2),
                round(zr, 2),
                status,
            ))

        # Catat baris audit Unknown & Tokopedia N/A secara eksplisit di app_versions (tidak dicampur Z-Score!)
        unk_g = df[(df["platform"] == "Gojek") & (df["appVersion"] == nc.UNKNOWN_VERSION_LABEL)]
        if len(unk_g) > 0:
            unk_bugs = int((unk_g["label_issue"] == 0).sum())
            ver_records.append((
                "Gojek",
                nc.UNKNOWN_VERSION_LABEL,
                int(len(unk_g)),
                unk_bugs,
                round(unk_bugs / len(unk_g) * 100.0, 2),
                round(float(unk_g["rating"].mean()), 2),
                round(float(unk_g["S_churn"].mean()), 2),
                0.0,
                0.0,
                "Metadata Kosong (Dikecualikan dari Radar)",
            ))
        tok_all = df[df["platform"] == "Tokopedia"]
        if len(tok_all) > 0:
            tok_bugs = int((tok_all["label_issue"] == 0).sum())
            ver_records.append((
                "Tokopedia",
                nc.TOKOPEDIA_NA_VERSION_LABEL,
                int(len(tok_all)),
                tok_bugs,
                round(tok_bugs / len(tok_all) * 100.0, 2),
                round(float(tok_all["rating"].mean()), 2),
                round(float(tok_all["S_churn"].mean()), 2),
                0.0,
                0.0,
                "Ulasan Produk (Tanpa Metadata appVersion)",
            ))

        cur.executemany("""
            INSERT INTO app_versions (
                platform, appVersion, total_reviews, it_bug_count, it_bug_rate_pct,
                avg_rating, avg_churn_score, version_bug_zscore, version_rate_zscore, regression_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, ver_records)

        # Tabel 3: model_benchmarks (100% DARI HASIL EKSPERIMEN RIIL models/eval_metrics.json)
        cur.execute("DROP TABLE IF EXISTS model_benchmarks")
        cur.execute("""
            CREATE TABLE model_benchmarks (
                model_id INTEGER PRIMARY KEY AUTOINCREMENT,
                eval_scope TEXT NOT NULL,
                test_size INTEGER NOT NULL,
                model_name TEXT NOT NULL,
                accuracy REAL NOT NULL,
                macro_precision REAL NOT NULL,
                macro_recall REAL NOT NULL,
                macro_f1 REAL NOT NULL,
                weighted_f1 REAL NOT NULL,
                train_seconds REAL NOT NULL
            )
        """)
        bench_rows = []
        s3 = eval_metrics.get("stage3_supervised_benchmarks", {})
        if "indobert_benchmark_split" in s3:
            b_split = s3["indobert_benchmark_split"]
            for m_name, m_val in b_split.get("models", {}).items():
                bench_rows.append((
                    "Stratified Benchmark (IndoBERT vs Klasik)",
                    int(b_split.get("test_size", 0)),
                    m_name,
                    float(m_val["accuracy_pct"]),
                    float(m_val["macro_precision_pct"]),
                    float(m_val["macro_recall_pct"]),
                    float(m_val["macro_f1_pct"]),
                    float(m_val["weighted_f1_pct"]),
                    float(m_val.get("train_seconds", 0.0)),
                ))
        if "full_corpus_split" in s3:
            f_split = s3["full_corpus_split"]
            for m_name, m_val in f_split.get("models", {}).items():
                bench_rows.append((
                    "Full Operational Corpus (10% Holdout Test)",
                    int(f_split.get("test_size", 0)),
                    m_name,
                    float(m_val["accuracy_pct"]),
                    float(m_val["macro_precision_pct"]),
                    float(m_val["macro_recall_pct"]),
                    float(m_val["macro_f1_pct"]),
                    float(m_val["weighted_f1_pct"]),
                    float(m_val.get("train_seconds", 0.0)),
                ))
        cur.executemany("""
            INSERT INTO model_benchmarks (
                eval_scope, test_size, model_name, accuracy, macro_precision,
                macro_recall, macro_f1, weighted_f1, train_seconds
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, bench_rows)

        # Tabel 4: bertopic_clusters (100% DARI HASIL KLASTERING RIIL IndoBERT + c-TF-IDF)
        cur.execute("DROP TABLE IF EXISTS bertopic_clusters")
        cur.execute("""
            CREATE TABLE bertopic_clusters (
                cluster_code TEXT PRIMARY KEY,
                topic_name TEXT NOT NULL,
                doc_count INTEGER NOT NULL,
                top_keywords_ctfidf TEXT NOT NULL,
                coherence_score_cv REAL NOT NULL
            )
        """)
        clusters_meta = eval_metrics.get("stage4_topic_and_version_radar", {}).get("clusters", [])
        cluster_rows = [
            (
                cm["cluster_code"],
                cm["topic_name"],
                int(cm["doc_count"]),
                cm["top_keywords_ctfidf"],
                float(cm["coherence_npmi"]),
            )
            for cm in clusters_meta
        ]
        cur.executemany("""
            INSERT INTO bertopic_clusters (
                cluster_code, topic_name, doc_count, top_keywords_ctfidf, coherence_score_cv
            ) VALUES (?, ?, ?, ?, ?)
        """, cluster_rows)

        # Tabel 5: reviews_processed
        cur.execute("DROP TABLE IF EXISTS reviews_processed")
        df_to_sql = df.copy()
        df_to_sql.insert(0, "review_id", range(1, len(df_to_sql) + 1))
        df_to_sql.to_sql("reviews_processed", conn, if_exists="replace", index=False)

        cur.execute("CREATE INDEX IF NOT EXISTS idx_reviews_platform ON reviews_processed(platform)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_reviews_issue ON reviews_processed(label_issue)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_reviews_version ON reviews_processed(appVersion)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_reviews_churn ON reviews_processed(S_churn DESC)")

        # Tabel 6: live_predictions_log (AUTOINCREMENT memastikan stream_id selalu unik & tidak bentrok)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS live_predictions_log (
                prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                stream_id TEXT UNIQUE NOT NULL,
                timestamp TEXT NOT NULL,
                platform TEXT NOT NULL,
                appVersion TEXT NOT NULL,
                rating INTEGER NOT NULL,
                raw_text TEXT NOT NULL,
                clean_text TEXT NOT NULL,
                label_issue INTEGER NOT NULL,
                issue_name TEXT NOT NULL,
                division TEXT NOT NULL,
                bug_topic TEXT NOT NULL,
                S_churn REAL NOT NULL,
                churn_zone TEXT NOT NULL,
                urgency TEXT NOT NULL
            )
        """)
        conn.commit()

        # Ambil riwayat live_predictions_log terbaru dari SQL untuk sinkronisasi ke NoSQL
        cur.execute("""
            SELECT stream_id, timestamp, platform, appVersion, rating,
                   raw_text, clean_text, label_issue, issue_name, division,
                   bug_topic, S_churn, churn_zone, urgency
            FROM live_predictions_log
            ORDER BY prediction_id DESC
            LIMIT 100
        """)
        sql_stream = [
            {
                "stream_id": r[0],
                "timestamp": r[1],
                "platform": r[2],
                "appVersion": r[3],
                "rating": int(r[4]),
                "raw_text": r[5],
                "clean_text": r[6],
                "label_issue": int(r[7]),
                "issue_name": r[8],
                "division": r[9],
                "bug_topic": r[10],
                "S_churn": float(r[11]),
                "churn_zone": r[12],
                "urgency": r[13],
                "source_db": "SQLite3 ACID + Cloud Firebase RTDB",
            }
            for r in cur.fetchall()
        ]

    # ==========================================================================
    # 2. MIGRASI KE DATABASE NOSQL / CLOUD FIREBASE REALTIME DATABASE
    # ==========================================================================
    nosql_doc = build_nosql_document_from_df(df, existing_stream=sql_stream, eval_metrics=eval_metrics)
    with open(NOSQL_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(nosql_doc, f, indent=2, ensure_ascii=False)

    cloud_statuses = {}
    for node_key in [
        "database_metadata",
        "figma_navigation_menus",
        "realtime_dashboard_summary",
        "realtime_critical_alerts",
    ]:
        _, msg = _firebase_rest_request(node_key, method="PUT", payload=nosql_doc[node_key])
        cloud_statuses[node_key] = msg

    if len(sql_stream) > 0:
        stream_dict = {item["stream_id"]: item for item in sql_stream}
        _, msg = _firebase_rest_request("live_prediction_stream", method="PUT", payload=stream_dict)
        cloud_statuses["live_prediction_stream"] = msg

    return {
        "status": "migrated",
        "sql_rows": len(df),
        "sql_path": SQL_DB_PATH,
        "nosql_path": NOSQL_JSON_PATH,
        "cloud_sync": cloud_statuses,
    }


def load_nosql_realtime_data() -> dict:
    """Membaca dokumen dari NoSQL Realtime Database (Cloud Firebase RTDB dengan fallback cache lokal)."""
    local_doc = {}
    if os.path.exists(NOSQL_JSON_PATH):
        with open(NOSQL_JSON_PATH, "r", encoding="utf-8") as f:
            local_doc = json.load(f)

    cfg = get_firebase_config()
    if cfg.get("use_cloud_firebase"):
        cloud_summary, _ = _firebase_rest_request("realtime_dashboard_summary", method="GET", timeout=5)
        if isinstance(cloud_summary, dict) and "total_reviews_analyzed" in cloud_summary:
            local_doc["realtime_dashboard_summary"] = cloud_summary
        cloud_menus, _ = _firebase_rest_request("figma_navigation_menus", method="GET", timeout=5)
        if isinstance(cloud_menus, dict) and len(cloud_menus) > 0:
            local_doc["figma_navigation_menus"] = cloud_menus
    return local_doc


def get_figma_menus_from_nosql() -> list:
    """Mengambil daftar menu navigasi aplikasi dari Database NoSQL sesuai spesifikasi Figma."""
    doc = load_nosql_realtime_data()
    menus_dict = doc.get("figma_navigation_menus", {})
    if not menus_dict:
        return get_default_figma_menus()
    menus_list = list(menus_dict.values()) if isinstance(menus_dict, dict) else menus_dict
    menus_list = [m for m in menus_list if isinstance(m, dict) and m.get("enabled", True)]
    menus_list.sort(key=lambda x: x.get("order", 99))
    return menus_list


def query_sql_dataframe(sql_query: str, params: tuple = ()) -> pd.DataFrame:
    """Menjalankan kueri SELECT read-only pada Database SQL (goto_pulse_sql.db)."""
    if not os.path.exists(SQL_DB_PATH):
        return pd.DataFrame()
    with sqlite3.connect(SQL_DB_PATH) as conn:
        return pd.read_sql_query(sql_query, conn, params=params)


def record_live_prediction_to_databases(prediction_record: dict) -> dict:
    """
    Dual-write yang aman dari bentrok ID:
      1. Commit ACID ke SQLite3 (`live_predictions_log`) terlebih dahulu untuk memperoleh AUTOINCREMENT ID.
      2. Bentuk `stream_id` monotonik (`RT-PRED-0001`, `RT-PRED-0002`, ...) yang tidak akan berulang meski list dipangkas 100 item.
      3. Simpan ke Local JSON mirror dan sinkronkan langsung ke Cloud Firebase RTDB (`/live_prediction_stream/{stream_id}`).
    """
    timestamp_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    platform = str(prediction_record.get("platform", "Gojek"))
    app_ver = str(prediction_record.get("appVersion", nc.UNKNOWN_VERSION_LABEL))
    rating = int(prediction_record.get("rating", 1))
    raw_text = str(prediction_record.get("raw_text", ""))
    clean_text = str(prediction_record.get("clean_text", ""))
    label_issue = int(prediction_record.get("label_issue", 0))
    issue_name = str(prediction_record.get("issue_name", ""))
    division = str(prediction_record.get("division", ""))
    bug_topic = str(prediction_record.get("bug_topic", ""))
    s_churn = float(prediction_record.get("S_churn", 0.0))
    churn_zone = str(prediction_record.get("churn_zone", ""))
    urgency = str(prediction_record.get("urgency", ""))

    # 1. SQLite ACID commit pertama untuk ID monotonik bebas bentrok
    stream_id = None
    if os.path.exists(SQL_DB_PATH):
        with sqlite3.connect(SQL_DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT COALESCE(MAX(prediction_id), 0) + 1 FROM live_predictions_log")
            next_id = int(cur.fetchone()[0])
            stream_id = f"RT-PRED-{next_id:04d}"
            cur.execute("""
                INSERT INTO live_predictions_log (
                    stream_id, timestamp, platform, appVersion, rating,
                    raw_text, clean_text, label_issue, issue_name, division,
                    bug_topic, S_churn, churn_zone, urgency
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                stream_id, timestamp_now, platform, app_ver, rating,
                raw_text, clean_text, label_issue, issue_name, division,
                bug_topic, s_churn, churn_zone, urgency,
            ))
            conn.commit()
    else:
        stream_id = f"RT-PRED-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    entry = {
        "stream_id": stream_id,
        "timestamp": timestamp_now,
        "platform": platform,
        "appVersion": app_ver,
        "rating": rating,
        "raw_text": raw_text,
        "clean_text": clean_text,
        "label_issue": label_issue,
        "issue_name": issue_name,
        "division": division,
        "bug_topic": bug_topic,
        "S_churn": s_churn,
        "churn_zone": churn_zone,
        "urgency": urgency,
        "source_db": "SQLite3 ACID + Cloud Firebase RTDB",
    }

    # 2. Update Local Realtime JSON Mirror (simpan 100 terbaru di tampilan stream)
    doc = {}
    if os.path.exists(NOSQL_JSON_PATH):
        with open(NOSQL_JSON_PATH, "r", encoding="utf-8") as f:
            doc = json.load(f)
    stream_list = doc.get("live_prediction_stream", [])
    if not isinstance(stream_list, list):
        stream_list = []
    stream_list.insert(0, entry)
    doc["live_prediction_stream"] = stream_list[:100]
    if "database_metadata" in doc:
        doc["database_metadata"]["last_synced_at"] = timestamp_now
    with open(NOSQL_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)

    # 3. Sinkronisasi ke Cloud Firebase Realtime Database
    _, cloud_msg = _firebase_rest_request(f"live_prediction_stream/{stream_id}", method="PUT", payload=entry)
    _firebase_rest_request("database_metadata/last_synced_at", method="PUT", payload=timestamp_now)

    return {
        "entry": entry,
        "cloud_sync_message": cloud_msg,
        "total_stream_items": len(doc["live_prediction_stream"]),
    }


def get_database_diagnostics() -> dict:
    """Mengambil ringkasan statistik tabel SQL dan node NoSQL untuk inspeksi dosen."""
    diag = {
        "sql_connected": False,
        "sql_file_size_mb": 0.0,
        "sql_tables": {},
        "nosql_connected": False,
        "nosql_file_size_kb": 0.0,
        "nosql_nodes": {},
        "firebase_cloud_config": get_firebase_config(),
    }
    if os.path.exists(SQL_DB_PATH):
        diag["sql_connected"] = True
        diag["sql_file_size_mb"] = round(os.path.getsize(SQL_DB_PATH) / (1024 * 1024), 2)
        try:
            with sqlite3.connect(SQL_DB_PATH) as conn:
                cur = conn.cursor()
                for tname in [
                    "platforms",
                    "app_versions",
                    "reviews_processed",
                    "model_benchmarks",
                    "bertopic_clusters",
                    "live_predictions_log",
                ]:
                    try:
                        cur.execute(f"SELECT COUNT(*) FROM {tname}")
                        diag["sql_tables"][tname] = cur.fetchone()[0]
                    except Exception:
                        diag["sql_tables"][tname] = 0
        except Exception:
            pass

    if os.path.exists(NOSQL_JSON_PATH):
        diag["nosql_connected"] = True
        diag["nosql_file_size_kb"] = round(os.path.getsize(NOSQL_JSON_PATH) / 1024, 2)
        try:
            with open(NOSQL_JSON_PATH, "r", encoding="utf-8") as f:
                doc = json.load(f)
            for k, v in doc.items():
                diag["nosql_nodes"][f"/{k}"] = len(v) if isinstance(v, (dict, list)) else 1
        except Exception:
            pass

    return diag
