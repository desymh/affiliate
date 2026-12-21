import os
import joblib
import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree, _tree
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
)

import database

MODEL_PATH = "model_dt.pkl"
FEATURES = ["harga", "terjual", "komisi"]
FEATURE_LABELS = {"harga": "Harga", "terjual": "Terjual", "komisi": "Komisi"}
CLASS_WEIGHT = {"Potensi Tinggi": 3, "Potensi Sedang": 2, "Potensi Rendah": 1}


def _ensure_label_column(df):
    if "label_potensi" not in df.columns:
        df = df.copy()
        df["label_potensi"] = [
            database._label_rule(r["harga"], r["terjual"], r["komisi"])
            for _, r in df.iterrows()
        ]
    return df


def _train_from_df(df):
    df = _ensure_label_column(df)
    if df is None or len(df) < 10:
        return None, None
    if df["label_potensi"].nunique() < 2:
        return None, None
    X = df[FEATURES].values
    y = df["label_potensi"].values
    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    model = DecisionTreeClassifier(
        criterion="entropy",
        max_depth=4,
        min_samples_split=5,
        random_state=42,
    )
    model.fit(Xtr, ytr)
    ypred = model.predict(Xte)
    metrics = {
        "accuracy": accuracy_score(yte, ypred),
        "precision": precision_score(yte, ypred, average="weighted", zero_division=0),
        "recall": recall_score(yte, ypred, average="weighted", zero_division=0),
        "f1": f1_score(yte, ypred, average="weighted", zero_division=0),
        "confusion_matrix": confusion_matrix(yte, ypred, labels=list(model.classes_)),
        "classes": list(model.classes_),
        "n_train": int(len(ytr)),
        "n_test": int(len(yte)),
    }
    joblib.dump(model, MODEL_PATH)
    return model, metrics


def ensure_model():
    if not os.path.exists(MODEL_PATH):
        df = database.get_dataset()
        if df is None or len(df) < 10:
            return None
        if df["label_potensi"].nunique() < 2:
            return None
        model, _ = _train_from_df(df)
        return model
    return joblib.load(MODEL_PATH)


def train_and_save():
    df = database.get_dataset()
    model, metrics = _train_from_df(df)
    if model is None:
        return None, None
    return model, metrics


def load_model():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH)
    return None


def predict_single(model, nama_produk, harga, terjual, komisi):
    estimasi = harga * terjual * (komisi / 100.0)
    row = np.array([[harga, terjual, komisi]], dtype=float)
    pred = model.predict(row)[0]
    proba = model.predict_proba(row)[0]
    confidence = float(np.max(proba)) * 100.0
    alasan = _extract_path_text(model, row[0])
    return {
        "nama_produk": nama_produk,
        "harga": float(harga),
        "terjual": int(terjual),
        "komisi": float(komisi),
        "estimasi_komisi": float(estimasi),
        "hasil_kelas": pred,
        "confidence_score": confidence,
        "alasan_aturan": alasan,
    }


def rank_candidates(cands):
    return sorted(
        cands,
        key=lambda c: (
            CLASS_WEIGHT.get(c["hasil_kelas"], 0),
            c["confidence_score"],
            c["estimasi_komisi"],
        ),
        reverse=True,
    )


def _extract_path_text(model, row_values):
    tree_ = model.tree_
    feature = tree_.feature
    threshold = tree_.threshold
    children_left = tree_.children_left
    indicator = model.decision_path([row_values])
    node_index = indicator.indices[indicator.indptr[0] : indicator.indptr[1]]
    conditions = []
    for i in range(len(node_index) - 1):
        nid = node_index[i]
        fid = feature[nid]
        if fid == _tree.TREE_UNDEFINED:
            continue
        fname = FEATURE_LABELS.get(FEATURES[fid], FEATURES[fid])
        thr = threshold[nid]
        nxt = node_index[i + 1]
        if nxt == children_left[nid]:
            conditions.append(f"{fname} <= {thr:.2f}")
        else:
            conditions.append(f"{fname} > {thr:.2f}")
    return " & ".join(conditions) if conditions else "Aturan default (root)"


def get_rules_text(model):
    return export_text(
        model,
        feature_names=[FEATURE_LABELS[f] for f in FEATURES],
    )


def plot_tree_figure(model):
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(14, 8))
    plot_tree(
        model,
        feature_names=[FEATURE_LABELS[f] for f in FEATURES],
        class_names=list(model.classes_),
        filled=True,
        rounded=True,
        fontsize=9,
        ax=ax,
    )
    return fig


