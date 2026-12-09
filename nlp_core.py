import re
import numpy as np

# ==============================================================================
# SHARED NLP CORE — SINGLE SOURCE OF TRUTH (GOTO PULSE)
# Dipakai konsisten oleh train_pipeline.py, database_manager.py, dan app.py
# ==============================================================================

SLANG_DICT = {
    "fc": "force close",
    "ojol": "driver",
    "drv": "driver",
    "drivernya": "driver",
    "kurirnya": "kurir",
    "uninstal": "uninstall",
    "uninstl": "uninstall",
    "apus": "uninstall",
    "hapus": "uninstall",
    "gk": "tidak",
    "ga": "tidak",
    "gak": "tidak",
    "tdk": "tidak",
    "enggak": "tidak",
    "nggak": "tidak",
    "ngga": "tidak",
    "gabisa": "tidak bisa",
    "gbs": "tidak bisa",
    "bgt": "banget",
    "bgtt": "banget",
    "lemot": "lambat",
    "lelet": "lambat",
    "ngelag": "lambat",
    "lag": "lambat",
    "error": "gagal",
    "eror": "gagal",
    "nyangkut": "gagal",
    "kepotong": "terpotong",
    "kpotong": "terpotong",
    "ilang": "hilang",
    "apk": "aplikasi",
    "app": "aplikasi",
    "apps": "aplikasi",
    "updet": "update",
    "apdet": "update",
    "yg": "yang",
    "dgn": "dengan",
    "utk": "untuk",
    "krn": "karena",
    "karna": "karena",
    "udh": "sudah",
    "sdh": "sudah",
    "blm": "belum",
    "tp": "tetapi",
    "tpi": "tetapi",
    "sy": "saya",
    "gw": "saya",
    "gue": "saya",
    "pake": "pakai",
    "kalo": "kalau",
    "kl": "kalau",
    "klu": "kalau",
    "sm": "sama",
    "dr": "dari",
    "jd": "jadi",
    "jgn": "jangan",
    "bkn": "bukan",
    "ongkirnya": "ongkir",
    "notif": "notifikasi",
    "ads": "iklan",
    "ngebug": "bug",
    "parahhh": "parah",
    "bgtu": "begitu",
    "knp": "kenapa",
    "gimana": "bagaimana",
    "gmn": "bagaimana",
    "brg": "barang",
    "hrg": "harga",
    "csnya": "cs",
    "sellernya": "seller",
}

STOPWORDS_UMUM = {
    "yang", "dan", "di", "ke", "dari", "ini", "itu", "pada",
    "untuk", "dengan", "adalah", "saya", "aku", "nya", "sih",
    "dong", "deh", "kok", "ya", "aja", "saja", "lah"
}

KATA_NEGASI_PENTING = {
    "tidak", "bukan", "jangan", "gagal", "hilang", "mental",
    "potong", "terpotong", "pindah", "uninstall", "force", "close",
    "bug", "crash", "blank", "otp", "gps", "lambat"
}

STOPWORDS_FINAL = STOPWORDS_UMUM - KATA_NEGASI_PENTING

CLASS_MAPPING = {
    0: "Kelas 0: Bug Teknis IT & Pembayaran (GoPay/Crash/OTP/GPS)",
    1: "Kelas 1: Operasional Lapangan (Mitra Driver/Kurir Logistik/Penjual)",
    2: "Kelas 2: Akun, Promo & Kebijakan Layanan",
    3: "Kelas 3: Apresiasi Positif / Normal",
}

CLASS_SHORT_LABELS = [
    "Kelas 0 (Bug IT)",
    "Kelas 1 (Operasional)",
    "Kelas 2 (Akun/Promo)",
    "Kelas 3 (Positif)",
]

DIVISION_ROUTING = {
    0: "Divisi IT Engineering, Payment & QA System",
    1: "Divisi Field Operations, Mitra Driver & Kurir Logistik",
    2: "Divisi Marketing, Promo & Customer Policy",
    3: "Customer Retention & Appreciation Archive (Tidak Perlu Tiket Bug)",
}

UNKNOWN_VERSION_LABEL = "Unknown / Tidak Tercatat"
TOKOPEDIA_NA_VERSION_LABEL = "N/A (Ulasan Produk)"


