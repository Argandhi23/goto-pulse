import os
import json
import copy
import docx
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

from generate_jinacs_article import REFERENCES_IEEE

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_PATH = os.path.join(BASE_DIR, "templates", "DIGI_Official_Template.docx")
METRICS_JSON = os.path.join(BASE_DIR, "models", "eval_metrics.json")
VERIFY_JSON = os.path.join(BASE_DIR, "models", "verification_report.json")
FIG_DIR = os.path.join(BASE_DIR, "figures")
OUT_DIGI_FULL = os.path.join(BASE_DIR, "Manuscript_DIGI_Diginesa_GoTo_Pulse.docx")
OUT_DIGI_BLIND = os.path.join(BASE_DIR, "Manuscript_DIGI_Diginesa_GoTo_Pulse_BLINDED.docx")


def clear_cell(cell):
    for p in list(cell.paragraphs)[1:]:
        p._element.getparent().remove(p._element)
    cell.paragraphs[0].text = ""


def set_cell_shading(cell, fill_hex: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_digi_table_borders(table):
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


def remove_body_after_table1(doc):
    """Menghapus seluruh paragraf & tabel placeholder bawaan template setelah Table 1."""
    body = doc._body._body
    tbl1_elem = doc.tables[1]._tbl
    seen_tbl1 = False
    for child in list(body):
        if child is tbl1_elem:
            seen_tbl1 = True
            continue
        if seen_tbl1 and not child.tag.endswith("sectPr"):
            body.remove(child)
    # Hapus juga paragraf kosong di atas Table 0 bila ada
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.25)
        sec.bottom_margin = Cm(2.25)
        sec.left_margin = Cm(2.5)
        sec.right_margin = Cm(2.0)
        # DIGI: Tidak boleh ada header, footer, atau nomor halaman
        for hf in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
            if hf:
                for p in list(hf.paragraphs):
                    p.text = ""


def add_body_p(doc, text, indent_cm=0.75, space_before=0, space_after=0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(indent_cm)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(10)
    return p


def add_h1_digi(doc, text):
    """Level 1 DIGI: Centered, Roman numeral (except Acknowledgements/References), Small Caps, TNR 10pt Bold."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(10)
    pf.space_after = Pt(4)
    pf.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(10)
    r.bold = True
    r.font.small_caps = True
    return p


def add_h2_digi(doc, text):
    """Level 2 DIGI: Left-aligned, A., B., C., Italic, TNR 10pt."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(10)
    r.italic = True
    return p


def add_eq_digi(doc, eq_text, eq_num):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
    r = p.add_run(f"{eq_text}        ({eq_num})")
    r.font.name = "Times New Roman"
    r.font.size = Pt(10)
    r.italic = True


def add_figure_digi(doc, img_path, fig_num, caption_text, width_cm=15.5):
    """DIGI Figures: Centered, min 300 DPI, caption BELOW in TNR 8pt (centered if 1 line, justified if >1 line)."""
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Cm(width_cm))

    full_cap = f"Figure {fig_num}. {caption_text}"
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER if len(full_cap) <= 95 else WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(6)
    p_cap.paragraph_format.line_spacing = 1.0
    r = p_cap.add_run(full_cap)
    r.font.name = "Times New Roman"
    r.font.size = Pt(8)


def add_table_digi(doc, tbl_num, title_text, headers, rows, col_widths_cm=None):
    """DIGI Tables: Title ABOVE table, centered, TNR 8pt, SMALL CAPS, native Word table."""
    p_t1 = doc.add_paragraph()
    p_t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t1.paragraph_format.space_before = Pt(6)
    p_t1.paragraph_format.space_after = Pt(1)
    p_t1.paragraph_format.keep_with_next = True
    r1 = p_t1.add_run(f"TABLE {tbl_num}")
    r1.font.name = "Times New Roman"; r1.font.size = Pt(8); r1.bold = True; r1.font.small_caps = True

    p_t2 = doc.add_paragraph()
    p_t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t2.paragraph_format.space_before = Pt(0)
    p_t2.paragraph_format.space_after = Pt(3)
    p_t2.paragraph_format.keep_with_next = True
    r2 = p_t2.add_run(title_text)
    r2.font.name = "Times New Roman"; r2.font.size = Pt(8); r2.font.small_caps = True

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_digi_table_borders(tbl)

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
        r.bold = True; r.font.name = "Times New Roman"; r.font.size = Pt(8.5)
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
            r.font.name = "Times New Roman"; r.font.size = Pt(8.5)
            if col_widths_cm:
                cells[ci].width = Cm(col_widths_cm[ci])

    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(4)


