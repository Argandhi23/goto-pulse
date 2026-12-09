import os
import json
import time
import math
import warnings
import joblib
import numpy as np
import pandas as pd
import torch
from scipy import sparse
from scipy.stats import binomtest
from transformers import AutoTokenizer, AutoModel
from sklearn.model_selection import StratifiedShuffleSplit, StratifiedKFold, cross_val_predict
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.neural_network import MLPClassifier
from sklearn.decomposition import TruncatedSVD, LatentDirichletAllocation
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize, StandardScaler
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    confusion_matrix,
    roc_auc_score,
)

import nlp_core as nc

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GOJEK_CSV = os.path.join(BASE_DIR, "gojek_reviews.csv")
TOKPED_CSV = os.path.join(BASE_DIR, "tokopedia_reviews.csv")
PROCESSED_CSV = os.path.join(BASE_DIR, "goto_pulse_processed.csv")
MODELS_DIR = os.path.join(BASE_DIR, "models")
METRICS_JSON = os.path.join(MODELS_DIR, "eval_metrics.json")

os.makedirs(MODELS_DIR, exist_ok=True)


def encode_indobert(texts: list, batch_size: int = 64, max_length: int = 64) -> np.ndarray:
    """Ekstraksi representasi kontekstual 768-D (mean pooling) dari indobenchmark/indobert-base-p1."""
    tok = AutoTokenizer.from_pretrained("indobenchmark/indobert-base-p1", local_files_only=True)
    mod = AutoModel.from_pretrained("indobenchmark/indobert-base-p1", local_files_only=True)
    mod.eval()

    embs = []
    t0 = time.time()
    n = len(texts)
    with torch.no_grad():
        for start in range(0, n, batch_size):
            batch = texts[start : start + batch_size]
            enc = tok(batch, padding=True, truncation=True, max_length=max_length, return_tensors="pt")
            out = mod(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1).float()
            pooled = (out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
            embs.append(pooled.cpu().numpy().astype(np.float32))
            if (start // batch_size) % 25 == 0 and start > 0:
                print(f"  [IndoBERT] Encoded {start}/{n} texts ({start / (time.time() - t0):.1f} texts/sec)")
    arr = np.vstack(embs)
    dt = time.time() - t0
    print(f"  [IndoBERT] Done {n} texts in {dt:.2f}s ({n / max(dt, 1e-6):.1f} texts/sec), shape={arr.shape}")
    return arr


def compute_npmi_coherence(topics_words: list, tokenized_docs: list, eps: float = 1e-12) -> tuple:
    """
    Menghitung Topic Coherence berbasis Normalized Pointwise Mutual Information (C_NPMI)
    secara eksak pada korpus dokumen target. Nilai lebih tinggi berarti koherensi topik lebih kuat.
    """
    n_docs = len(tokenized_docs)
    if n_docs == 0:
        return 0.0, [0.0 for _ in topics_words]

    # Indeks dokumen per kata
    word_doc_sets = {}
    all_topic_words = set(w for tw in topics_words for w in tw)
    for idx, doc_tokens in enumerate(tokenized_docs):
        present = set(doc_tokens) & all_topic_words
        for w in present:
            word_doc_sets.setdefault(w, set()).add(idx)

    per_topic_scores = []
    for tw in topics_words:
        pair_scores = []
        k = len(tw)
        for i in range(k):
            for j in range(i + 1, k):
                s_i = word_doc_sets.get(tw[i], set())
                s_j = word_doc_sets.get(tw[j], set())
                c_i = len(s_i)
                c_j = len(s_j)
                c_ij = len(s_i & s_j)
                if c_i == 0 or c_j == 0 or c_ij == 0:
                    pair_scores.append(0.0)
                    continue
                p_i = c_i / n_docs
                p_j = c_j / n_docs
                p_ij = c_ij / n_docs
                pmi = math.log((p_ij + eps) / (p_i * p_j + eps))
                npmi = pmi / (-math.log(p_ij + eps))
                pair_scores.append(npmi)
        score = float(np.mean(pair_scores)) if pair_scores else 0.0
        per_topic_scores.append(round(score, 4))

    return round(float(np.mean(per_topic_scores)), 4), per_topic_scores


def mcnemar_test(y_true: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray) -> dict:
    """Uji signifikansi statistik McNemar (exact binomial + chi-square) antara Model A dan Model B."""
    correct_a = (pred_a == y_true)
    correct_b = (pred_b == y_true)
    b = int(np.sum(correct_a & (~correct_b)))  # A benar, B salah
    c = int(np.sum((~correct_a) & correct_b))  # A salah, B benar
    n_disc = b + c
    if n_disc == 0:
        return {"a_only_correct": b, "b_only_correct": c, "chi2": 0.0, "p_value": 1.0, "significant_005": False}
    chi2 = ((abs(b - c) - 1) ** 2) / n_disc if abs(b - c) > 0 else 0.0
    p_val = float(binomtest(min(b, c), n_disc, 0.5).pvalue)
    return {
        "a_only_correct": b,
        "b_only_correct": c,
        "chi2": round(float(chi2), 4),
        "p_value": round(p_val, 6),
        "significant_005": bool(p_val < 0.05),
    }


def eval_classification(y_true, y_pred, labels=(0, 1, 2, 3)) -> dict:
    acc = accuracy_score(y_true, y_pred) * 100.0
    mp, mr, mf1, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    _, _, wf1, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="weighted", zero_division=0)
    p_c, r_c, f1_c, sup_c = precision_recall_fscore_support(y_true, y_pred, labels=labels, average=None, zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    per_class = []
    for idx, lbl in enumerate(labels):
        per_class.append({
            "class_id": int(lbl),
            "class_name": nc.CLASS_MAPPING[int(lbl)],
            "precision_pct": round(float(p_c[idx] * 100.0), 2),
            "recall_pct": round(float(r_c[idx] * 100.0), 2),
            "f1_pct": round(float(f1_c[idx] * 100.0), 2),
            "support": int(sup_c[idx]),
        })
    return {
        "accuracy_pct": round(float(acc), 2),
        "macro_precision_pct": round(float(mp * 100.0), 2),
        "macro_recall_pct": round(float(mr * 100.0), 2),
        "macro_f1_pct": round(float(mf1 * 100.0), 2),
        "weighted_f1_pct": round(float(wf1 * 100.0), 2),
        "confusion_matrix": cm,
        "per_class": per_class,
    }


def stage1_full_corpus_audit() -> dict:
    """Stage 1: Audit streaming seluruh 1,75 juta baris mentah Gojek + Tokopedia."""
    print("=== STAGE 1: Full-Corpus Streaming Ingestion & Metadata Audit ===")
    t0 = time.time()
    gojek_total = 0
    gojek_nonnull_ver = 0
    gojek_null_ver = 0
    unique_vers = set()
    date_min, date_max = None, None

    for chunk in pd.read_csv(GOJEK_CSV, usecols=["content", "score", "at", "appVersion"], chunksize=200000, low_memory=False):
        gojek_total += len(chunk)
        nn = chunk["appVersion"].notna()
        gojek_nonnull_ver += int(nn.sum())
        gojek_null_ver += int((~nn).sum())
        unique_vers.update(chunk.loc[nn, "appVersion"].astype(str).unique().tolist())
        c_min = str(chunk["at"].dropna().min())
        c_max = str(chunk["at"].dropna().max())
        if date_min is None or c_min < date_min:
            date_min = c_min
        if date_max is None or c_max > date_max:
            date_max = c_max

    tokped_df = pd.read_csv(TOKPED_CSV, low_memory=False)
    tokped_total = len(tokped_df)
    tokped_cats = tokped_df["category"].nunique()

    elapsed = time.time() - t0
    total_raw = gojek_total + tokped_total
    throughput = total_raw / max(elapsed, 1e-6)

    audit = {
        "gojek_raw_rows": int(gojek_total),
        "tokopedia_raw_rows": int(tokped_total),
        "total_raw_rows": int(total_raw),
        "gojek_file_size_mb": round(os.path.getsize(GOJEK_CSV) / (1024 * 1024), 2),
        "tokopedia_file_size_mb": round(os.path.getsize(TOKPED_CSV) / (1024 * 1024), 2),
        "gojek_nonnull_appVersion": int(gojek_nonnull_ver),
        "gojek_null_appVersion": int(gojek_null_ver),
        "gojek_null_appVersion_pct": round(gojek_null_ver / max(gojek_total, 1) * 100.0, 2),
        "gojek_unique_versions": int(len(unique_vers)),
        "gojek_date_min": str(date_min)[:10],
        "gojek_date_max": str(date_max)[:10],
        "tokopedia_categories_count": int(tokped_cats),
        "streaming_ingestion_seconds": round(elapsed, 2),
        "streaming_throughput_rows_per_sec": int(round(throughput)),
    }
    print(f"  Total raw rows audited: {total_raw:,} in {elapsed:.2f}s ({audit['streaming_throughput_rows_per_sec']:,} rows/sec)")
    print(f"  Gojek null appVersion: {gojek_null_ver:,} ({audit['gojek_null_appVersion_pct']}%), unique versions: {len(unique_vers)}")
    return audit


def stage2_build_clean_dataset() -> tuple:
    """
    Stage 2: Bangun dataset operasional bersih (~50K ulasan unik) TANPA imputasi versi palsu
    dan TANPA duplikat clean_text (mencegah kebocoran data train/test).
    """
    print("\n=== STAGE 2: Building Clean Multi-Platform Operational Dataset ===")
    t0 = time.time()

    # 1. Gojek: ambil 35.000 ulasan terawal (terbaru di file Play Store)
    g_raw = pd.read_csv(GOJEK_CSV, nrows=35000, usecols=["content", "score", "at", "appVersion"], low_memory=False)
    g_df = pd.DataFrame()
    g_df["content"] = g_raw["content"].fillna("").astype(str).str.strip()
    g_df["rating"] = pd.to_numeric(g_raw["score"], errors="coerce").fillna(3).astype(int).clip(1, 5)
    g_df["platform"] = "Gojek"
    g_df["at"] = pd.to_datetime(g_raw["at"], errors="coerce").dt.strftime("%Y-%m-%d").fillna("Unknown")
    # PERBAIKAN KRITIS: appVersion kosong TIDAK BOLEH diisi "4.79.2"! Tandai jujur sebagai Unknown.
    g_ver = g_raw["appVersion"].where(g_raw["appVersion"].notna(), nc.UNKNOWN_VERSION_LABEL).astype(str).str.strip()
    g_ver = g_ver.replace({"": nc.UNKNOWN_VERSION_LABEL, "nan": nc.UNKNOWN_VERSION_LABEL, "None": nc.UNKNOWN_VERSION_LABEL})
    g_df["appVersion"] = g_ver
    g_df["category"] = "Ride-Hailing & GoPay"

    # 2. Tokopedia: stratified 35.000 ulasan merata di 7 kategori produk (5.000 per kategori)
    t_raw = pd.read_csv(TOKPED_CSV, low_memory=False)
    t_samples = []
    for cat, grp in t_raw.groupby("category"):
        t_samples.append(grp.sample(n=min(5000, len(grp)), random_state=42))
    t_sel = pd.concat(t_samples, ignore_index=True)

    t_df = pd.DataFrame()
    t_df["content"] = t_sel["review"].fillna("").astype(str).str.strip()
    t_df["rating"] = pd.to_numeric(t_sel["rating"], errors="coerce").fillna(3).astype(int).clip(1, 5)
    t_df["platform"] = "Tokopedia"
    # PERBAIKAN KRITIS: Tokopedia adalah ulasan produk tanpa metadata versi/tanggal -> jangan buat versi palsu!
    t_df["at"] = "N/A"
    t_df["appVersion"] = nc.TOKOPEDIA_NA_VERSION_LABEL
    t_df["category"] = t_sel["category"].fillna("E-Commerce & Logistik").astype(str)

    raw_combined_count = len(g_df) + len(t_df)
    df = pd.concat([g_df, t_df], ignore_index=True)
    df = df[df["content"].str.len() > 0].copy()
    df = df[df["rating"].isin([1, 2, 3, 4, 5])].copy()

    # Deduplikasi konten mentah
    after_raw_dedup = len(df.drop_duplicates(subset=["content"]))
    df = df.drop_duplicates(subset=["content"]).copy()

    # Normalisasi teks & kamus slang
    norm_results = [nc.normalize_indonesian_text(x) for x in df["content"].tolist()]
    df["clean_text"] = [r[0] for r in norm_results]
    slang_hits = sum(len(r[1]) for r in norm_results)

    # Filter panjang minimum > 2 karakter & deduplikasi eksak pada clean_text (mencegah leakage!)
    df = df[df["clean_text"].str.len() > 2].copy()
    before_clean_dedup = len(df)
    df = df.drop_duplicates(subset=["clean_text"]).reset_index(drop=True)
    clean_dups_removed = before_clean_dedup - len(df)

    # Pelabelan Multi-Aspect (Y1) & Indikator Churn
    df["label_issue"] = [
        nc.classify_issue_rule(ct, int(rt), pl, raw)
        for ct, rt, pl, raw in zip(df["clean_text"], df["rating"], df["platform"], df["content"])
    ]
    df["issue_name"] = df["label_issue"].map(nc.CLASS_MAPPING)
    df["division"] = df["label_issue"].map(nc.DIVISION_ROUTING)
    df["I_lex"] = [nc.compute_lexical_index(ct) for ct in df["clean_text"]]
    df["label_churn_binary"] = ((df["I_lex"] >= 0.5) & (df["rating"] <= 2)).astype(int)
    df["churn_trigger"] = [nc.extract_churn_trigger_reason(ct) for ct in df["clean_text"]]
    df["competitor_signal"] = [nc.extract_competitor_mention(ct) for ct in df["clean_text"]]

    elapsed = time.time() - t0
    stats = {
        "sampled_raw_rows": int(raw_combined_count),
        "after_raw_dedup": int(after_raw_dedup),
        "clean_text_duplicates_removed": int(clean_dups_removed),
        "final_clean_rows": int(len(df)),
        "gojek_clean_rows": int((df["platform"] == "Gojek").sum()),
        "tokopedia_clean_rows": int((df["platform"] == "Tokopedia").sum()),
        "gojek_known_version_rows": int(((df["platform"] == "Gojek") & (df["appVersion"] != nc.UNKNOWN_VERSION_LABEL)).sum()),
        "gojek_unknown_version_rows": int(((df["platform"] == "Gojek") & (df["appVersion"] == nc.UNKNOWN_VERSION_LABEL)).sum()),
        "total_slang_replacements": int(slang_hits),
        "preprocessing_seconds": round(elapsed, 2),
        "preprocessing_rows_per_sec": int(round(raw_combined_count / max(elapsed, 1e-6))),
    }
    print(f"  Final unique clean rows: {len(df):,} (Gojek={stats['gojek_clean_rows']:,}, Tokopedia={stats['tokopedia_clean_rows']:,})")
    print(f"  Removed {clean_dups_removed:,} normalized-text duplicates; {slang_hits:,} slang tokens normalized in {elapsed:.2f}s")
    print("  Class distribution:\n", df["label_issue"].value_counts().sort_index().to_dict())
    return df, stats


def build_meta_features(df_sub: pd.DataFrame) -> np.ndarray:
    rating_norm = (df_sub["rating"].values.astype(np.float32) - 1.0) / 4.0
    is_gojek = (df_sub["platform"].values == "Gojek").astype(np.float32)
    return np.column_stack([rating_norm, is_gojek])


def stage3_train_and_benchmark(df: pd.DataFrame) -> dict:
    """
    Stage 3: Pelatihan & Evaluasi Riil (80/10/10 Stratified Split bebas data leakage):
      A. Full-Corpus Operational Models (~50K rows) + Simpan Model Produksi
      B. Head-to-Head IndoBERT (768-D) vs Hybrid IndoBERT+TF-IDF vs SVM vs LR pada Stratified 6.000 Benchmark
      C. Real Customer Churn Predictor (80/10/10 held-out eval + 5-fold OOF scoring)
    """
    print("\n=== STAGE 3: Real Model Training, IndoBERT Benchmarking & Significance Testing ===")
    y_all = df["label_issue"].values

    # Stratified 80 / 10 / 10 split pada seluruh korpus bersih
    sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    train_idx, temp_idx = next(sss1.split(df, y_all))
    sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.50, random_state=42)
    val_rel, test_rel = next(sss2.split(df.iloc[temp_idx], y_all[temp_idx]))
    val_idx = temp_idx[val_rel]
    test_idx = temp_idx[test_rel]

    df_train = df.iloc[train_idx]
    df_val = df.iloc[val_idx]
    df_test = df.iloc[test_idx]

    print(f"  Full Operational Split: Train={len(df_train):,}, Val={len(df_val):,}, Test={len(df_test):,}")

    # Vectorizer + Metadata features (text + rating + platform)
    tfidf_full = TfidfVectorizer(ngram_range=(1, 2), max_features=25000, sublinear_tf=True)
    X_tr_txt = tfidf_full.fit_transform(df_train["clean_text"])
    X_va_txt = tfidf_full.transform(df_val["clean_text"])
    X_te_txt = tfidf_full.transform(df_test["clean_text"])

    M_tr = sparse.csr_matrix(build_meta_features(df_train))
    M_va = sparse.csr_matrix(build_meta_features(df_val))
    M_te = sparse.csr_matrix(build_meta_features(df_test))

    X_tr = sparse.hstack([X_tr_txt, M_tr]).tocsr()
    X_va = sparse.hstack([X_va_txt, M_va]).tocsr()
    X_te = sparse.hstack([X_te_txt, M_te]).tocsr()

    y_tr = df_train["label_issue"].values
    y_va = df_val["label_issue"].values
    y_te = df_test["label_issue"].values

    # 3A-1. Full TF-IDF + Calibrated LinearSVC
    t0 = time.time()
    svm_full = CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=3)
    svm_full.fit(X_tr, y_tr)
    pred_svm_full = svm_full.predict(X_te)
    eval_svm_full = eval_classification(y_te, pred_svm_full)
    eval_svm_full["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Full Test n={len(y_te):,}] TF-IDF + Calibrated LinearSVC -> Acc={eval_svm_full['accuracy_pct']}%, MacroF1={eval_svm_full['macro_f1_pct']}%")

    # 3A-2. Full TF-IDF + Logistic Regression (L2)
    t0 = time.time()
    lr_full = LogisticRegression(C=2.0, max_iter=1000, class_weight="balanced", random_state=42)
    lr_full.fit(X_tr, y_tr)
    pred_lr_full = lr_full.predict(X_te)
    eval_lr_full = eval_classification(y_te, pred_lr_full)
    eval_lr_full["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Full Test n={len(y_te):,}] TF-IDF + Logistic Regression  -> Acc={eval_lr_full['accuracy_pct']}%, MacroF1={eval_lr_full['macro_f1_pct']}%")

    # 3A-3. Full TF-IDF + Complement Naive Bayes (text-only baseline)
    t0 = time.time()
    nb_full = ComplementNB(alpha=0.5)
    nb_full.fit(X_tr_txt, y_tr)
    pred_nb_full = nb_full.predict(X_te_txt)
    eval_nb_full = eval_classification(y_te, pred_nb_full)
    eval_nb_full["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Full Test n={len(y_te):,}] TF-IDF + Complement NB        -> Acc={eval_nb_full['accuracy_pct']}%, MacroF1={eval_nb_full['macro_f1_pct']}%")

    mcnemar_full_svm_vs_lr = mcnemar_test(y_te, pred_svm_full, pred_lr_full)

    # Simpan model produksi penuh (dilatih ulang pada train+val untuk performa optimal di Live Demo)
    X_trva = sparse.vstack([X_tr, X_va]).tocsr()
    y_trva = np.concatenate([y_tr, y_va])
    prod_issue_model = CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=3)
    prod_issue_model.fit(X_trva, y_trva)
    joblib.dump(
        {"vectorizer": tfidf_full, "classifier": prod_issue_model},
        os.path.join(MODELS_DIR, "issue_classifier.joblib"),
    )

    # ==========================================================================
    # 3B. HEAD-TO-HEAD INDOBERT (indobenchmark/indobert-base-p1) BENCHMARK
    # Stratified 6.000 ulasan (maks 1.500 per kelas) -> 80% Train / 10% Val / 10% Test
    # ==========================================================================
    print("\n  --- Running Real IndoBERT (indobenchmark/indobert-base-p1) Head-to-Head Benchmark ---")
    bench_parts = []
    for cls_id, grp in df.groupby("label_issue"):
        bench_parts.append(grp.sample(n=min(1500, len(grp)), random_state=42))
    df_bench = pd.concat(bench_parts, ignore_index=True).sample(frac=1.0, random_state=42).reset_index(drop=True)
    y_b = df_bench["label_issue"].values

    b_sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    b_tr_i, b_tmp_i = next(b_sss1.split(df_bench, y_b))
    b_sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.50, random_state=42)
    b_va_r, b_te_r = next(b_sss2.split(df_bench.iloc[b_tmp_i], y_b[b_tmp_i]))
    b_va_i = b_tmp_i[b_va_r]
    b_te_i = b_tmp_i[b_te_r]

    print(f"  IndoBERT Benchmark Corpus: N={len(df_bench):,} (Train={len(b_tr_i)}, Val={len(b_va_i)}, Test={len(b_te_i)})")
    bert_embs = encode_indobert(df_bench["clean_text"].tolist(), batch_size=64, max_length=64)

    # Metadata & TF-IDF pada split benchmark yang IDENTIK
    M_b = build_meta_features(df_bench)
    scaler_bert = StandardScaler()
    B_tr_scaled = scaler_bert.fit_transform(bert_embs[b_tr_i])
    B_te_scaled = scaler_bert.transform(bert_embs[b_te_i])

    # TF-IDF pada split benchmark yang IDENTIK
    tfidf_b = TfidfVectorizer(ngram_range=(1, 2), max_features=25000, sublinear_tf=True)
    T_tr = tfidf_b.fit_transform(df_bench.iloc[b_tr_i]["clean_text"])
    T_te = tfidf_b.transform(df_bench.iloc[b_te_i]["clean_text"])

    y_b_tr = y_b[b_tr_i]
    y_b_te = y_b[b_te_i]

    # Model B1: Hybrid IndoBERT (768-D L2-norm) + TF-IDF + Metadata -> Calibrated LinearSVC
    t0 = time.time()
    B_tr_norm = normalize(bert_embs[b_tr_i], norm="l2")
    B_te_norm = normalize(bert_embs[b_te_i], norm="l2")
    H_tr = sparse.hstack([T_tr, sparse.csr_matrix(B_tr_norm * 0.8), sparse.csr_matrix(M_b[b_tr_i])]).tocsr()
    H_te = sparse.hstack([T_te, sparse.csr_matrix(B_te_norm * 0.8), sparse.csr_matrix(M_b[b_te_i])]).tocsr()
    hybrid_clf = CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=3)
    hybrid_clf.fit(H_tr, y_b_tr)
    pred_hybrid = hybrid_clf.predict(H_te)
    eval_hybrid = eval_classification(y_b_te, pred_hybrid)
    eval_hybrid["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Bench Test n={len(y_b_te)}] Hybrid IndoBERT + TF-IDF + SVM -> Acc={eval_hybrid['accuracy_pct']}%, MacroF1={eval_hybrid['macro_f1_pct']}%")

    # Model B2: IndoBERT (768-D Contextual Embeddings) + Neural MLP Head
    t0 = time.time()
    X_bert_mlp_tr = np.hstack([B_tr_scaled, M_b[b_tr_i]])
    X_bert_mlp_te = np.hstack([B_te_scaled, M_b[b_te_i]])
    bert_mlp = MLPClassifier(hidden_layer_sizes=(256, 64), alpha=1e-3, max_iter=40, early_stopping=True, random_state=42)
    bert_mlp.fit(X_bert_mlp_tr, y_b_tr)
    pred_bert_mlp = bert_mlp.predict(X_bert_mlp_te)
    eval_bert_mlp = eval_classification(y_b_te, pred_bert_mlp)
    eval_bert_mlp["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Bench Test n={len(y_b_te)}] IndoBERT (768-D) + Neural MLP  -> Acc={eval_bert_mlp['accuracy_pct']}%, MacroF1={eval_bert_mlp['macro_f1_pct']}%")

    # Model B3: TF-IDF + Calibrated LinearSVC (on identical 6K benchmark)
    t0 = time.time()
    X_svm_b_tr = sparse.hstack([T_tr, sparse.csr_matrix(M_b[b_tr_i])]).tocsr()
    X_svm_b_te = sparse.hstack([T_te, sparse.csr_matrix(M_b[b_te_i])]).tocsr()
    svm_b = CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=3)
    svm_b.fit(X_svm_b_tr, y_b_tr)
    pred_svm_b = svm_b.predict(X_svm_b_te)
    eval_svm_b = eval_classification(y_b_te, pred_svm_b)
    eval_svm_b["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Bench Test n={len(y_b_te)}] TF-IDF + Calibrated LinearSVC  -> Acc={eval_svm_b['accuracy_pct']}%, MacroF1={eval_svm_b['macro_f1_pct']}%")

    # Model B4: TF-IDF + Logistic Regression (L2) (on identical 6K benchmark)
    t0 = time.time()
    lr_b = LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced", random_state=42)
    lr_b.fit(X_svm_b_tr, y_b_tr)
    pred_lr_b = lr_b.predict(X_svm_b_te)
    eval_lr_b = eval_classification(y_b_te, pred_lr_b)
    eval_lr_b["train_seconds"] = round(time.time() - t0, 2)
    print(f"  [Bench Test n={len(y_b_te)}] TF-IDF + Logistic Regression   -> Acc={eval_lr_b['accuracy_pct']}%, MacroF1={eval_lr_b['macro_f1_pct']}%")

    mcnemar_hybrid_vs_lr = mcnemar_test(y_b_te, pred_hybrid, pred_lr_b)
    mcnemar_hybrid_vs_svm = mcnemar_test(y_b_te, pred_hybrid, pred_svm_b)
    mcnemar_hybrid_vs_mlp = mcnemar_test(y_b_te, pred_hybrid, pred_bert_mlp)
    print(f"  McNemar Hybrid vs LR: p={mcnemar_hybrid_vs_lr['p_value']} | Hybrid vs SVM: p={mcnemar_hybrid_vs_svm['p_value']} | Hybrid vs MLP: p={mcnemar_hybrid_vs_mlp['p_value']}")

    # ==========================================================================
    # 3C. CUSTOMER CHURN RISK PROBABILITY CLASSIFIER (HELD-OUT EVAL + OOF SCORING)
    # ==========================================================================
    print("\n  --- Training & Evaluating Real Customer Churn Predictor (Held-Out Test + 5-Fold OOF) ---")
    y_ch_all = df["label_churn_binary"].values
    tfidf_ch = TfidfVectorizer(ngram_range=(1, 2), max_features=25000, sublinear_tf=True)
    X_ch_tr = tfidf_ch.fit_transform(df_train["clean_text"])
    X_ch_te = tfidf_ch.transform(df_test["clean_text"])
    y_ch_tr = df_train["label_churn_binary"].values
    y_ch_te = df_test["label_churn_binary"].values

    churn_eval_clf = LogisticRegression(C=1.5, max_iter=1000, random_state=42)
    churn_eval_clf.fit(X_ch_tr, y_ch_tr)
    ch_prob_te = churn_eval_clf.predict_proba(X_ch_te)[:, 1]
    ch_pred_te = (ch_prob_te >= 0.5).astype(int)
    ch_acc = accuracy_score(y_ch_te, ch_pred_te) * 100.0
    ch_p, ch_r, ch_f1, _ = precision_recall_fscore_support(y_ch_te, ch_pred_te, average="binary", zero_division=0)
    ch_auc = roc_auc_score(y_ch_te, ch_prob_te) * 100.0
    churn_eval = {
        "test_support": int(len(y_ch_te)),
        "positive_test_cases": int(y_ch_te.sum()),
        "accuracy_pct": round(float(ch_acc), 2),
        "precision_pct": round(float(ch_p * 100.0), 2),
        "recall_pct": round(float(ch_r * 100.0), 2),
        "f1_pct": round(float(ch_f1 * 100.0), 2),
        "roc_auc_pct": round(float(ch_auc), 2),
    }
    print(f"  [Churn Held-Out Test n={len(y_ch_te):,}] Acc={churn_eval['accuracy_pct']}%, P={churn_eval['precision_pct']}%, R={churn_eval['recall_pct']}%, F1={churn_eval['f1_pct']}%, AUC={churn_eval['roc_auc_pct']}%")

    # 5-fold Out-of-Fold probability untuk skor korpus tanpa in-sample overfitting!
    tfidf_ch_prod = TfidfVectorizer(ngram_range=(1, 2), max_features=25000, sublinear_tf=True)
    X_ch_all = tfidf_ch_prod.fit_transform(df["clean_text"])
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = cross_val_predict(
        LogisticRegression(C=1.5, max_iter=1000, random_state=42),
        X_ch_all,
        y_ch_all,
        cv=skf,
        method="predict_proba",
    )[:, 1]

    # Latih model produksi untuk Live Demo Predictor (konsisten!)
    prod_churn_clf = LogisticRegression(C=1.5, max_iter=1000, random_state=42)
    prod_churn_clf.fit(X_ch_all, y_ch_all)
    joblib.dump(
        {"vectorizer": tfidf_ch_prod, "classifier": prod_churn_clf},
        os.path.join(MODELS_DIR, "churn_predictor.joblib"),
    )

    df["P_BERT_churn"] = np.round(oof_probs, 4)
    churn_tuples = [
        nc.compute_churn_score(p, il, rt)
        for p, il, rt in zip(df["P_BERT_churn"], df["I_lex"], df["rating"])
    ]
    df["R_pen"] = [c[0] for c in churn_tuples]
    df["S_churn"] = [c[1] for c in churn_tuples]
    df["churn_zone"] = [c[2] for c in churn_tuples]

    return {
        "full_corpus_split": {
            "total_unique_clean": int(len(df)),
            "train_size": int(len(df_train)),
            "val_size": int(len(df_val)),
            "test_size": int(len(df_test)),
            "models": {
                "TF-IDF (25K, n-gram 1-2) + Calibrated LinearSVC": eval_svm_full,
                "TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)": eval_lr_full,
                "TF-IDF (25K, n-gram 1-2) + Complement Naive Bayes": eval_nb_full,
            },
            "mcnemar_svm_vs_lr": mcnemar_full_svm_vs_lr,
        },
        "indobert_benchmark_split": {
            "total_samples": int(len(df_bench)),
            "train_size": int(len(b_tr_i)),
            "val_size": int(len(b_va_i)),
            "test_size": int(len(b_te_i)),
            "models": {
                "Hybrid IndoBERT (768-D) + TF-IDF + Calibrated LinearSVC": eval_hybrid,
                "IndoBERT (indobenchmark/indobert-base-p1, 768-D) + Neural MLP": eval_bert_mlp,
                "TF-IDF (25K, n-gram 1-2) + Calibrated LinearSVC": eval_svm_b,
                "TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)": eval_lr_b,
            },
            "mcnemar_hybrid_vs_lr": mcnemar_hybrid_vs_lr,
            "mcnemar_hybrid_vs_svm": mcnemar_hybrid_vs_svm,
            "mcnemar_hybrid_vs_mlp": mcnemar_hybrid_vs_mlp,
        },
        "churn_classifier_eval": churn_eval,
    }


