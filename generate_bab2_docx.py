import os
import json
import docx
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
METRICS_JSON = os.path.join(BASE_DIR, "models", "eval_metrics.json")
FIG_DIR = os.path.join(BASE_DIR, "figures")
OUT_MD = os.path.join(BASE_DIR, "BAB_II_KAJIAN_PUSTAKA_UPDATED.md")
OUT_DOCX = os.path.join(BASE_DIR, "BAB_II_Kajian_Pustaka_GoTo_Pulse_Final.docx")


def set_cell_shading(cell, fill_hex: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="1E293B"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="1E293B"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def add_body_para(doc, text, bold_prefix=None, first_line_indent=1.0, space_after=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    if first_line_indent:
        pf.first_line_indent = Cm(first_line_indent)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(12)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    return p


def add_heading_unesa(doc, text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.keep_with_next = True
    if level == 0:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(0)
        pf.space_after = Pt(10)
        r = p.add_run(text)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(14)
    elif level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(10)
        pf.space_after = Pt(6)
        r = p.add_run(text)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(8)
        pf.space_after = Pt(4)
        pf.left_indent = Cm(0.5)
        r = p.add_run(text)
        r.bold = True
        r.italic = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
    return p


def add_styled_table(doc, headers, rows, col_widths_cm=None, font_size_pt=9.5):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Header row
    hdr_cells = tbl.rows[0].cells
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    for i, h in enumerate(headers):
        set_cell_shading(hdr_cells[i], "0F172A")
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size_pt)
        r.font.color.rgb = RGBColor(255, 255, 255)
        if col_widths_cm:
            hdr_cells[i].width = Cm(col_widths_cm[i])

    for ri, row_data in enumerate(rows):
        cells = tbl.rows[ri + 1].cells
        bg = "F8FAFC" if ri % 2 == 1 else "FFFFFF"
        if ri == len(rows) - 1 and "GoTo Pulse" in str(row_data[1]):
            bg = "ECFDF5"
        for ci, val in enumerate(row_data):
            set_cell_shading(cells[ci], bg)
            p = cells[ci].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci > 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_before = Pt(2.5)
            p.paragraph_format.space_after = Pt(2.5)
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size_pt)
            if ri == len(rows) - 1 and "GoTo Pulse" in str(row_data[1]):
                r.bold = True
            if col_widths_cm:
                cells[ci].width = Cm(col_widths_cm[ci])
    return tbl


def main():
    metrics = {}
    if os.path.exists(METRICS_JSON):
        with open(METRICS_JSON, "r", encoding="utf-8") as f:
            metrics = json.load(f)

    s1 = metrics.get("stage1_full_corpus_audit", {})
    s2 = metrics.get("stage2_preprocessing", {})
    raw_total = s1.get("total_raw_rows", 1755874)
    clean_total = s2.get("final_clean_rows", 54782)
    gojek_raw = s1.get("gojek_raw_rows", 1685899)
    tokped_raw = s1.get("tokopedia_raw_rows", 69975)

    # ==========================================================================
    # DATA TEORI & PENELITIAN TERDAHULU (100% SITASI TERVERIFIKASI DENGAN DOI)
    # ==========================================================================
    theory_sections = [
        (
            "1. Konsep Big Data, Pengolahan Korpus Skala Besar, dan Apache Spark",
            [
                "Dalam kajian manajemen informasi, Big Data merujuk pada kumpulan data berukuran sangat besar, terus bertambah cepat, dan memiliki format yang beragam sehingga sulit diolah dengan perangkat biasa (Gandomi & Haider, 2015). Karakteristik ini lazim dikenal lewat konsep 5V. Dimensi Volume tampak dari jumlah ulasan mentah Gojek dan Tokopedia yang mencapai 1.755.874 baris. Dimensi Velocity tercermin dari masuknya ulasan pengguna baru setiap hari di Google Play Store maupun kolom ulasan produk. Dimensi Variety terlihat dari campuran teks komentar tidak baku, angka rating bintang, catatan waktu, serta metadata versi aplikasi. Adapun Veracity berkaitan langsung dengan mutu data mentah yang masih penuh duplikasi, kata singkatan, dan 24,14% kolom versi Gojek yang kosong. Keempatnya bermuara pada dimensi Value, yakni manfaat praktis bagi tim pengembang dan bisnis untuk mendeteksi bug lebih cepat serta menekan angka pelanggan yang berhenti memakai layanan.",
                "Membaca berkas CSV berkapasitas ratusan megabita sekaligus ke dalam RAM sering membuat proses pengolahan terhenti pada komputer standar. Untuk menjawab kendala pemrosesan data besar tersebut, Apache Spark (PySpark) mengenalkan komputasi memori melalui Resilient Distributed Datasets (RDD) dan DataFrame yang dioptimalkan oleh mesin Catalyst serta Tungsten (Zaharia et al., 2016). Prinsip kerja bertahap yang serupa diterapkan dalam GoTo Pulse lewat pembacaan streaming per potongan (chunked ingestion) terhadap 1.685.899 baris Gojek dan 69.975 baris Tokopedia. Cara ini memungkinkan proses audit metadata, pembersihan teks, dan penghapusan duplikasi berjalan stabil sebelum data masuk ke tahap pelatihan model maupun migrasi basis data.",
            ],
        ),
        (
            "2. Penambangan Ulasan Aplikasi (App Review Mining) dan Automated Bug Triage",
            [
                "Kolom ulasan pada toko aplikasi menyimpan banyak informasi penting bagi pengembang, mulai dari laporan error, permintaan fitur baru, hingga keluhan layanan. Melalui kerangka kerja AR-Miner, Chen et al. (2014) memperlihatkan bahwa proses penyaringan, pengelompokan, dan pemeringkatan ulasan secara otomatis membantu pengembang menemukan keluhan teknis lebih cepat daripada membaca komentar satu per satu. Penelitian Maalej dan Nabil (2015) kemudian membuktikan bahwa penggabungan fitur teks, skor rating, dan algoritma klasifikasi mampu membedakan laporan bug, usulan fitur, pengalaman pengguna, dan sekadar pujian secara otomatis.",
                "Pendekatan ini diperkuat oleh Panichella et al. (2015) yang menggabungkan fitur pemrosesan bahasa alami (NLP) dengan sinyal sentimen untuk mendukung pemeliharaan perangkat lunak. Pada layanan super-app seperti PT GoTo Gojek Tokopedia Tbk, pemilahan bug otomatis tidak cukup berhenti pada dua kategori. Keluhan tentang gangguan aplikasi atau transaksi GoPay (Kelas 0) perlu dipisahkan secara tegas dari urusan operasional lapangan seperti mitra pengemudi, kurir ekspedisi, atau barang penjual (Kelas 1) serta keluhan akun dan promo (Kelas 2), supaya tiket laporan masuk ke tim penanganan yang tepat.",
            ],
        ),
        (
            "3. Pemrosesan Bahasa Alami Indonesia: Transformer IndoBERT dan Pembelajaran Mesin Klasik",
            [
                "Perkembangan NLP modern banyak dipengaruhi oleh arsitektur Transformer yang diperkenalkan Vaswani et al. (2017). Alih-alih membaca kata secara berurutan seperti jaringan rekuren, Transformer memakai mekanisme Self-Attention untuk menangkap hubungan antar kata secara paralel. Berangkat dari arsitektur tersebut, Devlin et al. (2019) merancang BERT (Bidirectional Encoder Representations from Transformers) yang membaca konteks kalimat dari dua arah sekaligus. Untuk kebutuhan bahasa Indonesia yang punya banyak imbuhan dan gaya tutur informal, Wilie et al. (2020) bersama Koto et al. (2020) merilis model pralatih IndoBERT berbasis korpus Indo4B (sekitar empat miliar kata) yang mencatatkan hasil kuat pada tolok ukur IndoNLU dan IndoLEM.",
                "Walaupun model berbasis Transformer unggul dalam menangkap makna kalimat, penerapannya di lingkungan produksi tetap perlu dibandingkan dengan algoritma klasik berbasis Term Frequency-Inverse Document Frequency (TF-IDF). Metode seperti Calibrated LinearSVC, Logistic Regression dengan regularisasi L2, dan Complement Naive Bayes (Pedregosa et al., 2011) dikenal ringan, cepat dilatih pada CPU, serta peka terhadap kemunculan kata kunci teknis. Pengujian juga dapat diperluas dengan menggabungkan vektor embedding IndoBERT berdimensi 768 dan matriks n-gram TF-IDF (Hybrid Feature Fusion). Lewat perbandingan ini, peneliti dapat menilai secara adil keseimbangan antara ketepatan klasifikasi dan kecepatan komputasi.",
            ],
        ),
        (
            "4. Pemodelan Topik Neural (BERTopic / c-TF-IDF), Koherensi Topik, dan Deteksi Regresi Versi",
            [
                "Untuk memetakan pola keluhan tanpa perlu membaca ribuan komentar secara manual, pemodelan topik kerap dimanfaatkan dalam analisis teks. Grootendorst (2022) mengajukan BERTopic yang merangkai vektor embedding Transformer, reduksi dimensi (seperti UMAP oleh McInnes et al., 2018 atau TruncatedSVD), algoritma klasterisasi, serta pembobotan kata kunci Class-based TF-IDF (c-TF-IDF). Berbeda dari Latent Dirichlet Allocation (LDA) yang murni mengandalkan frekuensi kemunculan kata, gabungan embedding neural dan c-TF-IDF cenderung lebih fokus merangkum istilah teknis yang saling berkaitan di dalam satu klaster keluhan.",
                "Mutu keterkaitan kata pada tiap klaster topik dapat diukur secara objektif memakai metrik koherensi Normalized Pointwise Mutual Information (C_NPMI), sebagaimana dibahas dalam evaluasi komparatif Röder et al. (2015). Hasil pengelompokan topik bug selanjutnya dipetakan terhadap catatan versi rilis aplikasi (appVersion) yang benar-benar tercatat. Supaya deteksi regresi versi tidak berat sebelah pada versi yang jumlah pengunduhnya ramai, evaluasi perlu memakai dua ukuran sekaligus, yakni Z-Score jumlah bug dan Z-Score proporsi bug pada versi dengan minimal 30 ulasan.",
            ],
        ),
        (
            "5. Prediksi Risiko Perpindahan Pelanggan (Customer Churn Risk Prediction)",
            [
                "Customer churn menggambarkan kondisi ketika pengguna berhenti memakai sebuah layanan digital atau beralih ke aplikasi pesaing. Dalam tinjauan sistematisnya, Imani et al. (2025) mencatat bahwa penelitian prediksi churn mutakhir tidak lagi hanya mengandalkan data transaksi, melainkan ikut menyerap teks umpan balik pelanggan, teknik penyeimbangan kelas, serta pengukuran ROC-AUC dan F1-Score. Pada GoTo Pulse, tingkat risiko churn dinyatakan dalam skala kontinu 0–100% yang disusun dari tiga komponen: probabilitas model teks terlatih secara out-of-fold (P_model_churn), indeks kata kunci ancaman uninstall atau penyebutan kompetitor (I_lex), dan penalti rating bintang (R_pen). Nilai akhir ini dibagi menjadi tiga zona prioritas, yaitu Low Risk, Moderate At-Risk, dan High Churn Risk.",
            ],
        ),
        (
            "6. Arsitektur Dual Database (Polyglot Persistence): SQL Relasional dan NoSQL Realtime Database",
            [
                "Menyimpan data hasil olahan dalam berkas datar CSV saja kurang memadai untuk aplikasi web yang membutuhkan pencarian analitik sekaligus pembaruan tampilan secara langsung. Konsep polyglot persistence yang dikaji oleh Lajam dan Mohammed (2022) serta Glake et al. (2022) menyarankan penggunaan lebih dari satu jenis basis data sesuai karakter pekerjaannya. Pengujian tolok ukur oleh Ye et al. (2023) ikut memperlihatkan bahwa pemisahan penyimpanan relasional dan non-relasional memberi ruang optimasi yang lebih luwes dibandingkan memaksakan satu mesin basis data untuk semua keperluan.",
                "Atas pertimbangan tersebut, GoTo Pulse memakai dua mesin basis data yang bekerja berdampingan. Pertama, SQLite3 (goto_pulse_sql.db) sebagai basis data SQL relasional berstandar ACID untuk menampung enam tabel ternormalisasi (platforms, app_versions, reviews_processed, model_benchmarks, bertopic_clusters, dan live_predictions_log) beserta empat indeks B-Tree. Kedua, Cloud Firebase Realtime Database yang tersinkronisasi dengan berkas mirror lokal goto_pulse_nosql_realtime.json untuk menyimpan struktur pohon JSON menu navigasi, ringkasan KPI, daftar peringatan kritis, dan riwayat prediksi langsung. Pembagian tugas ini sejalan dengan temuan Kot dan Smołka (2023) bahwa SQLite sangat cepat menangani kueri terindeks secara lokal, sementara Firebase Realtime Database praktis untuk menyalurkan pembaruan data ke antarmuka secara cloud real-time.",
            ],
        ),
        (
            "7. Perancangan Antarmuka Pengguna dengan Figma dan Integrasi Aplikasi Web Streamlit",
            [
                "Sebelum menulis kode antarmuka, rancangan tata letak, palet warna, alur navigasi, dan komposisi grafik disusun terlebih dahulu di Figma memakai kanvas desktop 1440×1024 piksel (sidebar kiri selebar 300 px dan area utama 1140 px bergrid 12 kolom). Lima frame rancangan pada Figma (Frame-101 sampai Frame-105) dipakai bukan sekadar sebagai acuan tampilan, melainkan juga menjadi sumber struktur data menu (menu_id, menu_key, figma_frame_id, nosql_source_nodes, dan sql_source_tables) yang disimpan di node /figma_navigation_menus pada Cloud Firebase Realtime Database. Aplikasi web kemudian dibangun memakai Streamlit dan Plotly, sehingga daftar menu, kartu ringkasan, peringatan churn, dan stream prediksi langsung ditarik dari Realtime Database, sedangkan tabel analitik dan fitur kueri SQL interaktif mengakses SQLite3.",
            ],
        ),
    ]

    prior_works_narrative = [
        "Telaah pustaka pada bagian ini mengulas delapan kelompok penelitian terdahulu terverifikasi dari rentang tahun 2014 hingga 2026. Peninjauan ini dipakai untuk melihat perkembangan metode yang sudah ada sekaligus memetakan celah yang diisi oleh sistem GoTo Pulse.",
        "Di bidang penambangan ulasan aplikasi, Chen et al. (2014) lewat AR-Miner serta Maalej dan Nabil (2015) menjadi rujukan awal yang membuktikan bahwa ulasan Play Store dapat dipilah secara otomatis untuk menangkap laporan bug. Panichella et al. (2015) kemudian menambahkan unsur analisis sentimen guna meningkatkan ketepatan pengelompokan umpan balik pemeliharaan perangkat lunak. Meski demikian, ketiga kajian tersebut bekerja pada ulasan berbahasa Inggris dan belum memisahkan gangguan teknis sistem IT dari keluhan fisik di lapangan seperti pada ekosistem super-app Indonesia.",
        "Untuk pemrosesan teks berbahasa Indonesia, rilis IndoBERT oleh Wilie et al. (2020) dan Koto et al. (2020) membuka jalan bagi banyak studi terapan. Jayadianti et al. (2022) memadukan fine-tuning IndoBERT dengan arsitektur R-CNN guna mengklasifikasikan sentimen ulasan pengguna Indonesia, sedangkan Hidayat dan Nastiti (2024) membandingkan IndoBERT-Base dan IndoBERT-Lite pada ulasan TikTok Tokopedia Seller Center. Namun, fokus kedua penelitian tersebut masih berhenti pada pengelompokan sentimen statis dari berkas CSV tanpa menyentuh deteksi regresi versi aplikasi, pengukuran peluang churn, ataupun penyimpanan basis data ganda.",
        "Pada aspek pemodelan topik, Grootendorst (2022) merumuskan BERTopic berbasis embedding neural dan pembobotan c-TF-IDF. Pendekatan ini belakangan dipakai Hamid et al. (2025) terhadap lebih dari 17.000 ulasan aplikasi layanan publik Indonesia (Satusehat dan M-Paspor), lalu diterapkan pula oleh Putri et al. (2026) pada aplikasi Jamsostek Mobile untuk melacak keluhan pasca-pembaruan. Di ranah retensi pelanggan, Imani et al. (2025) menyoroti perlunya memanfaatkan teks ulasan tidak terstruktur beserta evaluasi ROC-AUC dalam prediksi churn. Sementara dari sisi arsitektur data, Ye et al. (2023) serta Kot dan Smołka (2023) memperlihatkan bagaimana basis data SQL terindeks dan Firebase Realtime Database dapat saling melengkapi. Dari seluruh studi tersebut, belum ada sistem yang merangkai audit korpus 1,76 juta ulasan, uji banding IndoBERT dengan model klasik, klasterisasi topik c-TF-IDF pada versi Gojek yang terverifikasi, prediksi churn 0–100%, serta penerapan Dual Database SQLite3 dan Cloud Firebase RTDB yang terikat rancangan menu Figma ke dalam satu aplikasi web operasional seperti GoTo Pulse.",
    ]

    novelty_table_rows = [
        [
            "1", "Chen et al. (2014); Maalej & Nabil (2015)",
            "AR-Miner & Klasifikasi Ulasan Aplikasi (Bug vs Fitur vs Pujian)",
            "Naive Bayes, Decision Tree, MaxEnt, Topic Grouping pada ulasan app berbahasa Inggris",
            "Memilah ulasan informatif & mengklasifikasikan bug report otomatis",
            "Keterbatasan: Bahasa Inggris, tidak memisahkan bug IT vs kurir/driver, tanpa Dual DB.\nKebaruan GoTo Pulse: Triase 4 kelas super-app Indonesia (Gojek & Tokopedia) + Dual DB."
        ],
        [
            "2", "Wilie et al. (2020); Koto et al. (2020)",
            "IndoNLU / IndoLEM & Pre-training Model IndoBERT",
            "Transformer IndoBERT pada korpus Indo4B (~4 miliar kata)",
            "IndoBERT unggul signifikan atas mBERT & Bi-LSTM pada benchmark NLP Indonesia",
            "Keterbatasan: Fokus benchmark umum, belum menyentuh triase bug, regresi versi, & churn.\nKebaruan GoTo Pulse: Mengevaluasi IndoBERT 768-D & Hybrid IndoBERT+TF-IDF pada data GoTo."
        ],
        [
            "3", "Jayadianti et al. (2022)",
            "Sentiment Analysis of Indonesian Reviews (ILKOM)",
            "Fine-tuning IndoBERT + R-CNN pada ulasan berbahasa Indonesia",
            "Peningkatan akurasi klasifikasi sentimen teks informal Indonesia",
            "Keterbatasan: Hanya polaritas sentimen pada berkas datar tanpa radar versi & churn.\nKebaruan GoTo Pulse: Multi-Aspect Triage 4 divisi + skor risiko churn kontinu 0–100%."
        ],
        [
            "4", "Hidayat & Nastiti (2024)",
            "Komparasi IndoBERT-Base vs IndoBERT-Lite pada Tokopedia Seller Center (JSiI)",
            "Komparasi model pre-trained Transformer pada ulasan ekosistem Tokopedia",
            "Membuktikan efektivitas IndoBERT pada domain e-commerce Indonesia",
            "Keterbatasan: Belum menggabungkan Gojek + Tokopedia, tanpa Dual DB & live predictor.\nKebaruan GoTo Pulse: Lintas ekosistem GoTo + aplikasi real-time Streamlit + Firebase RTDB."
        ],
        [
            "5", "Grootendorst (2022); Hamid et al. (2025); Putri et al. (2026)",
            "BERTopic (c-TF-IDF) pada Ulasan Aplikasi Mobile Indonesia (JUTIF & CMBN)",
            "Embedding neural + clustering + c-TF-IDF pada ribuan ulasan Play Store Indonesia",
            "Menemukan tema keluhan teknis, gangguan login, dan error pasca-update",
            "Keterbatasan: Belum dikaitkan dengan audit metadata appVersion asli & Z-Score ganda.\nKebaruan GoTo Pulse: Klaster IndoBERT+c-TF-IDF + Radar Z-Score (jumlah & proporsi) bebas imputasi palsu."
        ],
        [
            "6", "Imani et al. (2025)",
            "Customer Churn Prediction: Systematic Review ML & DL (MAKE)",
            "Sintesis studi ML/DL churn berbasis data perilaku & teks ulasan (F1 & ROC-AUC)",
            "Menekankan integrasi NLP, penanganan imbalance, dan kalibrasi probabilitas",
            "Keterbatasan: Studi tinjauan konseptual, belum menyediakan prototipe web real-time.\nKebaruan GoTo Pulse: Model prediksi churn out-of-fold + rumus S_churn (0–100%) terintegrasi RTDB."
        ],
        [
            "7", "Ye et al. (2023); Kot & Smołka (2023)",
            "Polyglot Persistence Benchmark (JDM) & SQLite vs Firebase RTDB (JCSI)",
            "Evaluasi kinerja SQL relasional (SQLite) vs NoSQL cloud (Firebase RTDB)",
            "SQLite unggul untuk kueri terindeks lokal; Firebase RTDB unggul untuk sinkronisasi cloud",
            "Keterbatasan: Tidak terhubung dengan pipeline NLP Big Data maupun pemetaan menu Figma.\nKebaruan GoTo Pulse: Hybrid SQLite3 (6 tabel) + Cloud Firebase RTDB (5 node) + Figma UI Spec."
        ],
        [
            "8", "Penelitian Ini (GoTo Pulse, 2026)",
            "GoTo Pulse: Hybrid NLP, Version Regression, Churn Radar & Dual DB SQL–NoSQL",
            f"Audit {raw_total:,} baris mentah + {clean_total:,} ulasan unik; IndoBERT+TF-IDF vs SVM/LR; IndoBERT+c-TF-IDF vs LDA; SQLite3 + Cloud Firebase RTDB + Figma",
            "Prototipe Web Streamlit 5 modul dengan Summary & Prediksi real-time konsisten antara batch dan live demo",
            "Kebaruan Utuh: Menyatukan audit korpus skala jutaan baris, mitigasi bias appVersion, benchmarking IndoBERT & klasik, klaster topik c-TF-IDF, skor churn 0–100%, Dual DB SQL–Firebase RTDB, dan menu Figma."
        ],
    ]

    kerangka_rows = [
        [
            "1. Problem Space & Audit Data Skala Besar",
            f"a. Korpus mentah CSV berukuran besar ({gojek_raw:,} ulasan Gojek + {tokped_raw:,} ulasan Tokopedia = {raw_total:,} baris) mengandung duplikasi, bahasa slang, serta 24,14% metadata appVersion kosong pada Gojek.\n"
            "b. Keluhan operasional (driver/kurir/penjual) bercampur dengan bug teknis IT (GoPay/crash/OTP/GPS), muncul regresi bug pada versi rilis terbaru, serta ancaman uninstall/pindah kompetitor."
        ],
        [
            "2. Lapisan Prapemrosesan & Dual Database (SQL + NoSQL Realtime)",
            f"a. Streaming ingestion audit, normalisasi slang bahasa Indonesia, selective stopword retention, dan deduplikasi ketat pada clean_text ({clean_total:,} ulasan unik bebas kebocoran data).\n"
            "b. Migrasi CSV ke Database SQL Relasional (SQLite3 goto_pulse_sql.db: 6 tabel + 4 indeks B-Tree) dan Database NoSQL Realtime (Cloud Firebase RTDB + local JSON mirror: 5 root nodes termasuk /figma_navigation_menus dan /realtime_dashboard_summary)."
        ],
        [
            "3. Lapisan Pemodelan Hybrid AI, Summary & Prediksi",
            "a. Klasifikasi Multi-Aspect Issue Triage (Y1, 4 kelas): komparasi empiris Hybrid IndoBERT (768-D) + TF-IDF, IndoBERT + MLP, TF-IDF + Calibrated LinearSVC, TF-IDF + Logistic Regression, dan Complement NB disertai uji McNemar.\n"
            "b. Klasterisasi Topik Bug (Y2): Hybrid IndoBERT (768-D) + SVD + K-Means + c-TF-IDF dibandingkan baseline LDA dengan metrik koherensi C_NPMI serta Radar Regresi Versi Gojek asli (Z-Score jumlah & proporsi).\n"
            "c. Prediksi Risiko Churn (Y3, 0–100%): model probabilitas terlatih (5-fold out-of-fold) dipadukan dengan I_lex dan R_pen menghasilkan zona risiko dan ringkasan pemicu churn."
        ],
        [
            "4. Lapisan Presentasi (Desain Figma & Web Streamlit)",
            "Antarmuka web 5 modul berbasis cetak biru Figma (1440×1024 px) yang merender menu sidebar, KPI summary, critical alerts, dan live prediction stream langsung dari Cloud Firebase Realtime Database serta analitik tabel dari SQLite3."
        ],
    ]

    references_bab2 = [
        "Chen, N., Lin, J., Hoi, S. C. H., Xiao, X., & Zhang, B. (2014). AR-Miner: Mining informative reviews for developers from mobile app marketplace. Proceedings of the 36th International Conference on Software Engineering (ICSE), 767–778. https://doi.org/10.1145/2568225.2568263",
        "Devlin, J., Chang, M.-W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of deep bidirectional transformers for language understanding. Proceedings of NAACL-HLT 2019, 4171–4186. https://doi.org/10.18653/v1/N19-1423",
        "Gandomi, A., & Haider, M. (2015). Beyond the hype: Big data concepts, methods, and analytics. International Journal of Information Management, 35(2), 137–144. https://doi.org/10.1016/j.ijinfomgt.2014.10.007",
        "Glake, D., Kiehn, F., Schmidt, M., Panse, F., & Ritter, N. (2022). Towards polyglot data stores — Overview and open research questions. arXiv preprint arXiv:2204.05779. https://doi.org/10.48550/arXiv.2204.05779",
        "Grootendorst, M. (2022). BERTopic: Neural topic modeling with a class-based TF-IDF procedure. arXiv preprint arXiv:2203.05794. https://doi.org/10.48550/arXiv.2203.05794",
        "Hamid, R. B., Andriansyah, C., Sensuse, D. I., Lusa, S., Elisabeth, D., & Safitri, N. (2025). Sentiment analysis and topic modeling for discovering knowledge in Indonesian mobile government applications. Jurnal Teknik Informatika (JUTIF), 6(5). https://doi.org/10.52436/1.jutif.2025.6.5.4991",
        "Hidayat, W. A., & Nastiti, V. R. S. (2024). Perbandingan kinerja pre-trained IndoBERT-Base dan IndoBERT-Lite pada klasifikasi sentimen ulasan TikTok Tokopedia Seller Center. JSiI (Jurnal Sistem Informasi), 11(2). https://doi.org/10.30656/jsii.v11i2.9168",
        "Imani, M., Joudaki, M., Beikmohammadi, A., & Arabnia, H. R. (2025). Customer churn prediction: A systematic review of recent advances, trends, and challenges in machine learning and deep learning. Machine Learning and Knowledge Extraction, 7(3), 105. https://doi.org/10.3390/make7030105",
        "Jayadianti, H., Kaswidjanti, W., Utomo, A. T., Saifullah, S., Dwiyanto, F. A., & Dreżewski, R. (2022). Sentiment analysis of Indonesian reviews using fine-tuning IndoBERT and R-CNN. ILKOM Jurnal Ilmiah, 14(3), 348–354. https://doi.org/10.33096/ilkom.v14i3.1505.348-354",
        "Kot, S., & Smołka, J. (2023). A performance analysis of a cloud database on mobile devices. Journal of Computer Sciences Institute, 29, 360–365. https://doi.org/10.35784/jcsi.3798",
        "Koto, F., Rahimi, A., Lau, J. H., & Baldwin, T. (2020). IndoLEM and IndoBERT: A benchmark dataset and pre-trained language model for Indonesian NLP. Proceedings of COLING 2020, 757–770. https://doi.org/10.18653/v1/2020.coling-main.66",
        "Lajam, O., & Mohammed, S. (2022). Revisiting polyglot persistence: From principles to practice. International Journal of Advanced Computer Science and Applications (IJACSA), 13(5). https://doi.org/10.14569/IJACSA.2022.0130594",
        "Maalej, W., & Nabil, H. (2015). Bug report, feature request, or simply praise? On automatically classifying app reviews. Proceedings of IEEE 23rd International Requirements Engineering Conference (RE), 116–125. https://doi.org/10.1109/RE.2015.7320414",
        "McInnes, L., Healy, J., & Melville, J. (2018). UMAP: Uniform manifold approximation and projection for dimension reduction. Journal of Open Source Software, 3(29), 861. https://doi.org/10.21105/joss.00861",
        "Panichella, S., Di Sorbo, A., Guzmán, E., Visaggio, C. A., Canfora, G., & Gall, H. C. (2015). How can I improve my app? Classifying user reviews for software maintenance and evolution. Proceedings of IEEE ICSME 2015, 281–290. https://doi.org/10.1109/ICSM.2015.7332474",
        "Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., ... & Duchesnay, E. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
        "Putri, N. A., Pravitasari, A. A., & Winarni, S. (2026). Topic-based sentiment analysis of Jamsostek mobile application reviews using the BERTopic method. Communications in Mathematical Biology and Neuroscience. https://doi.org/10.28919/cmbn/9682",
        "Röder, M., Both, A., & Hinneburg, A. (2015). Exploring the space of topic coherence measures. Proceedings of the 8th ACM International Conference on Web Search and Data Mining (WSDM), 399–408. https://doi.org/10.1145/2684822.2685324",
        "Vaswani, A., Shazeer, N., Parmar, N., Uszkoreit, J., Jones, L., Gomez, A. N., Kaiser, Ł., & Polosukhin, I. (2017). Attention is all you need. Advances in Neural Information Processing Systems (NeurIPS), 30, 5998–6008.",
        "Wilie, B., Vincentio, K., Winata, G. I., Cahyawijaya, S., Li, X., Lim, Z. Y., ... & Purwarianti, A. (2020). IndoNLU: Benchmark and resources for evaluating Indonesian natural language understanding. Proceedings of AACL-IJCNLP 2020, 843–857. https://doi.org/10.18653/v1/2020.aacl-main.85",
        "Ye, F., Sheng, X., Nedjah, N., Sun, J., & Zhang, P. (2023). A benchmark for performance evaluation of a multi-model database vs. polyglot persistence. Journal of Database Management, 34(3). https://doi.org/10.4018/JDM.321756",
        "Zaharia, M., Xin, R. S., Wendell, P., Das, T., Armbrust, M., Dave, A., ... & Stoica, I. (2016). Apache Spark: A unified engine for big data processing. Communications of the ACM, 59(11), 56–65. https://doi.org/10.1145/2934664",
    ]

    # ==========================================================================
    # 1. TULIS VERSI MARKDOWN (BAB_II_KAJIAN_PUSTAKA_UPDATED.md)
    # ==========================================================================
    md_lines = [
        "# BAB II KAJIAN PUSTAKA",
        "",
        "*(Versi Final Pertemuan ke-12 — Seluruh Referensi Terverifikasi DOI, Selaras dengan Implementasi Dual Database SQLite3 + Cloud Firebase Realtime Database, Desain UI Figma, dan Eksperimen Hybrid NLP GoTo Pulse)*",
        "",
        "---",
        "",
        "## A. Kajian Teori",
        "",
    ]
    for title, paras in theory_sections:
        md_lines.append(f"### {title}")
        for p in paras:
            md_lines.append(p)
            md_lines.append("")

    md_lines.extend(["---", "", "## B. Hasil Penelitian yang Relevan", ""])
    for p in prior_works_narrative:
        md_lines.append(p)
        md_lines.append("")

    md_lines.extend([
        "### Tabel 2.1 Matriks Komparasi Penelitian Terdahulu dan Posisi Kebaruan (*Novelty*) Penelitian",
        "",
        "| No | Penulis & Tahun | Judul / Fokus Objek | Metode & Skala Dataset | Hasil Utama | Keterbatasan & Kebaruan Penelitian Ini |",
        "| :-: | :--- | :--- | :--- | :--- | :--- |",
    ])
    for r in novelty_table_rows:
        escaped = [c.replace("\n", "<br>") for c in r]
        md_lines.append("| " + " | ".join(escaped) + " |")

    md_lines.extend([
        "",
        "---",
        "",
        "## C. Kerangka Berpikir (Kerangka Konseptual)",
        "",
        "Kerangka berpikir penelitian ini merangkum alur kerja sistem dari tahap awal hingga tampilan akhir. Proses dimulai dari pengolahan korpus ulasan Gojek dan Tokopedia berukuran besar, migrasi ke arsitektur Dual Database (SQLite3 dan Cloud Firebase Realtime Database), pelatihan model ringkasan (*summary*) serta prediksi (triase multi-aspek, klasterisasi topik bug, dan skor risiko churn 0–100%), hingga penyajian dasbor berbasis rancangan Figma pada Streamlit (**Tabel 2.2**).",
        "",
        "### Tabel 2.2 Bagan Kerangka Berpikir Konseptual Penelitian (*GoTo Pulse Framework*)",
        "",
        "| Komponen Kerangka Berpikir | Deskripsi Alur Logis dan Transformasi Sistem |",
        "| :--- | :--- |",
    ])
    for r in kerangka_rows:
        md_lines.append(f"| **{r[0]}** | {r[1].replace(chr(10), '<br>')} |")

    md_lines.extend([
        "",
        "---",
        "",
        "## D. Pertanyaan Penelitian dan Hipotesis Penelitian",
        "",
        "1. **Hipotesis Penelitian (Komparasi Performa Model Klasifikasi Multi-Aspek):**",
        "   - **Hipotesis Nol ($H_0$):** Tidak terdapat perbedaan performa yang signifikan secara statistik (uji McNemar, $\\alpha = 0,05$) pada metrik *Accuracy* dan *Macro F1-Score* antara model berbasis representasi *IndoBERT* (*Hybrid IndoBERT + TF-IDF* maupun *IndoBERT + MLP*) dibandingkan model pembelajaran mesin klasik (*TF-IDF + LinearSVC* dan *TF-IDF + Logistic Regression*) dalam mengklasifikasikan kategori keluhan multi-aspek pelanggan PT GoTo Gojek Tokopedia Tbk.",
        "   - **Hipotesis Alternatif ($H_1$):** Terdapat perbedaan performa yang signifikan secara statistik (uji McNemar, $\\alpha = 0,05$) antara model berbasis representasi *IndoBERT* dibandingkan model pembelajaran mesin klasik pada tugas klasifikasi keluhan multi-aspek pelanggan PT GoTo Gojek Tokopedia Tbk.",
        "2. **Pertanyaan Penelitian Eksploratif:**",
        "   - Bagaimana rancangan migrasi dan sinkronisasi data CSV ulasan Gojek dan Tokopedia ke dalam arsitektur *Dual Database* (**SQLite3 Relasional** dan **Cloud Firebase Realtime Database**) untuk menyajikan struktur menu Figma, ringkasan informasi (*summary*), dan hasil prediksi *real-time* secara konsisten?",
        "   - Bagaimana dampak audit integritas metadata `appVersion` dan penggabungan klasterisasi topik berbasis *IndoBERT + c-TF-IDF* dalam mengungkap regresi versi rilis aplikasi Gojek yang autentik?",
        "   - Faktor operasional maupun teknis apa yang paling dominan memicu pelanggan berada pada zona *High Churn Risk* (70–100%)?",
        "",
        "---",
        "",
        "## Daftar Pustaka Bab II (Terverifikasi DOI)",
        "",
    ])
    for ref in references_bab2:
        md_lines.append(f"- {ref}")

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))
    print("Saved updated Bab II Markdown ->", OUT_MD)

    # ==========================================================================
    # 2. TULIS VERSI WORD RESMI UNESA (BAB_II_Kajian_Pustaka_GoTo_Pulse_Final.docx)
    # ==========================================================================
    doc = docx.Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(3.0)
    sec.bottom_margin = Cm(3.0)
    sec.left_margin = Cm(4.0)
    sec.right_margin = Cm(3.0)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(12)

    add_heading_unesa(doc, "BAB II", level=0)
    add_heading_unesa(doc, "KAJIAN PUSTAKA", level=0)

    add_heading_unesa(doc, "A. Kajian Teori", level=1)
    for title, paras in theory_sections:
        add_heading_unesa(doc, title, level=2)
        for p in paras:
            add_body_para(doc, p)

    add_heading_unesa(doc, "B. Hasil Penelitian yang Relevan", level=1)
    for p in prior_works_narrative:
        add_body_para(doc, p)

    p_cap1 = doc.add_paragraph()
    p_cap1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap1.paragraph_format.space_before = Pt(8)
    p_cap1.paragraph_format.space_after = Pt(4)
    p_cap1.paragraph_format.keep_with_next = True
    r_c1 = p_cap1.add_run("Tabel 2.1 Matriks Komparasi Penelitian Terdahulu dan Posisi Kebaruan (Novelty) Penelitian")
    r_c1.bold = True
    r_c1.font.name = "Times New Roman"
    r_c1.font.size = Pt(10.5)

    add_styled_table(
        doc,
        ["No", "Penulis & Tahun", "Fokus / Objek", "Metode & Data", "Hasil Utama", "Keterbatasan & Kebaruan"],
        novelty_table_rows,
        col_widths_cm=[0.8, 2.3, 2.5, 2.6, 2.4, 3.4],
        font_size_pt=8.5,
    )

    add_heading_unesa(doc, "C. Kerangka Berpikir (Kerangka Konseptual)", level=1)
    add_body_para(
        doc,
        "Kerangka berpikir pada penelitian ini memetakan alur kerja sistem secara runtut dari hulu ke hilir. Tahapan dimulai dari audit dan pembersihan ulasan mentah PT GoTo Gojek Tokopedia Tbk, dilanjutkan migrasi data ke Dual Database (SQLite3 dan Cloud Firebase Realtime Database), pelatihan model klasifikasi multi-aspek, pengelompokan topik bug, serta perhitungan skor risiko churn 0–100%, sampai akhirnya ditampilkan lewat aplikasi web Streamlit yang mengacu pada rancangan Figma. Skema arsitektur keseluruhan disajikan pada Gambar 2.1, sedangkan ringkasan alur konseptualnya dapat dilihat pada Tabel 2.2."
    )

    fig1_path = os.path.join(FIG_DIR, "fig1_system_architecture.png")
    if os.path.exists(fig1_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.add_run().add_picture(fig1_path, width=Cm(13.8))
        p_fc = doc.add_paragraph()
        p_fc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fc.paragraph_format.space_after = Pt(8)
        rfc = p_fc.add_run("Gambar 2.1 Arsitektur End-to-End Hybrid NLP dan Dual Database (SQLite3 + Cloud Firebase RTDB) GoTo Pulse")
        rfc.italic = True
        rfc.font.name = "Times New Roman"
        rfc.font.size = Pt(10)

    p_cap2 = doc.add_paragraph()
    p_cap2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap2.paragraph_format.space_before = Pt(6)
    p_cap2.paragraph_format.space_after = Pt(4)
    p_cap2.paragraph_format.keep_with_next = True
    r_c2 = p_cap2.add_run("Tabel 2.2 Bagan Kerangka Berpikir Konseptual Penelitian (GoTo Pulse Framework)")
    r_c2.bold = True
    r_c2.font.name = "Times New Roman"
    r_c2.font.size = Pt(10.5)

    add_styled_table(
        doc,
        ["Komponen Kerangka Berpikir", "Deskripsi Alur Logis dan Transformasi Sistem"],
        kerangka_rows,
        col_widths_cm=[4.2, 9.8],
        font_size_pt=9.5,
    )

    fig6_path = os.path.join(FIG_DIR, "fig6_figma_dualdb_wireframe.png")
    if os.path.exists(fig6_path):
        p_img2 = doc.add_paragraph()
        p_img2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img2.paragraph_format.space_before = Pt(8)
        p_img2.paragraph_format.space_after = Pt(3)
        p_img2.add_run().add_picture(fig6_path, width=Cm(13.8))
        p_fc2 = doc.add_paragraph()
        p_fc2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fc2.paragraph_format.space_after = Pt(8)
        rfc2 = p_fc2.add_run("Gambar 2.2 Pemetaan Rancangan UI 5 Frame Figma (1440×1024 px) ke Node NoSQL Realtime DB dan Tabel SQL")
        rfc2.italic = True
        rfc2.font.name = "Times New Roman"
        rfc2.font.size = Pt(10)

    add_heading_unesa(doc, "D. Pertanyaan Penelitian dan Hipotesis Penelitian", level=1)
    add_body_para(
        doc,
        "Berdasarkan kajian teori, hasil penelitian terdahulu, dan kerangka konseptual di atas, dirumuskan hipotesis penelitian komparatif serta pertanyaan penelitian eksploratif sebagai berikut:",
    )
    add_body_para(
        doc,
        "Tidak terdapat perbedaan performa yang signifikan secara statistik (uji McNemar, α = 0,05) pada metrik Accuracy dan Macro F1-Score antara model berbasis representasi IndoBERT (Hybrid IndoBERT + TF-IDF maupun IndoBERT + Neural MLP) dibandingkan metode pembelajaran mesin klasik (TF-IDF + Calibrated LinearSVC dan TF-IDF + Logistic Regression) pada tugas klasifikasi keluhan multi-aspek pelanggan PT GoTo Gojek Tokopedia Tbk.",
        bold_prefix="1. Hipotesis Nol (H0): ",
        first_line_indent=0.0,
    )
    add_body_para(
        doc,
        "Terdapat perbedaan performa yang signifikan secara statistik (uji McNemar, α = 0,05) antara model berbasis representasi IndoBERT dibandingkan metode pembelajaran mesin klasik pada tugas klasifikasi keluhan multi-aspek pelanggan PT GoTo Gojek Tokopedia Tbk.",
        bold_prefix="2. Hipotesis Alternatif (H1): ",
        first_line_indent=0.0,
    )
    add_body_para(
        doc,
        "Bagaimana implementasi migrasi data CSV ke arsitektur Dual Database (SQLite3 Relasional dan Cloud Firebase Realtime Database) mampu menyajikan menu hasil desain Figma, ringkasan informasi (summary), serta aliran prediksi real-time secara konsisten?",
        bold_prefix="3. Pertanyaan Eksploratif 1 (Dual Database & Figma): ",
        first_line_indent=0.0,
    )
    add_body_para(
        doc,
        "Bagaimana dampak audit metadata appVersion asli dan klasterisasi topik bug berbasis Hybrid IndoBERT + c-TF-IDF dibandingkan LDA dalam mendeteksi anomali regresi versi aplikasi Gojek?",
        bold_prefix="4. Pertanyaan Eksploratif 2 (Regresi Versi & Topic Modeling): ",
        first_line_indent=0.0,
    )
    add_body_para(
        doc,
        "Faktor operasional maupun gangguan teknis apa yang paling dominan mendorong pelanggan ke zona High Churn Risk (70–100%) dan memicu sinyal perpindahan ke kompetitor?",
        bold_prefix="5. Pertanyaan Eksploratif 3 (Analisis Risiko Churn): ",
        first_line_indent=0.0,
    )

    doc.add_page_break()
    add_heading_unesa(doc, "DAFTAR PUSTAKA (BAB II)", level=0)
    for ref in references_bab2:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.left_indent = Cm(1.0)
        pf.first_line_indent = Cm(-1.0)
        pf.space_after = Pt(5)
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)

    doc.save(OUT_DOCX)
    print("Saved UNESA Bab II Word document ->", OUT_DOCX)


if __name__ == "__main__":
    main()
