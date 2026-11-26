# Laporan UTS: Pengenalan Pola Bahasa Nusantara melalui NLP

**Implementasi:** NusaBahasa — deteksi bahasa daerah dari teks dan transkripsi suara.  
**Tanggal revisi:** 11 November 2026 (WIB).  
**Identitas mahasiswa, NIM, kelas, dan dosen:** diisi pemilik proyek sebelum pengumpulan.

Dokumen ini melaporkan implementasi dan eksperimen yang benar-benar dijalankan berdasarkan rancangan dan referensi tambahan tugas UTS NLP.

## Bab 1 — Masalah dan ruang lingkup

Bahasa daerah memiliki kosakata, morfologi, variasi ejaan, aksen, dan apostrof yang dapat menjadi pembeda. Tujuan proyek adalah mengklasifikasikan teks ke delapan bahasa daerah (Jawa, Sunda, Minang, Batak Toba, Bugis, Bali, Madura, Banjar) dan Bahasa Indonesia, menampilkan bukti prediksi, dan mengevaluasi model secara transparan.

Pertanyaan penelitian:

1. Bagaimana word TF-IDF dan character n-gram memengaruhi hasil pada korpus kecil?
2. Bagaimana baseline klasik dibandingkan Bi-LSTM dengan embedding karakter?
3. Kalimat apa yang salah diprediksi, dan apa dugaan penyebabnya?
4. Bagaimana mengukur kesalahan transkripsi sebelum digunakan sebagai masukan klasifikasi?

Label proyek adalah bahasa, bukan dialek di dalam satu bahasa. Istilah Batak dipersempit menjadi Batak Toba. Identitas penutur tidak diprediksi. CS224N pada referensi rancangan merupakan mata kuliah Stanford, bukan Harvard. Proyek ini tidak mengklaim sertifikasi dari universitas mana pun.

## Bab 2 — Dataset dan preprocessing

Korpus bawaan berisi **405 kalimat demonstrasi**, 9 kelas seimbang, dan 45 grup paralel. Sumber eksternal per baris, validasi penutur, rekaman audio, dan identitas penutur belum tersedia. Status ini merupakan keterbatasan utama penelitian, bukan detail administratif.

Satu grup menghubungkan padanan kalimat dalam sembilan bahasa. Pembagian latih/uji dilakukan per grup sebelum fit TF-IDF. Jika padanan dibiarkan tersebar di kedua sisi, kesamaan topik atau struktur dapat menaikkan skor tanpa mewakili generalisasi.

Preprocessing:

1. Normalisasi Unicode NFKC dan lowercase.
2. Penyamaan apostrof tipografis menjadi apostrof biasa.
3. Penghapusan URL, mention, hashtag, angka, dan tanda baca.
4. Pelestarian huruf Unicode, diakritik, dan apostrof.
5. Perapian spasi dan tokenisasi berbasis spasi untuk analisis OOV.

Stemmer Indonesia tidak diterapkan pada semua bahasa. Stopword tidak dihapus secara menyeluruh karena kata fungsional dapat membedakan bahasa. Pengenalan pola karakter membantu variasi ejaan; belum ada kamus normalisasi singkatan atau variasi ejaan yang divalidasi penutur.

Data card dan rencana penambahan provenance tersedia di `data/README.md`. Data berlisensi tidak diunduh atau diklaim tersedia pada revisi ini.

## Bab 3 — Representasi dan model

Model produksi menggabungkan TF-IDF karakter 2–5 gram (`char_wb`) serta kata 1–2 gram dengan bobot 1,0 dan 1,4. Logistic Regression menggunakan `class_weight=balanced`. Nilai C dipilih dari 1, 3, 8, dan 15 menggunakan macro-F1 pada lipatan internal.

Lima eksperimen:

- Word TF-IDF + Multinomial Naive Bayes.
- Word TF-IDF + Linear SVM.
- Character TF-IDF + Linear SVM.
- Hybrid TF-IDF + Logistic Regression.
- Character embedding + Bi-LSTM.