def normalize_indonesian_text(text: str):
    """Normalisasi teks ulasan bahasa Indonesia: case folding, regex cleaning, slang mapping, selective stopword."""
    if not isinstance(text, str):
        return "", []
    text = text.lower()
    text = re.sub(r"http\S+|www\S+|@\w+|#\w+|<.*?>", " ", text)
    text = re.sub(r"[^a-z\s]", " ", text)
    text = re.sub(r"(.)\1{2,}", r"\1", text)
    tokens = []
    replaced_pairs = []
    for word in text.split():
        if word in SLANG_DICT:
            mapped = SLANG_DICT[word]
            replaced_pairs.append(f"{word} -> {mapped}")
            for sub_w in mapped.split():
                if sub_w not in STOPWORDS_FINAL and len(sub_w) > 1:
                    tokens.append(sub_w)
        else:
            if word not in STOPWORDS_FINAL and len(word) > 1:
                tokens.append(word)
    return " ".join(tokens), replaced_pairs


def match_any_keyword(text: str, keywords: list) -> bool:
    for kw in keywords:
        if " " in kw:
            if kw in text:
                return True
        else:
            if re.search(r"\b" + re.escape(kw) + r"\b", text):
                return True
    return False


CRITICAL_IT_BUGS = [
    "force close", "crash", "mental", "blank", "gagal login",
    "otp", "saldo terpotong", "saldo kepotong", "potong saldo", "motong saldo",
    "bug aplikasi", "error sistem", "sistem error",
]

IT_KEYWORDS = [
    "bug", "force close", "crash", "blank screen", "layar blank", "layar putih",
    "layar hitam", "terpental", "keluar sendiri", "fc", "freeze", "hang", "stuck",
    "otp", "login akun", "gagal login", "tidak bisa login", "gabisa login", "gak bisa login",
    "tidak bisa masuk", "gabisa masuk", "gak bisa masuk", "gagal masuk",
    "tidak bisa buka", "gabisa buka", "gak bisa buka", "gagal buka",
    "gopay", "saldo terpotong", "saldo kepotong", "uang terpotong", "potong saldo",
    "motong saldo", "saldo hilang", "uang hilang", "qris", "topup", "top up",
    "pulsa", "gopulsa", "beli pulsa", "isi pulsa", "metode pembayaran",
    "gagal bayar", "tidak bisa bayar", "gagal transfer", "transfer gagal",
    "gps", "maps", "titik jemput", "peta ngaco", "titik maps", "akurasi gps",
    "server error", "server down", "gangguan server", "error sistem", "sistem error",
    "aplikasi error", "aplikasi gagal", "aplikasi lambat", "loading lama", "muter terus",
    "update versi", "versi baru error", "gagal update", "tidak bisa update",
    "gagal download", "tidak bisa download",
    "tombol x", "tanda x", "tidak bisa diklik", "tidak bisa dipencet", "tombol macet",
]

PROMO_POLICY_KEYWORDS = [
    "promo", "voucher", "diskon", "cashback", "mahal", "biaya admin", "biaya aplikasi",
    "biaya jasa", "ongkir mahal", "tarif mahal", "poin", "kupon",
    "kebijakan", "aturan", "akun diblokir", "suspend", "banned", "blokir akun",
    "iklan", "ads", "pop up", "popup", "banner iklan", "clickbait", "iklan mengganggu",
    "kebanyakan iklan", "iklan spam", "iklan judi", "iklan terus", "durasi iklan",
    "notifikasi", "notif", "spam notifikasi", "notifikasi promo", "notif mengganggu",
    "cs", "customer service", "chat cs", "ngadu ke cs", "bot cs", "bantuan cs", "telepon cs",
]

FIELD_KEYWORDS = [
    "driver", "pengemudi", "ojol", "abang ojol", "kurir", "paket", "pengiriman", "ekspedisi",
    "antar", "jemput", "kasar", "cancel", "batal", "nyasar", "driver cancel", "batal order",
    "penjual", "seller", "toko", "barang", "produk", "rusak", "pecah", "cacat",
    "palsu", "kemasan", "packing", "packaging", "dus", "kardus", "bubble", "ukuran",
    "warna", "pesanan", "orderan", "daging", "makanan", "baut", "kotor", "tumpah",
    "basi", "exp", "kadaluarsa", "ketinggalan", "retur", "tukar", "kualitas",
    "baterai", "lampu", "kabel", "charge", "colokan", "conek", "konek", "suara",
    "baju", "sepatu", "celana", "kain", "bahan", "jahitan", "bau", "wangi", "ongkir",
    "resto", "restoran", "porsi",
]


