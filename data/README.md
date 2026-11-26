# Data card: korpus awal NusaBahasa

- Berkas: `korpus.csv` (UTF-8).
- 405 kalimat, 9 kelas, masing-masing 45 contoh.
- 45 grup paralel. Satu grup menghubungkan satu maksud/kalimat dalam berbagai bahasa.
- Kolom: `bahasa`, `teks`, `grup`.
- Label Batak dimaksudkan sebagai Batak Toba; tidak mencakup seluruh bahasa Batak.
- Provenance: data demonstrasi bawaan proyek. Identitas penutur, referensi eksternal per baris, dan validasi linguistik tidak tersedia.
- Lisensi dataset eksternal: tidak diklaim; proyek tidak menyalin atau menambahkan dataset pihak ketiga pada revisi ini.
- Tujuan: demonstrasi pipeline, pembelajaran NLP, pengujian UI dan eksperimen awal.
- Tidak direkomendasikan sebagai dasar keputusan terkait asal, identitas, atau kemampuan penutur.

## Risiko bias

Padanan paralel, ragam topik terbatas, jumlah data kecil, dan ciri kosakata berulang dapat membuat skor internal terlalu optimistis. Ejaan dan terjemahan bahasa daerah perlu ditinjau penutur asli. Batak serta bahasa lain tidak boleh diperlakukan sebagai satu dialek homogen.

## Pembagian eksperimen

Pembagian dilakukan berdasarkan `grup` sebelum fit TF-IDF dan model. Hold-out memiliki 9 grup (81 kalimat); training 36 grup (324 kalimat). Nested CV memilih parameter hanya di grup latih setiap lipatan luar. Identitas grup eksperimen disimpan di `reports/experiments.json`.

## Pengembangan data yang dapat diverifikasi

Tambahkan pencatatan `id`, `sumber`, `lisensi`, `tanggal`, `dialek`, `penutur_id`, `validator`, dan status persetujuan sesuai kebutuhan data. Verifikasi hak penggunaan dan validasi bahasa sebelum memasukkan sumber baru. Pisahkan grup sumber/penutur untuk evaluasi luar domain. Untuk audio, simpan transkripsi manusia, label bahasa, metadata penutur anonim, dan format audio. Jangan membuat metadata sumber atau validasi yang tidak benar-benar tersedia.