Bi-LSTM menggunakan embedding karakter 32 dimensi, hidden size 48 per arah, dropout 0,25, dan linear head 96 ke 9 kelas. Panjang maksimum 240 karakter. Optimizer Adam (lr 0,004), batch 32, gradient clipping 1,0, maksimum 35 epoch. Vocabulary dibangun hanya dari training internal; indeks padding dan karakter tidak dikenal dipisahkan. `pack_padded_sequence` menjaga hidden state dari padding. Epoch dipilih menggunakan validation loss pada grup validation internal, bukan data uji. Seed ditetapkan 42.

Bi-LSTM memakai embedding karakter, bukan pretrained FastText atau Transformer. Checkpoint eksperimen berada di memori selama pelatihan; laporan disimpan. Model produksi yang disimpan tetap Logistic Regression.

Kata kunci diambil dari kontribusi TF-IDF kata dikalikan koefisien kelas positif. Metode ini bukan LIME/SHAP dan tidak menjelaskan seluruh kontribusi fitur karakter. Jika tidak ada kontribusi kata yang diketahui, sistem tidak mengarang kata pemicu. Skor klasifier belum dikalibrasi secara terpisah.

## Bab 4 — Suara dan integrasi aplikasi

Alur suara adalah **speech — transkripsi browser — teks — klasifikasi bahasa**. Pengguna dapat memilih bahasa ASR, merekam, meninjau transkripsi, lalu mendeteksi bahasa. Pilihan bahasa ASR dapat memengaruhi hasil; ini bukan identifikasi otomatis bahasa langsung dari audio. Dukungan bahasa, izin mikrofon, secure context, dan koneksi internet bergantung browser.

Evaluasi transkripsi menggunakan referensi manusia dan hipotesis ASR yang dimasukkan pengguna:

- WER = jarak edit tingkat kata / jumlah kata referensi.
- CER = jarak edit tingkat karakter / jumlah karakter referensi.
- Normalisasi diterapkan pada kedua sisi; CER mengabaikan spasi.
- Substitusi, penyisipan, dan penghapusan memiliki biaya 1.
- Nilai dapat melebihi 100% ketika penyisipan banyak.

Contoh pengujian numerik: `saya makan nasi` — `saya makan` menghasilkan WER 1/3. `aku` — `aki` menghasilkan CER 1/3. Hasil ini menguji fungsi evaluasi, bukan akurasi ASR pada rekaman bahasa daerah.

Unggah rekaman audio, Whisper, MFCC/SVM, Wav2Vec2, dan evaluasi penutur independen belum diimplementasikan. Tidak ada angka benchmark ASR yang dibuat tanpa data rekaman dan referensi manusia.

Aplikasi memiliki dashboard ringkasan, deteksi dan terjemahan, analisis massal, laboratorium suara, eksplorasi korpus, evaluasi, riwayat, serta dokumentasi. Riwayat disimpan di browser hingga 100 entri. Model dan dataset diproses server Flask lokal. Terjemahan online mengirim teks ke Google jika pengguna mengaktifkannya.

```mermaid
flowchart LR
  A[Teks pengguna] --> C[Normalisasi Unicode]
  B[Mikrofon browser] --> S[ASR browser]
  S --> T[Transkripsi yang ditinjau]
  T --> C
  C --> F[TF-IDF karakter dan kata]
  F --> M[Logistic Regression]
  M --> R[Skor kelas dan penjelasan]
  R --> D[Dashboard dan ekspor]
  T --> E[WER dan CER vs referensi manusia]
```

## Bab 5 — Eksperimen dan evaluasi

### Protokol

Hold-out memiliki 324 kalimat latih dan 81 kalimat uji (36 dan 9 grup). Semua model komparasi menggunakan hold-out grup identik. Parameter baseline komparasi ditetapkan sebelum pengujian; hasilnya merupakan eksperimen fixed-parameter. Bi-LSTM memiliki validation internal per grup sehingga data latih efektifnya lebih kecil daripada baseline. Perbedaan ini harus dipertimbangkan saat membandingkan skor.

