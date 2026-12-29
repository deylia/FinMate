# FinMate - Asisten Keuangan Pribadi

Aplikasi web untuk mencatat keuangan, membuat budget, dan bertanya ke chatbot.

## Fitur
- Halaman depan berisi pratinjau fitur
- Daftar dan login
- Dashboard (saldo, grafik 7 hari, target, transaksi terbaru)
- Chatbot keuangan (aturan bawaan + AI Gemini opsional)
- Catatan pemasukan dan pengeluaran
- Budget bulanan dan target tabungan
- Laporan keuangan
- Tampilan untuk laptop dan HP

## Chatbot bisa mencatat
- beli buku 20rb  (pengeluaran)
- makan 15rb dan bensin 20rb  (dua sekaligus)
- dapat uang 50rb  (pemasukan)
- batal  (hapus catatan terakhir dari chat)

Rencana atau pertanyaan ("aku mau beli ...") tidak dicatat.

## Cara menjalankan
1. Install Python 3.10+.
2. Buka folder ini di VS Code, lalu Terminal > New Terminal.
3. Jalankan:

       python -m pip install -r requirements.txt
       python app.py

4. Buka http://127.0.0.1:5000

Di Windows bisa juga klik dua kali "Buka FinMate.bat".

## Buka di HP (Wi-Fi rumah yang sama)

    python -m flask --app app run --host=0.0.0.0

Buka alamat yang muncul (selain 127.0.0.1) di HP. Jangan pakai di Wi-Fi umum.

## AI Gemini (opsional)
1. Buat API key di https://aistudio.google.com (usia 18+).
2. Simpan di file `api_key.txt` di folder ini. Jangan dibagikan.
3. Jalankan ulang aplikasi.

Di paket gratis, isi chat dan ringkasan saldo dikirim ke Google dan dipakai
untuk mengembangkan produknya. Jangan ketik PIN, password, atau nomor rekening.

## Database (SQLite)
File: `finmate.db`. Struktur: `schema.sql`.

| Tabel | Isi |
|---|---|
| users | akun (password di-hash) |
| login_log | riwayat login |
| transaksi | pemasukan dan pengeluaran |
| anggaran | batas budget |
| target | target tabungan |
| chat | percakapan chatbot |

Lihat isinya dengan ekstensi VS Code "SQLite Viewer".

## Struktur file
- app.py : aplikasi utama
- chatbot.py : chatbot berbasis aturan
- ai.py : sambungan ke Gemini
- templates/ : halaman
- static/style.css : tampilan
