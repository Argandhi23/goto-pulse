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
        f"Layanan digital PT GoTo Gojek Tokopedia Tbk setiap hari menerima ulasan pelanggan dalam jumlah besar yang sering mencampuradukkan keluhan lapangan dengan laporan error aplikasi. Kondisi ini membuat pembagian tiket masalah ke tim pengembang berjalan lambat dan menyulitkan deteksi gangguan pasca-pembaruan. Penelitian ini membangun dan menguji GoTo Pulse, sebuah aplikasi web analitik berbasis pemrosesan bahasa alami hibrida serta penyimpanan Dual Database (SQLite3 dan Cloud Firebase Realtime Database) yang tata letak menunya disusun melalui Figma pada kerangka Streamlit. Pembacaan streaming terhadap {s1['total_raw_rows']:,} baris ulasan mentah ({s1['gojek_raw_rows']:,} Gojek dan {s1['tokopedia_raw_rows']:,} Tokopedia) berjalan pada kecepatan {s1['streaming_throughput_rows_per_sec']:,} baris/detik dan menemukan 24,14% kolom versi Gojek kosong. Memisahkan baris tanpa versi tersebut mencegah munculnya peringatan regresi palsu. Pada {s2['final_clean_rows']:,} ulasan unik bersih hasil deduplikasi (pembagian 80/10/10), model TF-IDF dengan Logistic Regression (L2) memperoleh Accuracy {f_lr['accuracy_pct']}% dan Macro F1-Score {f_lr['macro_f1_pct']}%, lebih baik secara signifikan dibandingkan Calibrated LinearSVC ({f_svm['macro_f1_pct']}%, uji McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}). Pada pengujian berimbang 6.000 ulasan menggunakan indobenchmark/indobert-base-p1, gabungan Hybrid IndoBERT + TF-IDF + SVM ({b_hyb['macro_f1_pct']}% Macro F1) jauh melampaui IndoBERT beku + Neural MLP ({b_mlp['macro_f1_pct']}%, p < 0,0001). Pengelompokan topik bug memakai IndoBERT + c-TF-IDF (C_NPMI = {s4['neural_coherence_npmi']:.4f}) bersama pemantauan proporsi bug versi asli Gojek mendeteksi tren kenaikan bug beruntun pada rilis v5.67.1 hingga v5.70.1 (19,58%, Z_rate = +2,68). Model prediksi churn mencapai ROC-AUC {ch_ev['roc_auc_pct']}% dan menandai {ch['by_zone'][2]['total']:,} ulasan berisiko tinggi. Uji menyeluruh memastikan kelima modul aplikasi dan lima skenario prediksi langsung bekerja normal dengan sinkronisasi penuh ke Cloud Firebase RTDB (latensi {v['firebase_live_check']['latency_ms']} ms)."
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
        f"Customer reviews across PT GoTo Gojek Tokopedia Tbk frequently mix field service complaints with software defect reports, slowing down issue routing and hiding release regressions. This work builds and evaluates GoTo Pulse, a web analytics platform that pairs hybrid Natural Language Processing (NLP) with a dual-database setup (SQLite3 and Cloud Firebase Realtime Database) driven by a five-frame Figma menu specification in Streamlit. A chunked streaming audit over {s1['total_raw_rows']:,} raw Indonesian reviews ({s1['gojek_raw_rows']:,} Gojek and {s1['tokopedia_raw_rows']:,} Tokopedia) ran at {s1['streaming_throughput_rows_per_sec']:,} rows/sec and found that 24.14% of Gojek records lacked appVersion values, allowing false regression spikes to be removed before ranking. Across {s2['final_clean_rows']:,} deduplicated unique reviews (80/10/10 stratified split), TF-IDF with L2-regularized Logistic Regression reached {f_lr['accuracy_pct']}% Accuracy and {f_lr['macro_f1_pct']}% Macro F1-Score, beating Calibrated LinearSVC ({f_svm['macro_f1_pct']}%, McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}). On a balanced 6,000-review benchmark using indobenchmark/indobert-base-p1, Hybrid IndoBERT + TF-IDF + SVM ({b_hyb['macro_f1_pct']}% Macro F1) outperformed frozen IndoBERT + MLP ({b_mlp['macro_f1_pct']}%, p < 0.0001). Combining IndoBERT + c-TF-IDF clustering (C_NPMI = {s4['neural_coherence_npmi']:.4f}) with version-rate tracking revealed steady bug density growth across Gojek v5.67.1 to v5.70.1 (19.58%, Z_rate = +2.68). The churn classifier achieved {ch_ev['roc_auc_pct']}% ROC-AUC and flagged {ch['by_zone'][2]['total']:,} high-risk reviews. End-to-end checks passed all five UI modules and five live scenarios with verified SQLite3 and Cloud Firebase RTDB parity ({v['firebase_live_check']['latency_ms']} ms latency)."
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
        "Aplikasi serbaguna (super-app) dan lokapasar daring kini menjadi bagian rutin dari transaksi harian masyarakat Indonesia. PT GoTo Gojek Tokopedia Tbk menaungi tiga lini besar sekaligus, yakni layanan mobilitas serta pengantaran (Gojek), lokapasar (Tokopedia), dan layanan pembayaran digital (GoPay). Aktivitas jutaan pengguna tersebut menghasilkan tumpukan teks ulasan setiap hari dengan ciri 5V Big Data: Volume, Velocity, Variety, Veracity, dan Value [1]. Data ulasan publik Gojek dan Tokopedia saja sudah melewati 1,75 juta baris teks berbahasa Indonesia informal yang banyak mengandung singkatan, bahasa gaul (slang), duplikasi komentar, serta kolom metadata yang tidak selalu lengkap."
    )
    add_p(
        doc,
        "Walaupun kaya informasi, pemanfaatan ulasan pelanggan untuk mengawal mutu aplikasi masih terbentur tiga persoalan praktis. Pertama, keluhan pada ulasan berbintang rendah sangat beragam dan saling bercampur. Dalam satu tempat yang sama, komplain layanan lapangan seperti pengemudi membatalkan pesanan, kurir terlambat, atau barang penjual tidak sesuai deskripsi menumpuk bersama laporan kerusakan teknis aplikasi (force close, saldo GoPay terpotong saat gagal bayar, titik GPS meleset, hingga kode OTP tidak masuk) [3], [4]. Jika penyortiran masih mengandalkan tenaga manual, antrean tiket tim rekayasa IT cepat menumpuk oleh masalah non-teknis sehingga waktu penanganan gangguan (MTTR) ikut molor."
    )
    add_p(
        doc,
        "Persoalan kedua muncul saat melacak penurunan kualitas antar versi aplikasi (software version regression). Setiap rilis versi baru (appVersion) selalu membawa risiko kemunculan bug baru di sisi pengguna. Namun, hasil pemantauan versi bisa sangat keliru apabila kualitas data mentahnya tidak dicek terlebih dulu. Mengisi kolom appVersion yang kosong dengan satu nomor versi cadangan akan memicu lonjakan anomali buatan. Di samping itu, pemeringkatan yang hanya menghitung jumlah laporan bug mentah cenderung memihak versi populer yang memang punya ribuan ulasan, lalu melewatkan versi terbaru yang proporsi error-nya sebenarnya lebih parah."
    )
    add_p(
        doc,
        "Persoalan ketiga menyangkut keterbatasan analisis sentimen biasa dan pengelolaan basis data. Banyak studi ulasan aplikasi di Indonesia berhenti pada pelabelan sentimen statis (positif, netral, negatif) yang dibaca langsung dari berkas CSV [10], [11]. Pendekatan tersebut belum memberi skor risiko perpindahan pelanggan (customer churn) secara terukur pada skala 0–100% [16], padahal manajemen butuh indikator prioritas retensi. Dari sisi rekayasa sistem, menyimpan seluruh data analitik hanya di berkas datar juga kurang efisien dibanding memisahkan beban kerja kueri analitik SQL dan sinkronisasi antarmuka NoSQL Realtime Database [17]–[20]."
    )
    add_p(
        doc,
        "Untuk menjawab ketiga persoalan itu, penelitian ini membangun dan menguji GoTo Pulse secara menyeluruh. Tahap awal berupa audit streaming pada 1.755.874 baris mentah Gojek dan Tokopedia guna mengecek kelengkapan appVersion sekaligus mencegah kebocoran data latih-uji lewat deduplikasi teks bersih. Berikutnya, beberapa model pembelajaran mesin klasik (TF-IDF + Logistic Regression, Calibrated LinearSVC, Complement Naive Bayes) diuji langsung melawan representasi indobenchmark/indobert-base-p1 (IndoBERT 768-D + Neural MLP dan Hybrid IndoBERT + TF-IDF) memakai uji McNemar. Untuk pemetaan gangguan teknis, penelitian membandingkan klasterisasi Hybrid IndoBERT + c-TF-IDF terhadap Latent Dirichlet Allocation (LDA) lewat koherensi C_NPMI dan memantau versi asli Gojek dengan Z-Score jumlah serta proporsi bug. Di sisi retensi, model prediksi churn dilatih secara out-of-fold agar skornya seragam antara proses batch dan demo langsung. Seluruh hasilnya dijalankan pada arsitektur Dual Database (SQLite3 enam tabel dan Cloud Firebase Realtime Database lima node) yang menggerakkan lima modul antarmuka Streamlit berdasarkan rancangan Figma."
    )

    # ==========================================================================
    # II. TINJAUAN PUSTAKA
    # ==========================================================================
    add_h1(doc, "II. TINJAUAN PUSTAKA")
    add_p(
        doc,
        "Pemanfaatan ulasan toko aplikasi untuk membantu pengembangan perangkat lunak mulai banyak dikaji sejak Chen et al. [3] mengusulkan AR-Miner. Kerangka kerja tersebut menyaring komentar yang informatif, mengelompokkannya, lalu mengurutkan isu penting bagi pengembang. Maalej dan Nabil [4] melangkah lebih jauh dengan melatih pengklasifikasi otomatis untuk membedakan laporan bug, permintaan fitur, pengalaman pengguna, dan rating memakai gabungan teks serta metadata ulasan. Panichella et al. [5] juga mencatat bahwa penambahan fitur pemrosesan bahasa alami dan indikator sentimen membantu memilah masukan pemeliharaan perangkat lunak secara lebih tepat."
    )
    add_p(
        doc,
        "Di Indonesia, perkembangan NLP sangat terbantu oleh arsitektur Transformer [6] dan BERT [7] yang kemudian diadaptasi menjadi IndoBERT oleh Wilie et al. [8] serta Koto et al. [9] menggunakan korpus Indo4B. Model pralatih ini banyak dipakai untuk klasifikasi sentimen ulasan lokal. Jayadianti et al. [10], misalnya, menggabungkan fine-tuning IndoBERT dengan R-CNN pada ulasan berbahasa Indonesia, sementara Hidayat dan Nastiti [11] membandingkan kinerja IndoBERT-Base dan IndoBERT-Lite pada ulasan TikTok Tokopedia Seller Center. Walau hasilnya baik untuk deteksi sentimen, keduanya belum memisahkan bug teknis aplikasi dari kendala kurir atau pengemudi pada dua platform berbeda sekaligus."
    )
    add_p(
        doc,
        "Untuk menggali tema keluhan tanpa pelabelan manual, Grootendorst [12] memperkenalkan BERTopic yang memadukan embedding Transformer, reduksi dimensi [22], klasterisasi, dan pembobotan kata kunci Class-based TF-IDF (c-TF-IDF). Di ranah aplikasi lokal, Hamid et al. [13] memakai pendekatan pemodelan topik neural pada lebih dari 17.000 ulasan aplikasi Satusehat dan M-Paspor, diikuti Putri et al. [14] yang menerapkan BERTopic pada ulasan Jamsostek Mobile untuk melacak keluhan pasca-update. Tingkat keterpaduan kata dalam klaster topik biasanya dinilai dengan koherensi Normalized Pointwise Mutual Information (C_NPMI) sebagaimana ditelaah oleh Röder et al. [15]."
    )
    add_p(
        doc,
        "Dari sudut pandang retensi pengguna, tinjauan sistematis Imani et al. [16] menyarankan agar prediksi churn tidak hanya memakai data numerik, tetapi juga memanfaatkan teks ulasan, penanganan kelas tidak seimbang, serta evaluasi ROC-AUC. Sementara itu, di bidang rekayasa basis data, konsep polyglot persistence [17]–[19] mendorong pembagian penyimpanan sesuai kebutuhan akses: SQL relasional untuk pengolahan data terstruktur dan NoSQL untuk baca-tulis cepat. Pengujian Kot dan Smołka [20] menguatkan hal tersebut dengan memperlihatkan keunggulan SQLite pada operasi lokal terindeks serta kepraktisan Firebase Realtime Database untuk sinkronisasi cloud ke antarmuka aplikasi. Posisi kebaruan GoTo Pulse dibandingkan penelitian terdahulu dirangkum pada Tabel I."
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
        "Penelitian ini memadukan pengujian eksperimental model NLP dengan pengembangan prototipe aplikasi web. Alur keseluruhan sistem terlihat pada Gbr. 1, mulai dari pembacaan data mentah, pembersihan teks, pelatihan model klasifikasi serta topik, penyimpanan ke Dual Database (SQLite3 dan Cloud Firebase Realtime Database), hingga tampilan antarmuka Streamlit yang mengikuti tata letak Figma."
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
        f"Data ulasan diambil dari dua dataset publik Kaggle berbahasa Indonesia. Dataset pertama adalah Gojek Playstore Reviews (gojek_reviews.csv, {s1['gojek_file_size_mb']} MB) dengan {s1['gojek_raw_rows']:,} baris ulasan (periode {s1['gojek_date_min']} sampai {s1['gojek_date_max']}) yang memuat kolom content, score, at, dan appVersion. Dataset kedua adalah Tokopedia Product Reviews (tokopedia_reviews.csv, {s1['tokopedia_file_size_mb']} MB) berisi {s1['tokopedia_raw_rows']:,} baris ulasan pada {s1['tokopedia_categories_count']} kategori produk (elektronik, pertukangan, olahraga, fashion, hiburan, kecantikan, dan makanan_minuman). Mengikuti praktik pengolahan data skala besar [1], [2], seluruh {s1['total_raw_rows']:,} baris dibaca secara bertahap (chunksize = 200.000 baris) agar memori tetap aman, sekaligus mencatat kecepatan baca, jumlah versi unik Gojek, dan banyaknya appVersion yang kosong."
    )

    add_h2(doc, "B. Prapemrosesan NLP, Mitigasi Bias Versi, dan Taksonomi Triase")
    add_p(
        doc,
        f"Tahap berikutnya menyusun sampel operasional sebanyak {s2['sampled_raw_rows']:,} ulasan, terdiri atas 35.000 ulasan terbaru Gojek dan 35.000 sampel berimbang dari tujuh kategori Tokopedia. Agar hasil pemantauan versi tetap akurat, diterapkan dua aturan ketat pada metadata. Pertama, ulasan Gojek dengan kolom appVersion kosong tidak diisi angka versi tertentu, melainkan diberi tanda 'Unknown / Tidak Tercatat'. Kedua, ulasan produk Tokopedia yang memang tidak memiliki catatan versi aplikasi diberi label 'N/A (Ulasan Produk)' sehingga tidak ikut masuk ke peringkat regresi versi."
    )
    add_p(
        doc,
        "Proses pembersihan teks dipusatkan pada berkas nlp_core.py agar seragam di semua modul. Langkahnya meliputi penyeragaman huruf kecil, penghapusan tautan URL, tag HTML, dan tanda baca non-huruf, lalu pemangkasan huruf yang diulang berlebihan memakai regex (.)\\1{2,}. Selanjutnya dilakukan pemetaan 65 kata slang dan singkatan lokal (seperti 'fc' menjadi 'force close', 'ojol'/'drv' menjadi 'driver', 'gk'/'gak' menjadi 'tidak', 'kepotong' menjadi 'terpotong', dan 'uninstal'/'apus' menjadi 'uninstall'). Penghapusan stopword dibuat selektif agar kata negasi dan penanda masalah ('tidak', 'bukan', 'gagal', 'hilang', 'terpotong', 'uninstall') tidak ikut terbuang. Ulasan yang menyisakan kurang dari tiga karakter dibuang, lalu baris dengan teks clean_text yang sama persis dideduplikasi supaya tidak bocor antara data latih dan data uji."
    )
    add_p(
        doc,
        "Pembentukan label referensi Multi-Aspect Issue Triage (Y1) memakai pendekatan rule-assisted weak supervision sesuai pembagian divisi kerja: Kelas 0 untuk Bug Teknis IT & Pembayaran (GoPay, force close, OTP, GPS -> Divisi IT Engineering), Kelas 1 untuk Operasional Lapangan (mitra pengemudi, kurir, penjual, kualitas barang -> Divisi Field Operations), Kelas 2 untuk Akun, Promo & Kebijakan Layanan (Divisi Marketing & Policy), serta Kelas 3 untuk Apresiasi Positif / Normal (Customer Retention Archive). Ulasan berbintang 4 atau 5 dikelompokkan ke Kelas 3 selama tidak memuat keluhan bug teknis kritis."
    )

    add_h2(doc, "C. Pemodelan Klasifikasi, Uji McNemar, dan Prediksi Risiko Churn")
    add_p(
        doc,
        f"Sebanyak {s2['final_clean_rows']:,} ulasan unik bersih dibagi dengan Stratified Random Sampling menjadi 80% data latih ({s3['full_corpus_split']['train_size']:,}), 10% data validasi ({s3['full_corpus_split']['val_size']:,}), dan 10% data uji holdout ({s3['full_corpus_split']['test_size']:,}). Untuk pengujian korpus penuh, fitur TF-IDF unigram–bigram (maksimal 25.000 fitur, sublinear TF) digabungkan dengan fitur metadata terstandar (rating ternormalisasi dan penanda platform). Tiga algoritma klasik dilatih di atas fitur ini, yaitu Logistic Regression (regularisasi L2, C = 2,0, class_weight = balanced), Calibrated LinearSVC (C = 1,0), dan Complement Naive Bayes [21]."
    )
    add_p(
        doc,
        "Di samping itu, disiapkan pengujian terstratifikasi berimbang sebanyak 6.000 ulasan (1.500 sampel per kelas; 4.800 latih, 600 validasi, 600 uji) guna membandingkan model klasik dengan representasi kontekstual 768 dimensi (mean pooling) dari indobenchmark/indobert-base-p1 [8]. Empat skema diuji pada partisi yang persis sama: Hybrid IndoBERT (768-D ternormalisasi L2) + TF-IDF + Calibrated LinearSVC, IndoBERT (768-D beku) + Neural MLP (256–64 neuron), TF-IDF + Calibrated LinearSVC, dan TF-IDF + Logistic Regression (L2). Perbedaan ketepatan antar model diperiksa menggunakan uji McNemar pada taraf α = 0,05."
    )
    add_p(
        doc,
        "Untuk memprediksi peluang pelanggan berpindah layanan (Y3), model klasifikasi probabilitas berbasis teks (TF-IDF + Logistic Regression) dilatih hanya pada partisi latih 80% terhadap target proksi niat churn (I_lex ≥ 0,5 dan rating ≤ 2), kemudian diuji pada 10% data holdout lewat metrik Accuracy, Precision, Recall, F1-Score, dan ROC-AUC. Guna menghindari overfitting saat memberi skor pada korpus, nilai P_model_churn dihitung dengan 5-fold out-of-fold cross-validation. Model final disimpan ke berkas churn_predictor.joblib agar jalur batch maupun Modul 4 (Live Demo Predictor) menerapkan rumus yang sama pada (1) dan (2):"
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
        "Mengikuti pola polyglot persistence [17]–[20], data terolah dipindahkan dari berkas CSV ke dua mesin basis data melalui modul database_manager.py. Sisi relasional memakai SQLite3 (goto_pulse_sql.db) berstandar ACID berisi enam tabel (platforms, app_versions, reviews_processed, model_benchmarks, bertopic_clusters, dan live_predictions_log) yang dipercepat oleh empat indeks B-Tree. Sisi NoSQL memakai Cloud Firebase Realtime Database melalui REST API .json yang ikut disinkronkan ke berkas cache lokal goto_pulse_nosql_realtime.json dengan lima node utama (/database_metadata, /figma_navigation_menus, /realtime_dashboard_summary, /realtime_critical_alerts, dan /live_prediction_stream). Pemetaan lima frame rancangan Figma (1440×1024 px) ke kedua basis data tersebut dapat dilihat pada Gbr. 2. Saat pengguna menjalankan Modul 4 (Live Demo Predictor), sistem mencatat transaksi ke SQLite3 terlebih dahulu untuk memperoleh nomor urut AUTOINCREMENT yang aman dari tabrakan ID (RT-PRED-XXXX), baru kemudian meneruskan dokumen ke mirror lokal dan Cloud Firebase RTDB."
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
        f"Tabel II dan Gbr. 3 memperlihatkan perbedaan karakter keluhan yang cukup mencolok antara Gojek dan Tokopedia. Di Gojek, laporan Bug Teknis IT (Kelas 0) mencapai {pcs[0]['gojek_count']:,} ulasan (10,52% dari total ulasan Gojek) dengan rata-rata bintang hanya {pcs[0]['gojek_avg_rating']} dan skor risiko churn {pcs[0]['gojek_avg_churn']}%. Sebaliknya, keluhan pada produk Tokopedia lebih banyak menyangkut kurir pengiriman, pengemasan, atau mutu barang penjual (Kelas 1 sebanyak {pcs[1]['tokopedia_count']:,} ulasan atau 24,28%), sementara laporan bug aplikasi hanya {pcs[0]['tokopedia_count']} ulasan (0,15%). Jika seluruh ulasan tersebut tidak dipilah secara otomatis, {pcs[1]['total_count']:,} keluhan lapangan berisiko ikut memenuhi antrean tiket tim rekayasa IT."
    )

    add_h2(doc, "B. Evaluasi Komparatif Model Klasifikasi dan Uji Signifikansi McNemar")
    add_p(
        doc,
        "Hasil pengujian ketujuh konfigurasi model pada dua skenario holdout bebas duplikasi, yakni korpus operasional penuh (n uji = 5.479) dan tolok ukur berimbang IndoBERT (n uji = 600), tercantum pada Tabel III. Perbandingan skor dan matriks konfusi model terbaik ditampilkan pada Gbr. 4."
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
        f"Hasil pada Tabel III memberi catatan praktis yang penting dalam pemilihan model produksi. Di korpus penuh (n uji = 5.479), TF-IDF + Logistic Regression (L2) dengan bobot kelas seimbang memperoleh Accuracy {f_lr['accuracy_pct']}% dan Macro F1-Score {f_lr['macro_f1_pct']}%. Model ini mengenali 227 dari 257 laporan Bug IT di data uji (Recall Kelas 0 sebesar {f_lr['per_class'][0]['recall_pct']}%). Uji McNemar menunjukkan keunggulan yang signifikan terhadap Calibrated LinearSVC ({f_svm['macro_f1_pct']}% Macro F1; χ² = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['chi2']:.4f}, p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f} < 0,05), sedangkan Complement Naive Bayes tertinggal cukup jauh pada {f_nb['macro_f1_pct']}%."
    )
    add_p(
        doc,
        f"Pada uji berimbang 6.000 ulasan (n uji = 600), penggabungan Hybrid IndoBERT (768-D) + TF-IDF + SVM mencapai Macro F1 {b_hyb['macro_f1_pct']}%. Angka tersebut naik +15,52 poin dibandingkan IndoBERT 768-D beku + Neural MLP ({b_mlp['macro_f1_pct']}%, uji McNemar χ² = {s3['indobert_benchmark_split']['mcnemar_hybrid_vs_mlp']['chi2']:.2f}, p < 0,0001). Akan tetapi, kinerja Hybrid IndoBERT + TF-IDF ({b_hyb['macro_f1_pct']}%) ternyata setara secara statistik dengan TF-IDF + LinearSVC biasa ({b_svm['macro_f1_pct']}%, p = {s3['indobert_benchmark_split']['mcnemar_hybrid_vs_svm']['p_value']:.4f}). Penyebabnya cukup jelas: ketika bobot IndoBERT dibekukan di CPU tanpa fine-tuning menyeluruh, sinyal kata kunci teknis spesifik seperti 'gopay', 'otp', dan 'force close' cenderung melemah di dalam vektor semantik padat. Sebaliknya, fitur n-gram TF-IDF menangkap kata kunci tersebut dengan tajam sekaligus selesai dilatih kurang dari dua detik. Atas pertimbangan ketepatan dan kecepatan respons, TF-IDF + Logistic Regression (L2) dipilih sebagai mesin prediksi utama pada aplikasi."
    )

    add_h2(doc, "C. Pemodelan Topik Bug dan Deteksi Regresi Versi Asli Gojek")
    add_p(
        doc,
        f"Klasterisasi Hybrid IndoBERT (768-D) + TF-IDF teknis + SVD + K-Means + c-TF-IDF terhadap {s4['total_it_bugs_clustered']:,} ulasan Bug Teknis IT membentuk lima tema gangguan yang cukup rapi (Tabel IV). Rata-rata koherensi topik C_NPMI mencapai {s4['neural_coherence_npmi']:.4f}, bersaing ketat dengan LDA ({s4['lda_baseline_coherence_npmi']:.4f}). Pada klaster spesifik, metode hibrida ini mencatat koherensi tertinggi untuk Topik 2 terkait gangguan peta GPS dan titik jemput (C_NPMI = {s4['clusters'][2]['coherence_npmi']:.4f}, di atas topik GPS LDA sebesar 0,2090) serta Topik 3 terkait kendala login dan top-up GoPay (C_NPMI = {s4['clusters'][3]['coherence_npmi']:.4f})."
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
        f"Pada pelacakan versi aplikasi, menyisihkan {s4['unknown_version_audit']['unknown_total_reviews']:,} ulasan Gojek berlabel 'Unknown / Tidak Tercatat' ({s4['unknown_version_audit']['unknown_it_bugs']} bug IT) langsung membenahi hasil peringkat. Versi 4.79.2 yang sempat terlihat ekstrem saat data kosong diisi paksa ternyata hanya muncul pada {v['v4792_authentic_count']} ulasan asli. Dari {s4['authentic_gojek_versions_count']} versi resmi Gojek yang terekam ({s4['eligible_versions_min30_count']} versi dengan minimal 30 ulasan), hasil pemantauan disajikan pada Tabel V dan Gbr. 5."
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
        "Tabel V menunjukkan mengapa jumlah laporan bug tidak boleh dibaca terpisah dari proporsinya. Bila diurutkan menurut jumlah mentah saja, Gojek v5.52.1 memang berada di peringkat pertama (136 bug, Z_count = +6,66). Namun, karena versi ini juga menerima ulasan paling ramai (1.442 ulasan), persentase bug-nya hanya 9,43% (Z_rate = −0,29). Sebaliknya, pengurutan berbasis proporsi pada versi dengan minimal 30 ulasan memperlihatkan kenaikan rasio bug secara bertahap pada rilis-rilis terbaru Gojek: v5.67.1 (17,00%, Z_rate = +1,93), v5.68.1 (17,53%, Z_rate = +2,08), v5.69.1 (18,21%, Z_rate = +2,28), hingga mencapai 19,58% pada v5.70.1 (Z_rate = +2,68). Melihat Z_count bersama Z_rate membantu tim QA menangkap rilis bermasalah lebih dini tanpa terkecoh besarnya volume ulasan."
    )

    add_h2(doc, "D. Evaluasi Prediksi Risiko Churn dan Akar Masalah Retensi")
    add_p(
        doc,
        f"Pengujian model prediksi churn pada {ch_ev['test_support']:,} ulasan uji holdout menghasilkan Accuracy {ch_ev['accuracy_pct']}%, Precision {ch_ev['precision_pct']}%, Recall {ch_ev['recall_pct']}%, F1-Score {ch_ev['f1_pct']}%, dan ROC-AUC {ch_ev['roc_auc_pct']}%. Saat rumus S_churn out-of-fold dijalankan pada seluruh {s2['final_clean_rows']:,} ulasan, rata-rata skornya berada di angka {ch['avg_churn_score_pct']}%. Rinciannya mencakup {ch['by_zone'][0]['total']:,} ulasan ({ch['by_zone'][0]['pct']}%) pada zona Low Risk, {ch['by_zone'][1]['total']:,} ulasan ({ch['by_zone'][1]['pct']}%) pada Moderate At-Risk, serta {ch['by_zone'][2]['total']:,} ulasan ({ch['by_zone'][2]['pct']}%) yang masuk kategori High Churn Risk (70–100%). Di antara keseluruhan korpus tersebut, tercatat {ch['explicit_uninstall_count']:,} ulasan yang secara terang-terangan menyebut rencana menghapus aplikasi atau beralih ke pesaing."
    )

    add_fullwidth_figure(
        doc,
        os.path.join(FIG_DIR, "fig5_churn_radar_analysis.png"),
        "Gbr. 6. (a) Distribusi Skor Risiko Churn Pelanggan (S_churn 0–100%) dengan Ambang Zona Risiko; (b) Faktor Pemicu Dominan pada Populasi Berisiko (S_churn ≥ 35%, n = 4.783).",
        width_cm=16.8,
    )

    add_p(
        doc,
        f"Penelusuran terhadap {ch['at_risk_total']:,} ulasan berisiko (S_churn ≥ 35%) pada Gbr. 6(b) memperlihatkan bahwa kendala operasional masih menjadi pemicu terbesar. Tiga faktor teratas adalah pembatalan pesanan oleh pengemudi beserta masalah titik GPS ({ch['triggers'].get('Pembatalan Order Mitra Driver & Masalah Titik GPS', 0):,} kasus), keterlambatan kurir dan paket tertahan ({ch['triggers'].get('Keterlambatan Ekspedisi Kurir & Paket Nyangkut', 0):,} kasus), serta keluhan mutu layanan umum ({ch['triggers'].get('Ketidakpuasan Layanan Umum', 0):,} kasus). Di bawahnya menyusul masalah barang penjual Tokopedia ({ch['triggers'].get('Ketidaksesuaian Kualitas Barang / Penjual Tokopedia', 0):,} kasus) dan kasus saldo GoPay terpotong saat gagal bayar ({ch['triggers'].get('Insiden Saldo GoPay Terpotong / Gagal Bayar', 0):,} kasus). Ancaman uninstall tertulis pada {ch['competitors'].get('Ancaman Uninstall Eksplisit', 0)} ulasan, sementara kompetitor yang paling sering disebut adalah Grab ({ch['competitors'].get('Pindah ke Grab', 0)} ulasan), Maxim ({ch['competitors'].get('Pindah ke Maxim', 0)}), Shopee ({ch['competitors'].get('Pindah ke Shopee', 0)}), dan TikTok Shop ({ch['competitors'].get('Pindah ke TikTok Shop', 0)})."
    )

    add_h2(doc, "E. Verifikasi Dual Database (SQLite3–Firebase RTDB) dan Uji Fungsional Streamlit")
    add_p(
        doc,
        f"Proses pemindahan {s2['final_clean_rows']:,} data terolah ke kedua basis data berlangsung selama {v['migration_seconds']} detik. Hasilnya adalah berkas SQLite3 berukuran {v['sql_file_size_mb']} MB (6 tabel: platforms = 2, app_versions = {v['sql_diagnostics']['app_versions']}, reviews_processed = {v['sql_diagnostics']['reviews_processed']:,}, model_benchmarks = {v['sql_diagnostics']['model_benchmarks']}, bertopic_clusters = 5, dan live_predictions_log) serta pohon dokumen NoSQL berukuran {v['nosql_file_size_kb']} KB (5 node) yang tersinkronisasi langsung ke Cloud Firebase RTDB dengan latensi {v['firebase_live_check']['latency_ms']} ms."
    )
    add_p(
        doc,
        "Pengujian otomatis memakai Streamlit AppTest pada kelima modul (M01–M05) berjalan lancar tanpa error, dengan waktu muat berkisar 1.376–2.122 ms per modul. Lima skenario uji yang dimasukkan melalui Modul 4 (Live Demo Predictor) serta kesesuaian penulisan ganda antara SQLite3 dan Cloud Firebase RTDB dirangkum pada Tabel VI. Pengecekan silang rumus skor batch dan live pada 20 sampel acak juga menunjukkan hasil cocok 20/20."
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
        "Ada tiga keterbatasan yang perlu diperhatikan dalam menafsirkan hasil penelitian ini. Pertama, label empat kelas triase masih disusun melalui rule-assisted weak supervision, sehingga evaluasi lanjutan pada ulasan bermakna ganda tetap membutuhkan anotasi manual dari beberapa pakar manusia. Kedua, IndoBERT pada percobaan ini dipakai dalam mode fitur beku di CPU; pelatihan ulang penuh (full fine-tuning) pada GPU kemungkinan dapat mempertajam pemisahan makna kalimat yang lebih halus. Ketiga, skor risiko churn diukur dari pernyataan niat pengguna di ulasan publik, sehingga dampak retensi nyatanya masih perlu dicocokkan dengan log aktivitas pengguna internal perusahaan."
    )

    # ==========================================================================
    # V. KESIMPULAN
    # ==========================================================================
    add_h1(doc, "V. KESIMPULAN")
    add_p(
        doc,
        f"Sistem GoTo Pulse telah dibangun dan diuji untuk menggabungkan pengolahan NLP hibrida dengan penyimpanan Dual Database (SQLite3 dan Cloud Firebase Realtime Database) pada ulasan ekosistem PT GoTo Gojek Tokopedia Tbk. Audit streaming terhadap {s1['total_raw_rows']:,} baris data mentah menemukan 24,14% metadata versi Gojek yang kosong; pemisahan data tersebut menghilangkan lonjakan palsu pada v4.79.2 sekaligus memperlihatkan kenaikan proporsi bug secara beruntun pada rilis v5.67.1 sampai v5.70.1 (19,58%, Z_rate = +2,68). Pada {s2['final_clean_rows']:,} ulasan unik bersih, model TF-IDF + Logistic Regression (L2) mencatat kinerja operasional terbaik (Accuracy {f_lr['accuracy_pct']}%, Macro F1 {f_lr['macro_f1_pct']}%, uji McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}), sementara di pengujian 6.000 ulasan, Hybrid IndoBERT + TF-IDF melampaui IndoBERT beku + MLP sebesar +15,52 poin Macro F1 (p < 0,0001). Model prediksi churn mencapai ROC-AUC {ch_ev['roc_auc_pct']}% dan memetakan {ch['by_zone'][2]['total']:,} ulasan berisiko tinggi. Dari sisi perangkat lunak, kelima modul Streamlit berbasis desain Figma dan lima skenario uji live predictor berjalan normal dengan sinkronisasi penuh ke SQLite3 serta Cloud Firebase Realtime Database (latensi {v['firebase_live_check']['latency_ms']} ms)."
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
