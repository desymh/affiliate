import streamlit as st
import pandas as pd
import re
import io
import sqlite3
from datetime import datetime
import database as db
import model_engine as engine

st.set_page_config(
    page_title="AffiliPick — Shopee Affiliate Tool",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inisialisasi DB & Model
db.init_db()
model, feature_names, class_names, eval_metrics = engine.load_or_train_model()

# State Navigasi & Data
if "page" not in st.session_state:
    st.session_state.page = "Analisis & Rekomendasi"
if "num_candidates" not in st.session_state:
    st.session_state.num_candidates = 4
if "analysis_results" not in st.session_state:
    st.session_state.analysis_results = None
if "saved_details" not in st.session_state:
    st.session_state.saved_details = set()
if "is_importing" not in st.session_state:
    st.session_state.is_importing = False

# Contoh data default agar saat pertama dibuka sudah terisi realistis seperti desain
DEFAULT_SAMPLES = [
    {"nama": "", "harga": "", "terjual": "", "komisi": ""},
    {"nama": "", "harga": "", "terjual": "", "komisi": ""},
    {"nama": "", "harga": "", "terjual": "", "komisi": ""},
    {"nama": "", "harga": "", "terjual": "", "komisi": ""},
    {"nama": "", "harga": "", "terjual": "", "komisi": ""},
]

def format_ribuan(angka) -> str:
    try:
        val = int(angka)
    except (ValueError, TypeError):
        return ""
    if val <= 0:
        return ""
    return f"{val:,}".replace(",", ".")


def parse_int_ribuan(val) -> int:
    if val is None:
        return 0
    digits = re.sub(r"\D", "", str(val))
    return int(digits) if digits else 0


def parse_float_komisi(val) -> float:
    if val is None:
        return 0.0
    cleaned = str(val).strip().replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


if "inputs" not in st.session_state:
    st.session_state.inputs = [dict(item) for item in DEFAULT_SAMPLES]
    for i, item in enumerate(st.session_state.inputs):
        st.session_state[f"harga_str_{i}"] = format_ribuan(item["harga"])
        st.session_state[f"terjual_str_{i}"] = format_ribuan(item["terjual"])

# CSS Presisi Meniru Desain SaaS Referensi
st.markdown("""
<style>
@import url('https://googleapis.com');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    color: #0F172A;
}

/* Sembunyikan elemen bawaan Streamlit */
#MainMenu, footer, header[data-testid="stHeader"],
[data-testid="stAppDeployButton"],
[data-testid="stSidebarCollapseButton"],
[data-testid="collapsedControl"],
a.header-anchor {
    display: none !important;
}

.stApp {
    background-color: #F8FAFC !important;
}

.block-container {
    padding-top: 1.8rem !important;
    padding-bottom: 2.5rem !important;
    padding-left: 2.2rem !important;
    padding-right: 2.2rem !important;
    max-width: 1380px !important;
}

/* Sidebar Permanen */
section[data-testid="stSidebar"] {
    background-color: #FFFFFF !important;
    border-right: 1px solid #E2E8F0 !important;
    min-width: 245px !important;
    max-width: 245px !important;
    transform: none !important;
    visibility: visible !important;
}
section[data-testid="stSidebar"] > div:first-child {
    padding-top: 1.5rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
}

/* Tombol Menu Sidebar */
section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
    gap: 0.35rem !important;
}
section[data-testid="stSidebar"] .stButton > button {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    text-align: left !important;
    padding: 0.6rem 0.9rem !important;
    width: 100% !important;
    border: none !important;
    border-radius: 10px !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    box-shadow: none !important;
    margin-bottom: 2px !important;
    transition: all 0.15s ease;
}
section[data-testid="stSidebar"] .stButton > button > div,
section[data-testid="stSidebar"] .stButton > button p {
    text-align: left !important;
    justify-content: flex-start !important;
    width: 100% !important;
    margin: 0 !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background-color: #FFF5F2 !important;
    color: #EE4D2D !important;
    font-weight: 600 !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
    background-color: transparent !important;
    color: #475569 !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
    background-color: #F1F5F9 !important;
    color: #0F172A !important;
}
section[data-testid="stSidebar"] [data-testid="stElementContainer"] {
    margin-bottom: -6px !important;
}
section[data-testid="stSidebar"] .stButton > button span[data-testid="stIconMaterial"] {
    font-size: 18px !important;
    margin-right: 8px !important;
    vertical-align: middle !important;
}

/* Container Kartu Putih */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px !important;
    padding: 1.25rem 1.4rem !important;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03) !important;
}

/* Input Field Bersih tanpa tombol +/- */
input[type="number"]::-webkit-inner-spin-button,
input[type="number"]::-webkit-outer-spin-button {
    -webkit-appearance: none;
    margin: 0;
}
input[type="number"] {
    -moz-appearance: textfield;
}
div[data-baseweb="input"] {
    background-color: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 8px !important;
}
div[data-baseweb="input"]:focus-within {
    border-color: #EE4D2D !important;
    box-shadow: 0 0 0 2px rgba(238, 77, 45, 0.12) !important;
}

/* Tombol Utama Oranye */
.stButton > button[kind="primary"] {
    background-color: #EE4D2D !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    padding: 0.55rem 1.2rem !important;
}
.stButton > button[kind="primary"]:hover {
    background-color: #D93E1F !important;
}

/* Tombol Sekunder Putih */
.stButton > button[kind="secondary"] {
    background-color: #FFFFFF !important;
    color: #334155 !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    font-size: 13px !important;
}
.stButton > button[kind="secondary"]:hover {
    background-color: #F8FAFC !important;
    border-color: #CBD5E1 !important;
}

/* Custom Card Top 1 */
.top1-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 5px solid #10B981;
    border-radius: 12px;
    padding: 1.3rem 1.5rem;
    margin-top: 1rem;
    margin-bottom: 1.2rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
}
.badge-top1 {
    display: inline-block;
    background: #ECFDF5;
    color: #059669;
    font-size: 11px;
    font-weight: 700;
    padding: 3px 10px;
    border-radius: 999px;
    letter-spacing: 0.4px;
    margin-bottom: 6px;
}
.kpi-box {
    background: #F8FAFC;
    border: 1px solid #F1F5F9;
    border-radius: 8px;
    padding: 0.75rem 1rem;
}
.kpi-title {
    font-size: 13px;
    font-weight: 600;
    color: #0F172A;
}
.kpi-sub {
    font-size: 11px;
    color: #64748B;
    margin-top: 2px;
}
.pill-high { background:#DCFCE7; color:#15803D; padding:3px 10px; border-radius:999px; font-size:11.5px; font-weight:600; }
.pill-med  { background:#FEF3C7; color:#B45309; padding:3px 10px; border-radius:999px; font-size:11.5px; font-weight:600; }
.pill-low  { background:#FEE2E2; color:#B91C1C; padding:3px 10px; border-radius:999px; font-size:11.5px; font-weight:600; }
.rank-badge-1 { background:#10B981; color:#FFF; padding:2px 9px; border-radius:999px; font-size:11.5px; font-weight:700; }
.rank-badge-other { background:#94A3B8; color:#FFF; padding:2px 9px; border-radius:999px; font-size:11.5px; font-weight:700; }
</style>
""", unsafe_allow_html=True)

# ================= SIDEBAR =================
with st.sidebar:
    st.markdown("""
    <div style="display:flex; align-items:center; gap:10px; padding: 0 6px 22px 6px;">
        <div style="width:34px; height:34px; background:#FFF5F2; border:1px solid #FED7AA; border-radius:9px; display:flex; align-items:center; justify-content:center; color:#EE4D2D; font-weight:700; font-size:16px;">A</div>
        <div>
            <div style="font-size:16px; font-weight:700; color:#0F172A; line-height:1.1;">AffiliPick</div>
            <div style="font-size:11px; color:#64748B; margin-top:2px;">Shopee Affiliate Tool</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    menus = [
        ("Analisis & Rekomendasi", ":material/bar_chart:  Analisis & Rekomendasi"),
        ("Riwayat Analisis", ":material/history:  Riwayat Analisis"),
        ("Evaluasi & Aturan Model", ":material/account_tree:  Evaluasi & Aturan Model"),
        ("Input Dataset", ":material/database:  Input Dataset"),
    ]
    for page_key, label in menus:
        btn_type = "primary" if st.session_state.page == page_key else "secondary"
        if st.button(label, key=f"nav_{page_key}", type=btn_type, use_container_width=True):
            st.session_state.page = page_key
            st.rerun()

    st.markdown("""
    <div style="position:fixed; bottom:20px; left:22px; font-size:12px; color:#64748B;">
        👤 &nbsp;Akun Afiliasi • Pemula
    </div>
    """, unsafe_allow_html=True)

# ================= HALAMAN 1: ANALISIS & REKOMENDASI =================
if st.session_state.page == "Analisis & Rekomendasi":
    col_title, col_ctrl = st.columns([6.5, 3.5])
    with col_title:
        st.markdown("""
        <div style="font-size:22px; font-weight:700; color:#0F172A;">Analisis & Rekomendasi Produk</div>
        <div style="font-size:13.5px; color:#64748B; margin-top:2px;">Bandingkan kandidat produk untuk mendapatkan rekomendasi potensi komisi tertinggi</div>
        """, unsafe_allow_html=True)

    with col_ctrl:
        c_lbl, c_3, c_4, c_5, c_rst = st.columns([2.6, 1, 1, 1, 1.1])
        with c_lbl:
            st.markdown("<div style='font-size:12.5px; font-weight:600; color:#334155; padding-top:8px; text-align:right;'>Jumlah Kandidat:</div>", unsafe_allow_html=True)
        for idx_btn, n_val in enumerate([3, 4, 5]):
            with [c_3, c_4, c_5][idx_btn]:
                t = "primary" if st.session_state.num_candidates == n_val else "secondary"
                if st.button(str(n_val), key=f"cnt_{n_val}", type=t, use_container_width=True):
                    st.session_state.num_candidates = n_val
                    st.rerun()
        with c_rst:
            if st.button("↻", key="btn_reset_top", type="secondary", help="Reset Form", use_container_width=True):
                st.session_state.inputs = [{"nama": "", "harga": "", "terjual": "", "komisi": ""} for _ in range(5)]
                for i in range(5):
                    st.session_state[f"harga_str_{i}"] = ""
                    st.session_state[f"terjual_str_{i}"] = ""
                    st.session_state[f"komisi_{i}"] = ""
                st.session_state.analysis_results = None
                st.rerun()

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Kartu Input Kandidat Produk
    with st.container(border=True):
        st.markdown("""
        <div style="font-size:15.5px; font-weight:700; color:#0F172A;">Daftar Kandidat Produk</div>
        <div style="font-size:12.5px; color:#64748B; margin-bottom:14px;">Masukkan minimal 3 kandidat produk untuk dianalisis model Decision Tree</div>
        """, unsafe_allow_html=True)

        # Header Kolom
        h1, h2, h3, h4, h5 = st.columns([0.45, 3.6, 2.0, 2.0, 1.6])
        h1.markdown("<div style='font-size:12px; font-weight:600; color:#475569;'>No.</div>", unsafe_allow_html=True)
        h2.markdown("<div style='font-size:12px; font-weight:600; color:#475569;'>Nama Produk</div>", unsafe_allow_html=True)
        h3.markdown("<div style='font-size:12px; font-weight:600; color:#475569;'>Harga (Rp)</div>", unsafe_allow_html=True)
        h4.markdown("<div style='font-size:12px; font-weight:600; color:#475569;'>Terjual / Bulan (Unit)</div>", unsafe_allow_html=True)
        h5.markdown("<div style='font-size:12px; font-weight:600; color:#475569;'>Komisi (%)</div>", unsafe_allow_html=True)

        n = st.session_state.num_candidates
        collected_rows = []
        for i in range(n):
            c1, c2, c3, c4, c5 = st.columns([0.45, 3.6, 2.0, 2.0, 1.6])
            c1.markdown(f"<div style='font-size:13px; color:#64748B; padding-top:9px;'>{i+1}</div>", unsafe_allow_html=True)
            val_nama = c2.text_input(
                f"in_nama_{i}", value=st.session_state.inputs[i]["nama"],
                placeholder="Kemeja wanita" if i == 0 else "", label_visibility="collapsed"
            )
            val_harga = c3.text_input(
                f"in_harga_{i}", value=format_ribuan(st.session_state.inputs[i]["harga"]),
                placeholder="89.000" if i == 0 else "", label_visibility="collapsed"
            )
            val_terjual = c4.text_input(
                f"in_terjual_{i}", value=format_ribuan(st.session_state.inputs[i]["terjual"]),
                placeholder="4.500" if i == 0 else "", label_visibility="collapsed"
            )
            val_komisi = c5.text_input(
                f"in_komisi_{i}", value=st.session_state.inputs[i]["komisi"] or "",
                placeholder="10.0" if i == 0 else "", label_visibility="collapsed"
            )
            collected_rows.append({
                "nama": val_nama,
                "harga": val_harga,
                "terjual": val_terjual,
                "komisi": val_komisi,
            })

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        _, btn_col = st.columns([7.4, 2.6])
        with btn_col:
            analyze_clicked = st.button("✨ Analisis & Hitung Peringkat", type="primary", use_container_width=True)

    if analyze_clicked:
        active_items = []
        errors = []
        for idx in range(n):
            row = collected_rows[idx]
            nama_val = row["nama"]
            harga_val = row["harga"]
            terjual_val = row["terjual"]
            komisi_val = row["komisi"]
            harga_int = parse_int_ribuan(harga_val)
            terjual_int = parse_int_ribuan(terjual_val)
            komisi_float = parse_float_komisi(komisi_val)
            active_items.append({
                "nama": nama_val,
                "harga": harga_int,
                "terjual": terjual_int,
                "komisi": komisi_float,
            })
            if not nama_val.strip():
                errors.append(f"Baris {idx+1}: Nama produk wajib diisi.")
            if harga_int <= 0 or terjual_int <= 0 or komisi_float <= 0:
                errors.append(f"Baris {idx+1}: Lengkapi seluruh data produk dengan nilai lebih dari 0.")
        if errors:
            for e in errors:
                st.error(e)
        else:
            if model is None:
                st.info("Dataset latih masih kosong. Silakan unggah file Excel di menu Input Dataset lalu latih model terlebih dahulu.")
            else:
                ranked_df, session_id = engine.predict_and_rank(active_items, model)
                st.session_state.analysis_results = (ranked_df, session_id)

    # Hasil Analisis (Top 1 Card + Tabel Peringkat)
    if st.session_state.analysis_results is not None:
        ranked_df, session_id = st.session_state.analysis_results
        top1 = ranked_df.iloc[0]

        st.markdown(f"""
        <div class="top1-card">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:10px;">
                <div>
                    <span class="badge-top1">🏆 REKOMENDASI UTAMA • {top1['hasil_kelas'].upper()}</span>
                    <div style="font-size:20px; font-weight:700; color:#0F172A; margin-top:2px;">{top1['nama_produk']}</div>
                </div>
            </div>
            <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:12px; margin-top:14px;">
                <div class="kpi-box">
                    <div class="kpi-title">💰 Estimasi Komisi: Rp {f"{top1['estimasi_komisi']:,.0f}".replace(",", ".")}</div>
                    <div class="kpi-sub">Harga × Terjual × Komisi%</div>
                </div>
                <div class="kpi-box">
                    <div class="kpi-title">🎯 Confidence Score: {top1['confidence_score']:.1f}%</div>
                    <div class="kpi-sub">Keputusan Aturan Model</div>
                </div>
                <div class="kpi-box">
                    <div class="kpi-title">📋 Aturan Keputusan: {top1['alasan_aturan']}</div>
                    <div class="kpi-sub">Decision Path</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Tabel Hasil Evaluasi & Peringkat Kandidat
        with st.container(border=True):
            st.markdown("<div style='font-size:15.5px; font-weight:700; color:#0F172A; margin-bottom:12px;'>Hasil Evaluasi & Peringkat Kandidat</div>", unsafe_allow_html=True)
            cols_header = st.columns([0.7, 2.5, 1.3, 1.3, 1.0, 1.6, 1.5, 1.1, 1.0])
            headers = ["Rank", "Produk", "Harga", "Terjual", "Komisi", "Estimasi Komisi", "Hasil Prediksi", "Confidence", "Aksi"]
            for c, h in zip(cols_header, headers):
                c.markdown(f"<div style='font-size:12px; font-weight:600; color:#475569; border-bottom:1px solid #E2E8F0; padding-bottom:6px;'>{h}</div>", unsafe_allow_html=True)

            for _, row in ranked_df.iterrows():
                r_cols = st.columns([0.7, 2.5, 1.3, 1.3, 1.0, 1.6, 1.5, 1.1, 1.0])
                rank_cls = "rank-badge-1" if row["peringkat"] == 1 else "rank-badge-other"
                pill_cls = "pill-high" if "Tinggi" in row["hasil_kelas"] else ("pill-med" if "Sedang" in row["hasil_kelas"] else "pill-low")

                r_cols[0].markdown(f"<div style='padding-top:6px;'><span class='{rank_cls}'>#{row['peringkat']}</span></div>", unsafe_allow_html=True)
                r_cols[1].markdown(f"<div style='font-size:13px; font-weight:500; padding-top:6px;'>{row['nama_produk']}</div>", unsafe_allow_html=True)
                r_cols[2].markdown(f"<div style='font-size:13px; padding-top:6px;'>Rp {row['harga_input']:,.0f}</div>", unsafe_allow_html=True)
                r_cols[3].markdown(f"<div style='font-size:13px; padding-top:6px;'>{row['terjual_input']:,} unit</div>", unsafe_allow_html=True)
                r_cols[4].markdown(f"<div style='font-size:13px; padding-top:6px;'>{row['komisi_input']:.1f}%</div>", unsafe_allow_html=True)
                r_cols[5].markdown(f"<div style='font-size:13px; font-weight:600; padding-top:6px;'>Rp {row['estimasi_komisi']:,.0f}</div>", unsafe_allow_html=True)
                r_cols[6].markdown(f"<div style='padding-top:5px;'><span class='{pill_cls}'>{row['hasil_kelas']}</span></div>", unsafe_allow_html=True)
                r_cols[7].markdown(f"<div style='font-size:13px; padding-top:6px;'>{row['confidence_score']:.1f}%</div>", unsafe_allow_html=True)

                detail_id = int(row["id_detail"])
                already_saved = detail_id in st.session_state.saved_details
                if r_cols[8].button("Tersimpan" if already_saved else "Simpan", key=f"save_{detail_id}", disabled=already_saved, type="secondary"):
                    db.save_feedback_to_dataset(detail_id)
                    st.session_state.saved_details.add(detail_id)
                    st.rerun()

# ================= HALAMAN 2 & 3 =================
elif st.session_state.page == "Riwayat Analisis":
    st.markdown("<div style='font-size:22px; font-weight:700;'>Riwayat Analisis</div>", unsafe_allow_html=True)
    # Panggil fungsi tampilan riwayat dari database.py
    db.render_history_ui()

elif st.session_state.page == "Evaluasi & Aturan Model":
    st.markdown("<div style='font-size:22px; font-weight:700;'>Evaluasi & Aturan Model</div>", unsafe_allow_html=True)
    if model is None or eval_metrics is None:
        st.info("Belum ada data latih yang cukup untuk evaluasi. Silakan unggah dataset di menu Input Dataset.")
    else:
        # Panggil fungsi tampilan evaluasi & retrain dari model_engine.py
        engine.render_evaluation_ui(model, eval_metrics)

elif st.session_state.page == "Input Dataset":
    st.markdown("<div style='font-size:22px; font-weight:700; color:#0F172A;'>Input Dataset</div>", unsafe_allow_html=True)
    st.markdown("<div style='font-size:13.5px; color:#64748B; margin-bottom:1rem;'>Kelola dataset latih model Decision Tree melalui impor file Excel.</div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("<div style='font-size:15.5px; font-weight:700; color:#0F172A;'>Import Dataset dari File Excel</div>", unsafe_allow_html=True)
        st.markdown("<div style='font-size:12.5px; color:#64748B; margin-bottom:10px;'>Unggah file Excel (.xlsx / .xls) berisi kolom <code>nama_produk</code>, <code>harga</code>, <code>terjual</code>, dan <code>komisi</code> (kolom <code>label_potensi</code> bersifat opsional dan akan diisi otomatis oleh sistem jika dikosongkan).</div>", unsafe_allow_html=True)

        import_mode = st.radio(
            "Mode impor:",
            ["Tambahkan ke Dataset Lama (Append)", "Ganti Semua Dataset Lama (Replace)"],
            horizontal=True,
            key="ds_import_mode",
            index=0,
        )

        buf = io.BytesIO()
        pd.DataFrame(
            {
                "nama_produk": ["Contoh Produk A", "Contoh Produk B"],
                "harga": [89000, 150000],
                "terjual": [4500, 1200],
                "komisi": [10.0, 7.5],
                "label_potensi": ["Potensi Tinggi", "Potensi Sedang"],
            }
        ).to_excel(buf, index=False, engine="openpyxl")
        template_bytes = buf.getvalue()

        c_tpl, c_up = st.columns([1.2, 2])
        with c_tpl:
            st.download_button(
                "Unduh Template Excel (.xlsx)",
                data=template_bytes,
                file_name="template_dataset_produk.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="btn_download_template",
                use_container_width=True,
                type="secondary",
            )
        with c_up:
            uploaded = st.file_uploader("Pilih file Excel", type=["xlsx", "xls"], key="ds_excel_upload")

        if uploaded is not None:
            try:
                df_upload = pd.read_excel(uploaded)
            except Exception as e:
                df_upload = None
                st.error(f"Gagal membaca file Excel: {e}")
            if df_upload is not None:
                rename_map = {
                    "nama_produk": "nama_produk", "nama": "nama_produk", "produk": "nama_produk", "product": "nama_produk",
                    "harga": "harga", "price": "harga",
                    "terjual": "terjual", "units": "terjual", "terjual_bulan": "terjual",
                    "komisi": "komisi", "komisi_pct": "komisi", "komisi_percent": "komisi",
                    "label_potensi": "label_potensi", "label": "label_potensi", "potensi": "label_potensi",
                }
                df_upload.columns = [str(c).strip().lower() for c in df_upload.columns]
                df_upload = df_upload.rename(columns=rename_map)
                missing = [c for c in ["nama_produk", "harga", "terjual", "komisi"] if c not in df_upload.columns]
                if missing:
                    st.error(f"Kolom wajib tidak ditemukan: {', '.join(missing)}. Ada: {list(df_upload.columns)}")
                else:
                    st.markdown(f"<div style='font-size:12.5px; color:#64748B; margin:8px 0;'>Baris terbaca: <b>{len(df_upload)}</b></div>", unsafe_allow_html=True)
                    if st.button("Import ke Dataset", type="primary", use_container_width=True, key="btn_import_excel", disabled=st.session_state.is_importing):
                        st.session_state.is_importing = True
                        try:
                            with st.spinner("Sedang memproses dan mengimpor data ke database, mohon tunggu..."):
                                if import_mode.startswith("Ganti"):
                                    db.reset_dataset()
                                added = 0
                                skipped = 0
                                for _, r in df_upload.iterrows():
                                    nama = str(r.get("nama_produk", "")).strip()
                                    harga = parse_int_ribuan(r.get("harga", ""))
                                    terjual = parse_int_ribuan(r.get("terjual", ""))
                                    komisi = parse_float_komisi(r.get("komisi", ""))
                                    label = r.get("label_potensi")
                                    if pd.isna(label) or str(label).strip() == "":
                                        label = db.tentukan_label_otomatis(harga, terjual, komisi)
                                    else:
                                        label = str(label).strip() or None
                                    if not nama or harga <= 0 or terjual <= 0 or komisi <= 0:
                                        skipped += 1
                                        continue
                                    db.add_dataset_product(nama, harga, terjual, komisi, label)
                                    added += 1
                            st.success(
                                f"Berhasil menambahkan {added} produk ke dataset_produk (dilewati: {skipped} baris). "
                                "Jika ingin memperbarui model, tekan tombol **Latih Ulang Model** di halaman Evaluasi & Aturan Model."
                            )
                        finally:
                            st.session_state.is_importing = False
                        st.rerun()

        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
        st.markdown("<div style='font-size:15.5px; font-weight:700; color:#0F172A;'>Isi Dataset Produk (dataset_produk)</div>", unsafe_allow_html=True)
        df_ds = db.get_dataset()
        if df_ds.empty:
            st.info("Dataset masih kosong.")
        else:
            h_left, h_right = st.columns([4, 1])
            h_left.markdown(
                f"<div style='font-size:12.5px; color:#64748B; padding-top:6px;'>Total: <b>{len(df_ds)}</b> data</div>",
                unsafe_allow_html=True,
            )
            with h_right:
                if st.button(
                    "Reset Dataset",
                    type="secondary",
                    use_container_width=True,
                    key="btn_reset_dataset",
                ):
                    st.session_state.confirm_reset_dataset = True
                    st.rerun()

            if st.session_state.get("confirm_reset_dataset"):
                st.warning(
                    "Yakin ingin menghapus **seluruh** data dataset_produk? "
                    "Tindakan tidak dapat dibatalkan."
                )
                c_ya, c_batal = st.columns([1, 1])
                with c_ya:
                    if st.button(
                        "Ya, Hapus Semua Data",
                        type="primary",
                        use_container_width=True,
                        key="btn_confirm_reset",
                    ):
                        try:
                            import os, sqlite3
                            conn = sqlite3.connect("shopee_affiliate.db")
                            cur = conn.cursor()
                            cur.execute("DELETE FROM dataset_produk")
                            conn.commit()
                            conn.close()
                            if os.path.exists("model_dt.pkl"):
                                os.remove("model_dt.pkl")
                            st.session_state.confirm_reset_dataset = False
                            st.success("Dataset berhasil direset (kosong). Model akan dilatih ulang saat data baru diunggah.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Gagal mereset dataset: {e}")
                with c_batal:
                    if st.button(
                        "Batal",
                        type="secondary",
                        use_container_width=True,
                        key="btn_cancel_reset",
                    ):
                        st.session_state.confirm_reset_dataset = False
                        st.rerun()

            show_cols = [c for c in ["id_dataset", "nama_produk", "harga", "terjual", "komisi", "label_potensi"] if c in df_ds.columns]
            st.dataframe(
                df_ds[show_cols],
                use_container_width=True,
                hide_index=True,
            )

# Live formatter ribuan (per-ketukan) untuk input Harga & Terjual
st.components.v1.html(r"""
<script>
const doc = window.parent.document;
function formatRibuanLive(el) {
    let raw = el.value.replace(/\D/g, '');
    if (!raw) {
        if (el.value !== '') {
            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            nativeSetter.call(el, '');
            el.dispatchEvent(new Event('input', { bubbles: true }));
        }
        return;
    }
    let formatted = raw.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    if (el.value !== formatted) {
        const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
        nativeSetter.call(el, formatted);
        el.dispatchEvent(new Event('input', { bubbles: true }));
    }
}

function attachFormatters() {
    const inputs = doc.querySelectorAll('input[aria-label^="in_harga_"], input[aria-label^="in_terjual_"]');
    inputs.forEach(inp => {
        if (!inp.dataset.liveFormatted) {
            inp.dataset.liveFormatted = 'true';
            inp.addEventListener('input', () => formatRibuanLive(inp));
        }
    });
}

setInterval(attachFormatters, 400);
</script>
""", height=0)
