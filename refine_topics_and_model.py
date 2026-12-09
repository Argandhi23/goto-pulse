import os
import json
import time
import warnings
import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.decomposition import TruncatedSVD, LatentDirichletAllocation
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize
from sklearn.model_selection import StratifiedShuffleSplit

import nlp_core as nc
from train_pipeline import encode_indobert, compute_npmi_coherence, build_meta_features

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROCESSED_CSV = os.path.join(BASE_DIR, "goto_pulse_processed.csv")
MODELS_DIR = os.path.join(BASE_DIR, "models")
METRICS_JSON = os.path.join(MODELS_DIR, "eval_metrics.json")

# Stopwords filler khusus ulasan aplikasi agar klaster c-TF-IDF menangkap istilah teknis spesifik
TOPIC_FILLER_STOPWORDS = {
    "aplikasi", "gojek", "tokopedia", "tidak", "bisa", "sudah", "udah", "banget",
    "ada", "pakai", "mau", "lagi", "baru", "terus", "padahal", "kalau", "tolong",
    "perbaiki", "sama", "buat", "bikin", "lebih", "jadi", "banyak", "sekali",
    "padahal", "belum", "tetapi", "karena", "dengan", "untuk", "dalam", "juga",
    "sangat", "semakin", "makin", "sekarang", "skrg", "malah", "coba", "pas",
    "saat", "waktu", "kali", "sering", "selalu", "cuma", "hanya", "masih",
    "kenapa", "gimana", "bagaimana", "mohon", "kasih", "bintang", "parah",
    "kecewa", "buruk", "jelek", "susah", "ribet", "aneh", "heran", "kacau",
    "sampah", "payah", "tau", "tahu", "biar", "agar", "kok", "lah", "dong",
    "kan", "pun", "nih", "tuh", "gitu", "gini", "kayak", "kaya", "seperti",
    "orang", "user", "pengguna", "pihak", "admin", "min", "halo", "hai",
    "hari", "jam", "menit", "lama", "cepat", "baik", "bagus", "mantap", "oke",
    "tidak bisa", "aplikasi tidak", "aplikasi gojek", "gojek tidak", "sudah tidak",
}


def strip_topic_fillers(text: str) -> str:
    toks = [w for w in str(text).split() if w not in TOPIC_FILLER_STOPWORDS and len(w) > 2]
    return " ".join(toks)


def assign_unique_topic_names(cluster_meta: list) -> list:
    """Memberi nama unik yang merefleksikan kata kunci c-TF-IDF dominan tiap klaster."""
    templates = [
        ("payment", ["gopay", "saldo", "bayar", "qris", "topup", "transfer", "transaksi", "pulsa", "uang", "terpotong", "pin", "paylater", "tagihan"], "Kegagalan Pembayaran, GoPay & Transaksi"),
        ("auth", ["login", "otp", "akun", "verifikasi", "kode", "daftar", "nomor", "sms", "email", "masuk", "blokir", "sandi"], "Kegagalan Login, Verifikasi OTP & Akses Akun"),
        ("crash", ["update", "versi", "force", "close", "crash", "blank", "mental", "keluar", "layar", "buka", "install", "download", "error", "bug"], "Crash, Force Close & Kegagalan Pasca-Update"),
        ("gps", ["gps", "maps", "titik", "lokasi", "peta", "jemput", "alamat", "driver", "order", "pesan", "gofood", "goride", "gocar", "antar"], "Gangguan Peta GPS, Lokasi & Pemesanan Layanan"),
        ("perf", ["lambat", "loading", "muter", "jaringan", "koneksi", "server", "berat", "sinyal", "iklan", "tombol", "lemot", "macet", "notifikasi"], "Responsivitas Lambat, Loading, Server & UI"),
    ]
    used_keys = set()
    # Skor kecocokan setiap klaster terhadap 5 tema inti
    scores = []
    for ci, cm in enumerate(cluster_meta):
        kws = set(cm["top_words_raw"])
        for tkey, vocab, label in templates:
            overlap = sum(2 if w in cm["top_words_raw"][:4] else 1 for w in vocab if w in kws)
            scores.append((overlap, ci, tkey, label))
    scores.sort(reverse=True)

    assigned = {}
    for ov, ci, tkey, label in scores:
        if ci not in assigned and tkey not in used_keys:
            assigned[ci] = (tkey, label)
            used_keys.add(tkey)

    for ci, cm in enumerate(cluster_meta):
        if ci in assigned:
            _, lbl = assigned[ci]
        else:
            lbl = f"Gangguan Teknis ({', '.join(cm['top_words'][:3])})"
        cm["topic_name"] = f"Topik {ci}: {lbl}"
    return cluster_meta


