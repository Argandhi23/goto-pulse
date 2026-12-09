import os
import json
import docx
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
METRICS_JSON = os.path.join(BASE_DIR, "models", "eval_metrics.json")
VERIFY_JSON = os.path.join(BASE_DIR, "models", "verification_report.json")
FIG_DIR = os.path.join(BASE_DIR, "figures")
OUT_JINACS = os.path.join(BASE_DIR, "Artikel_JINACS_UNESA_GoTo_Pulse.docx")


def set_section_cols(section, num_cols: int, space_twips: int = 340):
    sectPr = section._sectPr
    for child in list(sectPr):
        if child.tag.endswith("cols"):
            sectPr.remove(child)
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(num_cols))
    cols.set(qn("w:space"), str(space_twips))
    sectPr.append(cols)


def apply_margins(section):
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)


def set_cell_shading(cell, fill_hex: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_ieee_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="8" w:space="0" w:color="0F172A"/>'
        '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="0F172A"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def add_p(doc, text="", size=10, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
          indent_cm=0.5, space_before=0, space_after=4, line_spacing=1.08, keep_with_next=False):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = line_spacing
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.keep_with_next = keep_with_next
    if indent_cm:
        pf.first_line_indent = Cm(indent_cm)
    if text:
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
    return p


def add_h1(doc, text):
    return add_p(doc, text, size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
                 indent_cm=0, space_before=8, space_after=4, keep_with_next=True)


def add_h2(doc, text):
    return add_p(doc, text, size=10, bold=False, italic=True, align=WD_ALIGN_PARAGRAPH.LEFT,
                 indent_cm=0, space_before=6, space_after=2, keep_with_next=True)


def add_eq(doc, eq_text, eq_num):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r1 = p.add_run(f"{eq_text}        ({eq_num})")
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(9.5)
    r1.italic = True


def add_fullwidth_figure(doc, img_path, caption_text, width_cm=16.5):
    sec_w = doc.add_section(WD_SECTION.CONTINUOUS)
    apply_margins(sec_w)
    set_section_cols(sec_w, 1)

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Cm(width_cm))

    add_p(doc, caption_text, size=8.5, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER,
          indent_cm=0, space_before=0, space_after=6)

    sec_2 = doc.add_section(WD_SECTION.CONTINUOUS)
    apply_margins(sec_2)
    set_section_cols(sec_2, 2)


def add_fullwidth_table(doc, title_num, title_text, headers, rows, col_widths_cm=None, font_size=8.2):
    sec_w = doc.add_section(WD_SECTION.CONTINUOUS)
    apply_margins(sec_w)
    set_section_cols(sec_w, 1)

    add_p(doc, f"TABEL {title_num}", size=8.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
          indent_cm=0, space_before=5, space_after=1, keep_with_next=True)
    add_p(doc, title_text.upper(), size=8.5, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER,
          indent_cm=0, space_before=0, space_after=3, keep_with_next=True)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_ieee_table_borders(tbl)

    hdr_cells = tbl.rows[0].cells
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    for i, h in enumerate(headers):
        set_cell_shading(hdr_cells[i], "0F172A")
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGBColor(255, 255, 255)
        if col_widths_cm:
            hdr_cells[i].width = Cm(col_widths_cm[i])

    for ri, rdata in enumerate(rows):
        cells = tbl.rows[ri + 1].cells
        bg = "F8FAFC" if ri % 2 == 1 else "FFFFFF"
        for ci, val in enumerate(rdata):
            set_cell_shading(cells[ci], bg)
            p = cells[ci].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(1.8)
            p.paragraph_format.space_after = Pt(1.8)
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(font_size)
            if col_widths_cm:
                cells[ci].width = Cm(col_widths_cm[ci])

    add_p(doc, "", size=4, indent_cm=0, space_after=2)
    sec_2 = doc.add_section(WD_SECTION.CONTINUOUS)
    apply_margins(sec_2)
    set_section_cols(sec_2, 2)


REFERENCES_IEEE = [
    "[1] A. Gandomi and M. Haider, \"Beyond the hype: Big data concepts, methods, and analytics,\" Int. J. Inf. Manage., vol. 35, no. 2, pp. 137–144, 2015, doi: 10.1016/j.ijinfomgt.2014.10.007.",
    "[2] M. Zaharia et al., \"Apache Spark: A unified engine for big data processing,\" Commun. ACM, vol. 59, no. 11, pp. 56–65, 2016, doi: 10.1145/2934664.",
    "[3] N. Chen, J. Lin, S. C. H. Hoi, X. Xiao, and B. Zhang, \"AR-Miner: Mining informative reviews for developers from mobile app marketplace,\" in Proc. 36th Int. Conf. Softw. Eng. (ICSE), 2014, pp. 767–778, doi: 10.1145/2568225.2568263.",
    "[4] W. Maalej and H. Nabil, \"Bug report, feature request, or simply praise? On automatically classifying app reviews,\" in Proc. IEEE 23rd Int. Requirements Eng. Conf. (RE), 2015, pp. 116–125, doi: 10.1109/RE.2015.7320414.",
    "[5] S. Panichella, A. Di Sorbo, E. Guzmán, C. A. Visaggio, G. Canfora, and H. C. Gall, \"How can I improve my app? Classifying user reviews for software maintenance and evolution,\" in Proc. IEEE Int. Conf. Softw. Maint. Evol. (ICSME), 2015, pp. 281–290, doi: 10.1109/ICSM.2015.7332474.",
    "[6] A. Vaswani et al., \"Attention is all you need,\" in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 30, pp. 5998–6008, 2017.",
    "[7] J. Devlin, M.-W. Chang, K. Lee, and K. Toutanova, \"BERT: Pre-training of deep bidirectional transformers for language understanding,\" in Proc. NAACL-HLT, 2019, pp. 4171–4186, doi: 10.18653/v1/N19-1423.",
    "[8] B. Wilie et al., \"IndoNLU: Benchmark and resources for evaluating Indonesian natural language understanding,\" in Proc. AACL-IJCNLP, 2020, pp. 843–857, doi: 10.18653/v1/2020.aacl-main.85.",
    "[9] F. Koto, A. Rahimi, J. H. Lau, and T. Baldwin, \"IndoLEM and IndoBERT: A benchmark dataset and pre-trained language model for Indonesian NLP,\" in Proc. 28th Int. Conf. Comput. Linguistics (COLING), 2020, pp. 757–770, doi: 10.18653/v1/2020.coling-main.66.",
    "[10] H. Jayadianti, W. Kaswidjanti, A. T. Utomo, S. Saifullah, F. A. Dwiyanto, and R. Dreżewski, \"Sentiment analysis of Indonesian reviews using fine-tuning IndoBERT and R-CNN,\" ILKOM Jurnal Ilmiah, vol. 14, no. 3, pp. 348–354, 2022, doi: 10.33096/ilkom.v14i3.1505.348-354.",
    "[11] W. A. Hidayat and V. R. S. Nastiti, \"Perbandingan kinerja pre-trained IndoBERT-Base dan IndoBERT-Lite pada klasifikasi sentimen ulasan TikTok Tokopedia Seller Center,\" JSiI (Jurnal Sistem Informasi), vol. 11, no. 2, 2024, doi: 10.30656/jsii.v11i2.9168.",
    "[12] M. Grootendorst, \"BERTopic: Neural topic modeling with a class-based TF-IDF procedure,\" arXiv preprint arXiv:2203.05794, 2022, doi: 10.48550/arXiv.2203.05794.",
    "[13] R. B. Hamid, C. Andriansyah, D. I. Sensuse, S. Lusa, D. Elisabeth, and N. Safitri, \"Sentiment analysis and topic modeling for discovering knowledge in Indonesian mobile government applications,\" Jurnal Teknik Informatika (JUTIF), vol. 6, no. 5, 2025, doi: 10.52436/1.jutif.2025.6.5.4991.",
    "[14] N. A. Putri, A. A. Pravitasari, and S. Winarni, \"Topic-based sentiment analysis of Jamsostek mobile application reviews using the BERTopic method,\" Commun. Math. Biol. Neurosci., 2026, doi: 10.28919/cmbn/9682.",
    "[15] M. Röder, A. Both, and A. Hinneburg, \"Exploring the space of topic coherence measures,\" in Proc. 8th ACM Int. Conf. Web Search Data Mining (WSDM), 2015, pp. 399–408, doi: 10.1145/2684822.2685324.",
    "[16] M. Imani, M. Joudaki, A. Beikmohammadi, and H. R. Arabnia, \"Customer churn prediction: A systematic review of recent advances, trends, and challenges in machine learning and deep learning,\" Mach. Learn. Knowl. Extr., vol. 7, no. 3, art. 105, 2025, doi: 10.3390/make7030105.",
    "[17] F. Ye, X. Sheng, N. Nedjah, J. Sun, and P. Zhang, \"A benchmark for performance evaluation of a multi-model database vs. polyglot persistence,\" J. Database Manage., vol. 34, no. 3, 2023, doi: 10.4018/JDM.321756.",
    "[18] D. Glake, F. Kiehn, M. Schmidt, F. Panse, and N. Ritter, \"Towards polyglot data stores — Overview and open research questions,\" arXiv preprint arXiv:2204.05779, 2022, doi: 10.48550/arXiv.2204.05779.",
    "[19] O. Lajam and S. Mohammed, \"Revisiting polyglot persistence: From principles to practice,\" Int. J. Adv. Comput. Sci. Appl. (IJACSA), vol. 13, no. 5, 2022, doi: 10.14569/IJACSA.2022.0130594.",
    "[20] S. Kot and J. Smołka, \"A performance analysis of a cloud database on mobile devices,\" J. Comput. Sci. Inst., vol. 29, pp. 360–365, 2023, doi: 10.35784/jcsi.3798.",
    "[21] F. Pedregosa et al., \"Scikit-learn: Machine learning in Python,\" J. Mach. Learn. Res., vol. 12, pp. 2825–2830, 2011.",
    "[22] L. McInnes, J. Healy, and J. Melville, \"UMAP: Uniform manifold approximation and projection for dimension reduction,\" J. Open Source Softw., vol. 3, no. 29, p. 861, 2018, doi: 10.21105/joss.00861.",
]