def load_or_train_model():
    """Muat model yang ada atau latih baru, kembalikan (model, fitur, kelas, metrik evaluasi)."""
    model = load_model()
    df = database.get_dataset()
    if df is None or len(df) < 10:
        if model is None:
            return None, FEATURES, [], None
        return model, FEATURES, list(model.classes_), None
    if model is None:
        if df["label_potensi"].nunique() < 2:
            return model, FEATURES, list(model.classes_), None
        model, _ = train_and_save()
        if model is None:
            return None, FEATURES, [], None
    metrics = _compute_metrics(model, df)
    return model, FEATURES, list(model.classes_), metrics


def _compute_metrics(model, df):
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import (
        accuracy_score,
        precision_score,
        recall_score,
        f1_score,
        confusion_matrix,
    )
    df = _ensure_label_column(df)
    if df is None or len(df) < 10:
        return None
    if df["label_potensi"].nunique() < 2:
        return None
    X = df[FEATURES].values
    y = df["label_potensi"].values
    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    ypred = model.predict(Xte)
    return {
        "accuracy": accuracy_score(yte, ypred),
        "precision": precision_score(yte, ypred, average="weighted", zero_division=0),
        "recall": recall_score(yte, ypred, average="weighted", zero_division=0),
        "f1": f1_score(yte, ypred, average="weighted", zero_division=0),
        "confusion_matrix": confusion_matrix(yte, ypred, labels=list(model.classes_)),
        "classes": list(model.classes_),
        "n_train": int(len(ytr)),
        "n_test": int(len(yte)),
    }


def predict_and_rank(active_items, model):
    """Jalankan prediksi, peringkat, simpan ke DB, kembalikan (DataFrame, id_sesi)."""
    results = [
        predict_single(model, it["nama"], it["harga"], it["terjual"], it["komisi"])
        for it in active_items
    ]
    ranked = rank_candidates(results)
    for idx, r in enumerate(ranked):
        r["peringkat"] = idx + 1

    id_sesi = database.insert_session(len(ranked), ranked[0]["nama_produk"])
    for r in ranked:
        r["id_detail"] = database.insert_detail(
            id_sesi,
            r["nama_produk"],
            r["harga"],
            r["terjual"],
            r["komisi"],
            r["estimasi_komisi"],
            r["hasil_kelas"],
            r["confidence_score"],
            r["alasan_aturan"],
            r["peringkat"],
        )

    import pandas as pd

    df = pd.DataFrame(
        [
            {
                "peringkat": r["peringkat"],
                "nama_produk": r["nama_produk"],
                "harga_input": r["harga"],
                "terjual_input": r["terjual"],
                "komisi_input": r["komisi"],
                "estimasi_komisi": r["estimasi_komisi"],
                "hasil_kelas": r["hasil_kelas"],
                "confidence_score": r["confidence_score"],
                "alasan_aturan": r["alasan_aturan"],
                "id_detail": r["id_detail"],
            }
            for r in ranked
        ]
    )
    return df, id_sesi


def render_evaluation_ui(model, eval_metrics):
    """Render halaman Evaluasi & Aturan Model (metrik, confusion matrix, aturan, pohon, retrain)."""
    import streamlit as st
    import matplotlib.pyplot as plt
    import seaborn as sns

    if model is None or eval_metrics is None:
        st.info("Data latih belum cukup untuk mengevaluasi model.")
        return

    c1, c2, c3, c4 = st.columns(4)
    cards = [
        ("Accuracy", f"{eval_metrics['accuracy']*100:.2f}%"),
        ("Precision", f"{eval_metrics['precision']*100:.2f}%"),
        ("Recall", f"{eval_metrics['recall']*100:.2f}%"),
        ("F1-Score", f"{eval_metrics['f1']*100:.2f}%"),
    ]
    for col, (label, val) in zip([c1, c2, c3, c4], cards):
        with col:
            st.metric(label, val)

    st.markdown("### Confusion Matrix (Data Uji 20%)")
    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(
        eval_metrics["confusion_matrix"],
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=eval_metrics["classes"],
        yticklabels=eval_metrics["classes"],
        ax=ax,
    )
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Aktual")
    st.pyplot(fig)

    st.markdown("### Teks Aturan Pohon Keputusan")
    st.code(get_rules_text(model))

    st.markdown("### Visualisasi Pohon Keputusan")
    fig_tree = plot_tree_figure(model)
    st.pyplot(fig_tree)

    st.markdown("---")
    if st.button("Retrain Model", key="btn_retrain_eval"):
        model2, m2 = train_and_save()
        st.success(
            f"Model berhasil dilatih ulang. Akurasi terbaru: {m2['accuracy']*100:.2f}%"
        )

