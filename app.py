"""Web app deteksi bahasa daerah.

Jalankan:
    python app.py
Lalu buka http://127.0.0.1:5000
"""

from __future__ import annotations

import argparse
import os
import json
import re
from functools import lru_cache

from flask import Flask, jsonify, render_template, request, send_file

from bahasa_detector.config import BASE_DIR, MODEL_PATH, TERJEMAHAN_ONLINE, DATA_PATH, REPORT_DIR, WILAYAH
from bahasa_detector.dataset import muat_data
from bahasa_detector.evaluasi import ukur_transkripsi
from bahasa_detector.model import DetektorBahasa
from bahasa_detector.terjemah import Penerjemah

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024


@app.errorhandler(413)
def terlalu_besar(_error):
    return jsonify(error="Ukuran permintaan maksimal 1 MB."), 413


@app.errorhandler(ValueError)
def input_tidak_valid(error):
    return jsonify(error=str(error)), 400


def baca_json():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Body harus berupa objek JSON yang valid.")
    return data


def baca_teks(data, kunci="teks"):
    teks = data.get(kunci)
    if not isinstance(teks, str) or not teks.strip():
        raise ValueError(f"{kunci.capitalize()} harus berupa teks yang tidak kosong.")
    if len(teks) > 5000:
        raise ValueError("Teks terlalu panjang (maksimal 5000 karakter).")
    return teks.strip()

_detektor: DetektorBahasa | None = None
_penerjemah: Penerjemah | None = None


def dapatkan_detektor() -> DetektorBahasa:
    """Muat model sekali saja (lazy loading)."""
    global _detektor
    if _detektor is None:
        _detektor = DetektorBahasa.dari_file(MODEL_PATH)
    return _detektor


def dapatkan_penerjemah() -> Penerjemah:
    """Muat mesin terjemahan sekali saja (lazy loading)."""
    global _penerjemah
    if _penerjemah is None:
        _penerjemah = Penerjemah()
    return _penerjemah


def info_model() -> dict:
    """Informasi model untuk halaman dan endpoint /api/info."""
    if not MODEL_PATH.exists():
        return {
            "siap": False,
            "pesan": "Model belum dilatih. Jalankan: python train.py",
            "n_data": 0,
            "jumlah_kelas": 0,
            "akurasi_cv": None,
            "akurasi_holdout": None,
            "dibuat": None,
            "nama_model": "-",
        }

    metadata = dapatkan_detektor().metadata
    return {
        "siap": True,
        "pesan": "",
        "n_data": metadata.get("n_data", 0),
        "jumlah_kelas": metadata.get("jumlah_kelas", 0),
        "akurasi_cv": metadata.get("akurasi_cv"),
        "akurasi_holdout": metadata.get("akurasi_holdout"),
        "dibuat": metadata.get("dibuat"),
        "nama_model": metadata.get("nama_model", "-"),
    }


@app.get("/")
def beranda():
    return render_template(
        "index.html", info=info_model(), terjemahan_online=TERJEMAHAN_ONLINE
    )


@app.get("/api/info")
def api_info():
    return jsonify(info_model())


@app.get("/api/sehat")
def api_sehat():
    return jsonify({"status": "ok"})


@app.post("/api/deteksi")
def api_deteksi():
    data = baca_json()
    teks = baca_teks(data)

    try:
        hasil = dapatkan_detektor().prediksi(teks)
    except FileNotFoundError as kesalahan:
        return jsonify({"error": str(kesalahan)}), 503
    except ValueError as kesalahan:
        return jsonify({"error": str(kesalahan)}), 400
    except Exception:  # pragma: no cover - jaring pengaman untuk server
        app.logger.exception("Gagal melakukan deteksi")
        return jsonify({"error": "Terjadi kesalahan internal pada server."}), 500

    return jsonify(hasil)


@app.post("/api/terjemahkan")
def api_terjemahkan():
    data = baca_json()
    teks = baca_teks(data)

    bahasa = data.get("bahasa")
    if bahasa is not None and not isinstance(bahasa, str):
        raise ValueError("Bahasa harus berupa teks.")
    bahasa = (bahasa or "").strip() or None
    online = data.get("online")
    if isinstance(online, str):
        nilai = online.strip().lower()
        if nilai not in {"0", "false", "off", "tidak", "no", "1", "true", "on", "ya", "yes"}:
            raise ValueError("Online harus bernilai true atau false.")
        online = nilai in {"1", "true", "on", "ya", "yes"}
    elif online is not None:
        if not isinstance(online, bool):
            raise ValueError("Online harus bernilai true atau false.")

    try:
        detektor = dapatkan_detektor() if bahasa is None else None
        hasil = dapatkan_penerjemah().terjemahkan(
            teks, bahasa=bahasa, online=online, detektor=detektor
        )
    except FileNotFoundError as kesalahan:
        return jsonify({"error": str(kesalahan)}), 503
    except ValueError as kesalahan:
        return jsonify({"error": str(kesalahan)}), 400
    except Exception:  # pragma: no cover - jaring pengaman untuk server
        app.logger.exception("Gagal menerjemahkan teks")
        return jsonify({"error": "Terjadi kesalahan internal pada server."}), 500

    return jsonify(hasil)