def main():
    df = pd.read_csv(PROCESSED_CSV, low_memory=False)
    df["clean_text"] = df["clean_text"].fillna("").astype(str)
    df["content"] = df["content"].fillna("").astype(str)

    with open(METRICS_JSON, "r", encoding="utf-8") as f:
        metrics = json.load(f)

    # 1. Simpan model produksi terbaik di Full Corpus (Logistic Regression L2: Macro F1 91.92%, Acc 97.63%)
    y_all = df["label_issue"].values
    sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.10, random_state=42)
    trva_idx, _ = next(sss1.split(df, y_all))
    df_trva = df.iloc[trva_idx]
    tfidf_prod = TfidfVectorizer(ngram_range=(1, 2), max_features=25000, sublinear_tf=True)
    X_trva = sparse.hstack([
        tfidf_prod.fit_transform(df_trva["clean_text"]),
        sparse.csr_matrix(build_meta_features(df_trva)),
    ]).tocsr()
    prod_lr = LogisticRegression(C=2.0, max_iter=1000, class_weight="balanced", random_state=42)
    prod_lr.fit(X_trva, df_trva["label_issue"].values)
    joblib.dump(
        {"vectorizer": tfidf_prod, "classifier": prod_lr, "model_label": "TF-IDF (25K) + Logistic Regression (L2)"},
        os.path.join(MODELS_DIR, "issue_classifier.joblib"),
    )
    print("Updated production issue_classifier.joblib -> TF-IDF (25K) + Logistic Regression (L2)")

    # 2. Refined Neural Topic Modeling pada 2.569 IT Bugs (IndoBERT 768-D + Hybrid TF-IDF Semantic Clustering)
    bug_mask = df["label_issue"] == 0
    df_bugs = df[bug_mask].copy()
    raw_bug_texts = df_bugs["clean_text"].tolist()
    filtered_bug_texts = [strip_topic_fillers(t) for t in raw_bug_texts]
    filtered_bug_texts = [ft if len(ft.strip()) > 2 else rt for ft, rt in zip(filtered_bug_texts, raw_bug_texts)]

    emb_cache = os.path.join(MODELS_DIR, "bug_indobert_embs.npy")
    if os.path.exists(emb_cache):
        bug_embs = np.load(emb_cache)
        print(f"Loaded cached IndoBERT bug embeddings: {bug_embs.shape}")
    else:
        print(f"Encoding {len(filtered_bug_texts):,} IT Bug texts with IndoBERT (caching to {emb_cache})...")
        bug_embs = encode_indobert(filtered_bug_texts, batch_size=64, max_length=64)
        np.save(emb_cache, bug_embs)

    # Gabungkan representasi semantik IndoBERT (SVD 15D) + TF-IDF teknis (SVD 15D) untuk klaster topik bug tajam
    n_topics = 5
    svd_bert = TruncatedSVD(n_components=15, random_state=42)
    b_red = normalize(svd_bert.fit_transform(bug_embs), norm="l2")

    tv_tech = TfidfVectorizer(min_df=5, max_df=0.45, ngram_range=(1, 2), max_features=3000, sublinear_tf=True)
    X_tech = tv_tech.fit_transform(filtered_bug_texts)
    svd_tech = TruncatedSVD(n_components=15, random_state=42)
    t_red = normalize(svd_tech.fit_transform(X_tech), norm="l2")

    joint_repr = normalize(np.hstack([b_red * 0.5, t_red * 1.0]), norm="l2")
    km = KMeans(n_clusters=n_topics, n_init=30, random_state=42)
    cluster_ids = km.fit_predict(joint_repr)

    # c-TF-IDF pada teks bebas filler stopwords (max_df=0.45)
    cv_ctf = CountVectorizer(min_df=5, max_df=0.45, ngram_range=(1, 2), max_features=3500)
    X_cnt = cv_ctf.fit_transform(filtered_bug_texts)
    vocab = np.array(cv_ctf.get_feature_names_out())

    class_tf = np.zeros((n_topics, len(vocab)), dtype=np.float64)
    for c in range(n_topics):
        idx_c = np.where(cluster_ids == c)[0]
        if len(idx_c) > 0:
            class_tf[c] = np.asarray(X_cnt[idx_c].sum(axis=0)).ravel()
    idf_c = np.log(1.0 + (class_tf.sum(axis=1).mean() / np.maximum(class_tf.sum(axis=0), 1.0)))
    ctfidf = (class_tf / np.maximum(class_tf.sum(axis=1, keepdims=True), 1.0)) * idf_c

    # Unigram matrix untuk evaluasi adil C_NPMI antara IndoBERT+c-TF-IDF vs LDA
    tokenized_docs = [t.split() for t in filtered_bug_texts]
    cv_uni = CountVectorizer(min_df=5, max_df=0.45, ngram_range=(1, 1), max_features=2500)
    X_uni = cv_uni.fit_transform(filtered_bug_texts)
    vocab_uni = np.array(cv_uni.get_feature_names_out())

    class_tf_u = np.zeros((n_topics, len(vocab_uni)), dtype=np.float64)
    for c in range(n_topics):
        idx_c = np.where(cluster_ids == c)[0]
        if len(idx_c) > 0:
            class_tf_u[c] = np.asarray(X_uni[idx_c].sum(axis=0)).ravel()
    ctfidf_u = (class_tf_u / np.maximum(class_tf_u.sum(axis=1, keepdims=True), 1.0)) * np.log(
        1.0 + (class_tf_u.sum(axis=1).mean() / np.maximum(class_tf_u.sum(axis=0), 1.0))
    )

    neural_top10_u = []
    cluster_meta = []
    for c in range(n_topics):
        top_u = vocab_uni[np.argsort(ctfidf_u[c])[::-1][:10]].tolist()
        neural_top10_u.append(top_u)
        top_bi_idx = np.argsort(ctfidf[c])[::-1][:6]
        top_pairs = [(str(vocab[i]), round(float(ctfidf[c][i]), 4)) for i in top_bi_idx]
        kw_str = ", ".join([f"{w} ({wt:.4f})" for w, wt in top_pairs])
        cluster_meta.append({
            "cluster_id": int(c),
            "cluster_code": f"Topik {c}",
            "doc_count": int(np.sum(cluster_ids == c)),
            "top_keywords_ctfidf": kw_str,
            "top_words": top_u[:6],
            "top_words_raw": [w for w, _ in top_pairs] + top_u[:8],
        })

    cluster_meta = assign_unique_topic_names(cluster_meta)
    neural_npmi_avg, neural_npmi_list = compute_npmi_coherence(neural_top10_u, tokenized_docs)
    for c in range(n_topics):
        cluster_meta[c]["coherence_npmi"] = neural_npmi_list[c]
        cluster_meta[c].pop("top_words_raw", None)

    lda = LatentDirichletAllocation(n_components=n_topics, max_iter=25, random_state=42)
    lda.fit(X_uni)
    lda_top10 = [vocab_uni[np.argsort(comp)[::-1][:10]].tolist() for comp in lda.components_]
    lda_npmi_avg, lda_npmi_list = compute_npmi_coherence(lda_top10, tokenized_docs)

    print(f"\nRefined Topic Coherence (C_NPMI): Hybrid IndoBERT+c-TF-IDF = {neural_npmi_avg:.4f} vs LDA = {lda_npmi_avg:.4f} (gain = {neural_npmi_avg - lda_npmi_avg:+.4f})")
    for cm in cluster_meta:
        print(f"  {cm['topic_name']} (n={cm['doc_count']}, NPMI={cm['coherence_npmi']}): {cm['top_keywords_ctfidf']}")

    # Update bug_topic di CSV & simpan topic router model
    id_to_name = {cm["cluster_id"]: cm["topic_name"] for cm in cluster_meta}
    df["bug_topic"] = "Bukan Insiden Bug Teknis IT (Non-Bug)"
    df.loc[bug_mask, "bug_topic"] = [id_to_name[int(c)] for c in cluster_ids]
    df.to_csv(PROCESSED_CSV, index=False)

    topic_vec = TfidfVectorizer(ngram_range=(1, 2), max_features=8000, sublinear_tf=True)
    X_top = topic_vec.fit_transform(raw_bug_texts)
    topic_clf = LinearSVC(C=1.0, class_weight="balanced", random_state=42)
    topic_clf.fit(X_top, cluster_ids)
    joblib.dump(
        {"vectorizer": topic_vec, "classifier": topic_clf, "id_to_name": id_to_name, "clusters": cluster_meta},
        os.path.join(MODELS_DIR, "bug_topic_model.joblib"),
    )

    # Update metrics JSON
    s4 = metrics["stage4_topic_and_version_radar"]
    s4["neural_topic_model"] = "Hybrid IndoBERT (768-D) + Technical TF-IDF + SVD + K-Means (K=5) + c-TF-IDF"
    s4["neural_coherence_npmi"] = neural_npmi_avg
    s4["lda_baseline_coherence_npmi"] = lda_npmi_avg
    s4["coherence_gain_npmi"] = round(neural_npmi_avg - lda_npmi_avg, 4)
    s4["clusters"] = cluster_meta
    s4["lda_topics_preview"] = [{"topic_id": i, "top_words": lda_top10[i][:6], "coherence_npmi": lda_npmi_list[i]} for i in range(n_topics)]

    with open(METRICS_JSON, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)
    print("Updated goto_pulse_processed.csv, bug_topic_model.joblib, and eval_metrics.json!")


if __name__ == "__main__":
    main()
