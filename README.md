# GoTo Pulse — Hybrid NLP & Dual Database (SQLite3 + Cloud Firebase RTDB)

Sistem analitik prediktif berbasis web (Streamlit) untuk **Auto-Bug Triage**, **Deteksi Regresi Versi Aplikasi (`appVersion`)**, dan **Prediksi Risiko Customer Churn (0–100%)** pada ekosistem PT GoTo Gojek Tokopedia Tbk (**Gojek** & **Tokopedia**).

## Fitur & Pemenuhan Instruksi Proyek Big Data
1. **Dual Database Nyata (SQL + NoSQL Realtime Database):**
   - **SQL Relasional (`goto_pulse_sql.db` — SQLite3, 31,59 MB):** 6 tabel ternormalisasi ACID (`platforms`, `app_versions`, `reviews_processed`, `model_benchmarks`, `bertopic_clusters`, `live_predictions_log`) dengan 4 indeks B-Tree.
   - **NoSQL Realtime Database (Cloud Firebase RTDB + Local Mirror `goto_pulse_nosql_realtime.json`):** Tersinkronisasi live ke `https://gotopluse-default-rtdb.asia-southeast1.firebasedatabase.app` (5 *root nodes*: `/database_metadata`, `/figma_navigation_menus`, `/realtime_dashboard_summary`, `/realtime_critical_alerts`, `/live_prediction_stream`).
2. **Desain Antarmuka Figma & Data Menu dari NoSQL:**
   - Spesifikasi 5 Frame desktop (`1440×1024 px`) pada `FIGMA_UI_DAN_NOSQL_MENU_SPEC.md` dan preview visual interaktif pada Modul 5. Seluruh menu navigasi sidebar, kartu KPI *summary*, peringatan kritis, dan *live prediction stream* dirender langsung dari NoSQL Realtime Database.
3. **Pengolahan Data Riil, Summary & Model Prediksi Terlatih:**
   - Audit *streaming* atas **1.755.874 ulasan mentah** (1.685.899 Gojek + 69.975 Tokopedia) dengan mitigasi bias metadata versi (`appVersion` kosong ditandai `Unknown / Tidak Tercatat`, tanpa imputasi palsu).
   - **54.782 ulasan bersih unik** bebas duplikasi normalisasi (`goto_pulse_processed.csv`).
   - Model terlatih riil tersimpan di `models/` (`issue_classifier.joblib`, `churn_predictor.joblib`, `bug_topic_model.joblib`) beserta metrik & uji McNemar pada `models/eval_metrics.json`.
   - Konsistensi 100% antara jalur *batch* dan *Live Demo Predictor* (Modul 4) dengan *dual-write* ACID SQLite → Cloud Firebase RTDB.

## Struktur Berkas Utama
- `nlp_core.py`: Modul tunggal normalisasi teks Indonesia, kamus slang (65 pasangan), taksonomi 4 kelas, dan rumus $S_{\text{churn}}$.
- `train_pipeline.py` & `refine_topics_and_model.py`: Pipeline audit 1,76M baris, pelatihan & evaluasi komparatif (TF-IDF+LR, LinearSVC, ComplementNB, Hybrid IndoBERT+TF-IDF, IndoBERT+MLP), klasterisasi topik IndoBERT+c-TF-IDF vs LDA, dan model churn 5-fold OOF.
- `database_manager.py`: Pengelola Dual Database SQLite3 + Cloud Firebase RTDB (`sanitize_firebase_keys`, monotonic `stream_id`, live connection test).
- `app.py`: Aplikasi Web Interaktif Streamlit (5 modul sesuai spesifikasi Figma).
- `verify_end_to_end.py`: Suite pengujian otomatis (paritas SQL/NoSQL/Firebase, `Streamlit AppTest` 5 modul & 5 skenario demo, laporan di `models/verification_report.json`).
- `generate_figures.py`: Generator 6 grafik publikasi ilmiah 300 DPI (`figures/`).
- **Dokumen Proposal & Jurnal:**
  - `BAB_II_Kajian_Pustaka_GoTo_Pulse_Final.docx` & `.pdf` (dan `BAB_II_KAJIAN_PUSTAKA_UPDATED.md`)
  - `Artikel_JINACS_UNESA_GoTo_Pulse.docx` & `.pdf` (Template JINACS UNESA 2 kolom)
  - `Manuscript_DIGI_Diginesa_GoTo_Pulse.docx` & `.pdf` + versi `*_BLINDED.docx` (Template resmi DIGI Diginesa berbahasa Inggris, *double-blind*)

## Menjalankan Aplikasi
```bash
# 1. Jalankan aplikasi Streamlit (Dual DB SQLite3 + Cloud Firebase RTDB)
streamlit run app.py

# 2. (Opsional) Jalankan ulang verifikasi menyeluruh
python verify_end_to_end.py
```

> **Catatan:** File mentah `gojek_reviews.csv` (>469 MB) dikecualikan di `.gitignore` agar repositori tetap ringan.
