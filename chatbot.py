"""Chatbot FinMate: berbasis aturan, jalan offline tanpa API key."""
import re

KATEGORI = {
    "Makan": ["makan", "minum", "jajan", "kopi", "sarapan", "nasi"],
    "Transportasi": ["transport", "bensin", "ojek", "ojol", "parkir", "angkot", "krl"],
    "Belanja": ["belanja", "baju", "sepatu", "skincare"],
    "Tagihan": ["tagihan", "listrik", "pulsa", "kuota", "kos", "wifi"],
}


def rupiah(n):
    return ("-" if n < 0 else "") + "Rp" + f"{abs(int(n)):,}".replace(",", ".")


def baca_nominal(teks):
    """Ambil nominal pertama: 100000, 100.000, Rp100rb, 1,5 juta, 20k."""
    pola = r"(?<![\w.,])(?:rp\.?\s*)?(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)\s*(ribu|rb|k|juta|jt)?(?![a-z0-9])"
    for angka, satuan in re.findall(pola, teks.lower()):
        nilai = float(angka.replace(".", "").replace(",", "."))
        nilai *= {"ribu": 1e3, "rb": 1e3, "k": 1e3, "juta": 1e6, "jt": 1e6}.get(satuan, 1)
        if 100 <= nilai <= 1e12:  # angka kecil (mis. "7 hari") diabaikan
            return int(round(nilai))
    return None


def tebak_kategori(teks):
    for nama, kata in KATEGORI.items():
        if any(re.search(rf"\b{k}", teks) for k in kata):
            return nama
    return "Lainnya"


def bagi_uang(uang, hari):
    makan = uang * 50 // 100
    transport = uang * 20 // 100
    tabung = uang * 20 // 100
    lain = uang - makan - transport - tabung
    return (
        f"Oke! Ini saran pembagian {rupiah(uang)} untuk {hari} hari:\n"
        f"• Makan: {rupiah(makan)} (sekitar {rupiah(makan // hari)}/hari)\n"
        f"• Transportasi: {rupiah(transport)}\n"
        f"• Kebutuhan lain: {rupiah(lain)}\n"
        f"• Tabungan: {rupiah(tabung)}\n"
        "Jangan lupa catat setiap pengeluaranmu, ya! 😊"
    )


BELI = r"\b(beli|bayar)\b"


def sisa_uang(riwayat):
    """Cari uang yang terakhir disebut, dikurangi pembelian sesudahnya."""
    uang, hari = None, 7
    for teks in riwayat:
        t = teks.lower()
        n = baca_nominal(t)
        if not n or t.startswith("catat"):
            continue
        if re.search(BELI, t) and not re.search(r"\b(uang|punya)", t):
            if uang is not None:
                uang -= n
        elif re.search(r"\b(uang|punya|sisa|seminggu|sebulan)", t):
            m = re.search(r"(\d+)\s*hari", t)
            uang, hari = n, int(m.group(1)) if m and int(m.group(1)) else 30 if "bulan" in t else 7
    return uang, hari


MASUK = r"\b(dapat|dapet|terima|diterima|dikasih|dikasi|gaji|gajian|kiriman|dikirim|pemasukan|masuk|uang saku|bonus)\b"
KELUAR = r"\b(beli|membeli|bayar|jajan|habis|keluar|pengeluaran|isi|ongkos|sewa)\b"
# Rencana, pertanyaan, dan pengandaian tidak boleh tercatat
BUKAN_CATAT = (r"\?|\b(mau|akan|harus|perlu|pengen|pingin|ingin|rencana|bakal|kalau|kalo|misal|misalnya|"
               r"gimana|bagaimana|berapa|cukup|bisa|boleh|belum|jangan|gak jadi|ga jadi|target|nabung|atur|"
               r"saran|tips|seminggu|sebulan)\b")


def baca_transaksi(pesan):
    """Ubah kalimat biasa jadi daftar transaksi. Kosong kalau bukan laporan transaksi."""
    t = pesan.lower().strip()
    wajib = t.startswith("catat")
    if not wajib and re.search(BUKAN_CATAT, t):
        return []
    hasil, jenis_lalu = [], None
    for bagian in re.split(r",\s+|\s+(?:dan|terus|lalu|sama)\s+|;|\n", pesan):
        b = bagian.lower()
        nominal = baca_nominal(b)
        if not nominal:
            continue
        kategori = tebak_kategori(b)
        if re.search(MASUK, b):
            jenis = "masuk"
        elif re.search(KELUAR, b) or kategori != "Lainnya":
            jenis = "keluar"
        elif re.search(r"\b(punya|tinggal|sisa|saldo|uang)", b) and not wajib:
            continue
        else:
            jenis = jenis_lalu or ("keluar" if wajib else None)
        if not jenis:
            continue
        jenis_lalu = jenis
        if jenis == "masuk":
            kategori = "Pemasukan"
        elif kategori == "Lainnya" and re.search(r"\b(beli|membeli)\b", b):
            kategori = "Belanja"
        hasil.append({"jenis": jenis, "kategori": kategori, "jumlah": nominal,
                      "catatan": bagian.strip()[:100]})
    return hasil