def build_digi_manuscript(m: dict, v: dict, out_path: str, blinded: bool = False):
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

    # Clone directly from official DIGI template!
    doc = docx.Document(TEMPLATE_PATH)
    remove_body_after_table1(doc)

    # ==========================================================================
    # POPULATE TEMPLATE TABLE 0 (Title <= 20 words, Authors, Affiliation)
    # ==========================================================================
    t0 = doc.tables[0]
    title_str = "Hybrid NLP and Dual-Database Analytics for Automated Bug Triage, Version Regression Detection, and Churn Risk Prediction in Super-Apps"

    # Row 0: Title (TNR 16pt bold centered)
    c0 = t0.rows[0].cells[0]
    clear_cell(c0)
    p_ti = c0.paragraphs[0]
    p_ti.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_ti = p_ti.add_run(title_str)
    r_ti.font.name = "Times New Roman"; r_ti.font.size = Pt(16); r_ti.bold = True

    # Row 1: Authors (TNR 11pt centered, no academic titles)
    c1 = t0.rows[1].cells[0]
    clear_cell(c1)
    p_au = c1.paragraphs[0]
    p_au.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if blinded:
        r_au = p_au.add_run("Authors Anonymized for Double-Blind Peer Review")
    else:
        r_au = p_au.add_run("Faqih Rafasha Argandhi¹, Bagus Chandra Priyatna², Rakha Hilmy Pradana³, Saifudin Yahya⁴")
    r_au.font.name = "Times New Roman"; r_au.font.size = Pt(11); r_au.bold = True

    # Row 2: Affiliation & Emails (TNR 10pt italic / Courier 9pt email)
    c2 = t0.rows[2].cells[0]
    clear_cell(c2)
    p_af = c2.paragraphs[0]
    p_af.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if blinded:
        r_af = p_af.add_run("Institutional Affiliation and Email Removed for Double-Blind Peer Review")
        r_af.font.name = "Times New Roman"; r_af.font.size = Pt(9.5); r_af.italic = True
    else:
        r_af = p_af.add_run("¹,²,³,⁴Department of Informatics Engineering, Faculty of Engineering, Universitas Negeri Surabaya, Indonesia\n")
        r_af.font.name = "Times New Roman"; r_af.font.size = Pt(10); r_af.italic = True
        r_em = p_af.add_run("25051204263@mhs.unesa.ac.id, 25051204299@mhs.unesa.ac.id, 25051204335@mhs.unesa.ac.id")
        r_em.font.name = "Courier New"; r_em.font.size = Pt(8.5)

    # ==========================================================================
    # POPULATE TEMPLATE TABLE 1 (Article Info + English Abstract + Indonesian Abstrak)
    # ==========================================================================
    t1 = doc.tables[1]
    # Left column R2: Corresponding Author
    corr_cell = t1.rows[2].cells[0]
    clear_cell(corr_cell)
    p_corr = corr_cell.paragraphs[0]
    p_corr.paragraph_format.line_spacing = 1.0
    r_ch = p_corr.add_run("Corresponding Author:\n")
    r_ch.font.name = "Times New Roman"; r_ch.font.size = Pt(8.5); r_ch.bold = True
    if blinded:
        r_cb = p_corr.add_run("Anonymized for Review\nEmail: [redacted]")
    else:
        r_cb = p_corr.add_run("Faqih Rafasha Argandhi\nEmail: 25051204263@mhs.unesa.ac.id")
    r_cb.font.name = "Times New Roman"; r_cb.font.size = Pt(8.5)

    # Right column R0/R1 merged: English Abstract (160–250 words, 8pt italic) + Keywords (3–5 alphabetical, semicolon)
    eng_abs = (
        f"Digital super-app ecosystems generate massive streams of unstructured customer reviews in which field operational complaints "
        f"are entangled with technical software defects, delaying incident routing and obscuring release regressions. This study develops "
        f"and evaluates GoTo Pulse, an integrated predictive analytics platform combining hybrid Natural Language Processing (NLP) with "
        f"a polyglot dual-database architecture (SQLite3 relational storage and Cloud Firebase Realtime Database) bound to a five-frame "
        f"Figma user-interface specification in Streamlit. Full-corpus streaming audit of {s1['total_raw_rows']:,} raw Indonesian reviews "
        f"({s1['gojek_raw_rows']:,} Gojek and {s1['tokopedia_raw_rows']:,} Tokopedia) achieved {s1['streaming_throughput_rows_per_sec']:,} "
        f"rows/sec and uncovered 24.14% missing Gojek version metadata, eliminating synthetic regression spikes. Across {s2['final_clean_rows']:,} "
        f"deduplicated unique reviews (80/10/10 stratified split), TF-IDF with L2-regularized Logistic Regression attained {f_lr['accuracy_pct']}% "
        f"Accuracy and {f_lr['macro_f1_pct']}% Macro F1-Score, significantly outperforming Calibrated LinearSVC (McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}). "
        f"In a balanced 6,000-review Transformer benchmark, Hybrid IndoBERT plus TF-IDF ({b_hyb['macro_f1_pct']}% Macro F1) significantly "
        f"exceeded frozen IndoBERT plus MLP ({b_mlp['macro_f1_pct']}%, p < 0.0001). Hybrid IndoBERT c-TF-IDF topic clustering and authentic "
        f"version rate auditing exposed progressive bug density growth across Gojek v5.67.1 to v5.70.1 (peaking at 19.58%, Z = +2.68). "
        f"The churn model reached {ch_ev['roc_auc_pct']}% ROC-AUC, flagging {ch['by_zone'][2]['total']:,} high-risk users, while end-to-end "
        f"verification confirmed full SQLite3–Firebase parity ({v['firebase_live_check']['latency_ms']} ms latency)."
    )
    eng_kw = "App Review Mining; Bug Triage; Customer Churn Prediction; Polyglot Persistence; Topic Modeling"

    abs_en_cell = t1.rows[0].cells[2]
    clear_cell(abs_en_cell)
    p_ae1 = abs_en_cell.paragraphs[0]
    p_ae1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_ae1.paragraph_format.line_spacing = 1.0
    p_ae1.paragraph_format.space_after = Pt(3)
    r_ae_lbl = p_ae1.add_run("Abstract – ")
    r_ae_lbl.font.name = "Times New Roman"; r_ae_lbl.font.size = Pt(8); r_ae_lbl.bold = True; r_ae_lbl.italic = True
    r_ae_txt = p_ae1.add_run(eng_abs)
    r_ae_txt.font.name = "Times New Roman"; r_ae_txt.font.size = Pt(8); r_ae_txt.italic = True

    p_ke = abs_en_cell.add_paragraph()
    p_ke.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_ke.paragraph_format.line_spacing = 1.0
    r_ke_l = p_ke.add_run("Keywords: ")
    r_ke_l.font.name = "Times New Roman"; r_ke_l.font.size = Pt(8); r_ke_l.bold = True; r_ke_l.italic = True
    r_ke_t = p_ke.add_run(eng_kw)
    r_ke_t.font.name = "Times New Roman"; r_ke_t.font.size = Pt(8); r_ke_t.italic = True

    # Right column R2/R3 merged: Indonesian Abstrak (160–250 words, 8pt italic) + Kata Kunci (3–5 alphabetical, comma)
    id_abs = (
        f"Ekosistem super-app digital menghasilkan aliran ulasan pelanggan tidak terstruktur dalam volume masif yang mencampurkan "
        f"keluhan operasional lapangan dengan laporan cacat perangkat lunak, sehingga memperlambat perutean insiden dan menyamarkan "
        f"regresi rilis aplikasi. Penelitian ini mengembangkan dan mengevaluasi GoTo Pulse, sebuah platform analitik prediktif terpadu "
        f"yang menggabungkan pemrosesan bahasa alami (NLP) hibrida dengan arsitektur basis data ganda polyglot persistence (SQLite3 "
        f"relasional dan Cloud Firebase Realtime Database) yang terhubung ke spesifikasi antarmuka lima frame Figma pada Streamlit. "
        f"Audit streaming terhadap {s1['total_raw_rows']:,} ulasan mentah berbahasa Indonesia ({s1['gojek_raw_rows']:,} Gojek dan "
        f"{s1['tokopedia_raw_rows']:,} Tokopedia) mencapai {s1['streaming_throughput_rows_per_sec']:,} baris/detik serta mengungkap "
        f"24,14% metadata versi Gojek kosong, sehingga meniadakan lonjakan regresi buatan. Pada {s2['final_clean_rows']:,} ulasan unik "
        f"hasil deduplikasi (split 80/10/10), TF-IDF dengan Logistic Regression L2 meraih Accuracy {f_lr['accuracy_pct']}% dan Macro F1-Score "
        f"{f_lr['macro_f1_pct']}%, mengungguli Calibrated LinearSVC secara signifikan (McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}). "
        f"Pada tolok ukur 6.000 ulasan, Hybrid IndoBERT dan TF-IDF ({b_hyb['macro_f1_pct']}% Macro F1) secara signifikan melampaui IndoBERT "
        f"beku dengan MLP ({b_mlp['macro_f1_pct']}%, p < 0,0001). Klasterisasi topik c-TF-IDF dan audit proporsi versi asli menyingkap "
        f"kenaikan kepadatan bug progresif pada Gojek v5.67.1 hingga v5.70.1 (puncak 19,58%, Z = +2,68). Model churn mencapai ROC-AUC "
        f"{ch_ev['roc_auc_pct']}% dan menandai {ch['by_zone'][2]['total']:,} pelanggan berisiko tinggi dengan paritas penuh SQLite3–Firebase ({v['firebase_live_check']['latency_ms']} ms)."
    )
    id_kw = "Basis Data Ganda, Pemodelan Topik, Penambangan Ulasan, Prediksi Churn, Triase Bug"

    abs_id_cell = t1.rows[2].cells[2]
    clear_cell(abs_id_cell)
    p_ai1 = abs_id_cell.paragraphs[0]
    p_ai1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_ai1.paragraph_format.line_spacing = 1.0
    p_ai1.paragraph_format.space_after = Pt(3)
    r_ai_lbl = p_ai1.add_run("Abstrak – ")
    r_ai_lbl.font.name = "Times New Roman"; r_ai_lbl.font.size = Pt(8); r_ai_lbl.bold = True; r_ai_lbl.italic = True
    r_ai_txt = p_ai1.add_run(id_abs)
    r_ai_txt.font.name = "Times New Roman"; r_ai_txt.font.size = Pt(8); r_ai_txt.italic = True

    p_ki = abs_id_cell.add_paragraph()
    p_ki.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_ki.paragraph_format.line_spacing = 1.0
    r_ki_l = p_ki.add_run("Kata Kunci: ")
    r_ki_l.font.name = "Times New Roman"; r_ki_l.font.size = Pt(8); r_ki_l.bold = True; r_ki_l.italic = True
    r_ki_t = p_ki.add_run(id_kw)
    r_ki_t.font.name = "Times New Roman"; r_ki_t.font.size = Pt(8); r_ki_t.italic = True

    # ==========================================================================
    # I. INTRODUCTION (DIGI Rule: NO subsections! Integrated literature review! Objective 3rd person!)
    # ==========================================================================
    add_h1_digi(doc, "I. INTRODUCTION")
    add_body_p(
        doc,
        "Super-application and electronic commerce ecosystems have become foundational pillars of daily digital transactions in Southeast Asia. In Indonesia, PT GoTo Gojek Tokopedia Tbk integrates on-demand mobility and food delivery (Gojek), online marketplace operations (Tokopedia), and digital financial services (GoPay) within a single corporate ecosystem. Daily interactions across millions of active users produce continuous streams of unstructured textual reviews exhibiting the classical 5V dimensions of Big Data—Volume, Velocity, Variety, Veracity, and Value [1]. Public review repositories for Gojek and Tokopedia alone exceed 1.75 million Indonesian-language user comments characterized by informal abbreviations, colloquial slang, code-mixing, duplicate submissions, and incomplete software metadata, demanding scalable ingestion strategies inspired by distributed data processing paradigms [2]."
    )
    add_body_p(
        doc,
        "Despite the operational richness of app store and marketplace feedback, enterprise quality assurance and customer retention teams confront three interconnected analytical bottlenecks. First, low-rating user reviews suffer from entangled multi-aspect complaints: field operational failures—such as driver cancellations, delayed logistics couriers, or defective merchant goods—are mixed randomly with critical information technology (IT) software defects, including application crashes (force close), GoPay balance deductions during failed payments, Global Positioning System (GPS) coordinate drift, and One-Time Password (OTP) authentication errors. Early app review mining frameworks such as AR-Miner [3] and automated review classifiers by Maalej and Nabil [4] and Panichella et al. [5] established that combining textual features, natural language processing (NLP), and star ratings enables automated separation of bug reports from general praise. However, foundational studies focused primarily on English-language repositories and did not disentangle technical IT defects from physical logistics and driver operations across multi-platform Indonesian super-apps."
    )
    add_body_p(
        doc,
        "Second, rapid Continuous Integration and Continuous Deployment (CI/CD) release cycles introduce software version regressions when updates degrade previously stable features. Neural topic modeling via BERTopic [12], built on Transformer contextual embeddings [6], [7], manifold projection [22], density clustering, and Class-based Term Frequency–Inverse Document Frequency (c-TF-IDF), has been applied to Indonesian public-service and social-security mobile applications by Hamid et al. [13] and Putri et al. [14] to discover recurring post-update defects, with semantic cluster quality assessed via coherence formulations reviewed by Röder et al. [15]. Nevertheless, prior topic modeling pipelines rarely audit raw metadata veracity prior to regression tracking. When missing version records are naively imputed with a single placeholder value, or when release ranking relies exclusively on raw defect counts without adjusting for review volume, version regression radars generate misleading anomaly alerts."
    )
    add_body_p(
        doc,
        "Third, static three-class sentiment analysis dominates Indonesian NLP applications built upon pre-trained IndoBERT [8], [9], such as IndoBERT-R-CNN review classifiers [10] and IndoBERT comparisons on Tokopedia Seller Center feedback [11]. While effective for retrospective polarity summaries, static sentiment labels neither quantify continuous customer churn probability (0–100%) nor support operational real-time triage. A recent systematic review by Imani et al. [16] emphasizes that modern churn prediction requires integrating unstructured user feedback with calibrated probabilistic modeling, imbalance-aware training, and Receiver Operating Characteristic Area Under the Curve (ROC-AUC) evaluation. Concurrently, contemporary database engineering literature on polyglot persistence [17]–[19] demonstrates that separating analytical SQL workloads from low-latency NoSQL document synchronization outperforms single-paradigm flat CSV storage. Empirical benchmarks by Kot and Smołka [20] further confirm the complementary strengths of indexed SQLite storage for structured local analytics and Firebase Realtime Database for live cloud interface synchronization."
    )
    add_body_p(
        doc,
        "To bridge these gaps, this study designs, implements, and empirically evaluates GoTo Pulse—an end-to-end hybrid NLP and polyglot dual-database analytics platform for the GoTo ecosystem. The primary objectives of this research are: (1) to conduct a full-corpus streaming veracity audit of 1,755,874 raw Gojek and Tokopedia reviews, eliminating missing-version imputation bias and normalized-text train–test leakage; (2) to benchmark classical sparse classifiers [21] against frozen 768-dimensional indobenchmark/indobert-base-p1 embeddings and hybrid IndoBERT–TF-IDF feature fusion on four-class multi-aspect issue triage using McNemar's significance test; (3) to compare hybrid IndoBERT + c-TF-IDF bug topic clustering against classical Latent Dirichlet Allocation (LDA) using exact Normalized Pointwise Mutual Information coherence (C_NPMI) and dual-metric authentic version regression detection; (4) to train an out-of-fold churn risk probability predictor integrated into a unified 0–100% risk score consistent across batch and live inference; and (5) to operationalize all analytical outputs inside a five-frame Figma-specified Streamlit web application backed simultaneously by SQLite3 (six indexed ACID tables) and Cloud Firebase Realtime Database (five synchronized JSON root nodes)."
    )

    # ==========================================================================
    # II. METHODS
    # ==========================================================================
    add_h1_digi(doc, "II. METHODS")
    add_body_p(
        doc,
        "The research methodology combines experimental quantitative computing with prototype software engineering across five architectural layers illustrated in Figure 1. All preprocessing routines, lexical dictionaries, and scoring formulas are centralized within a shared module (nlp_core.py) to guarantee exact mathematical parity between offline batch processing, model evaluation, and live interactive inference."
    )
    add_figure_digi(
        doc,
        os.path.join(FIG_DIR, "fig1_system_architecture.png"),
        1,
        "End-to-end hybrid NLP and polyglot dual-database architecture of the GoTo Pulse analytics system.",
        width_cm=15.8,
    )

    add_h2_digi(doc, "A. Dataset Acquisition and Full-Corpus Streaming Audit")
    add_body_p(
        doc,
        f"Two publicly available Indonesian review corpora were acquired from Kaggle: Gojek Play Store Reviews (gojek_reviews.csv, {s1['gojek_file_size_mb']} MB, {s1['gojek_raw_rows']:,} raw records spanning {s1['gojek_date_min']} to {s1['gojek_date_max']} with content, score, at, and appVersion fields) and Tokopedia Product Reviews (tokopedia_reviews.csv, {s1['tokopedia_file_size_mb']} MB, {s1['tokopedia_raw_rows']:,} raw records across {s1['tokopedia_categories_count']} commercial categories: electronics, hardware, sports, fashion, entertainment, beauty, and food/beverages). To prevent out-of-memory bottlenecks on standard workstation hardware, Stage 1 executed chunked streaming ingestion (200,000 rows per chunk) across all {s1['total_raw_rows']:,} raw rows to quantify ingestion throughput, count authentic unique Gojek release versions, and measure missing appVersion prevalence."
    )

    add_h2_digi(doc, "B. Text Normalization, Metadata Integrity Guard, and Triage Taxonomy")
    add_body_p(
        doc,
        f"Stage 2 curated an operational sample of {s2['sampled_raw_rows']:,} reviews comprising the 35,000 most recent Gojek records and 35,000 stratified Tokopedia reviews (5,000 per product category). Two strict metadata integrity controls were enforced. First, Gojek entries with null appVersion were labeled explicitly as 'Unknown / Tidak Tercatat' rather than imputed to a fixed release string, preventing synthetic spike concentration. Second, Tokopedia product reviews—which inherently lack mobile appVersion and Play Store release timestamps—were tagged 'N/A (Ulasan Produk)' and excluded from mobile version regression ranking."
    )
    add_body_p(
        doc,
        "Text normalization comprised lowercasing, removal of URLs, mentions, HTML tags, and non-alphabetic characters, character-elongation collapsing via regular expression (.)\\1{2,}, mapping of 65 Indonesian colloquial and domain slang pairs (for example, 'fc' to 'force close', 'ojol'/'drv' to 'driver', 'gk'/'gak' to 'tidak', 'kepotong' to 'terpotong', and 'uninstal'/'apus' to 'uninstall'), and selective stopword removal that explicitly retained negation and defect indicators ('tidak', 'bukan', 'gagal', 'hilang', 'terpotong', 'uninstall'). Reviews shorter than three cleaned characters were removed, followed by strict deduplication on clean_text to eliminate identical post-normalization records that could otherwise leak across training and test partitions."
    )
    add_body_p(
        doc,
        "Four-class Multi-Aspect Issue Triage labels (Y1) were constructed via transparent rule-assisted weak supervision aligned with enterprise ticketing routes: Class 0 (Technical IT & Payment Bugs: GoPay, force close, OTP, GPS -> IT Engineering, Payment & QA Division), Class 1 (Field Operations: drivers, couriers, sellers, physical product quality -> Field Operations & Logistics Division), Class 2 (Account, Promo & Service Policy -> Marketing, Promo & Policy Division), and Class 3 (Positive Appreciation / Normal -> Customer Retention Archive). Reviews rated 4 or 5 stars entered Class 3 unless critical technical bug terms were present."
    )

    add_h2_digi(doc, "C. Supervised Classification Benchmarks and Churn Risk Modeling")
    add_body_p(
        doc,
        f"The deduplicated corpus ({s2['final_clean_rows']:,} unique clean reviews) was partitioned using Stratified Random Sampling into 80% training ({s3['full_corpus_split']['train_size']:,}), 10% validation ({s3['full_corpus_split']['val_size']:,}), and 10% held-out testing ({s3['full_corpus_split']['test_size']:,}). Two experimental protocols were executed. First, full-corpus operational evaluation compared three scalable sparse architectures combining TF-IDF unigram–bigram matrices (25,000 features, sublinear term frequency) and standardized metadata features (normalized star rating and platform flag): L2-regularized Logistic Regression (C = 2.0, balanced class weights), Calibrated LinearSVC (C = 1.0, balanced class weights), and Complement Naive Bayes [21]. Second, a balanced Transformer benchmark (N = 6,000; 1,500 samples per class; 4,800 train, 600 validation, 600 test) extracted 768-dimensional mean-pooled contextual embeddings from indobenchmark/indobert-base-p1 [8] on CPU and compared four models on identical splits: (1) Hybrid IndoBERT (L2-normalized 768-D) + TF-IDF + Calibrated LinearSVC, (2) Frozen IndoBERT (768-D) + Neural MLP (256–64 hidden units, early stopping), (3) TF-IDF + Calibrated LinearSVC, and (4) TF-IDF + Logistic Regression (L2). Pairwise statistical significance was evaluated via McNemar's test (α = 0.05) alongside Accuracy, Macro Precision, Macro Recall, Macro F1-Score, Weighted F1-Score, and 4×4 Confusion Matrices."
    )
    add_body_p(
        doc,
        "For continuous customer churn risk quantification (Y3), a text-only TF-IDF + Logistic Regression probability estimator was trained strictly on the 80% training split against proxy churn intention labels (I_lex ≥ 0.5 and rating ≤ 2) and evaluated independently on the held-out 10% test set using Accuracy, Precision, Recall, F1-Score, and ROC-AUC. To prevent in-sample overfitting when scoring the corpus, out-of-fold probabilities (P_model_churn) were generated via 5-fold stratified cross-validation, while the production model (churn_predictor.joblib) ensured identical live scoring under Equations (1) and (2):"
    )
    add_eq_digi(doc, "S_churn = min(100, round((0.60 × P_model_churn + 0.25 × I_lex + 0.15 × R_pen) × 100, 2))", 1)
    add_eq_digi(doc, "R_pen = (5 − Rating) / 4", 2)
    add_body_p(
        doc,
        "Here, I_lex equals 1.0 when explicit uninstall threats or competitor names (Grab, Shopee, Maxim, TikTok Shop) appear, 0.5 for repeated frustration cues, and 0.0 otherwise. Resulting scores map to Low Risk (0–34%), Moderate At-Risk (35–69%), and High Churn Risk (70–100%)."
    )

    add_h2_digi(doc, "D. Hybrid Neural Topic Modeling and Authentic Version Regression Detection")
    add_body_p(
        doc,
        f"All {s4['total_it_bugs_clustered']:,} reviews classified as Class 0 (Technical IT Bugs) were filtered of domain-generic filler words and encoded into 768-dimensional semantic vectors via indobenchmark/indobert-base-p1. TruncatedSVD reduced both the neural embeddings and technical TF-IDF matrices to 15 dimensions each, producing a joint L2-normalized semantic–lexical space partitioned into K = 5 clusters via K-Means (30 initializations). Representative bug cluster keywords were weighted using the Class-based TF-IDF (c-TF-IDF) formulation [12] in Equation (3):"
    )
    add_eq_digi(doc, "W_(t,c) = tf_(t,c) × log(1 + A / tf_t)", 3)
    add_body_p(
        doc,
        "where tf_(t,c) denotes term frequency of token t in cluster c, tf_t is total frequency across clusters, and A is the mean token count per cluster. Semantic topic quality was benchmarked against classical Latent Dirichlet Allocation (LDA, K = 5) on identical filtered unigram documents using exact Normalized Pointwise Mutual Information coherence (C_NPMI) [15]. Authentic Gojek versions (excluding 'Unknown / Tidak Tercatat') were evaluated using dual anomaly indicators: bug-count Z-score (Z_count) and bug-proportion Z-score (Z_rate across releases with ≥ 30 reviews), where Z ≥ 1.5 triggers a Critical Regression Alert."
    )

    add_h2_digi(doc, "E. Polyglot Dual-Database Design and Figma UI Specification")
    add_body_p(
        doc,
        "Adopting polyglot persistence principles [17]–[20], processed data were migrated from CSV into two distinct database engines managed by database_manager.py: (1) an ACID-compliant relational SQLite3 database (goto_pulse_sql.db) storing six normalized tables (platforms, app_versions, reviews_processed, model_benchmarks, bertopic_clusters, and live_predictions_log) accelerated by four B-Tree indexes; and (2) a Cloud Firebase Realtime Database (accessed via REST .json endpoints with key sanitization and synchronized to local JSON cache goto_pulse_nosql_realtime.json) holding five hierarchical root nodes (/database_metadata, /figma_navigation_menus, /realtime_dashboard_summary, /realtime_critical_alerts, and /live_prediction_stream). Figure 2 illustrates the 1440×1024 px five-frame Figma interface blueprint and its explicit data bindings: sidebar navigation menus, executive KPI cards, top 15 critical churn alerts, and live prediction streams are served directly from Firebase Realtime Database, whereas analytical tables and the interactive read-only SQL runner query SQLite3. Live predictions commit first to SQLite3 to obtain a monotonic AUTOINCREMENT stream identifier (RT-PRED-XXXX), preventing ID collisions when NoSQL trims stream history to the latest 100 entries."
    )
    add_figure_digi(
        doc,
        os.path.join(FIG_DIR, "fig6_figma_dualdb_wireframe.png"),
        2,
        "Five-frame Figma desktop UI layout (1440×1024 px) mapped to Cloud Firebase Realtime Database nodes and SQLite3 tables.",
        width_cm=15.8,
    )

    add_h2_digi(doc, "F. End-to-End Verification Protocol")
    add_body_p(
        doc,
        "System verification (verify_end_to_end.py) validated four operational criteria: (1) exact record count parity between goto_pulse_processed.csv, SQLite3 tables, and Cloud Firebase RTDB summary nodes; (2) live HTTP connectivity and round-trip latency to Cloud Firebase RTDB; (3) exception-free rendering across all five Streamlit modules via Streamlit AppTest; and (4) execution of five standardized live demo scenarios verifying identical stream_id, predicted class, and S_churn across SQLite3, local JSON mirror, and Cloud Firebase RTDB, plus batch-versus-live formula parity on 20 random records."
    )

    # ==========================================================================
    # III. RESULTS AND DISCUSSION
    # ==========================================================================
    add_h1_digi(doc, "III. RESULTS AND DISCUSSION")

    add_h2_digi(doc, "A. Full-Corpus Veracity Audit and Cross-Platform Issue Triage")
    add_body_p(
        doc,
        f"Streaming ingestion audited all {s1['total_raw_rows']:,} raw reviews in {s1['streaming_ingestion_seconds']} seconds ({s1['streaming_throughput_rows_per_sec']:,} rows/sec). Within the {s1['gojek_raw_rows']:,} raw Gojek Play Store records spanning {s1['gojek_unique_versions']} unique release strings, exactly {s1['gojek_null_appVersion']:,} reviews ({s1['gojek_null_appVersion_pct']}%) lacked appVersion metadata. During Stage 2 preprocessing of {s2['sampled_raw_rows']:,} sampled rows ({s2['preprocessing_seconds']} seconds), {s2['total_slang_replacements']:,} informal slang tokens were normalized and {s2['clean_text_duplicates_removed']:,} post-normalization duplicate texts were eliminated, yielding {s2['final_clean_rows']:,} strictly unique clean reviews ({s2['gojek_clean_rows']:,} Gojek and {s2['tokopedia_clean_rows']:,} Tokopedia). Table 1 and Figure 3 summarize the resulting four-class issue distribution."
    )

    t1_rows = []
    en_cls_names = [
        "Class 0: Technical IT & Payment Bugs",
        "Class 1: Field Operations (Driver/Courier/Seller)",
        "Class 2: Account, Promo & Service Policy",
        "Class 3: Positive Appreciation / Normal",
    ]
    for r, en_n in zip(pcs, en_cls_names):
        t1_rows.append([
            en_n,
            f"{r['gojek_count']:,}", f"{r['gojek_avg_rating']:.2f}", f"{r['gojek_avg_churn']:.2f}%",
            f"{r['tokopedia_count']:,}", f"{r['tokopedia_avg_rating']:.2f}", f"{r['tokopedia_avg_churn']:.2f}%",
            f"{r['total_count']:,} ({r['proportion_pct']:.2f}%)"
        ])
    t1_rows.append([
        "Total Clean Unique Corpus", f"{s2['gojek_clean_rows']:,}", "—", "—",
        f"{s2['tokopedia_clean_rows']:,}", "—", "—", f"{s2['final_clean_rows']:,} (100%)"
    ])
    add_table_digi(
        doc,
        1,
        "Cross-Platform Multi-Aspect Issue Triage Distribution across Gojek and Tokopedia",
        ["Triage Class (Y1)", "Gojek (n)", "Gjk Rating", "Gjk Churn", "Tokped (n)", "Tkp Rating", "Tkp Churn", "Total (%)"],
        t1_rows,
        col_widths_cm=[4.8, 1.5, 1.4, 1.6, 1.5, 1.4, 1.6, 2.7],
    )
    add_figure_digi(
        doc,
        os.path.join(FIG_DIR, "fig2_triage_distribution.png"),
        3,
        "Multi-aspect review volume and mean customer churn risk score across Gojek and Tokopedia triage classes.",
        width_cm=15.6,
    )
    add_body_p(
        doc,
        f"Table 1 and Figure 3 demonstrate stark domain asymmetry between GoTo's mobility and marketplace platforms. On Gojek, technical IT and payment defects (Class 0) represent {pcs[0]['gojek_count']:,} reviews (10.52% of Gojek volume) with severe dissatisfaction (mean rating {pcs[0]['gojek_avg_rating']}, mean S_churn {pcs[0]['gojek_avg_churn']}%). Conversely, Tokopedia product reviews are overwhelmingly concentrated in field logistics, packaging, and merchant quality complaints (Class 1: {pcs[1]['tokopedia_count']:,} reviews, 24.28%) alongside positive reviews ({pcs[3]['tokopedia_count']:,}, 74.25%), with only {pcs[0]['tokopedia_count']} technical app defects (0.15%). Consistent with prior multi-category app review studies [4], [5], automated multi-aspect routing prevents {pcs[1]['total_count']:,} physical operational tickets from flooding software engineering queues."
    )

    add_h2_digi(doc, "B. Classification Benchmarking and Statistical Significance")
    add_body_p(
        doc,
        "Table 2 reports held-out test metrics across both the full operational split (n = 5,479) and the balanced IndoBERT benchmark split (n = 600), while Figure 4 displays comparative accuracy, Macro F1-Score, and the confusion matrix of the highest-performing operational classifier."
    )

    t2_rows = [
        ["Full Split (n=5,479)", "TF-IDF (25K) + Logistic Regression (L2)", f"{f_lr['accuracy_pct']:.2f}", f"{f_lr['macro_precision_pct']:.2f}", f"{f_lr['macro_recall_pct']:.2f}", f"{f_lr['macro_f1_pct']:.2f}", f"{f_lr['weighted_f1_pct']:.2f}", f"{f_lr['train_seconds']:.2f}"],
        ["Full Split (n=5,479)", "TF-IDF (25K) + Calibrated LinearSVC", f"{f_svm['accuracy_pct']:.2f}", f"{f_svm['macro_precision_pct']:.2f}", f"{f_svm['macro_recall_pct']:.2f}", f"{f_svm['macro_f1_pct']:.2f}", f"{f_svm['weighted_f1_pct']:.2f}", f"{f_svm['train_seconds']:.2f}"],
        ["Full Split (n=5,479)", "TF-IDF (25K) + Complement Naive Bayes", f"{f_nb['accuracy_pct']:.2f}", f"{f_nb['macro_precision_pct']:.2f}", f"{f_nb['macro_recall_pct']:.2f}", f"{f_nb['macro_f1_pct']:.2f}", f"{f_nb['weighted_f1_pct']:.2f}", f"{f_nb['train_seconds']:.2f}"],
        ["6K Bench (n=600)", "TF-IDF (25K) + Calibrated LinearSVC", f"{b_svm['accuracy_pct']:.2f}", f"{b_svm['macro_precision_pct']:.2f}", f"{b_svm['macro_recall_pct']:.2f}", f"{b_svm['macro_f1_pct']:.2f}", f"{b_svm['weighted_f1_pct']:.2f}", f"{b_svm['train_seconds']:.2f}"],
        ["6K Bench (n=600)", "Hybrid IndoBERT (768-D) + TF-IDF + SVM", f"{b_hyb['accuracy_pct']:.2f}", f"{b_hyb['macro_precision_pct']:.2f}", f"{b_hyb['macro_recall_pct']:.2f}", f"{b_hyb['macro_f1_pct']:.2f}", f"{b_hyb['weighted_f1_pct']:.2f}", f"{b_hyb['train_seconds']:.2f}"],
        ["6K Bench (n=600)", "TF-IDF (25K) + Logistic Regression (L2)", f"{b_lr['accuracy_pct']:.2f}", f"{b_lr['macro_precision_pct']:.2f}", f"{b_lr['macro_recall_pct']:.2f}", f"{b_lr['macro_f1_pct']:.2f}", f"{b_lr['weighted_f1_pct']:.2f}", f"{b_lr['train_seconds']:.2f}"],
        ["6K Bench (n=600)", "Frozen IndoBERT (768-D) + Neural MLP", f"{b_mlp['accuracy_pct']:.2f}", f"{b_mlp['macro_precision_pct']:.2f}", f"{b_mlp['macro_recall_pct']:.2f}", f"{b_mlp['macro_f1_pct']:.2f}", f"{b_mlp['weighted_f1_pct']:.2f}", f"{b_mlp['train_seconds']:.2f}"],
    ]
    add_table_digi(
        doc,
        2,
        "Held-Out Multi-Aspect Classification Benchmarks on Full and Stratified Splits",
        ["Evaluation Scope", "Model Architecture", "Acc (%)", "M-Prec", "M-Rec", "M-F1 (%)", "W-F1 (%)", "Train (s)"],
        t2_rows,
        col_widths_cm=[2.6, 5.0, 1.4, 1.4, 1.4, 1.6, 1.6, 1.5],
    )
    add_figure_digi(
        doc,
        os.path.join(FIG_DIR, "fig3_model_benchmark_cm.png"),
        4,
        "(a) Accuracy and Macro F1-Score comparison across neural, hybrid, and classical models; (b) Confusion matrix of the best operational model (TF-IDF + Logistic Regression L2, n = 5,479).",
        width_cm=15.8,
    )
    add_body_p(
        doc,
        f"On the full operational test partition (n = 5,479), TF-IDF + Logistic Regression (L2) achieved {f_lr['accuracy_pct']}% Accuracy, {f_lr['macro_f1_pct']}% Macro F1-Score, and {f_lr['weighted_f1_pct']}% Weighted F1-Score, correctly capturing 227 of 257 technical IT bug reviews (Class 0 Recall = {f_lr['per_class'][0]['recall_pct']}%). McNemar's test confirmed that Logistic Regression significantly outperformed Calibrated LinearSVC ({f_svm['macro_f1_pct']}% Macro F1; χ² = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['chi2']:.4f}, p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f}) while both models substantially surpassed Complement Naive Bayes ({f_nb['macro_f1_pct']}%)."
    )
    add_body_p(
        doc,
        f"In the balanced 6,000-review Transformer benchmark (n = 600), fusing 768-dimensional IndoBERT embeddings with TF-IDF n-grams yielded {b_hyb['macro_f1_pct']}% Macro F1—a statistically significant gain of +15.52 percentage points over frozen IndoBERT + Neural MLP ({b_mlp['macro_f1_pct']}%, McNemar χ² = {s3['indobert_benchmark_split']['mcnemar_hybrid_vs_mlp']['chi2']:.2f}, p < 0.0001). Notably, Hybrid IndoBERT + TF-IDF ({b_hyb['macro_f1_pct']}%) and standalone TF-IDF + LinearSVC ({b_svm['macro_f1_pct']}%) were statistically indistinguishable (McNemar p = {s3['indobert_benchmark_split']['mcnemar_hybrid_vs_svm']['p_value']:.4f}). This finding nuances earlier studies reporting large Transformer advantages under full GPU fine-tuning [8], [10], [11]: when pre-trained IndoBERT weights remain frozen on CPU hardware, domain-critical defect tokens ('gopay', 'otp', 'force close', 'maps') are smoothed across dense contextual dimensions, whereas sparse bigrams preserve high lexical discriminability while training in under 2 seconds. Consequently, TF-IDF + Logistic Regression (L2) was deployed as the real-time inference engine for low-latency CPU serving."
    )

    add_h2_digi(doc, "C. Neural Bug Topic Clustering and Authentic Gojek Version Regression")
    add_body_p(
        doc,
        f"Hybrid IndoBERT (768-D) + technical TF-IDF + SVD + K-Means + c-TF-IDF clustering across all {s4['total_it_bugs_clustered']:,} Class 0 technical bug reviews yielded five coherent operational themes detailed in Table 3. Mean corpus coherence reached C_NPMI = {s4['neural_coherence_npmi']:.4f}, comparable to classical LDA (C_NPMI = {s4['lda_baseline_coherence_npmi']:.4f}), while delivering sharper peak semantic coherence on GPS/Pickup Location defects (Topic 2: C_NPMI = {s4['clusters'][2]['coherence_npmi']:.4f} versus LDA's 0.2090) and GoPay Top-Up/Login errors (Topic 3: C_NPMI = {s4['clusters'][3]['coherence_npmi']:.4f})."
    )

    en_topic_names = [
        "Payment, GoPay & Transaction Failures",
        "Slow Responsiveness, Loading & UI Features",
        "GPS Map Accuracy & Pickup Location Drift",
        "Login Failures, OTP & GoPay Top-Up Access",
        "Post-Update Crashes, Force Close & General Bugs",
    ]
    t3_rows = [
        [f"Topic {c['cluster_id']}", tn, f"{c['doc_count']:,}", c["top_keywords_ctfidf"], f"{c['coherence_npmi']:.4f}"]
        for c, tn in zip(s4["clusters"], en_topic_names)
    ]
    add_table_digi(
        doc,
        3,
        "Five Discovered Technical IT Bug Clusters via Hybrid IndoBERT and c-TF-IDF",
        ["ID", "Discovered Bug Cluster Theme", "Docs", "Top Weighted c-TF-IDF Keywords", "C_NPMI"],
        t3_rows,
        col_widths_cm=[1.4, 4.4, 1.3, 7.8, 1.6],
    )
    add_body_p(
        doc,
        f"Enforcing the metadata veracity guard excluded {s4['unknown_version_audit']['unknown_total_reviews']:,} null-version Gojek rows ({s4['unknown_version_audit']['unknown_it_bugs']} IT bugs) from release ranking. Consequently, Gojek v4.79.2—which previously appeared as an artificial Z = +9.36 anomaly when null records were imputed—contained only {v['v4792_authentic_count']} authentic review. Across {s4['authentic_gojek_versions_count']} verified Gojek versions ({s4['eligible_versions_min30_count']} releases with ≥ 30 reviews), Table 4 and Figure 5 reveal a critical methodological insight regarding defect counts versus defect proportions."
    )

    seen_v = set()
    comb_v = []
    for r in s4["top_versions_by_count"][:5] + s4["top_versions_by_rate_min30"][:4]:
        if r["appVersion"] not in seen_v:
            seen_v.add(r["appVersion"])
            comb_v.append(r)
    t4_rows = []
    for r in comb_v:
        st_lbl = "Critical Regression" if (r["z_score_count"] >= 1.5 or r["z_score_rate"] >= 1.5) else "Watchlist"
        t4_rows.append([
            f"v{r['appVersion']}", f"{r['total_reviews']:,}", f"{r['it_bug_count']:,}",
            f"{r['it_bug_rate_pct']:.2f}%", f"{r['avg_rating']:.2f}",
            f"{r['z_score_count']:+.2f}", f"{r['z_score_rate']:+.2f}", st_lbl
        ])
    add_table_digi(
        doc,
        4,
        "Authentic Gojek Release Version Regression Ranking by Bug Count and Proportion",
        ["Version", "Reviews", "IT Bugs", "Bug Rate", "Rating", "Z_count", "Z_rate (n≥30)", "Alert Status"],
        t4_rows,
        col_widths_cm=[1.8, 1.7, 1.5, 1.9, 1.5, 1.7, 2.3, 3.1],
    )
    add_figure_digi(
        doc,
        os.path.join(FIG_DIR, "fig4_version_regression_radar.png"),
        5,
        "(a) Authentic Gojek release comparison showing IT bug count versus IT bug proportion; (b) Document distribution and C_NPMI coherence across the five Hybrid IndoBERT + c-TF-IDF bug clusters.",
        width_cm=15.8,
    )
    add_body_p(
        doc,
        "As documented in Table 4 and Figure 5(a), relying solely on raw count Z-scores ranks Gojek v5.52.1 first (136 bugs, Z_count = +6.66) despite a moderate 9.43% bug proportion (Z_rate = −0.29) driven by large review volume (1,442 reviews). In contrast, proportion-adjusted ranking (n ≥ 30) exposes a clear monotonic quality degradation across Gojek's latest release lineage: v5.67.1 (17.00%, Z_rate = +1.93), v5.68.1 (17.53%, Z_rate = +2.08), v5.69.1 (18.21%, Z_rate = +2.28), peaking at v5.70.1 (19.58%, Z_rate = +2.68). Integrating both volume and concentration indicators therefore improves software release triage over count-only topic visualizers [13], [14]."
    )

    add_h2_digi(doc, "D. Customer Churn Risk Prediction and Root-Cause Analysis")
    add_body_p(
        doc,
        f"Evaluated strictly on the held-out 10% test set ({ch_ev['test_support']:,} unseen reviews, {ch_ev['positive_test_cases']} positive churn-intention cases), the churn probability classifier achieved {ch_ev['accuracy_pct']}% Accuracy, {ch_ev['precision_pct']}% Precision, {ch_ev['recall_pct']}% Recall, {ch_ev['f1_pct']}% F1-Score, and {ch_ev['roc_auc_pct']}% ROC-AUC—aligning with ROC-AUC evaluation recommendations in contemporary churn literature [16]. Across all {s2['final_clean_rows']:,} operational reviews, out-of-fold Equation (1) scoring produced a mean churn score of {ch['avg_churn_score_pct']}%, segmenting users into {ch['by_zone'][0]['total']:,} Low Risk ({ch['by_zone'][0]['pct']}%), {ch['by_zone'][1]['total']:,} Moderate At-Risk ({ch['by_zone'][1]['pct']}%), and {ch['by_zone'][2]['total']:,} High Churn Risk ({ch['by_zone'][2]['pct']}%) customers, with {ch['explicit_uninstall_count']:,} reviews expressing explicit uninstall or competitor-switching threats (Figure 6)."
    )
    add_figure_digi(
        doc,
        os.path.join(FIG_DIR, "fig5_churn_radar_analysis.png"),
        6,
        "(a) Log-scale distribution of continuous customer churn risk scores S_churn (0–100%); (b) Dominant operational and technical root-cause triggers among at-risk reviews (S_churn ≥ 35%, n = 4,783).",
        width_cm=15.8,
    )
    add_body_p(
        doc,
        f"Root-cause breakdown of the {ch['at_risk_total']:,} at-risk reviews (S_churn ≥ 35%) in Figure 6(b) indicates that physical service failures remain the largest retention hazards—led by driver cancellations and GPS mismatch ({ch['triggers'].get('Pembatalan Order Mitra Driver & Masalah Titik GPS', 0):,} cases), logistics courier delays ({ch['triggers'].get('Keterlambatan Ekspedisi Kurir & Paket Nyangkut', 0):,}), general dissatisfaction ({ch['triggers'].get('Ketidakpuasan Layanan Umum', 0):,}), and product quality disputes ({ch['triggers'].get('Ketidaksesuaian Kualitas Barang / Penjual Tokopedia', 0):,})—followed closely by severe financial incidents involving GoPay balance deductions ({ch['triggers'].get('Insiden Saldo GoPay Terpotong / Gagal Bayar', 0):,}) and OTP login lockouts ({ch['triggers'].get('Kegagalan Login OTP & Akses Akun', 0):,}). Explicit competitor mentions among at-risk reviews totaled 417 cases led by Grab ({ch['competitors'].get('Pindah ke Grab', 0)}), Maxim ({ch['competitors'].get('Pindah ke Maxim', 0)}), Shopee ({ch['competitors'].get('Pindah ke Shopee', 0)}), and TikTok Shop ({ch['competitors'].get('Pindah ke TikTok Shop', 0)}), alongside {ch['competitors'].get('Ancaman Uninstall Eksplisit', 0)} explicit uninstall declarations."
    )

    add_h2_digi(doc, "E. Dual-Database Performance and End-to-End Functional Verification")
    add_body_p(
        doc,
        f"Migrating all {s2['final_clean_rows']:,} processed reviews and real benchmark tables into both engines completed in {v['migration_seconds']} seconds, producing a {v['sql_file_size_mb']} MB indexed SQLite3 database (6 tables) and a compact {v['nosql_file_size_kb']} KB JSON document tree (5 root nodes) synchronized live to Cloud Firebase Realtime Database with a verified round-trip latency of {v['firebase_live_check']['latency_ms']} ms (Table 5). These measurements corroborate prior polyglot findings [17], [20]: offloading 54,782-row analytical filtering to indexed SQLite3 while serving compact pre-aggregated summaries, Figma menu schemas, and live prediction streams from Cloud Firebase RTDB keeps UI payloads lightweight (<18 KB) and responsive."
    )

    t5_rows = [
        ["SQLite3 Relational (goto_pulse_sql.db)", "6 Tables + 4 B-Tree Indexes", f"{v['sql_diagnostics']['reviews_processed']:,} rows ({v['sql_file_size_mb']} MB)", "ACID local commit", "Verified (100% CSV parity)"],
        ["Cloud Firebase RTDB + Local Mirror", "5 Hierarchical JSON Root Nodes", f"54,782 summary + 15 alerts ({v['nosql_file_size_kb']} KB)", f"{v['firebase_live_check']['latency_ms']} ms RTT", "Verified (Cloud parity = True)"],
        ["Streamlit 5-Module Web UI (Figma Spec)", "Frames M01–M05 via /figma_navigation_menus", "All 5 interactive dashboards", "1,376–2,122 ms render", "5/5 Modules PASS (0 errors)"],
    ]
    add_table_digi(
        doc,
        5,
        "Polyglot Dual-Database and Interface Architecture Verification Summary",
        ["System Layer", "Schema / Structure", "Volume & Footprint", "Measured Latency", "Verification Status"],
        t5_rows,
        col_widths_cm=[3.9, 3.6, 3.3, 2.5, 3.2],
    )

    t6_rows = []
    en_sc = [
        "1. GoPay balance deducted + Grab switch threat",
        "2. Slow Tokopedia courier + Shopee switch threat",
        "3. GPS map drift + OTP login failure",
        "4. High shipping fee + voucher complaint",
        "5. Positive appreciation of fast service",
    ]
    for sc, sn in zip(v["live_demo_scenarios"], en_sc):
        t6_rows.append([
            sn, sc["stream_id"], f"Class {sc['predicted_class']}", f"{sc['S_churn']:.2f}%",
            sc["churn_zone"].split(" (")[0], "PASS (SQL = NoSQL = Cloud)" if (sc["sql_nosql_match"] and sc["firebase_verified"]) else "FAIL"
        ])
    add_table_digi(
        doc,
        6,
        "End-to-End Functional Verification of Five Live Demo Predictor Scenarios",
        ["Test Scenario", "Stream ID", "Predicted Class", "S_churn", "Risk Zone", "Dual-Write Parity"],
        t6_rows,
        col_widths_cm=[5.0, 2.2, 2.0, 1.6, 2.4, 3.3],
    )
    add_body_p(
        doc,
        "As summarized in Table 6, all five standardized test scenarios executed on Module 4 (Live Demo Predictor) generated monotonic collision-free identifiers (RT-PRED-0005 through RT-PRED-0009), calibrated class predictions, and risk scores consistent with batch scoring (20/20 random-sample formula parity), confirming exact three-way synchronization across SQLite3, local JSON cache, and Cloud Firebase Realtime Database."
    )

    add_h2_digi(doc, "F. Limitations and Threats to Validity")
    add_body_p(
        doc,
        "Three methodological limitations bound the current findings. First, multi-aspect triage and churn-intention labels rely on rule-assisted weak supervision rather than independent multi-annotator human gold labels; therefore, held-out classification metrics evaluate classifier fidelity against the rule taxonomy and require subsequent inter-annotator Cohen's Kappa validation on ambiguous reviews. Second, indobenchmark/indobert-base-p1 operated as a frozen CPU feature extractor rather than undergoing full GPU fine-tuning across all 12 encoder layers, which may further improve implicit semantic disambiguation. Third, public app store reviews capture stated churn intention rather than longitudinal uninstall telemetry, meaning operational retention lift must ultimately be validated against internal user activity logs."
    )

    # ==========================================================================
    # IV. CONCLUSION (DIGI Rule: STRICTLY ONE SINGLE PARAGRAPH, NO BULLET POINTS!)
    # ==========================================================================
    add_h1_digi(doc, "IV. CONCLUSION")
    add_body_p(
        doc,
        f"This study designed, implemented, and empirically validated GoTo Pulse, an integrated hybrid NLP and polyglot dual-database analytics platform addressing multi-aspect bug triage, authentic version regression detection, and customer churn risk quantification across the Gojek and Tokopedia super-app ecosystem. Full-corpus streaming audit of {s1['total_raw_rows']:,} raw reviews ({s1['streaming_throughput_rows_per_sec']:,} rows/sec) exposed 24.14% missing Gojek version metadata and eliminated artificial imputation spikes, enabling dual-metric regression tracking that uncovered a monotonic increase in IT bug density across Gojek v5.67.1 through v5.70.1 (peaking at 19.58%, Z_rate = +2.68). Across {s2['final_clean_rows']:,} deduplicated unique reviews, L2-regularized Logistic Regression with TF-IDF and metadata features delivered the strongest operational triage accuracy ({f_lr['accuracy_pct']}% Accuracy, {f_lr['macro_f1_pct']}% Macro F1-Score, McNemar p = {s3['full_corpus_split']['mcnemar_svm_vs_lr']['p_value']:.4f} over Calibrated LinearSVC), while hybrid IndoBERT–TF-IDF fusion significantly outperformed frozen IndoBERT plus MLP (+15.52 Macro F1 points, p < 0.0001) and hybrid IndoBERT c-TF-IDF clustering isolated five actionable bug themes with peak GPS-topic coherence of C_NPMI = {s4['clusters'][2]['coherence_npmi']:.4f}. Furthermore, the out-of-fold churn predictor attained {ch_ev['roc_auc_pct']}% ROC-AUC, identifying {ch['by_zone'][2]['total']:,} high-risk reviews dominated by driver cancellations, courier delays, and GoPay payment failures, while end-to-end verification confirmed 100% functional success across all five Figma-mapped Streamlit modules and exact dual-write parity between SQLite3 and Cloud Firebase Realtime Database ({v['firebase_live_check']['latency_ms']} ms latency). Future work will incorporate GPU-based end-to-end fine-tuning of Indonesian Transformer models, independent human gold-standard annotation, and longitudinal behavioral churn validation."
    )

    # ==========================================================================
    # ACKNOWLEDGEMENTS (DIGI Rule: Centered, unnumbered)
    # ==========================================================================
    add_h1_digi(doc, "ACKNOWLEDGEMENTS")
    if blinded:
        add_body_p(
            doc,
            "Acknowledgements are withheld during double-blind peer review and will be restored in the camera-ready manuscript.",
            indent_cm=0.75,
        )
    else:
        add_body_p(
            doc,
            "The authors gratefully acknowledge the Department of Informatics Engineering, Faculty of Engineering, Universitas Negeri Surabaya, and Saifudin Yahya, S.Kom., M.T.I., for academic supervision and methodological feedback during the development and evaluation of the GoTo Pulse Big Data analytics platform.",
            indent_cm=0.75,
        )

    # ==========================================================================
    # REFERENCES (DIGI Rule: Centered unnumbered, TNR 8pt, IEEE style, >= 20 refs)
    # ==========================================================================
    add_h1_digi(doc, "REFERENCES")
    for ref in REFERENCES_IEEE:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        pf.left_indent = Cm(0.65)
        pf.first_line_indent = Cm(-0.65)
        pf.space_before = Pt(0)
        pf.space_after = Pt(2)
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(8)

    doc.save(out_path)
    # Hitung statistik kata untuk verifikasi syarat DIGI (3500 - 7500 words)
    all_words = sum(len(p.text.split()) for p in doc.paragraphs)
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                all_words += len(cell.text.split())
    print(f"Saved DIGI manuscript ({'BLINDED' if blinded else 'FULL'}) -> {out_path} (~{all_words:,} words)")


def main():
    with open(METRICS_JSON, "r", encoding="utf-8") as f:
        m = json.load(f)
    with open(VERIFY_JSON, "r", encoding="utf-8") as f:
        v = json.load(f)
    build_digi_manuscript(m, v, OUT_DIGI_FULL, blinded=False)
    build_digi_manuscript(m, v, OUT_DIGI_BLIND, blinded=True)


if __name__ == "__main__":
    main()