@lru_cache(maxsize=1)
def data_dashboard():
    teks, bahasa, grup = muat_data(DATA_PATH)
    return [dict(id=i + 1, teks=t, bahasa=b, grup=g) for i, (t, b, g) in enumerate(zip(teks, bahasa, grup))]


@app.get("/api/dashboard")
def api_dashboard():
    info = info_model()
    metrik_path = REPORT_DIR / "metrics.json"
    metrik = json.loads(metrik_path.read_text(encoding="utf-8")) if metrik_path.exists() else None
    eksperimen_path = REPORT_DIR / "experiments.json"
    eksperimen = json.loads(eksperimen_path.read_text(encoding="utf-8")) if eksperimen_path.exists() else None
    return jsonify(info=info, metrik=metrik, eksperimen=eksperimen,
                   bahasa=[dict(bahasa=b, wilayah=w) for b, w in WILAYAH.items()],
                   catatan="Korpus demonstrasi, 405 kalimat paralel buatan. Belum divalidasi penutur asli; skor bukan jaminan generalisasi.")


@app.get("/api/korpus")
def api_korpus():
    try:
        halaman = max(1, int(request.args.get("halaman", 1)))
    except ValueError:
        raise ValueError("Halaman harus berupa angka.")
    bahasa = request.args.get("bahasa", "")
    cari = request.args.get("cari", "").casefold()
    rows = [r for r in data_dashboard() if (not bahasa or r["bahasa"] == bahasa) and cari in r["teks"].casefold()]
    return jsonify(data=rows[(halaman - 1) * 12:halaman * 12], total=len(rows), halaman=halaman, per_halaman=12)


@app.post("/api/batch")
def api_batch():
    data = baca_json()
    daftar = data.get("daftar")
    if not isinstance(daftar, list) or not 1 <= len(daftar) <= 100:
        raise ValueError("Daftar harus berisi 1–100 teks.")
    # Validasi seluruh input sebelum mulai komputasi.
    daftar = [baca_teks({"teks": item}) for item in daftar]
    try:
        detektor = dapatkan_detektor()
    except FileNotFoundError as error:
        return jsonify(error=str(error)), 503
    hasil = []
    for i, teks in enumerate(daftar):
        try:
            hasil.append(dict(nomor=i + 1, **detektor.prediksi(teks)))
        except ValueError as error:
            hasil.append(dict(nomor=i + 1, teks=teks, error=str(error)))
    return jsonify(hasil=hasil, total=len(hasil))


@app.post("/api/segmen")
def api_segmen():
    teks = baca_teks(baca_json())
    kalimat = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", teks) if s.strip()]
    if len(kalimat) > 50:
        raise ValueError("Maksimal 50 kalimat untuk analisis per kalimat.")
    try:
        detektor = dapatkan_detektor()
    except FileNotFoundError as error:
        return jsonify(error=str(error)), 503
    hasil = []
    for s in kalimat:
        try:
            hasil.append(detektor.prediksi(s))
        except ValueError as error:
            hasil.append(dict(teks=s, error=str(error)))
    return jsonify(hasil=hasil, catatan="Analisis per kalimat bersifat eksploratif; bukan detektor campur kode per kata.")


@app.post("/api/evaluasi-suara")
def api_evaluasi_suara():
    data = baca_json()
    referensi = baca_teks(data, "referensi")
    hipotesis = data.get("hipotesis", "")
    if not isinstance(hipotesis, str) or len(hipotesis) > 5000:
        raise ValueError("Hipotesis harus berupa teks maksimal 5000 karakter.")
    return jsonify(ukur_transkripsi(referensi, hipotesis))


@app.get("/api/unduh/<jenis>")
def api_unduh(jenis):
    paths = {
        "korpus": DATA_PATH,
        "metrik": REPORT_DIR / "metrics.json",
        "laporan": REPORT_DIR / "laporan_evaluasi.txt",
        "eksperimen": REPORT_DIR / "experiments.json",
        "laporan-uts": BASE_DIR / "docs" / "LAPORAN_UTS.pdf",
    }
    path = paths.get(jenis)
    if path is None or not path.exists():
        return jsonify(error="Berkas tidak tersedia."), 404
    return send_file(path, as_attachment=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Jalankan web app deteksi bahasa daerah.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "5000")))
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()

    print(f"Detektor Bahasa Daerah berjalan di http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