def name_topic_from_keywords(keywords: list, cluster_idx: int) -> str:
    kw_set = set(keywords)
    joined = " ".join(keywords)
    if any(w in joined for w in ["gopay", "saldo", "bayar", "qris", "topup", "transfer", "transaksi", "pulsa"]):
        return f"Topik {cluster_idx}: Gangguan Pembayaran, GoPay & Transaksi"
    if any(w in joined for w in ["login", "otp", "akun", "masuk", "verifikasi", "daftar", "nomor", "sms"]):
        return f"Topik {cluster_idx}: Kegagalan Login, Verifikasi OTP & Akses Akun"
    if any(w in joined for w in ["gps", "maps", "titik", "lokasi", "peta", "jemput", "alamat"]):
        return f"Topik {cluster_idx}: Gangguan Peta Lokasi & Akurasi Titik GPS"
    if any(w in joined for w in ["update", "versi", "force", "close", "crash", "blank", "buka", "mental", "keluar", "install"]):
        return f"Topik {cluster_idx}: Crash, Force Close & Regresi Pasca-Update"
    if any(w in joined for w in ["lambat", "loading", "muter", "jaringan", "koneksi", "server", "berat", "iklan", "tombol"]):
        return f"Topik {cluster_idx}: Responsivitas Lambat, Loading & Koneksi Aplikasi"
    return f"Topik {cluster_idx}: Gangguan Teknis Aplikasi ({', '.join(keywords[:3])})"