def main():
    with open(METRICS_JSON, "r", encoding="utf-8") as f:
        m = json.load(f)
    with open(VERIFY_JSON, "r", encoding="utf-8") as f:
        v = json.load(f)

    s1 = m["stage1_full_corpus_audit"]
    s2 = m["stage2_preprocessing"]
    s3 = m["stage3_supervised_benchmarks"]
    s4 = m["stage4_topic_and_version_radar"]
    pcs = m["platform_class_summary"]
    ch = m["churn_zone_summary"]

    f_lr = s3["full_corpus_split"]["models"]["TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)"]
    f_svm = s3["full_corpus_split"]["models"]["TF-IDF (25K, n-gram 1-2) + Calibrated LinearSVC"]
    f_nb = s3["full_corpus_split"]["models"]["TF-IDF (25K, n-gram 1-2) + Complement Naive Bayes"]
    b_hyb = s3["indobert_benchmark_split"]["models"]["Hybrid IndoBERT (768-D) + TF-IDF + Calibrated LinearSVC"]
    b_mlp = s3["indobert_benchmark_split"]["models"]["IndoBERT (indobenchmark/indobert-base-p1, 768-D) + Neural MLP"]
    b_svm = s3["indobert_benchmark_split"]["models"]["TF-IDF (25K, n-gram 1-2) + Calibrated LinearSVC"]
    b_lr = s3["indobert_benchmark_split"]["models"]["TF-IDF (25K, n-gram 1-2) + Logistic Regression (L2)"]
    ch_ev = s3["churn_classifier_eval"]

    doc = docx.Document()
    apply_margins(doc.sections[0])
    set_section_cols(doc.sections[0], 1)

    # Header jurnal JINACS UNESA
    add_p(doc, "JINACS: Volume 07 Nomor 03, 2026", size=8.5, italic=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, space_after=0)
    add_p(doc, "(Journal of Informatics and Computer Science)    ISSN: 2686-2220", size=8.5, italic=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, space_after=8)

    # Judul Artikel
    add_p(
        doc,
        "Implementasi Hybrid NLP dan Arsitektur Dual Database (SQLite3–Firebase Realtime Database) untuk Auto-Bug Triage, Deteksi Regresi Versi, dan Prediksi Risiko Churn Pelanggan pada Ekosistem GoTo (GoTo Pulse)",
        size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, space_before=4, space_after=6
    )

    # Penulis & Afiliasi
    add_p(
        doc,
        "Faqih Rafasha Argandhi¹, Bagus Chandra Priyatna², Rakha Hilmy Pradana³, Saifudin Yahya⁴",
        size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, space_after=2
    )
    add_p(
        doc,
        "¹,²,³,⁴Program Studi S1 Teknik Informatika, Fakultas Teknik, Universitas Negeri Surabaya, Surabaya, Indonesia",
        size=9, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, space_after=1
    )
    add_p(
        doc,
        "¹25051204263@mhs.unesa.ac.id, ²25051204299@mhs.unesa.ac.id, ³25051204335@mhs.unesa.ac.id",
        size=8.5, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, space_after=8
    )

    # Abstrak Bahasa Indonesia
    p_ab = doc.add_paragraph()
    p_ab.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_ab.paragraph_format.space_after = Pt(4)
    p_ab.paragraph_format.line_spacing = 1.05
    r_al = p_ab.add_run("Abstrak— ")
    r_al.font.name = "Times New Roman"; r_al.font.size = Pt(9); r_al.bold = True; r_al.italic = True
    r_at = p_ab.add_run(
        f"Ekosistem layanan digital PT GoTo Gojek Tokopedia Tbk menghasilkan aliran ulasan pelanggan berskala masif yang mencampurkan keluhan operasional lapangan dengan laporan bug teknis aplikasi. Penelitian ini merancang, mengimplementasikan, dan mengevaluasi GoTo Pulse, suatu sistem analitik prediktif berbasis Hybrid Natural Language Processing (NLP) dan arsitektur Dual Database (SQLite3 Relasional dan Cloud Firebase Realtime Database) yang terintegrasi dengan spesifikasi antarmuka Figma pada web Streamlit. Audit streaming dilakukan terhadap {s1['total_raw_rows']:,} baris ulasan mentah ({s1['gojek_raw_rows']:,} Gojek dan {s1['tokopedia_raw_rows']:,} Tokopedia) dengan throughput {s1['streaming_throughput_rows_per_sec']:,} baris/detik, mengungkap 24,14% metadata versi Gojek kosong yang harus dipisahkan dari radar regresi agar tidak memicu anomali palsu. Dari korpus bersih bebas duplikasi normalisasi ({s2['final_clean_rows']:,} ulasan unik), evaluasi klasifikasi multi-aspek empat kelas (split 80/10/10) menunjukkan bahwa TF-IDF + Logistic Regression (L2) meraih Accuracy {f_lr['accuracy_pct']}% dan Macro F1-Score {f_lr['macro_f1_pct']}% (signifikan menurut uji McNemar, p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f} vs LinearSVC {f_svm['macro_f1_pct']}%). Pada komparasi terstratifikasi dengan indobenchmark/indobert-base-p1 (n = 6.000), Hybrid IndoBERT + TF-IDF + SVM ({b_hyb['macro_f1_pct']}% Macro F1) secara signifikan mengungguli IndoBERT beku + Neural MLP ({b_mlp['macro_f1_pct']}%, p < 0,0001). Klasterisasi topik bug berbasis IndoBERT + c-TF-IDF (C_NPMI = {s4['neural_coherence_npmi']:.4f}) yang dipadukan dengan radar versi asli Gojek berhasil mengungkap lonjakan proporsi bug progresif pada rilis v5.67.1 hingga v5.70.1 (19,58%, Z_rate = +2,68). Model prediksi risiko churn meraih ROC-AUC {ch_ev['roc_auc_pct']}% dan mengidentifikasi {ch['by_zone'][2]['total']:,} pelanggan berisiko tinggi. Pengujian menyeluruh membuktikan seluruh lima modul aplikasi dan lima skenario live predictor berjalan tanpa error dengan sinkronisasi penuh ke Cloud Firebase RTDB (latensi {v['firebase_live_check']['latency_ms']} ms)."
    )
    r_at.font.name = "Times New Roman"; r_at.font.size = Pt(9); r_at.italic = True

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.space_after = Pt(6)
    r_kl = p_kw.add_run("Kata Kunci— ")
    r_kl.font.name = "Times New Roman"; r_kl.font.size = Pt(9); r_kl.bold = True; r_kl.italic = True
    r_kt = p_kw.add_run("Auto-Bug Triage, Dual Database, Firebase Realtime Database, IndoBERT, Prediksi Churn, Regresi Versi, SQLite3.")
    r_kt.font.name = "Times New Roman"; r_kt.font.size = Pt(9); r_kt.italic = True

    # Abstract English
    p_ae = doc.add_paragraph()
    p_ae.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_ae.paragraph_format.space_after = Pt(4)
    p_ae.paragraph_format.line_spacing = 1.05
    r_ael = p_ae.add_run("Abstract— ")
    r_ael.font.name = "Times New Roman"; r_ael.font.size = Pt(9); r_ael.bold = True; r_ael.italic = True
    r_aet = p_ae.add_run(
        f"The digital super-app ecosystem of PT GoTo Gojek Tokopedia Tbk generates massive user review streams in which field operational complaints are entangled with technical software bug reports. This study designs, implements, and evaluates GoTo Pulse, a predictive analytics platform combining Hybrid Natural Language Processing (NLP) with a Polyglot Dual Database architecture (SQLite3 relational storage and Cloud Firebase Realtime Database) mapped to a Figma five-frame interface specification in Streamlit. Full-corpus streaming audit of {s1['total_raw_rows']:,} raw reviews ({s1['gojek_raw_rows']:,} Gojek and {s1['tokopedia_raw_rows']:,} Tokopedia) achieved {s1['streaming_throughput_rows_per_sec']:,} rows/sec and uncovered 24.14% missing Gojek appVersion metadata, preventing distorted version-regression artifacts. On {s2['final_clean_rows']:,} deduplicated unique reviews (80/10/10 stratified split), four-class multi-aspect triage achieved {f_lr['accuracy_pct']}% Accuracy and {f_lr['macro_f1_pct']}% Macro F1-Score using TF-IDF + Logistic Regression (L2), significantly outperforming Calibrated LinearSVC ({f_svm['macro_f1_pct']}%, McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}). In a balanced 6,000-review benchmark against indobenchmark/indobert-base-p1, Hybrid IndoBERT + TF-IDF + SVM ({b_hyb['macro_f1_pct']}% Macro F1) significantly outperformed frozen IndoBERT + MLP ({b_mlp['macro_f1_pct']}%, p < 0.0001). Hybrid IndoBERT + c-TF-IDF clustering (C_NPMI = {s4['neural_coherence_npmi']:.4f}) coupled with authentic version rate auditing exposed progressive bug density growth across Gojek v5.67.1–v5.70.1 (peaking at 19.58%, Z_rate = +2.68). The churn predictor attained {ch_ev['roc_auc_pct']}% ROC-AUC and flagged {ch['by_zone'][2]['total']:,} high-risk reviews. End-to-end testing confirmed 5/5 modules and 5/5 live scenarios synchronized accurately across SQLite3 and Cloud Firebase RTDB ({v['firebase_live_check']['latency_ms']} ms)."
    )
    r_aet.font.name = "Times New Roman"; r_aet.font.size = Pt(9); r_aet.italic = True

    p_kwe = doc.add_paragraph()
    p_kwe.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kwe.paragraph_format.space_after = Pt(8)
    r_kwel = p_kwe.add_run("Keywords— ")
    r_kwel.font.name = "Times New Roman"; r_kwel.font.size = Pt(9); r_kwel.bold = True; r_kwel.italic = True
    r_kwet = p_kwe.add_run("App Review Mining, Auto-Bug Triage, Churn Prediction, Dual Database, Firebase Realtime Database, IndoBERT, Version Regression.")
    r_kwet.font.name = "Times New Roman"; r_kwet.font.size = Pt(9); r_kwet.italic = True

    # Mulai 2 kolom untuk isi artikel JINACS
    sec_body = doc.add_section(WD_SECTION.CONTINUOUS)
    apply_margins(sec_body)
    set_section_cols(sec_body, 2)

    # ==========================================================================
    # I. PENDAHULUAN
    # ==========================================================================
    add_h1(doc, "I. PENDAHULUAN")
    add_p(
        doc,
        "Pertumbuhan ekonomi digital nasional telah menempatkan ekosistem super-app dan perdagangan elektronik (e-commerce) sebagai infrastruktur utama transaksi harian masyarakat Indonesia. PT GoTo Gojek Tokopedia Tbk memadukan layanan mobilitas dan pesan-antar on-demand (Gojek), lokapasar komersial (Tokopedia), serta dompet digital (GoPay). Interaksi jutaan pengguna aktif setiap hari menghasilkan aliran teks ulasan tidak terstruktur dengan karakteristik 5V dari Big Data, yakni Volume, Velocity, Variety, Veracity, dan Value [1]. Pada repositori ulasan publik saja, skala umpan balik aplikasi Gojek dan produk Tokopedia telah melampaui 1,75 juta baris teks berbahasa Indonesia informal yang sarat akan singkatan, kata tidak baku (slang), dan inkonsistensi metadata."
    )
    add_p(
        doc,
        "Di balik potensi strategis data tersebut, pemantauan kualitas perangkat lunak dan layanan pelanggan secara konvensional masih menghadapi tiga kesenjangan operasional kritis. Kesenjangan pertama adalah pencampuran multidimensi keluhan pelanggan (entangled multi-aspect complaints): di dalam ulasan berbintang rendah, laporan gangguan operasional lapangan—seperti pembatalan pesanan oleh mitra pengemudi, keterlambatan kurir ekspedisi, atau cacat fisik produk penjual—bercampur secara acak dengan laporan kegagalan teknis sistem teknologi informasi (IT) seperti aplikasi force close, saldo GoPay terpotong saat transaksi gagal, ketidakakuratan titik GPS, dan kegagalan otentikasi OTP [3], [4]. Tanpa pemilahan otomatis (auto-bug triage), tim rekayasa perangkat lunak dan tim operasional lapangan harus menyortir laporan secara manual sehingga memperlambat Mean Time to Resolution (MTTR)."
    )
    add_p(
        doc,
        "Kesenjangan kedua menyangkut deteksi regresi versi perangkat lunak (software version regression). Dalam siklus pembaruan aplikasi berkala, rilis versi baru (appVersion) berpotensi memunculkan lonjakan cacat teknis di lingkungan produksi. Namun, analisis regresi versi sangat rentan terhadap bias data mentah: apabila nilai appVersion yang kosong diisi secara serampangan dengan satu versi bawaan, atau bila pemeringkatan hanya bertumpu pada jumlah laporan absolut tanpa mempertimbangkan proporsi bug terhadap total ulasan versi tersebut, radar regresi akan menghasilkan peringatan palsu yang menyesatkan tim Quality Assurance (QA)."
    )
    add_p(
        doc,
        "Kesenjangan ketiga berkaitan dengan prediksi risiko perpindahan pelanggan (customer churn) dan kesiapan arsitektur penyajian data. Penelitian analisis sentimen konvensional umumnya hanya menghasilkan kelas polaritas statis (positif, netral, negatif) di atas berkas datar Comma-Separated Values (CSV) [10], [11], belum menyediakan kuantifikasi skor risiko churn kontinu (0–100%) [16], serta belum memanfaatkan arsitektur basis data ganda (polyglot persistence) yang menggabungkan basis data relasional SQL dan basis data NoSQL Realtime Database [17]–[20]."
    )
    add_p(
        doc,
        "Menjawab ketiga kesenjangan tersebut, penelitian ini merancang, membangun, dan mengevaluasi secara empiris sistem GoTo Pulse dengan lima kontribusi utama: (1) audit streaming penuh atas 1.755.874 baris ulasan mentah Gojek dan Tokopedia untuk menjamin integritas metadata versi serta deduplikasi teks terbersihkan guna mencegah kebocoran data latih-uji; (2) pengujian komparatif terukur antara model pembelajaran mesin klasik (TF-IDF + Logistic Regression, Calibrated LinearSVC, Complement Naive Bayes) melawan representasi Transformer indobenchmark/indobert-base-p1 (IndoBERT 768-D + Neural MLP dan Hybrid IndoBERT + TF-IDF) disertai uji signifikansi McNemar; (3) klasterisasi topik bug teknis menggunakan Hybrid IndoBERT + c-TF-IDF dibandingkan Latent Dirichlet Allocation (LDA) dengan metrik koherensi C_NPMI serta radar regresi versi asli Gojek berbasis Z-Score ganda (jumlah dan proporsi bug); (4) formulasi dan pelatihan model prediksi risiko churn out-of-fold yang konsisten antara jalur pemrosesan batch dan formulir prediksi langsung; serta (5) penerapan nyata Dual Database SQLite3 (6 tabel terindeks ACID) dan Cloud Firebase Realtime Database (5 root nodes) yang menggerakkan antarmuka Streamlit 5 modul sesuai spesifikasi desain Figma."
    )

    # ==========================================================================
    # II. TINJAUAN PUSTAKA
    # ==========================================================================
    add_h1(doc, "II. TINJAUAN PUSTAKA")
    add_p(
        doc,
        "Kajian penambangan ulasan aplikasi (app review mining) telah berkembang pesat sejak Chen et al. [3] memperkenalkan kerangka kerja AR-Miner untuk menyaring, mengelompokkan, dan memeringkatkan ulasan informatif bagi pengembang aplikasi seluler. Maalej dan Nabil [4] memperluas konsep ini dengan mengklasifikasikan ulasan Google Play Store dan App Store ke dalam kategori laporan bug, permintaan fitur, pengalaman pengguna, dan rating menggunakan kombinasi fitur teks serta metadata numerik. Panichella et al. [5] menegaskan bahwa integrasi NLP, analisis teks, dan indikator sentimen meningkatkan presisi identifikasi umpan balik untuk pemeliharaan perangkat lunak."
    )
    add_p(
        doc,
        "Pada ranah pemrosesan bahasa Indonesia, kehadiran arsitektur Transformer [6] dan BERT [7] mendorong peluncuran model pralatih IndoBERT oleh Wilie et al. [8] serta Koto et al. [9] yang dilatih di atas korpus Indo4B. Jayadianti et al. [10] menerapkan fine-tuning IndoBERT berpadu R-CNN untuk klasifikasi sentimen ulasan berbahasa Indonesia, sementara Hidayat dan Nastiti [11] membandingkan performa IndoBERT-Base dan IndoBERT-Lite pada ulasan aplikasi TikTok Tokopedia Seller Center. Namun, studi-studi tersebut masih berfokus pada klasifikasi sentimen statis dari berkas datar dan belum memisahkan keluhan teknis IT dari operasional lapangan secara lintas platform Gojek dan Tokopedia."
    )
    add_p(
        doc,
        "Untuk pemodelan topik keluhan pengguna, Grootendorst [12] memperkenalkan BERTopic yang menggabungkan embedding dokumen berbasis Transformer, reduksi dimensi [22], klasterisasi, dan pembobotan kata kunci Class-based TF-IDF (c-TF-IDF). Di Indonesia, Hamid et al. [13] menerapkan pemodelan topik neural pada >17.000 ulasan aplikasi layanan publik (Satusehat dan M-Paspor), sedangkan Putri et al. [14] menganalisis ulasan aplikasi Jamsostek Mobile menggunakan BERTopic untuk mengungkap gangguan teknis pasca-pembaruan. Evaluasi kualitas topik secara kuantitatif mengacu pada metrik koherensi berbasis Normalized Pointwise Mutual Information (C_NPMI) yang dikaji secara sistematis oleh Röder et al. [15]."
    )
    add_p(
        doc,
        "Dari sisi retensi pelanggan, tinjauan sistematis Imani et al. [16] menekankan bahwa sistem prediksi churn modern perlu mengombinasikan fitur teks ulasan, penanganan ketidakseimbangan kelas, dan metrik kalibrasi seperti ROC-AUC. Sementara itu, dalam arsitektur penyimpanan sistem informasi analitik, literatur polyglot persistence [17]–[19] membuktikan bahwa pemisahan beban kerja antara basis data SQL relasional dan NoSQL menghasilkan fleksibilitas performa yang optimal. Kot dan Smołka [20] secara khusus mengonfirmasi bahwa SQLite unggul dalam kecepatan kueri terindeks lokal, sedangkan Firebase Realtime Database efektif menyinkronkan data dokumen pohon JSON secara waktu nyata ke antarmuka pengguna. Posisi kebaruan GoTo Pulse terhadap studi terdahulu dirangkum pada Tabel I."
    )

    add_fullwidth_table(
        doc,
        "I",
        "Perbandingan Penelitian Terdahulu dan Posisi Kebaruan GoTo Pulse",
        ["Peneliti & Tahun", "Fokus & Metode Utama", "Keterbatasan Studi Terdahulu", "Kebaruan GoTo Pulse"],
        [
            ["Chen et al. [3]; Maalej & Nabil [4]; Panichella et al. [5]", "AR-Miner & klasifikasi ulasan aplikasi (bug, fitur, pujian)", "Korpus berbahasa Inggris; tanpa pemisahan divisi IT vs kurir/driver dan tanpa Dual DB", "Triase 4 kelas lintas ekosistem super-app Indonesia (Gojek–Tokopedia) + Dual DB"],
            ["Wilie et al. [8]; Koto et al. [9]; Jayadianti et al. [10]; Hidayat & Nastiti [11]", "Pre-training & fine-tuning IndoBERT untuk NLP & sentimen Indonesia", "Fokus polaritas sentimen pada CSV statis; belum menyentuh radar versi & churn", "Komparasi IndoBERT 768-D, Hybrid IndoBERT+TF-IDF, SVM, & LR disertai uji McNemar"],
            ["Grootendorst [12]; Hamid et al. [13]; Putri et al. [14]", "Pemodelan topik neural BERTopic (c-TF-IDF) pada ulasan aplikasi", "Belum mengaudit bias imputasi appVersion kosong & belum memakai Z-Score proporsi", "Klaster IndoBERT+c-TF-IDF vs LDA (C_NPMI) + Radar versi asli Gojek bebas imputasi"],
            ["Imani et al. [16]", "Tinjauan sistematis prediksi churn berbasis ML/DL & NLP", "Studi konseptual; belum menyediakan aplikasi prediktif web real-time", "Model churn OOF (ROC-AUC 98,51%) + skor S_churn 0–100% konsisten batch & live"],
            ["Ye et al. [17]; Glake et al. [18]; Lajam & Mohammed [19]; Kot & Smołka [20]", "Polyglot persistence SQL–NoSQL & benchmark SQLite vs Firebase RTDB", "Belum diintegrasikan dengan pipeline NLP skala besar & kontrak menu desain Figma", "SQLite3 (6 tabel ACID) + Cloud Firebase RTDB (5 node) + 5 Frame Figma pada Streamlit"],
        ],
        col_widths_cm=[3.6, 4.1, 4.7, 5.0],
        font_size=8.0,
    )

    # ==========================================================================
    # III. METODE PENELITIAN
    # ==========================================================================
    add_h1(doc, "III. METODE PENELITIAN")
    add_p(
        doc,
        "Penelitian ini menerapkan pendekatan rekayasa perangkat lunak berbasis prototipe yang dipadukan dengan eksperimen komputasi kuantitatif terukur. Alur arsitektur sistem dari hulu ke hilir diperlihatkan pada Gbr. 1, mencakup lima lapis utama: akuisisi dan audit korpus mentah, prapemrosesan NLP bebas kebocoran data, pemodelan prediktif hibrida dan klasterisasi topik, persistensi Dual Database (SQLite3 dan Cloud Firebase Realtime Database), serta lapisan presentasi berbasis desain Figma pada Streamlit."
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig1_system_architecture.png"),
        "Gbr. 1. Arsitektur End-to-End Hybrid NLP dan Dual Database (SQLite3 + Cloud Firebase Realtime Database) pada Sistem GoTo Pulse.",
        width_cm=16.8,
    )

    add_h2(doc, "A. Akuisisi Data dan Audit Streaming Korpus Mentah")
    add_p(
        doc,
        f"Sumber data operasional terdiri atas dua repositori publik Kaggle berbahasa Indonesia: (1) Gojek Playstore Reviews (gojek_reviews.csv, {s1['gojek_file_size_mb']} MB) sebanyak {s1['gojek_raw_rows']:,} baris ulasan (rentang {s1['gojek_date_min']} hingga {s1['gojek_date_max']}) yang memuat kolom content, score, at, dan appVersion; serta (2) Tokopedia Product Reviews (tokopedia_reviews.csv, {s1['tokopedia_file_size_mb']} MB) sebanyak {s1['tokopedia_raw_rows']:,} baris ulasan pada {s1['tokopedia_categories_count']} kategori produk (elektronik, pertukangan, olahraga, fashion, hiburan, kecantikan, dan makanan_minuman). Untuk menjamin efisiensi memori selaras prinsip pemrosesan Big Data [1], [2], tahap pertama menjalankan pembacaan streaming bertahap (chunksize = 200.000 baris) pada seluruh {s1['total_raw_rows']:,} baris guna mengukur throughput ingesti, memverifikasi kelengkapan metadata appVersion, dan mencatat jumlah versi aplikasi unik Gojek."
    )

    add_h2(doc, "B. Prapemrosesan NLP, Mitigasi Bias Versi, dan Taksonomi Triase")
    add_p(
        doc,
        f"Dari korpus mentah tersebut diambil {s2['sampled_raw_rows']:,} ulasan operasional (35.000 ulasan terbaru Gojek dan 35.000 sampel terstratifikasi merata pada 7 kategori Tokopedia). Untuk mengatasi kesalahan metodologis yang kerap muncul pada data dunia nyata, sistem menerapkan dua aturan integritas metadata yang ketat: pertama, baris Gojek dengan appVersion kosong TIDAK diimputasi ke nomor versi tertentu melainkan ditandai eksplisit sebagai 'Unknown / Tidak Tercatat'; kedua, ulasan produk Tokopedia yang memang tidak memiliki metadata rilis aplikasi ditandai 'N/A (Ulasan Produk)' sehingga tidak mencemari radar regresi versi."
    )
    add_p(
        doc,
        "Seluruh teks diproses melalui modul tunggal nlp_core.py meliputi case folding, penghapusan URL/tag HTML/karakter non-alfabet, reduksi pemanjangan huruf berulang (regex (.)\\1{2,}), normalisasi 65 pasangan kamus slang bahasa Indonesia (misalnya 'fc' -> 'force close', 'ojol'/'drv' -> 'driver', 'gk'/'gak' -> 'tidak', 'kepotong' -> 'terpotong', 'uninstal'/'apus' -> 'uninstall'), serta selective stopword retention yang membuang kata tugas umum namun mempertahankan kata negasi dan indikator masalah ('tidak', 'bukan', 'gagal', 'hilang', 'terpotong', 'uninstall'). Setelah membuang teks kurang dari 3 karakter, dilakukan deduplikasi ketat pada kolom clean_text untuk menjamin tidak ada kalimat ternormalisasi identik yang bocor antara data latih dan data uji."
    )
    add_p(
        doc,
        "Pelabelan referensi Multi-Aspect Issue Triage (Y1) menerapkan rule-assisted weak supervision ke dalam empat kelas operasional: Kelas 0 (Bug Teknis IT & Pembayaran: GoPay/Crash/OTP/GPS -> Divisi IT Engineering), Kelas 1 (Operasional Lapangan: Mitra Driver/Kurir/Penjual -> Divisi Field Operations), Kelas 2 (Akun, Promo & Kebijakan Layanan -> Divisi Marketing & Policy), dan Kelas 3 (Apresiasi Positif / Normal -> Customer Retention Archive). Ulasan berbintang 4–5 otomatis masuk Kelas 3 kecuali memuat istilah bug teknis kritis."
    )

    add_h2(doc, "C. Pemodelan Klasifikasi, Uji McNemar, dan Prediksi Risiko Churn")
    add_p(
        doc,
        f"Dataset bersih unik ({s2['final_clean_rows']:,} baris) dibagi menggunakan Stratified Random Sampling sebesar 80% data latih ({s3['full_corpus_split']['train_size']:,}), 10% data validasi ({s3['full_corpus_split']['val_size']:,}), dan 10% data uji holdout ({s3['full_corpus_split']['test_size']:,}). Fitur masukan menggabungkan matriks TF-IDF unigram–bigram (maksimum 25.000 fitur, sublinear TF) dengan vektor metadata terstandar (rating ternormalisasi dan indikator platform) untuk melatih Logistic Regression (regularisasi L2, C = 2,0, class_weight = balanced), Calibrated LinearSVC (C = 1,0), dan Complement Naive Bayes [21]."
    )
    add_p(
        doc,
        "Selain evaluasi korpus penuh, dilakukan uji komparasi terstratifikasi berimbang (n = 6.000, masing-masing 1.500 ulasan per kelas; 4.800 latih, 600 validasi, 600 uji) yang melibatkan ekstraksi representasi kontekstual 768 dimensi (mean pooling) dari model pralatih indobenchmark/indobert-base-p1 [8]. Empat arsitektur dibandingkan pada partisi uji yang identik: (1) Hybrid IndoBERT (768-D ternormalisasi L2) + TF-IDF + Calibrated LinearSVC, (2) IndoBERT (768-D beku) + Neural MLP (256–64 neuron), (3) TF-IDF + Calibrated LinearSVC, dan (4) TF-IDF + Logistic Regression (L2). Signifikansi perbedaan ketepatan antarmodel diuji menggunakan uji McNemar (α = 0,05)."
    )
    add_p(
        doc,
        "Untuk kuantifikasi risiko perpindahan pelanggan (Y3), dilatih model klasifikasi probabilitas churn berbasis teks (TF-IDF + Logistic Regression) secara eksklusif pada data latih 80% terhadap target proksi niat churn (I_lex ≥ 0,5 dan rating ≤ 2) dan dievaluasi secara independen pada 10% data uji holdout (Accuracy, Precision, Recall, F1-Score, dan ROC-AUC). Agar skor korpus bebas dari bias in-sample overfitting, probabilitas P_model_churn diestimasi melalui 5-fold out-of-fold cross-validation, sedangkan model terlatih disimpan sebagai berkas churn_predictor.joblib agar jalur batch dan Modul 4 (Live Demo Predictor) menggunakan rumus yang identik pada (1) dan (2):"
    )
    add_eq(doc, "S_churn = min(100, round((0,60 × P_model_churn + 0,25 × I_lex + 0,15 × R_pen) × 100, 2))", "1")
    add_eq(doc, "R_pen = (5 − Rating) / 4", "2")
    add_p(
        doc,
        "dengan I_lex bernilai 1,0 apabila ulasan memuat ancaman eksplisit uninstall atau nama kompetitor (Grab, Shopee, Maxim, TikTok Shop), 0,5 apabila memuat ekspresi frustrasi berulang, dan 0,0 untuk lainnya. Skor akhir dipetakan ke tiga zona operasional: Low Risk (0–34%), Moderate At-Risk (35–69%), dan High Churn Risk (70–100%)."
    )

    add_h2(doc, "D. Pemodelan Topik Neural IndoBERT + c-TF-IDF dan Radar Regresi Versi")
    add_p(
        doc,
        f"Seluruh {s4['total_it_bugs_clustered']:,} ulasan berlabel Bug Teknis IT (Kelas 0) dibersihkan dari kata filler ulasan umum dan dikodekan menjadi vektor semantik 768 dimensi oleh IndoBERT. Vektor tersebut direduksi menjadi 15 dimensi (TruncatedSVD), dipadukan dengan representasi SVD teknis 15 dimensi, lalu dikelompokkan menjadi K = 5 klaster menggunakan K-Means. Kata kunci representatif tiap klaster diekstraksi menggunakan bobot Class-based TF-IDF (c-TF-IDF) [12] sebagaimana (3):"
    )
    add_eq(doc, "W_(t,c) = tf_(t,c) × log(1 + A / tf_t)", "3")
    add_p(
        doc,
        "dengan tf_(t,c) adalah frekuensi kata t pada klaster c, tf_t total frekuensi kata t pada seluruh klaster, dan A rata-rata jumlah kata per klaster. Kualitas koherensi topik dibandingkan langsung melawan baseline Latent Dirichlet Allocation (LDA, K = 5) menggunakan metrik eksak C_NPMI [15]. Selanjutnya, hanya ulasan Gojek dengan appVersion asli yang masuk ke perhitungan Radar Regresi Versi menggunakan dua indikator komplementer: Z-Score jumlah bug (Z_count) dan Z-Score proporsi konsentrasi bug (Z_rate pada versi dengan dukungan ≥ 30 ulasan)."
    )

    add_h2(doc, "E. Arsitektur Dual Database (SQLite3 & Cloud Firebase RTDB) serta Desain Figma")
    add_p(
        doc,
        "Memenuhi prinsip polyglot persistence [17]–[20], data terolah dimigrasikan dari CSV ke dua mesin basis data berbeda melalui modul database_manager.py: (1) SQLite3 Relasional (goto_pulse_sql.db) yang menampung 6 tabel ACID (platforms, app_versions, reviews_processed, model_benchmarks, bertopic_clusters, dan live_predictions_log) dengan 4 indeks B-Tree; serta (2) Cloud Firebase Realtime Database (endpoint REST API .json tersinkronisasi dengan mirror lokal goto_pulse_nosql_realtime.json) yang menyimpan 5 root nodes (/database_metadata, /figma_navigation_menus, /realtime_dashboard_summary, /realtime_critical_alerts, dan /live_prediction_stream). Pemetaan antarmuka 5 frame Figma (1440×1024 px) ke node NoSQL dan tabel SQL ditampilkan pada Gbr. 2. Pada jalur transaksi Live Demo Predictor, sistem melakukan commit ACID ke SQLite terlebih dahulu untuk memperoleh AUTOINCREMENT stream_id monotonik bebas bentrok (RT-PRED-XXXX), baru kemudian meneruskan dokumen ke mirror lokal dan Cloud Firebase RTDB."
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig6_figma_dualdb_wireframe.png"),
        "Gbr. 2. Rancangan Tata Letak 5 Frame Antarmuka Figma (1440×1024 px) beserta Pemetaan Node Cloud Firebase RTDB dan Tabel SQLite3.",
        width_cm=16.8,
    )

    # ==========================================================================
    # IV. HASIL DAN PEMBAHASAN
    # ==========================================================================
    add_h1(doc, "IV. HASIL DAN PEMBAHASAN")

    add_h2(doc, "A. Hasil Audit Korpus Skala Besar dan Distribusi Triase Multi-Aspek")
    add_p(
        doc,
        f"Pembacaan streaming terhadap seluruh {s1['total_raw_rows']:,} baris mentah diselesaikan dalam {s1['streaming_ingestion_seconds']} detik dengan throughput {s1['streaming_throughput_rows_per_sec']:,} baris/detik. Audit mengungkap bahwa pada korpus mentah Gojek ({s1['gojek_raw_rows']:,} baris; {s1['gojek_unique_versions']} versi rilis), sebanyak {s1['gojek_null_appVersion']:,} baris ({s1['gojek_null_appVersion_pct']}%) tidak memiliki nilai appVersion. Pada tahap pembersihan {s2['sampled_raw_rows']:,} sampel operasional, sistem menormalisasi {s2['total_slang_replacements']:,} token slang dan membuang {s2['clean_text_duplicates_removed']:,} baris duplikat pasca-normalisasi, menghasilkan {s2['final_clean_rows']:,} ulasan bersih yang sepenuhnya unik ({s2['gojek_clean_rows']:,} Gojek dan {s2['tokopedia_clean_rows']:,} Tokopedia). Distribusi hasil triase lintas platform disajikan pada Tabel II dan Gbr. 3."
    )

    t2_rows = []
    for r in pcs:
        short_lbl = r["issue_name"].split("(")[0].strip()
        t2_rows.append([
            short_lbl,
            f"{r['gojek_count']:,}", f"{r['gojek_avg_rating']:.2f}", f"{r['gojek_avg_churn']:.2f}%",
            f"{r['tokopedia_count']:,}", f"{r['tokopedia_avg_rating']:.2f}", f"{r['tokopedia_avg_churn']:.2f}%",
            f"{r['total_count']:,} ({r['proportion_pct']:.2f}%)"
        ])
    t2_rows.append([
        "Total Keseluruhan", f"{s2['gojek_clean_rows']:,}", "—", "—",
        f"{s2['tokopedia_clean_rows']:,}", "—", "—", f"{s2['final_clean_rows']:,} (100%)"
    ])
    add_fullwidth_table(
        doc,
        "II",
        "Distribusi Hasil Triase Multi-Aspek Lintas Platform Gojek dan Tokopedia",
        ["Kategori Aspek (Y1)", "Gojek (n)", "Rating Gjk", "Churn Gjk", "Tokped (n)", "Rating Tkp", "Churn Tkp", "Total (%)"],
        t2_rows,
        col_widths_cm=[4.8, 1.6, 1.5, 1.7, 1.6, 1.5, 1.7, 3.0],
        font_size=8.0,
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig2_triage_distribution.png"),
        "Gbr. 3. Perbandingan Volume Ulasan dan Rata-Rata Skor Risiko Churn Antar Kelas Triase pada Gojek dan Tokopedia.",
        width_cm=16.6,
    )

    add_p(
        doc,
        f"Tabel II dan Gbr. 3 memperlihatkan kontras domain yang tajam antara kedua entitas grup GoTo. Pada aplikasi Gojek, laporan Bug Teknis IT (Kelas 0) mencapai {pcs[0]['gojek_count']:,} ulasan (10,52% dari ulasan Gojek) dengan rata-rata rating sangat rendah ({pcs[0]['gojek_avg_rating']}) dan skor risiko churn rata-rata {pcs[0]['gojek_avg_churn']}%. Sebaliknya, pada dataset produk Tokopedia, keluhan didominasi aspek operasional lapangan/kurir/kualitas produk penjual (Kelas 1, {pcs[1]['tokopedia_count']:,} ulasan atau 24,28%) sementara laporan bug teknis aplikasi hanya {pcs[0]['tokopedia_count']} ulasan (0,15%). Temuan ini menegaskan bahwa tanpa sistem auto-bug triage, sebanyak {pcs[1]['total_count']:,} keluhan operasional lapangan berpotensi membebani antrean tiket tim rekayasa IT."
    )

    add_h2(doc, "B. Evaluasi Komparatif Model Klasifikasi dan Uji Signifikansi McNemar")
    add_p(
        doc,
        "Hasil pengujian seluruh model pada dua skenario holdout bebas kebocoran data—korpus operasional penuh (n uji = 5.479) dan benchmark berimbang IndoBERT vs klasik (n uji = 600)—dirangkum pada Tabel III dan divisualisasikan bersama matriks konfusi model terbaik pada Gbr. 4."
    )

    t3_rows = [
        ["Full Corpus (n=5.479)", "TF-IDF (25K) + Logistic Regression (L2)", f"{f_lr['accuracy_pct']:.2f}", f"{f_lr['macro_precision_pct']:.2f}", f"{f_lr['macro_recall_pct']:.2f}", f"{f_lr['macro_f1_pct']:.2f}", f"{f_lr['weighted_f1_pct']:.2f}", f"{f_lr['train_seconds']:.2f}"],
        ["Full Corpus (n=5.479)", "TF-IDF (25K) + Calibrated LinearSVC", f"{f_svm['accuracy_pct']:.2f}", f"{f_svm['macro_precision_pct']:.2f}", f"{f_svm['macro_recall_pct']:.2f}", f"{f_svm['macro_f1_pct']:.2f}", f"{f_svm['weighted_f1_pct']:.2f}", f"{f_svm['train_seconds']:.2f}"],
        ["Full Corpus (n=5.479)", "TF-IDF (25K) + Complement Naive Bayes", f"{f_nb['accuracy_pct']:.2f}", f"{f_nb['macro_precision_pct']:.2f}", f"{f_nb['macro_recall_pct']:.2f}", f"{f_nb['macro_f1_pct']:.2f}", f"{f_nb['weighted_f1_pct']:.2f}", f"{f_nb['train_seconds']:.2f}"],
        ["Benchmark 6K (n=600)", "TF-IDF (25K) + Calibrated LinearSVC", f"{b_svm['accuracy_pct']:.2f}", f"{b_svm['macro_precision_pct']:.2f}", f"{b_svm['macro_recall_pct']:.2f}", f"{b_svm['macro_f1_pct']:.2f}", f"{b_svm['weighted_f1_pct']:.2f}", f"{b_svm['train_seconds']:.2f}"],
        ["Benchmark 6K (n=600)", "Hybrid IndoBERT (768-D) + TF-IDF + SVM", f"{b_hyb['accuracy_pct']:.2f}", f"{b_hyb['macro_precision_pct']:.2f}", f"{b_hyb['macro_recall_pct']:.2f}", f"{b_hyb['macro_f1_pct']:.2f}", f"{b_hyb['weighted_f1_pct']:.2f}", f"{b_hyb['train_seconds']:.2f}"],
        ["Benchmark 6K (n=600)", "TF-IDF (25K) + Logistic Regression (L2)", f"{b_lr['accuracy_pct']:.2f}", f"{b_lr['macro_precision_pct']:.2f}", f"{b_lr['macro_recall_pct']:.2f}", f"{b_lr['macro_f1_pct']:.2f}", f"{b_lr['weighted_f1_pct']:.2f}", f"{b_lr['train_seconds']:.2f}"],
        ["Benchmark 6K (n=600)", "IndoBERT (768-D Beku) + Neural MLP", f"{b_mlp['accuracy_pct']:.2f}", f"{b_mlp['macro_precision_pct']:.2f}", f"{b_mlp['macro_recall_pct']:.2f}", f"{b_mlp['macro_f1_pct']:.2f}", f"{b_mlp['weighted_f1_pct']:.2f}", f"{b_mlp['train_seconds']:.2f}"],
    ]
    add_fullwidth_table(
        doc,
        "III",
        "Hasil Benchmarking Performa Klasifikasi Multi-Aspek pada Data Uji Holdout",
        ["Skenario Uji", "Model Algoritma", "Acc (%)", "M-Prec (%)", "M-Rec (%)", "Macro F1 (%)", "W-F1 (%)", "Latih (dtk)"],
        t3_rows,
        col_widths_cm=[2.8, 5.2, 1.4, 1.6, 1.6, 1.7, 1.5, 1.6],
        font_size=7.8,
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig3_model_benchmark_cm.png"),
        "Gbr. 4. (a) Perbandingan Accuracy dan Macro F1-Score Antar Model; (b) Confusion Matrix Model Terbaik TF-IDF + Logistic Regression (L2) pada Data Uji Holdout Penuh (n = 5.479).",
        width_cm=16.8,
    )

    add_p(
        doc,
        f"Analisis Tabel III menghasilkan temuan empiris yang penting bagi pengembangan sistem NLP operasional. Pada korpus penuh (n uji = 5.479), TF-IDF + Logistic Regression (L2) dengan bobot kelas seimbang mencapai Accuracy {f_lr['accuracy_pct']}% dan Macro F1-Score {f_lr['macro_f1_pct']}% (Recall Kelas 0 Bug IT sebesar {f_lr['per_class'][0]['recall_pct']}%, yakni 227 tepat dari 257 sampel), mengungguli Calibrated LinearSVC ({f_svm['macro_f1_pct']}% Macro F1) secara signifikan secara statistik berdasarkan uji McNemar (χ² = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['chi2']:.4f}, p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f} < 0,05) serta jauh melampaui Complement Naive Bayes ({f_nb['macro_f1_pct']}%)."
    )
    add_p(
        doc,
        f"Sementara itu, pada benchmark berimbang 6.000 ulasan (n uji = 600), penggabungan fitur Hybrid IndoBERT (768-D) + TF-IDF + SVM meraih {b_hyb['macro_f1_pct']}% Macro F1—meningkat tajam sebesar +15,52 poin persentase dan signifikan secara statistik (McNemar χ² = {s3['indobert_benchmark_split']['mcnemar_hybrid_vs_mlp']['chi2']:.2f}, p < 0,0001) dibandingkan representasi IndoBERT 768-D beku + Neural MLP ({b_mlp['macro_f1_pct']}%). Menariknya, perbedaan antara Hybrid IndoBERT + TF-IDF ({b_hyb['macro_f1_pct']}%) dan TF-IDF + LinearSVC murni ({b_svm['macro_f1_pct']}%) tidak berbeda signifikan (McNemar p = {s3['indobert_benchmark_split']['mcnemar_hybrid_vs_svm']['p_value']:.4f}). Hal ini menjelaskan fenomena domain spesifik: tanpa fine-tuning penuh seluruh 12 blok encoder pada GPU, embedding Transformer beku cenderung meratakan sinyal kata kunci teknis seperti 'gopay', 'otp', atau 'force close', sedangkan fitur n-gram TF-IDF menangkap sinyal leksikal tersebut secara tajam dengan waktu latih < 2 detik di CPU. Oleh karena itu, model produksi modul Live Demo Predictor menggunakan TF-IDF + Logistic Regression (L2) yang terkalibrasi penuh."
    )

    add_h2(doc, "C. Pemodelan Topik Bug dan Deteksi Regresi Versi Asli Gojek")
    add_p(
        doc,
        f"Pemodelan topik Hybrid IndoBERT (768-D) + TF-IDF teknis + SVD + K-Means + c-TF-IDF terhadap {s4['total_it_bugs_clustered']:,} ulasan Bug Teknis IT menghasilkan lima klaster keluhan yang terpisah secara tematis (Tabel IV) dengan rata-rata koherensi topik C_NPMI sebesar {s4['neural_coherence_npmi']:.4f}, kompetitif terhadap baseline LDA (C_NPMI = {s4['lda_baseline_coherence_npmi']:.4f}), bahkan mencapai koherensi tertinggi pada Topik 2 (Gangguan Peta GPS & Titik Jemput, C_NPMI = {s4['clusters'][2]['coherence_npmi']:.4f} vs topik GPS LDA 0,2090) dan Topik 3 (Kegagalan Login & Top-Up GoPay, C_NPMI = {s4['clusters'][3]['coherence_npmi']:.4f})."
    )

    t4_rows = [
        [c["cluster_code"], c["topic_name"].split(": ", 1)[-1], f"{c['doc_count']:,}", c["top_keywords_ctfidf"], f"{c['coherence_npmi']:.4f}"]
        for c in s4["clusters"]
    ]
    add_fullwidth_table(
        doc,
        "IV",
        "Lima Klaster Topik Bug Teknis IT Hasil Hybrid IndoBERT + c-TF-IDF",
        ["ID", "Tema Klaster Topik Bug", "Dokumen", "Kata Kunci Teratas Berbobot c-TF-IDF", "C_NPMI"],
        t4_rows,
        col_widths_cm=[1.5, 4.3, 1.6, 8.2, 1.8],
        font_size=7.9,
    )

    add_p(
        doc,
        f"Pada analisis regresi versi, pengecualian {s4['unknown_version_audit']['unknown_total_reviews']:,} ulasan Gojek berstatus 'Unknown / Tidak Tercatat' ({s4['unknown_version_audit']['unknown_it_bugs']} bug IT) berhasil mengeliminasi distorsi lonjakan palsu versi 4.79.2 (yang pada data mentah asli hanya memiliki {v['v4792_authentic_count']} ulasan). Dari {s4['authentic_gojek_versions_count']} versi rilis asli Gojek yang terpantau ({s4['eligible_versions_min30_count']} versi dengan dukungan ≥ 30 ulasan), Tabel V dan Gbr. 5 mengungkap wawasan rekayasa perangkat lunak yang jauh lebih akurat."
    )

    t5_rows = []
    # Tampilkan top 5 by count + top 3 highest bug rate (gabung tanpa duplikat)
    seen_v = set()
    comb_v = []
    for r in s4["top_versions_by_count"][:5] + s4["top_versions_by_rate_min30"][:4]:
        if r["appVersion"] not in seen_v:
            seen_v.add(r["appVersion"])
            comb_v.append(r)
    for r in comb_v:
        st_lbl = "Anomali Kritis" if (r["z_score_count"] >= 1.5 or r["z_score_rate"] >= 1.5) else "Waspada"
        t5_rows.append([
            f"v{r['appVersion']}", f"{r['total_reviews']:,}", f"{r['it_bug_count']:,}",
            f"{r['it_bug_rate_pct']:.2f}%", f"{r['avg_rating']:.2f}",
            f"{r['z_score_count']:+.2f}", f"{r['z_score_rate']:+.2f}", st_lbl
        ])
    add_fullwidth_table(
        doc,
        "V",
        "Peringkat Regresi Versi Asli Gojek Berdasarkan Jumlah dan Proporsi Bug IT (Bebas Imputasi Kosong)",
        ["Versi Asli", "Total Ulasan", "Bug IT", "Proporsi Bug", "Avg Rating", "Z_count", "Z_rate (n≥30)", "Status Radar"],
        t5_rows,
        col_widths_cm=[2.0, 2.1, 1.6, 2.2, 1.9, 1.9, 2.4, 3.3],
        font_size=8.0,
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig4_version_regression_radar.png"),
        "Gbr. 5. (a) Perbandingan Jumlah Bug IT dan Proporsi Konsentrasi Bug pada Versi Asli Gojek; (b) Distribusi 5 Klaster Topik Bug Hasil Hybrid IndoBERT + c-TF-IDF.",
        width_cm=16.8,
    )

    add_p(
        doc,
        "Tabel V memperlihatkan pentingnya menggunakan metrik ganda (jumlah dan proporsi). Apabila hanya melihat jumlah absolut, Gojek v5.52.1 menempati posisi teratas (136 bug, Z_count = +6,66), namun proporsi bug-nya hanya 9,43% (Z_rate = −0,29) karena volume instalasinya besar (1.442 ulasan). Sebaliknya, metrik proporsi pada versi dengan dukungan ≥ 30 ulasan mengungkap regresi kualitas progresif yang nyata pada lini rilis terbaru Gojek: v5.67.1 (17,00%, Z_rate = +1,93), v5.68.1 (17,53%, Z_rate = +2,08), v5.69.1 (18,21%, Z_rate = +2,28), hingga memuncak pada v5.70.1 (19,58%, Z_rate = +2,68). Kombinasi Z_count dan Z_rate memberikan sinyal peringatan dini yang akurat bagi tim QA tanpa terkecoh volume ulasan."
    )

    add_h2(doc, "D. Evaluasi Prediksi Risiko Churn dan Akar Masalah Retensi")
    add_p(
        doc,
        f"Evaluasi independen model prediksi sinyal churn pada {ch_ev['test_support']:,} data uji holdout menghasilkan Accuracy {ch_ev['accuracy_pct']}%, Precision {ch_ev['precision_pct']}%, Recall {ch_ev['recall_pct']}%, F1-Score {ch_ev['f1_pct']}%, dan ROC-AUC {ch_ev['roc_auc_pct']}%. Penerapan formula S_churn berbasis probabilitas out-of-fold pada seluruh {s2['final_clean_rows']:,} ulasan menghasilkan rata-rata skor {ch['avg_churn_score_pct']}%, dengan rincian {ch['by_zone'][0]['total']:,} ulasan ({ch['by_zone'][0]['pct']}%) pada zona Low Risk, {ch['by_zone'][1]['total']:,} ulasan ({ch['by_zone'][1]['pct']}%) pada Moderate At-Risk, dan {ch['by_zone'][2]['total']:,} ulasan ({ch['by_zone'][2]['pct']}%) pada zona High Churn Risk (70–100%). Sebanyak {ch['explicit_uninstall_count']:,} ulasan mengandung sinyal ancaman eksplisit uninstall atau perpindahan kompetitor."
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig5_churn_radar_analysis.png"),
        "Gbr. 6. (a) Distribusi Skor Risiko Churn Pelanggan (S_churn 0–100%) dengan Ambang Zona Risiko; (b) Faktor Pemicu Dominan pada Populasi Berisiko (S_churn ≥ 35%, n = 4.783).",
        width_cm=16.8,
    )

    add_p(
        doc,
        f"Bedah akar masalah terhadap {ch['at_risk_total']:,} ulasan berisiko (S_churn ≥ 35%) pada Gbr. 6(b) menunjukkan bahwa tiga pemicu terbesar adalah pembatalan order mitra pengemudi dan masalah titik GPS ({ch['triggers'].get('Pembatalan Order Mitra Driver & Masalah Titik GPS', 0):,} kasus), keterlambatan ekspedisi kurir/paket tertahan ({ch['triggers'].get('Keterlambatan Ekspedisi Kurir & Paket Nyangkut', 0):,} kasus), dan ketidakpuasan layanan umum ({ch['triggers'].get('Ketidakpuasan Layanan Umum', 0):,} kasus), diikuti ketidaksesuaian produk penjual Tokopedia ({ch['triggers'].get('Ketidaksesuaian Kualitas Barang / Penjual Tokopedia', 0):,} kasus) serta insiden finansial saldo GoPay terpotong ({ch['triggers'].get('Insiden Saldo GoPay Terpotong / Gagal Bayar', 0):,} kasus). Dari sisi kompetitor, ancaman uninstall eksplisit tercatat sebanyak {ch['competitors'].get('Ancaman Uninstall Eksplisit', 0)} ulasan, sedangkan penyebutan kompetitor dipimpin oleh Grab ({ch['competitors'].get('Pindah ke Grab', 0)} ulasan), Maxim ({ch['competitors'].get('Pindah ke Maxim', 0)}), Shopee ({ch['competitors'].get('Pindah ke Shopee', 0)}), dan TikTok Shop ({ch['competitors'].get('Pindah ke TikTok Shop', 0)})."
    )

    add_h2(doc, "E. Verifikasi Dual Database (SQLite3–Firebase RTDB) dan Uji Fungsional Streamlit")
    add_p(
        doc,
        f"Migrasi seluruh {s2['final_clean_rows']:,} baris terolah ke Dual Database selesai dalam {v['migration_seconds']} detik, menghasilkan basis data SQLite3 berukuran {v['sql_file_size_mb']} MB (6 tabel: platforms = 2, app_versions = {v['sql_diagnostics']['app_versions']}, reviews_processed = {v['sql_diagnostics']['reviews_processed']:,}, model_benchmarks = {v['sql_diagnostics']['model_benchmarks']}, bertopic_clusters = 5, dan live_predictions_log) serta dokumen NoSQL Realtime Database ({v['nosql_file_size_kb']} KB, 5 root nodes) yang tersinkronisasi penuh ke Cloud Firebase RTDB dengan waktu respons live {v['firebase_live_check']['latency_ms']} ms (paritas penuh terverifikasi)."
    )
    add_p(
        doc,
        "Pengujian otomatis menyeluruh menggunakan Streamlit AppTest terhadap seluruh lima modul (M01–M05) menunjukkan tingkat keberhasilan 100% tanpa exception (waktu render 1.376–2.122 ms per modul). Hasil uji lima skenario input baru pada Modul 4 (Live Demo Predictor) serta verifikasi konsistensi dual-write SQLite3–Cloud Firebase RTDB disajikan pada Tabel VI. Selain itu, uji paritas rumus batch vs live pada 20 sampel acak mencapai kesesuaian 20/20."
    )

    t6_rows = []
    short_sc = [
        "1. Bug GoPay terpotong & ancaman pindah Grab",
        "2. Kurir Tokopedia lambat & ancaman pindah Shopee",
        "3. Bug titik GPS & gagal login OTP",
        "4. Komplain ongkir mahal & kendala voucher",
        "5. Apresiasi positif layanan cepat & ramah",
    ]
    for sc, sn in zip(v["live_demo_scenarios"], short_sc):
        t6_rows.append([
            sn, sc["stream_id"], f"Kelas {sc['predicted_class']}", f"{sc['S_churn']:.2f}%",
            sc["churn_zone"].split(" (")[0], "Cocok (SQL=NoSQL=Cloud)" if (sc["sql_nosql_match"] and sc["firebase_verified"]) else "Gagal"
        ])
    add_fullwidth_table(
        doc,
        "VI",
        "Hasil Pengujian Fungsional Lima Skenario Live Demo Predictor dan Sinkronisasi Dual Database",
        ["Skenario Uji", "Stream ID", "Kelas Prediksi", "S_churn", "Zona Risiko", "Verifikasi Dual-Write"],
        t6_rows,
        col_widths_cm=[5.3, 2.2, 1.9, 1.8, 2.6, 3.6],
        font_size=7.9,
    )

    add_h2(doc, "F. Keterbatasan Penelitian")
    add_p(
        doc,
        "Meskipun seluruh tahapan sistem telah dieksekusi dan diverifikasi secara menyeluruh, terdapat tiga keterbatasan yang dicatat secara transparan: (1) label referensi empat kelas masih dibentuk melalui rule-assisted weak supervision sehingga validasi akhir pada kasus kalimat ambigu tetap memerlukan sampel anotasi pakar manusia independen (gold standard); (2) ekstraksi fitur IndoBERT dijalankan dalam mode beku pada CPU, sehingga fine-tuning penuh 12 lapisan Transformer pada GPU berpeluang meningkatkan pemisahan semantik lebih lanjut; dan (3) validasi skor risiko churn terhadap perilaku uninstall aktual pelanggan memerlukan integrasi data log aktivitas longitudinal internal perusahaan."
    )

    # ==========================================================================
    # V. KESIMPULAN
    # ==========================================================================
    add_h1(doc, "V. KESIMPULAN")
    add_p(
        doc,
        f"Penelitian ini berhasil merancang, mengimplementasikan, dan memverifikasi sistem GoTo Pulse yang memadukan Hybrid NLP dan arsitektur Dual Database (SQLite3 Relasional serta Cloud Firebase Realtime Database) untuk analisis ulasan ekosistem PT GoTo Gojek Tokopedia Tbk. Audit streaming pada {s1['total_raw_rows']:,} baris mentah berhasil mengidentifikasi 24,14% metadata versi kosong sehingga mencegah distorsi anomali palsu v4.79.2 dan menyingkap regresi bug autentik yang meningkat progresif pada Gojek v5.67.1–v5.70.1 (puncak 19,58%, Z_rate = +2,68). Pada {s2['final_clean_rows']:,} ulasan unik bebas duplikasi normalisasi, TF-IDF + Logistic Regression (L2) mencapai kinerja produksi tertinggi (Accuracy {f_lr['accuracy_pct']}%, Macro F1 {f_lr['macro_f1_pct']}%, signifikan McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}), sementara Hybrid IndoBERT + TF-IDF secara signifikan mengungguli IndoBERT beku + MLP (+15,52 poin Macro F1, p < 0,0001). Model prediksi churn mencapai ROC-AUC {ch_ev['roc_auc_pct']}% dengan identifikasi {ch['by_zone'][2]['total']:,} pelanggan High Churn Risk. Seluruh lima modul aplikasi web Streamlit berbasis rancangan Figma dan lima skenario uji live predictor lulus pengujian 100% dengan sinkronisasi penuh ke SQLite3 dan Cloud Firebase Realtime Database (latensi {v['firebase_live_check']['latency_ms']} ms)."
    )

    add_h1(doc, "UCAPAN TERIMA KASIH")
    add_p(
        doc,
        "Penulis menyampaikan terima kasih kepada Program Studi S1 Teknik Informatika, Fakultas Teknik, Universitas Negeri Surabaya, serta Bapak Saifudin Yahya, S.Kom., M.T.I. selaku dosen pengampu mata kuliah Big Data atas bimbingan, arahan metodologis, dan masukan selama pengembangan proyek GoTo Pulse."
    )

    add_h1(doc, "DAFTAR PUSTAKA")
    for ref in REFERENCES_IEEE:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.line_spacing = 1.05
        pf.left_indent = Cm(0.65)
        pf.first_line_indent = Cm(-0.65)
        pf.space_after = Pt(2.5)
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8.5)

    doc.save(OUT_JINACS)
    print("Saved JINACS UNESA manuscript ->", OUT_JINACS)


if __name__ == "__main__":
    main()
