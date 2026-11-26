"""Eksperimen baseline dan Bi-LSTM pada split grup yang identik.

Jalankan: python experiments.py [--epochs 35]
Dependensi tambahan: pip install -r requirements-research.txt
"""
from __future__ import annotations
import argparse
import copy
import json
import time

from bahasa_detector.dataset import muat_data
from bahasa_detector.config import REPORT_DIR
from bahasa_detector.latih import _bagi_grup
from bahasa_detector.model import buat_pipeline
from bahasa_detector.teks import normalisasi
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.metrics import accuracy_score, f1_score, classification_report, confusion_matrix


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=35)
    args = parser.parse_args()
    if not 1 <= args.epochs <= 200:
        parser.error("epochs harus 1–200")
    X, y, groups = muat_data()
    tr, te = _bagi_grup(X, y, groups, .2, 42)
    Xtr, Xte = [X[i] for i in tr], [X[i] for i in te]
    ytr, yte = [y[i] for i in tr], [y[i] for i in te]
    labels = sorted(set(y))
    results = []

    def record(name, prediction, start, **extra):
        results.append(dict(nama=name, akurasi=accuracy_score(yte, prediction),
            macro_f1=f1_score(yte, prediction, average="macro", zero_division=0),
            durasi_detik=round(time.perf_counter() - start, 3),
            per_kelas=classification_report(yte, prediction, output_dict=True, zero_division=0),
            matriks=confusion_matrix(yte, prediction, labels=labels).tolist(),
            kesalahan=[dict(teks=t, aktual=a, prediksi=str(p)) for t, a, p in zip(Xte, yte, prediction) if a != p], **extra))

    models = {
        "Word TF-IDF + Naive Bayes": Pipeline([("fitur", TfidfVectorizer(preprocessor=normalisasi, ngram_range=(1, 2))), ("model", MultinomialNB())]),
        "Word TF-IDF + SVM": Pipeline([("fitur", TfidfVectorizer(preprocessor=normalisasi, ngram_range=(1, 2))), ("model", LinearSVC(random_state=42))]),
        "Character TF-IDF + SVM": Pipeline([("fitur", TfidfVectorizer(preprocessor=normalisasi, analyzer="char_wb", ngram_range=(2, 5))), ("model", LinearSVC(random_state=42))]),
        "Hybrid TF-IDF + Logistic Regression": buat_pipeline(C=1.0),
    }
    for name, model in models.items():
        start = time.perf_counter()
        model.fit(Xtr, ytr)
        record(name, model.predict(Xte), start, parameter="Parameter ditetapkan sebelum evaluasi uji")
        print(name, results[-1]["macro_f1"], flush=True)

    import torch
    from torch import nn
    from torch.nn.utils.rnn import pack_padded_sequence
    torch.set_num_threads(1)
    torch.manual_seed(42)
    start = time.perf_counter()
    # Validation hanya berasal dari grup training; test tidak memilih epoch.
    inner_tr, inner_val = _bagi_grup(Xtr, ytr, [groups[i] for i in tr], .25, 17)
    train_text = [Xtr[i] for i in inner_tr]
    chars = sorted(set("".join(normalisasi(t) for t in train_text)))
    vocab = {c: i + 2 for i, c in enumerate(chars)}  # 0 pad, 1 unknown
    max_len = 240

    def encode(texts):
        sequences = [[vocab.get(c, 1) for c in normalisasi(t)[:max_len]] or [1] for t in texts]
        lengths = torch.tensor([len(s) for s in sequences])
        values = torch.zeros((len(sequences), int(lengths.max())), dtype=torch.long)
        for i, s in enumerate(sequences):
            values[i, :len(s)] = torch.tensor(s)
        return values, lengths

    class BiLSTM(nn.Module):
        def __init__(self):
            super().__init__()
            self.embedding = nn.Embedding(len(vocab) + 2, 32, padding_idx=0)
            self.lstm = nn.LSTM(32, 48, batch_first=True, bidirectional=True)
            self.head = nn.Sequential(nn.Dropout(.25), nn.Linear(96, len(labels)))

        def forward(self, values, lengths):
            packed = pack_padded_sequence(self.embedding(values), lengths.cpu(), batch_first=True, enforce_sorted=False)
            _, (hidden, _) = self.lstm(packed)
            return self.head(torch.cat([hidden[-2], hidden[-1]], dim=1))

    model = BiLSTM()
    optimizer = torch.optim.Adam(model.parameters(), lr=.004)
    loss_fn = nn.CrossEntropyLoss()
    values, lengths = encode(train_text)
    target = torch.tensor([labels.index(ytr[i]) for i in inner_tr])
    validation, val_lengths = encode([Xtr[i] for i in inner_val])
    val_target = torch.tensor([labels.index(ytr[i]) for i in inner_val])
    best_loss, best_state, best_epoch = float("inf"), None, 0
    for epoch in range(args.epochs):
        model.train()
        order = torch.randperm(len(target))
        for batch in order.split(32):
            optimizer.zero_grad()
            loss = loss_fn(model(values[batch], lengths[batch]), target[batch])
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        model.eval()
        with torch.no_grad():
            val_loss = loss_fn(model(validation, val_lengths), val_target).item()
        if val_loss < best_loss:
            best_loss, best_state, best_epoch = val_loss, copy.deepcopy(model.state_dict()), epoch + 1
    model.load_state_dict(best_state)
    test_values, test_lengths = encode(Xte)
    model.eval()
    with torch.no_grad():
        prediction = [labels[i] for i in model(test_values, test_lengths).argmax(1).tolist()]
    record("Character embedding + Bi-LSTM", prediction, start, epoch_terpilih=best_epoch,
           catatan="Subword tingkat karakter; epoch dipilih dari validation terpisah per grup. Data kecil dapat membatasi performa.")
    print(results[-1]["nama"], results[-1]["macro_f1"], flush=True)
    report = dict(seed=42, n_latih=len(tr), n_uji=len(te), label=labels,
        grup_latih=sorted(set(groups[i] for i in tr)), grup_uji=sorted(set(groups[i] for i in te)),
        metode="Hold-out grup 80/20 identik; parameter baseline ditetapkan sebelumnya. Bi-LSTM memakai validation internal per grup.",
        catatan="Dataset demonstrasi buatan, bukan tolok ukur umum. Jangan memilih pemenang lalu mengklaim skor uji sebagai estimasi independen baru.", hasil=results)
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "experiments.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
