# NusaBahasa — Detektor Bahasa Daerah

Proyek UTS Natural Language Processing dengan **dashboard Flask**, deteksi **8 bahasa daerah + Indonesia**, analisis teks, transkripsi mikrofon, dan evaluasi eksperimen yang dapat ditelusuri.

![Dashboard NusaBahasa](docs/dashboard-desktop.png)

## Mulai cepat

Python 3.10+ untuk aplikasi inti. Lingkungan pengerjaan diuji menggunakan Python 3.14 di Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python train.py
python app.py
```

Buka **http://127.0.0.1:5000**. Model hasil pelatihan sudah tersedia pada workspace pengerjaan ini; model dan laporan dapat dibuat ulang dengan perintah di atas.

Jika kebijakan PowerShell membatasi aktivasi, gunakan `.venv\Scripts\python.exe` langsung tanpa mengubah kebijakan komputer. `python app.py --port 8000` menggunakan port lain.

## Isi dashboard

| Halaman | Fitur |
|---|---|
| Ringkasan | Status model, jumlah bahasa, data, akurasi aktual, distribusi korpus, deteksi cepat |
| Deteksi | Skor seluruh kelas, wilayah, kata kunci, normalisasi, token, OOV, contoh 9 bahasa, analisis per kalimat, unduh JSON |
| Terjemahan | Korpus paralel dan kamus offline; layanan Google online opsional |
| Analisis massal | Sampai 100 teks, impor UTF-8 `.txt`, validasi per baris, ekspor CSV |
| Laboratorium suara | Mikrofon pada detektor, transkripsi browser, evaluasi WER/CER terhadap referensi manusia |
| Riwayat | Sampai 100 deteksi terakhir di localStorage browser, uji ulang, ekspor dan hapus |
| Korpus | Pencarian, filter bahasa, pagination, uji contoh dan unduh CSV |
| Evaluasi | Accuracy, precision, recall, macro-F1, confusion matrix, kesalahan nested CV, komparasi 5 model |
| Dokumentasi | Pipeline, metodologi, cakupan dan keterbatasan |

Bahasa: Jawa, Sunda, Minang, Batak Toba, Bugis, Bali, Madura, Banjar, dan Indonesia. Sistem mengklasifikasikan **bahasa**, belum dialek regional di dalam satu bahasa.

## Pelatihan dan eksperimen

```powershell
python train.py
python -m pip install -r requirements-research.txt
python experiments.py --epochs 35
```

Untuk instalasi PyTorch CPU di Windows:

```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
```

PyTorch hanya diperlukan untuk menjalankan ulang eksperimen Bi-LSTM. Aplikasi inti tidak mengimpor PyTorch. Dependensi dan model eksperimental dipisah dari jalur inferensi agar aplikasi tetap ringan.

- `train.py`: hybrid TF-IDF karakter 2–5 gram + kata 1–2 gram, Logistic Regression; pemilihan C pada 3 lipatan internal; hold-out per grup; **nested CV** 5 lipatan luar × 3 internal; model akhir dilatih ulang dengan seluruh korpus.
- `experiments.py`: Word TF-IDF + Naive Bayes; Word TF-IDF + SVM; Character TF-IDF + SVM; Hybrid TF-IDF + Logistic Regression; Character embedding + Bi-LSTM. Semua memakai **grup hold-out identik**. Baseline memakai parameter yang ditetapkan sebelum pengujian. Bi-LSTM memakai validation internal per grup untuk memilih epoch, sehingga data latih efektifnya lebih kecil.
- `reports/metrics.json`, `reports/laporan_evaluasi.txt`: metrik dan laporan produksi.
- `reports/experiments.json`: perbandingan, per-kelas, confusion matrix, kesalahan, dan identitas grup latih/uji.
- Tidak ada endpoint pelatihan publik; jalankan training lewat CLI lalu restart aplikasi untuk memuat model baru.

**Hasil aktual pada data demonstrasi**: Logistic Regression hold-out 100%, nested CV 99,26%, macro-F1 nested CV 99,26%. Bi-LSTM macro-F1 hold-out sekitar 67,84% pada eksperimen 35 epoch. Lihat berkas JSON untuk presisi dan hasil lengkap. Angka ini bukan jaminan akurasi pada teks nyata.

## Pengujian

```powershell
python -m unittest discover -s tests -v
node --check static/app.js
```

46 pengujian mencakup prediksi, terjemahan offline, Unicode, input JSON salah tipe, payload terlalu besar, batch, segmentasi, OOV, pemisahan grup, WER/CER dan API. Pengujian integrasi browser opsional:

```powershell
python -m pip install playwright
# Memakai Chrome yang sudah terpasang. Mulai python app.py di terminal lain.
python tests/browser_qa.py
```

Pengujian browser meliputi desktop dan seluler, navigasi, deteksi, invalidasi hasil setelah edit, terjemahan offline, ekspor batch, pencarian, WER/CER, dan persistensi riwayat. Mikrofon nyata serta Google Translate online belum diuji secara end-to-end; keduanya bergantung layanan luar dan izin perangkat.

## API

| Metode | Endpoint | Masukan / fungsi |
|---|---|---|
| GET | `/api/sehat` | Health check server |
| GET | `/api/info` | Status dan metadata model |
| GET | `/api/dashboard` | Metadata, metrik, eksperimen, daftar bahasa |
| POST | `/api/deteksi` | `{"teks":"Aku arep mangan."}` |
| POST | `/api/terjemahkan` | `{"teks":"Aku mangan.","bahasa":"Jawa","online":false}` |
| POST | `/api/segmen` | `{"teks":"Aku mangan. Abdi badé angkat."}`; maksimal 50 kalimat |
| POST | `/api/batch` | `{"daftar":["Aku mangan.","Abdi badé angkat."]}`; maksimal 100 baris |
| POST | `/api/evaluasi-suara` | `{"referensi":"saya makan nasi","hipotesis":"saya makan"}` |
| GET | `/api/korpus` | Query `bahasa`, `cari`, `halaman`; 12 baris/halaman |
| GET | `/api/unduh/<jenis>` | Jenis: `korpus`, `metrik`, `laporan`, `eksperimen`, `laporan-uts` |

Teks maksimal 5.000 karakter. Request maksimal 1 MB. Batch mengembalikan error per baris untuk teks tanpa huruf, sehingga baris valid tetap diproses. Kesalahan struktur/tipenya ditolak sebelum komputasi. CSV menetralkan awalan formula spreadsheet; UI menampilkan teks dengan `textContent`.

CLI lama tetap tersedia:

```powershell
python predict.py "Aku arep menyang pasar tuku sayur."
python predict.py --json --terjemahkan --offline "Ulun handak tulak ka pasar."
```

## Data, suara, dan batasan

Korpus awal: **405 kalimat demonstrasi, 9 kelas, 45 grup paralel**, bukan dataset lapangan terverifikasi. Jangan mengklaim sumber eksternal, validasi penutur, lisensi sumber, atau generalisasi yang belum dibuktikan. Lihat [data/README.md](data/README.md).

Normalisasi mempertahankan huruf Unicode, aksen dan apostrof. Tidak ada stemming Indonesia universal atau penghapusan stopword yang dapat menghilangkan ciri daerah. Kata di luar kosakata dilaporkan sebagai OOV; character n-gram membantu pola ejaan tetapi tidak membuktikan kemampuan mengenali bahasa baru. Model selalu memilih salah satu kelas; peringatan OOV/rendahnya skor membantu peninjauan, bukan detektor bahasa asing terlatih.

Transkripsi memakai **Web Speech API**, bukan Whisper lokal. Gunakan Chrome/Edge pada localhost atau HTTPS. Audio dikirim ke layanan pengenalan suara browser. Tinjau transkripsi sebelum deteksi. WER/CER dihitung dari transkripsi masukan setelah normalisasi; CER mengabaikan spasi; nilai dapat melebihi 100% akibat penyisipan.

Terjemahan default offline. Korpus memakai pencarian kalimat paralel dan kamus memakai penggantian kata/frasa; hasilnya bukan penerjemahan neural. Mode online memakai endpoint publik Google yang ketersediaannya tidak dijamin dan mengirim teks ke layanan tersebut.

Belum tersedia: unggah audio, model akustik langsung, evaluasi penutur independen, FastText, Transformer, dan dataset luar domain berlisensi. Bi-LSTM eksperimen telah dijalankan; tidak dipakai untuk inferensi produksi. Analisis per kalimat bersifat eksploratif, belum segmentasi campur kode per kata.

Riwayat tersimpan hanya di browser dan tidak dikirim ke server sebagai database pengguna. Font Google bersifat dekoratif dan memiliki fallback sistem jika offline. Server Flask bawaan digunakan untuk demonstrasi lokal.

## Dokumentasi tugas

- [Laporan UTS PDF](docs/LAPORAN_UTS.pdf) — isi identitas mahasiswa sebelum dikumpulkan. Untuk membuat ulang: `pip install -r requirements-dev.txt`, lalu `python export_report.py` (memerlukan Chrome).
- [Laporan UTS dan pemetaan kebutuhan PDF](docs/LAPORAN_UTS.md)
- [Data card korpus](data/README.md)
- [Tampilan desktop](docs/dashboard-desktop.png)
- [Tampilan deteksi](docs/deteksi-desktop.png)
- [Tampilan evaluasi](docs/evaluasi-desktop.png)
- [Tampilan seluler](docs/dashboard-mobile.png)

CS224N merujuk Stanford. Penyebutan materi Harvard/Stanford pada dokumen tugas bukan sertifikasi proyek atau penilaian resmi universitas tersebut.