def stage4_neural_topic_modeling_and_version_radar(df: pd.DataFrame) -> dict:
    """
    Stage 4: Real Neural Topic Modeling (IndoBERT 768-D + SVD + K-Means + c-TF-IDF) vs Classical LDA
    pada seluruh laporan Bug Teknis IT (Kelas 0) + Radar Regresi Versi Gojek Asli.
    """
    print("\n=== STAGE 4: Real Neural Topic Modeling (IndoBERT + c-TF-IDF vs LDA) & Authentic Version Radar ===")
    bug_mask = df["label_issue"] == 0
    df_bugs = df[bug_mask].copy()
    bug_texts = df_bugs["clean_text"].tolist()
    print(f"  Encoding {len(bug_texts):,} IT Bug documents via IndoBERT (768-D)...")
    bug_embs = encode_indobert(bug_texts, batch_size=64, max_length=64)

    # Reduksi dimensi 768D -> 15D (TruncatedSVD) + L2 normalize + KMeans (K=5)
    n_topics = 5
    svd = TruncatedSVD(n_components=15, random_state=42)
    red_embs = normalize(svd.fit_transform(bug_embs), norm="l2")
    km = KMeans(n_clusters=n_topics, n_init=20, random_state=42)
    cluster_ids = km.fit_predict(red_embs)

    # Hitung c-TF-IDF eksak (Grootendorst 2022): W_{t,c} = tf_{t,c} * log(1 + A / tf_t)
    cv_ctf = CountVectorizer(min_df=5, max_df=0.85, ngram_range=(1, 2), max_features=4000)
    X_counts = cv_ctf.fit_transform(bug_texts)
    vocab = np.array(cv_ctf.get_feature_names_out())

    class_tf = np.zeros((n_topics, len(vocab)), dtype=np.float64)
    for c in range(n_topics):
        idx_c = np.where(cluster_ids == c)[0]
        if len(idx_c) > 0:
            class_tf[c] = np.asarray(X_counts[idx_c].sum(axis=0)).ravel()

    tf_per_word = class_tf.sum(axis=0)
    avg_words_per_class = class_tf.sum(axis=1).mean()
    idf_c = np.log(1.0 + (avg_words_per_class / np.maximum(tf_per_word, 1.0)))
    # Normalisasi L1 per kelas agar bobot c-TF-IDF mudah dibaca seperti distribusi probabilitas
    tf_norm = class_tf / np.maximum(class_tf.sum(axis=1, keepdims=True), 1.0)
    ctfidf_matrix = tf_norm * idf_c

    # Tokenized docs (unigram) untuk hitung C_NPMI eksak
    tokenized_docs = [t.split() for t in bug_texts]
    cv_uni = CountVectorizer(min_df=5, max_df=0.85, ngram_range=(1, 1), max_features=3000)
    X_uni = cv_uni.fit_transform(bug_texts)
    vocab_uni = np.array(cv_uni.get_feature_names_out())

    # Hitung c-TF-IDF unigram juga untuk perbandingan coherence adil vs LDA unigram
    class_tf_u = np.zeros((n_topics, len(vocab_uni)), dtype=np.float64)
    for c in range(n_topics):
        idx_c = np.where(cluster_ids == c)[0]
        if len(idx_c) > 0:
            class_tf_u[c] = np.asarray(X_uni[idx_c].sum(axis=0)).ravel()
    ctfidf_uni = (class_tf_u / np.maximum(class_tf_u.sum(axis=1, keepdims=True), 1.0)) * np.log(
        1.0 + (class_tf_u.sum(axis=1).mean() / np.maximum(class_tf_u.sum(axis=0), 1.0))
    )

    neural_top10_uni = []
    cluster_meta = []
    for c in range(n_topics):
        top_idx_u = np.argsort(ctfidf_uni[c])[::-1][:10]
        top_words_u = vocab_uni[top_idx_u].tolist()
        neural_top10_uni.append(top_words_u)

        top_idx_bi = np.argsort(ctfidf_matrix[c])[::-1][:6]
        top_pairs = [(str(vocab[i]), round(float(ctfidf_matrix[c][i]), 4)) for i in top_idx_bi]
        kw_str = ", ".join([f"{w} ({wt:.4f})" for w, wt in top_pairs])
        tname = name_topic_from_keywords([w for w, _ in top_pairs] + top_words_u[:4], c)
        cluster_meta.append({
            "cluster_id": int(c),
            "cluster_code": f"Topik {c}",
            "topic_name": tname,
            "doc_count": int(np.sum(cluster_ids == c)),
            "top_keywords_ctfidf": kw_str,
            "top_words": top_words_u[:6],
        })

    neural_npmi_avg, neural_npmi_list = compute_npmi_coherence(neural_top10_uni, tokenized_docs)
    for c in range(n_topics):
        cluster_meta[c]["coherence_npmi"] = neural_npmi_list[c]

    # Baseline Classical LDA pada dokumen IT Bug yang IDENTIK
    lda = LatentDirichletAllocation(n_components=n_topics, max_iter=20, random_state=42)
    lda.fit(X_uni)
    lda_top10 = [vocab_uni[np.argsort(comp)[::-1][:10]].tolist() for comp in lda.components_]
    lda_npmi_avg, lda_npmi_list = compute_npmi_coherence(lda_top10, tokenized_docs)

    print(f"  Topic Coherence (C_NPMI): IndoBERT+c-TF-IDF = {neural_npmi_avg:.4f} vs LDA = {lda_npmi_avg:.4f} (delta = {neural_npmi_avg - lda_npmi_avg:+.4f})")
    for cm in cluster_meta:
        print(f"    {cm['topic_name']} (n={cm['doc_count']}, NPMI={cm['coherence_npmi']}): {cm['top_keywords_ctfidf'][:90]}")

    # Assign topic name back to df_bugs and train fast router for Live Demo
    id_to_name = {cm["cluster_id"]: cm["topic_name"] for cm in cluster_meta}
    bug_topic_names = [id_to_name[int(c)] for c in cluster_ids]

    topic_vec = TfidfVectorizer(ngram_range=(1, 2), max_features=8000, sublinear_tf=True)
    X_top = topic_vec.fit_transform(bug_texts)
    topic_clf = LinearSVC(C=1.0, class_weight="balanced", random_state=42)
    topic_clf.fit(X_top, cluster_ids)
    joblib.dump(
        {"vectorizer": topic_vec, "classifier": topic_clf, "id_to_name": id_to_name, "clusters": cluster_meta},
        os.path.join(MODELS_DIR, "bug_topic_model.joblib"),
    )

    # Isi kolom bug_topic di seluruh df (hanya relevan utk Kelas 0; selain Kelas 0 -> Non-Bug)
    df["bug_topic"] = "Bukan Insiden Bug Teknis IT (Non-Bug)"
    df.loc[bug_mask, "bug_topic"] = bug_topic_names

    # ==========================================================================
    # AUTHENTIC GOJEK APP VERSION REGRESSION RADAR (TANPA FAKE v4.79.2!)
    # ==========================================================================
    gojek_df = df[df["platform"] == "Gojek"].copy()
    gojek_known = gojek_df[gojek_df["appVersion"] != nc.UNKNOWN_VERSION_LABEL].copy()

    ver_grp = gojek_known.groupby("appVersion").agg(
        total_reviews=("content", "count"),
        it_bug_count=("label_issue", lambda s: int((s == 0).sum())),
        avg_rating=("rating", "mean"),
        avg_churn_score=("S_churn", "mean"),
    ).reset_index()
    ver_grp["it_bug_rate_pct"] = (ver_grp["it_bug_count"] / ver_grp["total_reviews"] * 100.0).round(2)

    # Hitung Z-Score pada jumlah bug antarversi Gojek asli yang memiliki >= 1 bug
    if len(ver_grp) > 1 and ver_grp["it_bug_count"].std() > 0:
        ver_grp["z_score_count"] = ((ver_grp["it_bug_count"] - ver_grp["it_bug_count"].mean()) / ver_grp["it_bug_count"].std()).round(2)
    else:
        ver_grp["z_score_count"] = 0.0

    # Hitung Z-Score proporsi bug pada versi Gojek dengan dukungan >= 30 ulasan agar tidak bias sampel kecil
    eligible = ver_grp["total_reviews"] >= 30
    ver_grp["z_score_rate"] = 0.0
    if eligible.sum() > 1 and ver_grp.loc[eligible, "it_bug_rate_pct"].std() > 0:
        m_rate = ver_grp.loc[eligible, "it_bug_rate_pct"].mean()
        s_rate = ver_grp.loc[eligible, "it_bug_rate_pct"].std()
        ver_grp.loc[eligible, "z_score_rate"] = ((ver_grp.loc[eligible, "it_bug_rate_pct"] - m_rate) / s_rate).round(2)

    ver_grp = ver_grp.sort_values(by=["z_score_count", "it_bug_rate_pct"], ascending=False).reset_index(drop=True)
    z_map = dict(zip(ver_grp["appVersion"], ver_grp["z_score_count"]))
    df["version_bug_zscore"] = np.where(
        df["platform"] == "Gojek",
        df["appVersion"].map(z_map).fillna(0.0),
        0.0,
    )

    unknown_gojek = gojek_df[gojek_df["appVersion"] == nc.UNKNOWN_VERSION_LABEL]
    unknown_stats = {
        "unknown_total_reviews": int(len(unknown_gojek)),
        "unknown_it_bugs": int((unknown_gojek["label_issue"] == 0).sum()),
        "unknown_it_bug_rate_pct": round(float((unknown_gojek["label_issue"] == 0).mean() * 100.0), 2) if len(unknown_gojek) > 0 else 0.0,
    }

    top_versions_by_count = ver_grp.head(10).to_dict(orient="records")
    top_versions_by_rate = ver_grp[ver_grp["total_reviews"] >= 30].sort_values(by="it_bug_rate_pct", ascending=False).head(10).to_dict(orient="records")

    print(f"  Authentic Gojek versions monitored: {len(ver_grp)} (excluded {unknown_stats['unknown_total_reviews']:,} Unknown version rows)")
    print("  Top 5 Authentic Gojek Versions by IT Bug Count:")
    for r in top_versions_by_count[:5]:
        print(f"    v{r['appVersion']}: total={r['total_reviews']}, bugs={r['it_bug_count']} ({r['it_bug_rate_pct']}%), Z_count={r['z_score_count']}, Z_rate={r['z_score_rate']}")
    print("  Top 5 Authentic Gojek Versions by IT Bug Rate (n>=30):")
    for r in top_versions_by_rate[:5]:
        print(f"    v{r['appVersion']}: total={r['total_reviews']}, bugs={r['it_bug_count']} ({r['it_bug_rate_pct']}%), Z_rate={r['z_score_rate']}")

    return {
        "total_it_bugs_clustered": int(len(df_bugs)),
        "neural_topic_model": "IndoBERT (768-D) + TruncatedSVD (15-D) + K-Means (K=5) + c-TF-IDF",
        "neural_coherence_npmi": neural_npmi_avg,
        "lda_baseline_coherence_npmi": lda_npmi_avg,
        "coherence_gain_npmi": round(neural_npmi_avg - lda_npmi_avg, 4),
        "clusters": cluster_meta,
        "lda_topics_preview": [{"topic_id": i, "top_words": lda_top10[i][:6], "coherence_npmi": lda_npmi_list[i]} for i in range(n_topics)],
        "authentic_gojek_versions_count": int(len(ver_grp)),
        "eligible_versions_min30_count": int(eligible.sum()),
        "unknown_version_audit": unknown_stats,
        "top_versions_by_count": top_versions_by_count,
        "top_versions_by_rate_min30": top_versions_by_rate,
    }


