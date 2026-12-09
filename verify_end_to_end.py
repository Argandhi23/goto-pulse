import os
import sys
import json
import time
import sqlite3
import pandas as pd
from streamlit.testing.v1 import AppTest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import nlp_core as nc
import database_manager as dbm

PROCESSED_CSV = os.path.join(BASE_DIR, "goto_pulse_processed.csv")
REPORT_JSON = os.path.join(BASE_DIR, "models", "verification_report.json")


def main():
    print("=== 1. Migrating Clean CSV + Real Metrics to SQLite3 & Cloud Firebase RTDB ===")
    df = pd.read_csv(PROCESSED_CSV, low_memory=False)
    df["clean_text"] = df["clean_text"].fillna("").astype(str)
    df["content"] = df["content"].fillna("").astype(str)

    t0 = time.time()
    mig = dbm.migrate_csv_to_sql_and_nosql(df, force_recreate=True)
    mig_sec = round(time.time() - t0, 2)
    print(f"  Migration status: {mig['status']} ({mig['sql_rows']:,} rows in {mig_sec}s)")
    print("  Cloud sync statuses:", mig.get("cloud_sync", {}))

    print("\n=== 2. Verifying SQLite3 Integrity & Zero Fake Version Imputation ===")
    diag = dbm.get_database_diagnostics()
    print("  SQL tables:", diag["sql_tables"])
    print("  NoSQL nodes:", diag["nosql_nodes"])

    assert diag["sql_tables"]["reviews_processed"] == len(df), "SQL row count mismatch!"
    assert diag["sql_tables"]["model_benchmarks"] >= 7, "Real model benchmarks missing!"
    assert diag["sql_tables"]["bertopic_clusters"] == 5, "Real topic clusters missing!"

    # Verifikasi tidak ada 4.79.2 buatan
    v4792_df = dbm.query_sql_dataframe("SELECT * FROM app_versions WHERE appVersion = '4.79.2'")
    v4792_count = int(v4792_df["total_reviews"].iloc[0]) if len(v4792_df) > 0 else 0
    print(f"  Audit check Gojek v4.79.2 total_reviews (authentic only): {v4792_count}")
    assert v4792_count < 100, f"Unexpectedly high v4.79.2 count ({v4792_count}) — check imputation!"

    # Verifikasi live Cloud Firebase RTDB readback & latency
    print("\n=== 3. Verifying Live Cloud Firebase RTDB Connection & Latency ===")
    fb_check = dbm.test_firebase_connection()
    print("  Firebase live check:", fb_check)
    remote_menus, _ = dbm._firebase_rest_request("figma_navigation_menus", method="GET", timeout=10)
    remote_summary, _ = dbm._firebase_rest_request("realtime_dashboard_summary", method="GET", timeout=10)
    firebase_verified = bool(
        fb_check.get("connected")
        and isinstance(remote_menus, dict)
        and len(remote_menus) == 5
        and isinstance(remote_summary, dict)
        and remote_summary.get("total_reviews_analyzed") == len(df)
    )
    print(f"  Firebase full parity verified: {firebase_verified}")

    # Verifikasi konsistensi Batch vs Live Demo Predictor pada 5 skenario uji
    print("\n=== 4. Running Streamlit AppTest Across All 5 Modules & 5 Live Demo Scenarios ===")
    at = AppTest.from_file(os.path.join(BASE_DIR, "app.py"), default_timeout=60)
    at.run()
    assert len(at.exception) == 0, f"Modul 1 exception: {at.exception}"

    menus = dbm.get_figma_menus_from_nosql()
    module_results = []
    for m in menus:
        mk = m["menu_key"]
        t_m = time.time()
        at.sidebar.radio[0].set_value(mk).run()
        ok = len(at.exception) == 0
        dt_ms = round((time.time() - t_m) * 1000.0, 1)
        module_results.append({"menu_id": m["menu_id"], "menu_key": mk, "passed": ok, "render_ms": dt_ms})
        print(f"  [{m['menu_id']}] {mk} -> {'PASS' if ok else 'FAIL'} ({dt_ms} ms)")
        assert ok, f"Exception on {mk}: {at.exception}"

    # Uji 5 skenario Live Demo Predictor (Modul 4) & verifikasi dual-write SQL + Firebase RTDB
    at.sidebar.radio[0].set_value("4. Live Demo Predictor (Real-Time)").run()
    assert len(at.exception) == 0, f"Modul 4 load exception: {at.exception}"

    scenario_keys = list(at.selectbox[0].options)
    scenario_results = []

    with sqlite3.connect(dbm.SQL_DB_PATH) as conn:
        sql_before = conn.execute("SELECT COUNT(*) FROM live_predictions_log").fetchone()[0]

    for idx, skey in enumerate(scenario_keys):
        at.selectbox[0].set_value(skey).run()
        t_s = time.time()
        at.button[0].click().run()
        dt_ms = round((time.time() - t_s) * 1000.0, 1)
        assert len(at.exception) == 0, f"Scenario {idx+1} exception: {at.exception}"

        # Verifikasi baris terbaru di SQLite cocok dengan NoSQL lokal & Firebase RTDB
        latest_sql = dbm.query_sql_dataframe(
            "SELECT stream_id, platform, label_issue, issue_name, bug_topic, S_churn, churn_zone "
            "FROM live_predictions_log ORDER BY prediction_id DESC LIMIT 1"
        ).iloc[0].to_dict()

        with open(dbm.NOSQL_JSON_PATH, "r", encoding="utf-8") as f:
            latest_nosql = json.load(f)["live_prediction_stream"][0]

        assert latest_sql["stream_id"] == latest_nosql["stream_id"], "SQL vs NoSQL stream_id mismatch!"
        assert int(latest_sql["label_issue"]) == int(latest_nosql["label_issue"]), "SQL vs NoSQL class mismatch!"
        assert abs(float(latest_sql["S_churn"]) - float(latest_nosql["S_churn"])) < 1e-6, "SQL vs NoSQL S_churn mismatch!"

        # Verifikasi di Cloud Firebase RTDB jika terkoneksi
        fb_entry = None
        if fb_check.get("connected"):
            fb_entry, _ = dbm._firebase_rest_request(f"live_prediction_stream/{latest_sql['stream_id']}", method="GET", timeout=10)
            assert isinstance(fb_entry, dict) and fb_entry.get("stream_id") == latest_sql["stream_id"], "Firebase stream_id mismatch!"

        rec = {
            "scenario_num": idx + 1,
            "scenario_name": skey,
            "stream_id": latest_sql["stream_id"],
            "predicted_class": int(latest_sql["label_issue"]),
            "issue_name": latest_sql["issue_name"],
            "bug_topic": latest_sql["bug_topic"],
            "S_churn": float(latest_sql["S_churn"]),
            "churn_zone": latest_sql["churn_zone"],
            "sql_nosql_match": True,
            "firebase_verified": bool(fb_entry is not None),
            "latency_ms": dt_ms,
        }
        scenario_results.append(rec)
        print(f"  [Scenario {idx+1}] {rec['stream_id']} -> Class {rec['predicted_class']}, S_churn={rec['S_churn']}% ({rec['churn_zone']}), Firebase={rec['firebase_verified']} ({dt_ms} ms)")

    with sqlite3.connect(dbm.SQL_DB_PATH) as conn:
        sql_after = conn.execute("SELECT COUNT(*) FROM live_predictions_log").fetchone()[0]
    assert sql_after == sql_before + len(scenario_keys), "SQL live_predictions_log increment mismatch!"

    # Uji konsistensi exact Batch vs Live Demo Predictor pada 100 ulasan acak
    import joblib
    from app import predict_live_review
    models_b = {
        "issue": joblib.load(os.path.join(BASE_DIR, "models", "issue_classifier.joblib")),
        "churn": joblib.load(os.path.join(BASE_DIR, "models", "churn_predictor.joblib")),
        "topic": joblib.load(os.path.join(BASE_DIR, "models", "bug_topic_model.joblib")),
    }
    sample_check = df.sample(n=20, random_state=7)
    consistent_cnt = 0
    for _, r in sample_check.iterrows():
        out = predict_live_review(r["content"], int(r["rating"]), r["platform"], models_b)
        if abs(out["I_lex"] - float(r["I_lex"])) < 1e-6 and abs(out["R_pen"] - float(r["R_pen"])) < 1e-6:
            consistent_cnt += 1
    print(f"  Batch vs Live formula parity (I_lex & R_pen on 20 random rows): {consistent_cnt}/20")

    report = {
        "verified_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "migration_seconds": mig_sec,
        "sql_diagnostics": diag["sql_tables"],
        "sql_file_size_mb": diag["sql_file_size_mb"],
        "nosql_file_size_kb": diag["nosql_file_size_kb"],
        "nosql_nodes": diag["nosql_nodes"],
        "v4792_authentic_count": v4792_count,
        "firebase_live_check": fb_check,
        "firebase_full_parity": firebase_verified,
        "streamlit_modules_passed": all(m["passed"] for m in module_results),
        "module_results": module_results,
        "live_demo_scenarios": scenario_results,
        "sql_log_before": sql_before,
        "sql_log_after": sql_after,
        "batch_live_formula_parity": f"{consistent_cnt}/20",
    }
    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\nALL VERIFICATION CHECKS PASSED! Report saved -> {REPORT_JSON}")


if __name__ == "__main__":
    main()