def classify_issue_rule(clean_text: str, rating: int, platform: str = "Gojek", raw_text: str = "") -> int:
    """Rule-assisted weak supervision untuk anotasi 4 kelas Multi-Aspect Issue Triage (Y1)."""
    t = (str(clean_text) + " " + str(raw_text)).lower()

    if rating >= 4 and not match_any_keyword(t, CRITICAL_IT_BUGS):
        return 3

    it_kws = IT_KEYWORDS
    if platform == "Gojek" and any(k in t for k in ["mental", "keluar sendiri", "fc", "force close"]):
        return 0

    if match_any_keyword(t, it_kws):
        return 0

    if match_any_keyword(t, PROMO_POLICY_KEYWORDS):
        return 2

    if match_any_keyword(t, FIELD_KEYWORDS):
        return 1

    if rating >= 4:
        return 3
    elif match_any_keyword(t, ["aplikasi", "apk", "sistem", "fitur", "update", "versi", "layar"]):
        return 0
    elif match_any_keyword(t, ["layanan", "pelayanan", "harga", "aturan", "penipu", "rugi"]):
        return 2
    return 1


def compute_lexical_index(clean_text: str) -> float:
    """Indeks pemicu leksikal ancaman eksplisit uninstall/kompetitor (I_lex)."""
    t = str(clean_text).lower()
    if any(k in t for k in [
        "uninstall", "hapus aplikasi", "kapok", "pindah", "grab", "shopee", "maxim", "tiktok"
    ]):
        return 1.0
    elif any(k in t for k in [
        "kecewa", "parah", "buruk", "jelek", "rugi", "terus", "selalu", "capek", "kesal"
    ]):
        return 0.5
    return 0.0


def compute_churn_score(p_churn: float, i_lex: float, rating: int) -> tuple:
    """
    Rumus terpadu Customer Churn Risk Score (0-100%):
        S_churn = min(100, round((0.60 * P_model_churn + 0.25 * I_lex + 0.15 * R_pen) * 100, 2))
    """
    r_pen = (5.0 - float(rating)) / 4.0
    s_churn = min(100.0, round((0.60 * float(p_churn) + 0.25 * float(i_lex) + 0.15 * r_pen) * 100.0, 2))
    if s_churn >= 70.0:
        zone = "High Churn Risk (70-100%)"
        urgency = "KRITIS / HIGH CHURN RISK (Prioritas Eskalasi < 1 Jam)"
    elif s_churn >= 35.0:
        zone = "Moderate At-Risk (35-69%)"
        urgency = "SEDANG / MODERATE AT-RISK (Tindak Lanjut < 24 Jam)"
    else:
        zone = "Low Risk (0-34%)"
        urgency = "RENDAH / LOW RISK (Pemantauan Rutin)"
    return round(r_pen, 4), s_churn, zone, urgency


def extract_churn_trigger_reason(clean_text: str) -> str:
    t = str(clean_text).lower()
    if any(k in t for k in ["gopay", "saldo", "terpotong", "topup", "qris"]):
        return "Insiden Saldo GoPay Terpotong / Gagal Bayar"
    elif any(k in t for k in ["force close", "mental", "blank", "crash", "update"]):
        return "Regresi Bug Force Close / Blank Screen Pasca-Update"
    elif any(k in t for k in ["otp", "login", "blokir", "akun"]):
        return "Kegagalan Login OTP & Akses Akun"
    elif any(k in t for k in ["kurir", "paket", "pengiriman", "ekspedisi", "lama"]):
        return "Keterlambatan Ekspedisi Kurir & Paket Nyangkut"
    elif any(k in t for k in ["driver", "pengemudi", "cancel", "batal", "gps"]):
        return "Pembatalan Order Mitra Driver & Masalah Titik GPS"
    elif any(k in t for k in ["mahal", "ongkir", "biaya", "promo", "voucher"]):
        return "Kenaikan Biaya Layanan / Ongkir & Ketiadaan Promo"
    elif any(k in t for k in ["iklan", "ads", "popup", "notifikasi", "spam"]):
        return "Intensitas Iklan & Notifikasi Spam Mengganggu"
    elif any(k in t for k in [
        "barang", "produk", "seller", "penjual", "kualitas", "rusak", "pecah",
        "cacat", "palsu", "kemasan", "packing", "dus", "kardus", "ukuran",
        "daging", "makanan", "basi", "kotor", "retur", "tukar", "tidak berfungsi", "mati"
    ]):
        return "Ketidaksesuaian Kualitas Barang / Penjual Tokopedia"
    return "Ketidakpuasan Layanan Umum"


def extract_competitor_mention(clean_text: str) -> str:
    t = str(clean_text).lower()
    if "grab" in t:
        return "Pindah ke Grab"
    elif "shopee" in t:
        return "Pindah ke Shopee"
    elif "maxim" in t:
        return "Pindah ke Maxim"
    elif "tiktok" in t:
        return "Pindah ke TikTok Shop"
    elif "uninstall" in t or "hapus" in t or "kapok" in t:
        return "Ancaman Uninstall Eksplisit"
    return "Keluhan Frustrasi Berulang (Implisit)"