def main():
    t_start = time.time()
    audit_stats = stage1_full_corpus_audit()
    df, prep_stats = stage2_build_clean_dataset()
    bench_results = stage3_train_and_benchmark(df)
    topic_radar = stage4_neural_topic_modeling_and_version_radar(df)

    # Simpan processed CSV
    df.to_csv(PROCESSED_CSV, index=False)
    print(f"\nSaved clean processed CSV -> {PROCESSED_CSV} ({len(df):,} rows)")

    # Ringkasan distribusi lintas platform untuk laporan & artikel
    platform_class_summary = []
    for cls_id in [0, 1, 2, 3]:
        g_sub = df[(df["platform"] == "Gojek") & (df["label_issue"] == cls_id)]
        t_sub = df[(df["platform"] == "Tokopedia") & (df["label_issue"] == cls_id)]
        tot = len(g_sub) + len(t_sub)
        platform_class_summary.append({
            "class_id": cls_id,
            "issue_name": nc.CLASS_MAPPING[cls_id],
            "division": nc.DIVISION_ROUTING[cls_id],
            "gojek_count": int(len(g_sub)),
            "gojek_avg_rating": round(float(g_sub["rating"].mean()), 2) if len(g_sub) else 0.0,
            "gojek_avg_churn": round(float(g_sub["S_churn"].mean()), 2) if len(g_sub) else 0.0,
            "tokopedia_count": int(len(t_sub)),
            "tokopedia_avg_rating": round(float(t_sub["rating"].mean()), 2) if len(t_sub) else 0.0,
            "tokopedia_avg_churn": round(float(t_sub["S_churn"].mean()), 2) if len(t_sub) else 0.0,
            "total_count": int(tot),
            "proportion_pct": round(tot / len(df) * 100.0, 2),
        })

    churn_zone_summary = {
        "avg_churn_score_pct": round(float(df["S_churn"].mean()), 2),
        "explicit_uninstall_count": int((df["I_lex"] == 1.0).sum()),
        "by_zone": [],
    }
    for z in ["Low Risk (0-34%)", "Moderate At-Risk (35-69%)", "High Churn Risk (70-100%)"]:
        g_z = int(((df["platform"] == "Gojek") & (df["churn_zone"] == z)).sum())
        t_z = int(((df["platform"] == "Tokopedia") & (df["churn_zone"] == z)).sum())
        tot_z = g_z + t_z
        churn_zone_summary["by_zone"].append({
            "zone": z,
            "gojek": g_z,
            "tokopedia": t_z,
            "total": tot_z,
            "pct": round(tot_z / len(df) * 100.0, 2),
        })

    at_risk = df[df["S_churn"] >= 35.0]
    churn_zone_summary["at_risk_total"] = int(len(at_risk))
    churn_zone_summary["triggers"] = {str(k): int(v) for k, v in at_risk["churn_trigger"].value_counts().items()}
    churn_zone_summary["competitors"] = {str(k): int(v) for k, v in at_risk["competitor_signal"].value_counts().items()}

    all_metrics = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_pipeline_seconds": round(time.time() - t_start, 2),
        "stage1_full_corpus_audit": audit_stats,
        "stage2_preprocessing": prep_stats,
        "stage3_supervised_benchmarks": bench_results,
        "stage4_topic_and_version_radar": topic_radar,
        "platform_class_summary": platform_class_summary,
        "churn_zone_summary": churn_zone_summary,
    }
    with open(METRICS_JSON, "w", encoding="utf-8") as f:
        json.dump(all_metrics, f, indent=2, ensure_ascii=False)
    print(f"Saved real reproducible metrics -> {METRICS_JSON}")
    print(f"Total pipeline finished in {all_metrics['total_pipeline_seconds']}s!")


if __name__ == "__main__":
    main()
