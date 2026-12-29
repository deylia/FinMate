"""Jawaban AI lewat Gemini API. Aktif hanya kalau API key tersedia."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from chatbot import rupiah

FILE_KEY = Path(__file__).parent / "api_key.txt"
# Dicoba berurutan kalau model pertama tidak tersedia atau kuotanya habis
MODEL = ["gemini-3.5-flash", "gemini-3.1-flash-lite"]


def ambil_key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    if FILE_KEY.exists():
        return FILE_KEY.read_text(encoding="utf-8-sig").strip()
    return ""


def tanya_ai(pesan, riwayat, r):
    """riwayat: [(pengirim, pesan)]. Kembalikan teks jawaban, atau None kalau gagal."""
    key = ambil_key()
    if not key:
        return None
    sistem = (
        "Kamu FinMate, asisten keuangan pribadi yang ramah. Jawab dalam bahasa Indonesia santai, "
        "singkat, tanpa format markdown. Perhatikan percakapan sebelumnya: kalau pengguna menyebut "
        "kebutuhan baru (misalnya beli buku), kurangkan dari uang yang sudah disebut lalu atur ulang "
        "sisanya. Hitung dengan teliti, pastikan total pembagian sama dengan uang yang ada. Kalau uangnya "
        "tidak cukup, katakan terus terang. Aplikasi mencatat transaksi otomatis, bukan kamu, jadi jangan "
        "mengaku sudah mencatat. Untuk mencatat, minta pengguna mengetik misalnya: catat makan 15rb. Data aplikasi: "
        f"pemasukan {rupiah(r['masuk'])}, pengeluaran {rupiah(r['keluar'])}, saldo {rupiah(r['saldo'])}."
    )
    isi = [{"role": "user" if p == "user" else "model", "parts": [{"text": t}]} for p, t in riwayat]
    isi.append({"role": "user", "parts": [{"text": pesan}]})
    badan = json.dumps({"system_instruction": {"parts": [{"text": sistem}]}, "contents": isi}).encode()

    for model in MODEL:
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=badan, headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                data = json.load(res)
            bagian = data["candidates"][0]["content"]["parts"]
            teks = "".join(b.get("text", "") for b in bagian if not b.get("thought")).strip()
            if teks:
                return teks
        except urllib.error.HTTPError as e:
            print(f"[AI] {model} gagal: HTTP {e.code} {e.read().decode(errors='replace')[:300]}")
        except Exception as e:
            print(f"[AI] {model} gagal: {e}")
    return None