Pipeline produksi juga dievaluasi dengan **nested StratifiedGroupKFold**: 5 lipatan luar, masing-masing dengan pencarian C melalui 3 lipatan internal. Seluruh vocabulary dan IDF dipelajari hanya dari data latih lipatan tersebut. Set uji hold-out tidak digunakan untuk memilih C produksi. Setelah evaluasi, model final dilatih ulang pada seluruh data untuk inferensi aplikasi.

### Hasil aktual

| Model eksperimen | Akurasi hold-out | Macro-F1 | Durasi latih + uji (detik) |
|---|---:|---:|---:|
| Word TF-IDF + Naive Bayes | 100.00% | 1.0000 | 0.032 |
| Word TF-IDF + SVM | 100.00% | 1.0000 | 0.032 |
| Character TF-IDF + SVM | 100.00% | 1.0000 | 0.082 |
| Hybrid TF-IDF + Logistic Regression | 100.00% | 1.0000 | 0.290 |
| Character embedding + Bi-LSTM | 67.90% | 0.6784 | 28.874 |

Logistic Regression produksi: akurasi hold-out **100.00%**, macro-F1 hold-out **1.0000**, akurasi nested CV **99.26%**, macro-F1 nested CV **0.9926**.

Confusion matrix, precision/recall/F1/support per kelas, dan hasil lipatan tersedia pada `reports/metrics.json`. Identitas grup, matriks setiap model, dan kesalahan eksperimen tersedia pada `reports/experiments.json`. Dashboard menampilkan data dari kedua berkas tersebut, bukan angka contoh.

### Analisis kesalahan nested CV

- Aktual **Bali**, prediksi **Jawa**: Ujane banget mawinan margine blabar.
- Aktual **Bali**, prediksi **Indonesia**: Sajebag anak bungah rikala mirengang orta punika.
- Aktual **Banjar**, prediksi **Sunda**: Sabarataan urang sanang waktu mandangar habar itu.

Kesalahan ini perlu ditinjau penutur ahli. Dugaan yang perlu diuji meliputi kosakata serapan, kemiripan ejaan antarkelas, ketergantungan pada kata penanda yang sering berulang, dan keterbatasan keragaman training. Label aktual tetap mengacu korpus demonstrasi yang belum divalidasi; kesalahan terhadap label ini tidak otomatis menjadi kesalahan linguistik yang telah dikonfirmasi.

### Interpretasi kritis

Baseline mencapai skor lebih tinggi daripada Bi-LSTM pada split ini. Hal tersebut konsisten dengan kesulitan melatih representasi neural dari awal pada data kecil, tetapi eksperimen tunggal ini belum membuktikan penyebabnya. Bi-LSTM juga menggunakan training internal lebih kecil dan pemotongan 240 karakter; keduanya menjadi faktor pembaur. Jangan menyimpulkan bahwa SVM selalu lebih baik daripada Bi-LSTM dari hasil ini.

Word dan character TF-IDF sama-sama sangat tinggi pada hold-out. Karena tidak ada variasi domain yang besar, hasil belum cukup membuktikan keunggulan karakter untuk seluruh bentuk OOV. Pengujian terkontrol variasi ejaan, code-mixing, serta data sumber baru perlu dirancang terpisah.

Model tetap memilih satu dari sembilan kelas untuk bahasa asing atau kata acak. OOV dan peringatan skor rendah membantu pemeriksaan, tetapi bukan klasifier open-set. Analisis per kalimat membantu eksplorasi; belum mendeteksi campur kode per token. Skor hold-out 100% tidak berarti model tanpa bug atau akurasi sempurna pada dunia nyata.

## Bab 6 — Validasi perangkat lunak, pemetaan kebutuhan, dan penutup

### Pengujian implementasi

46 unit/integration tests lulus: preprocessing, dataset, prediksi contoh dan kalimat baru, terjemahan offline, JSON salah tipe, bahasa tidak dikenal, batas ukuran, batch, segmentasi, pagination, OOV, split tanpa kebocoran grup, missing model, dan rumus WER/CER.

