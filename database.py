import os
import sqlite3
import random
import pandas as pd

DB_NAME = "shopee_affiliate.db"


def get_conn():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _table_has_column(cur, table, column):
    cur.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cur.fetchall())


def _migrate_if_needed(conn):
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='dataset_produk'"
    )
    if cur.fetchone() and _table_has_column(cur, "dataset_produk", "kategori"):
        cur.execute("DROP TABLE IF EXISTS detail_analisis")
        cur.execute("DROP TABLE IF EXISTS sesi_analisis")
        cur.execute("DROP TABLE IF EXISTS dataset_produk")
        conn.commit()


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    _migrate_if_needed(conn)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS sesi_analisis (
            id_sesi INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu_analisis DATETIME DEFAULT CURRENT_TIMESTAMP,
            jumlah_kandidat INTEGER NOT NULL,
            rekomendasi_top1 TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS detail_analisis (
            id_detail INTEGER PRIMARY KEY AUTOINCREMENT,
            id_sesi INTEGER NOT NULL,
            nama_produk TEXT NOT NULL,
            harga_input REAL NOT NULL,
            terjual_input INTEGER NOT NULL,
            komisi_input REAL NOT NULL,
            estimasi_komisi REAL NOT NULL,
            hasil_kelas TEXT NOT NULL,
            confidence_score REAL NOT NULL,
            alasan_aturan TEXT NOT NULL,
            peringkat INTEGER NOT NULL,
            FOREIGN KEY (id_sesi) REFERENCES sesi_analisis(id_sesi) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS dataset_produk (
            id_dataset INTEGER PRIMARY KEY AUTOINCREMENT,
            id_detail INTEGER NULL,
            nama_produk TEXT NOT NULL,
            harga REAL NOT NULL,
            terjual INTEGER NOT NULL,
            komisi REAL NOT NULL,
            label_potensi TEXT NOT NULL,
            FOREIGN KEY (id_detail) REFERENCES detail_analisis(id_detail)
        )
    """)

    conn.commit()
    _seed_if_empty(conn)
    conn.close()


def _seed_if_empty(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM dataset_produk")
    if cur.fetchone()[0] > 0:
        return

    random.seed(42)
    rows = []
    for _ in range(150):
        profile = random.randint(0, 3)
        if profile == 0:
            harga = round(random.uniform(50000, 300000), 0)
            terjual = random.randint(30, 2000)
            komisi = round(random.uniform(5, 15), 2)
        elif profile == 1:
            harga = round(random.uniform(30000, 200000), 0)
            terjual = random.randint(50, 3000)
            komisi = round(random.uniform(3, 12), 2)
        elif profile == 2:
            harga = round(random.uniform(200000, 5000000), 0)
            terjual = random.randint(5, 500)
            komisi = round(random.uniform(2, 7), 2)
        else:
            harga = round(random.uniform(20000, 500000), 0)
            terjual = random.randint(20, 1000)
            komisi = round(random.uniform(4, 10), 2)

        label = _label_rule(harga, terjual, komisi)
        nama = f"Produk {random.randint(1000, 9999)}"
        rows.append((None, nama, harga, terjual, komisi, label))

    cur.executemany(
        "INSERT INTO dataset_produk "
        "(id_detail, nama_produk, harga, terjual, komisi, label_potensi) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()


def _label_rule(harga, terjual, komisi):
    if komisi >= 7 and terjual >= 200 and harga >= 100000:
        return "Potensi Tinggi"
    if komisi < 4 or terjual < 60:
        return "Potensi Rendah"
    return "Potensi Sedang"


def get_dataset():
    conn = get_conn()
    df = pd.read_sql_query(
        "SELECT * FROM dataset_produk ORDER BY id_dataset", conn
    )
    conn.close()
    return df


def insert_session(jumlah_kandidat, rekomendasi_top1):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sesi_analisis (jumlah_kandidat, rekomendasi_top1) VALUES (?, ?)",
        (jumlah_kandidat, rekomendasi_top1),
    )
    id_sesi = cur.lastrowid
    conn.commit()
    conn.close()
    return id_sesi


def insert_detail(
    id_sesi,
    nama_produk,
    harga_input,
    terjual_input,
    komisi_input,
    estimasi_komisi,
    hasil_kelas,
    confidence_score,
    alasan_aturan,
    peringkat,
):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO detail_analisis
        (id_sesi, nama_produk, harga_input, terjual_input, komisi_input,
         estimasi_komisi, hasil_kelas, confidence_score, alasan_aturan, peringkat)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            id_sesi,
            nama_produk,
            harga_input,
            terjual_input,
            komisi_input,
            estimasi_komisi,
            hasil_kelas,
            confidence_score,
            alasan_aturan,
            peringkat,
        ),
    )
    id_detail = cur.lastrowid
    conn.commit()
    conn.close()
    return id_detail


def get_sessions(date_from=None, date_to=None):
    conn = get_conn()
    query = "SELECT * FROM sesi_analisis"
    params = []
    if date_from and date_to:
        query += " WHERE date(waktu_analisis) BETWEEN ? AND ?"
        params = [date_from, date_to]
    query += " ORDER BY id_sesi DESC"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df


def get_details_by_session(id_sesi):
    conn = get_conn()
    df = pd.read_sql_query(
        "SELECT * FROM detail_analisis WHERE id_sesi = ? ORDER BY peringkat",
        conn,
        params=[id_sesi],
    )
    conn.close()
    return df


def is_detail_saved(id_detail):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM dataset_produk WHERE id_detail = ?", (id_detail,))
    exists = cur.fetchone() is not None
    conn.close()
    return exists


def save_feedback_to_dataset(detail_id):
    """Simpan baris detail_analisis ke dataset_produk (untuk data latih)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM dataset_produk WHERE id_detail = ?", (detail_id,))
    if cur.fetchone():
        conn.close()
        return False, "Produk sudah pernah disimpan ke dataset latih."

    cur.execute(
        "SELECT nama_produk, harga_input, terjual_input, komisi_input, hasil_kelas "
        "FROM detail_analisis WHERE id_detail = ?",
        (detail_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return False, "Detail analisis tidak ditemukan."

    nama_produk, harga, terjual, komisi, label_potensi = row
    cur.execute(
        """
        INSERT INTO dataset_produk
        (id_detail, nama_produk, harga, terjual, komisi, label_potensi)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (detail_id, nama_produk, harga, terjual, komisi, label_potensi),
    )
    conn.commit()
    conn.close()
    return True, "Berhasil disimpan ke dataset latih."


def render_history_ui():
    """Render halaman Riwayat Analisis."""
    import streamlit as st
    import pandas as pd

    df_sesi = get_sessions()
    if df_sesi.empty:
        st.info("Belum ada riwayat analisis.")
        return

    df_sesi["waktu_analisis"] = pd.to_datetime(df_sesi["waktu_analisis"])
    min_d = df_sesi["waktu_analisis"].min().date()
    max_d = df_sesi["waktu_analisis"].max().date()
    d1, d2 = st.date_input("Filter tanggal", value=(min_d, max_d))
    df_f = df_sesi[
        (df_sesi["waktu_analisis"].dt.date >= d1)
        & (df_sesi["waktu_analisis"].dt.date <= d2)
    ]

    st.dataframe(
        df_f[["id_sesi", "waktu_analisis", "jumlah_kandidat", "rekomendasi_top1"]],
        use_container_width=True,
        hide_index=True,
    )

    if not df_f.empty:
        sel = st.selectbox(
            "Pilih sesi untuk melihat detail",
            df_f["id_sesi"].tolist(),
        )
        if sel is not None:
            df_det = get_details_by_session(sel)
            st.markdown(
                f"<div style='font-size:15.5px; font-weight:700; color:#0F172A; margin-top:16px;'>Detail Analisis Sesi {sel}</div>",
                unsafe_allow_html=True,
            )
            st.dataframe(
                df_det.drop(columns=["id_sesi"], errors="ignore"),
                use_container_width=True,
                hide_index=True,
            )


def save_to_dataset(
    nama_produk, harga, terjual, komisi, label_potensi, id_detail
):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM dataset_produk WHERE id_detail = ?", (id_detail,))
    if cur.fetchone():
        conn.close()
        return False, "Produk sudah pernah disimpan ke dataset latih."

    cur.execute(
        """
        INSERT INTO dataset_produk
        (id_detail, nama_produk, harga, terjual, komisi, label_potensi)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (id_detail, nama_produk, harga, terjual, komisi, label_potensi),
    )
    conn.commit()
    conn.close()
    return True, "Berhasil disimpan ke dataset latih."
