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
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='dataset_produk'"
    )
    if cur.fetchone() and not _table_has_column(cur, "dataset_produk", "label_potensi"):
        cur.execute("ALTER TABLE dataset_produk ADD COLUMN label_potensi TEXT")
        conn.commit()

def _backfill_label(conn):
    cur = conn.cursor()
    cur.execute(
        "SELECT id_dataset, harga, terjual, komisi FROM dataset_produk "
        "WHERE label_potensi IS NULL OR label_potensi = ''"
    )
    rows = cur.fetchall()
    for id_ds, harga, terjual, komisi in rows:
        cur.execute(
            "UPDATE dataset_produk SET label_potensi = ? WHERE id_dataset = ?",
            (_label_rule(harga, terjual, komisi), id_ds),
        )
    if rows:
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

    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='dataset_produk'"
    )
    dataset_table_exists = cur.fetchone() is not None

    # Jika tabel lama belum punya kolom label_potensi, buat ulang tabel agar skema benar
    if dataset_table_exists:
        cur.execute("PRAGMA table_info(dataset_produk)")
        existing_cols = [row[1] for row in cur.fetchall()]
        if "label_potensi" not in existing_cols:
            cur.execute("DROP TABLE IF EXISTS dataset_produk")
            conn.commit()
            dataset_table_exists = False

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
    if not dataset_table_exists:
        pass  # _seed_if_empty(conn) dinonaktifkan: tidak ada data dummy otomatis saat startup
    _backfill_label(conn)
    conn.close()


def _sample_features(cls, rng):
    if cls == "Potensi Tinggi":
        harga = round(rng.uniform(200000, 5000000), 0)
        terjual = rng.randint(300, 3000)
        komisi = round(rng.uniform(8, 15), 2)
    elif cls == "Potensi Sedang":
        harga = round(rng.uniform(30000, 1500000), 0)
        terjual = rng.randint(80, 700)
        komisi = round(rng.uniform(4, 9), 2)
    else:  # Potensi Rendah
        harga = round(rng.uniform(5000, 500000), 0)
        terjual = rng.randint(5, 250)
        komisi = round(rng.uniform(2, 5), 2)
    return harga, int(terjual), komisi


def _seed_if_empty(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM dataset_produk")
    if cur.fetchone()[0] > 0:
        return

    classes = ["Potensi Tinggi", "Potensi Sedang", "Potensi Rendah"]
    rng = random.Random(42)
    per_class = 50
    rows = []
    for cls in classes:
        for _ in range(per_class):
            harga, terjual, komisi = _sample_features(cls, rng)
            nama = f"Produk {rng.randint(1000, 9999)}"
            rows.append((None, nama, harga, terjual, komisi, cls))

    # noise ~7%: balik label sejumlah baris ke kelas lain agar daun pohon
    # memiliki kemurnian realistis (bukan semuanya 100.0%)
    n_noise = max(2, int(len(rows) * 0.07))
    for i in rng.sample(range(len(rows)), n_noise):
        others = [c for c in classes if c != rows[i][5]]
        rows[i] = (rows[i][0], rows[i][1], rows[i][2], rows[i][3], rows[i][4],
                   rng.choice(others))

    cur.executemany(
        "INSERT INTO dataset_produk "
        "(id_detail, nama_produk, harga, terjual, komisi, label_potensi) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()


def reset_dataset():
    """Kosongkan seluruh isi tabel dataset_produk tanpa menghapus tabel itu sendiri."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM dataset_produk")
    conn.commit()
    conn.close()
    return True


def _label_rule(harga, terjual, komisi):
    if komisi >= 7 and terjual >= 200 and harga >= 100000:
        return "Potensi Tinggi"
    if komisi < 4 or terjual < 60:
        return "Potensi Rendah"
    return "Potensi Sedang"


def tentukan_label_otomatis(harga, terjual, komisi):
    """Tentukan label potensi secara otomatis dari fitur produk."""
    return _label_rule(harga, terjual, komisi)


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


def add_dataset_product(nama_produk, harga, terjual, komisi, label_potensi=None):
    """Tambah produk baru langsung ke dataset_produk (untuk halaman Input Dataset)."""
    if label_potensi is None:
        label_potensi = _label_rule(harga, terjual, komisi)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO dataset_produk (id_detail, nama_produk, harga, terjual, komisi, label_potensi)
        VALUES (NULL, ?, ?, ?, ?, ?)
        """,
        (nama_produk, harga, terjual, komisi, label_potensi),
    )
    conn.commit()
    conn.close()
    return True, "Berhasil ditambahkan ke dataset_produk."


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