Browser QA dengan Chrome mencakup desktop dan viewport seluler 390 px: semua halaman, deteksi Jawa/Sunda, hasil dihapus saat input berubah, terjemahan offline, segmentasi, impor/ekspor batch, filter/pencarian, perhitungan WER/CER, persistensi riwayat, serta pemeriksaan overflow horizontal. Tidak ada error JavaScript dalam skenario yang dijalankan.

Mikrofon nyata, izin perangkat, dan terjemahan online belum diuji end-to-end. Pengujian yang lulus tidak merupakan jaminan bebas semua bug.

### Ketertelusuran kebutuhan PDF

| Kebutuhan akademik | Bukti implementasi | Status |
|---|---|---|
| Minimal 3 bahasa daerah + Indonesia | 9 kelas, data/korpus.csv | Ada, data demonstrasi |
| Unicode dan ciri dialek | bahasa_detector/teks.py | Ada |
| Word dan character n-gram | model.py, experiments.py | Ada |
| Baseline SVM vs Bi-LSTM | experiments.py, reports/experiments.json | Dijalankan |
| FastText/contextual embedding | — | Belum tersedia |
| Split independen sebelum fit fitur | latih.py, experiments.py | Ada per grup paralel |
| Macro-F1, per-kelas, confusion matrix | metrics.json dan dashboard evaluasi | Ada |
| Error analysis dan OOV | model.py, dashboard, laporan ini | Ada, interpretasi terbatas |
| LIME/SHAP | — | Belum; kontribusi linear tersedia |
| Input teks dan rekam mikrofon | dashboard deteksi, Web Speech API | Ada; rekaman nyata belum diuji |
| WER/CER | evaluasi.py dan laboratorium suara | Ada sebagai alat hitung |
| Dataset audio berlabel/speaker split | — | Belum tersedia |
| Unggah audio/klasifikasi akustik | — | Belum tersedia |
| Riwayat dan ekspor | localStorage, JSON dan CSV | Ada |
| Dataset terverifikasi dan luar domain | — | Belum tersedia |

Pemetaan Bloom: C1–C2 dijawab teori/preprocessing/data card; C3 pipeline dan aplikasi; C4 perbandingan eksperimen serta analisis OOV/error; C5 penilaian kritis; C6 dashboard dan artefak reproduksi.

### Prioritas pengembangan yang membutuhkan data nyata

1. Validasi contoh korpus oleh penutur setiap bahasa dan dokumentasikan koreksi.
2. Tambah sumber berlisensi dengan provenance per baris, topik dan gaya yang beragam.
3. Susun test set luar domain yang dikunci sebelum eksperimen berikutnya.
4. Rekam audio dengan persetujuan, metadata anonim, dan transkripsi manusia; pisahkan penutur.
5. Ukur ASR dan klasifikasi secara terpisah, kemudian ukur pipeline gabungan.
6. Uji kalibrasi skor, penolakan bahasa di luar cakupan, dan code-mixing per token.

### Reproduksi

```powershell
python -m pip install -r requirements.txt
python train.py
python -m pip install -r requirements-research.txt
python experiments.py --epochs 35
python -m unittest discover -s tests -v
python app.py
```

Hasil ini merupakan prototipe penelitian lokal yang dapat dijalankan dan dievaluasi. Kelengkapan aplikasi tidak menggantikan kebutuhan korpus terverifikasi dan evaluasi eksternal.

### Bahan acuan yang diberikan

1. `UTS-Rancangan proyek Natural Language Processing.pdf`, dokumen rancangan dari pengguna.
2. `Refrensi-UTSProyek-NLP-BahasaDaerah.pdf`, dokumen referensi tambahan dari pengguna.

Pernyataan sumber dan koreksi nomenklatur di atas mengikuti bahan yang diberikan. Tidak ada klaim bahwa semua komponen lanjutan dalam dokumen sudah terpenuhi.