def balas(pesan, ringkasan, riwayat=()):
    """Kembalikan (balasan, daftar_transaksi_baru)."""
    t = pesan.lower().strip()
    nominal = baca_nominal(t)

    # 1. Catat pemasukan / pengeluaran
    trx = baca_transaksi(pesan)
    if trx:
        baris, saldo = [], ringkasan["saldo"]
        for x in trx:
            saldo += x["jumlah"] if x["jenis"] == "masuk" else -x["jumlah"]
            label = "Pemasukan" if x["jenis"] == "masuk" else f"Pengeluaran {x['kategori']}"
            baris.append(f"• {label}: {rupiah(x['jumlah'])}")
        return ("Sudah dicatat ✅\n" + "\n".join(baris) + f"\nSaldo sekarang: {rupiah(saldo)}"
                + "\nSalah catat? Ketik: batal"), trx
    if t.startswith("catat"):
        return "Nominalnya berapa? Contoh: catat makan 15rb", []

    # 2. Tips hemat
    if re.search(r"\b(tips|hemat|irit|boros)", t):
        return (
            "Tips hemat:\n"
            "• Catat semua pengeluaran, sekecil apa pun\n"
            "• Sisihkan tabungan di awal, bukan dari sisa\n"
            "• Masak atau bawa bekal kalau bisa\n"
            "• Tunggu 1 hari sebelum beli barang yang tidak mendesak"
        ), []

    # Beli/bayar sesuatu: kurangi dari uang yang sudah disebut
    if nominal and re.search(BELI, t) and not re.search(r"\b(uang|punya)", t):
        uang, hari = sisa_uang(riwayat)
        if uang is None:
            return "Uang kamu sekarang ada berapa? Biar aku hitung sisanya.", []
        sisa = uang - nominal
        if sisa <= 0:
            return f"Uangmu {rupiah(uang)}, jadi untuk {rupiah(nominal)} " + (
                "pas habis." if sisa == 0 else f"masih kurang {rupiah(-sisa)}."), []
        return (f"Setelah dikurangi {rupiah(nominal)}, sisa uangmu {rupiah(sisa)}.\n\n"
                + bagi_uang(sisa, hari)), []

    # 3. Atur uang dengan nominal
    if nominal:
        hari = 30 if "bulan" in t else 7
        m = re.search(r"(\d+)\s*hari", t)
        if m and int(m.group(1)) > 0:
            hari = int(m.group(1))
        return bagi_uang(nominal, hari), []

    # 4. Tanya kondisi keuangan
    if re.search(r"\b(saldo|kondisi|keuangan|laporan|pengeluaran|pemasukan|sisa)", t):
        teks = (
            f"Kondisi keuanganmu:\n• Pemasukan: {rupiah(ringkasan['masuk'])}\n"
            f"• Pengeluaran: {rupiah(ringkasan['keluar'])}\n• Saldo: {rupiah(ringkasan['saldo'])}"
        )
        if ringkasan["terbesar"]:
            kat, jml = ringkasan["terbesar"][0]
            teks += f"\nPaling banyak keluar untuk {kat}: {rupiah(jml)}."
        if ringkasan["saldo"] < 0:
            teks += "\n⚠️ Pengeluaranmu lebih besar dari pemasukan. Tahan dulu belanja yang tidak penting."
        return teks, []

    if re.search(r"\b(halo|hai|hi|pagi|siang|sore|malam)\b", t):
        return "Halo! 👋 Berapa uang yang kamu miliki saat ini?", []

    return (
        "Aku belum paham. Coba salah satu ini:\n"
        "• Uang aku 100rb untuk seminggu\n"
        "• beli buku 20rb (otomatis dicatat)\n"
        "• dapat uang 50rb (otomatis dicatat)\n"
        "• berapa saldo aku?\n"
        "• kasih tips hemat"
    ), []
