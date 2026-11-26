"""Evaluasi transkripsi dengan jarak edit, tanpa layanan eksternal."""
from .teks import normalisasi


def jarak_edit(referensi, hipotesis):
    sebelumnya = list(range(len(hipotesis) + 1))
    for i, a in enumerate(referensi, 1):
        sekarang = [i]
        for j, b in enumerate(hipotesis, 1):
            sekarang.append(min(sekarang[-1] + 1, sebelumnya[j] + 1, sebelumnya[j - 1] + (a != b)))
        sebelumnya = sekarang
    return sebelumnya[-1]


def ukur_transkripsi(referensi: str, hipotesis: str) -> dict:
    r, h = normalisasi(referensi), normalisasi(hipotesis)
    if not r:
        raise ValueError("Referensi harus mengandung huruf.")
    rw, hw = r.split(), h.split()
    # CER memakai karakter tanpa spasi; kebijakan dilaporkan eksplisit.
    rc, hc = r.replace(" ", ""), h.replace(" ", "")
    ew, ec = jarak_edit(rw, hw), jarak_edit(rc, hc)
    return dict(wer=ew / len(rw), cer=ec / len(rc), edit_kata=ew, edit_karakter=ec,
                jumlah_kata=len(rw), jumlah_karakter=len(rc), referensi=r, hipotesis=h,
                kebijakan="Normalisasi Unicode, lowercase, tanpa tanda baca; CER tanpa spasi. Nilai dapat melebihi 100% akibat penyisipan.")
