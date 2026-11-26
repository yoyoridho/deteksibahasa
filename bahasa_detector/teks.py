"""Pembersihan dan normalisasi teks."""

import re
import unicodedata

_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_MENTION = re.compile(r"[@#]\w+")
_SPASI = re.compile(r"\s+")


def normalisasi(teks: str) -> str:
    """Ubah teks menjadi bentuk yang konsisten untuk model.

    - Unicode diseragamkan (NFKC) dan huruf diubah ke kecil.
    - URL, mention, hashtag, angka, dan tanda baca dihapus.
    - Apostrof dipertahankan karena dipakai di beberapa bahasa daerah.
    - Spasi berlebih dirapikan.
    """
    if not isinstance(teks, str):
        raise TypeError("Teks harus berupa string.")

    teks = unicodedata.normalize("NFKC", teks).lower()
    teks = teks.translate(str.maketrans({"’": "'", "‘": "'", "`": "'"}))
    teks = _URL.sub(" ", teks)
    teks = _MENTION.sub(" ", teks)
    teks = "".join(c if c.isalpha() or unicodedata.category(c).startswith("M") or c in " '" else " " for c in teks)
    teks = _SPASI.sub(" ", teks)
    return teks.strip() if any(c.isalpha() for c in teks) else ""


def normalisasi_banyak(daftar_teks) -> list[str]:
    """Normalisasi sekumpulan teks (dipakai di dalam pipeline scikit-learn)."""
    return [normalisasi(teks) for teks in daftar_teks]
