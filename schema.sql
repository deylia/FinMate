-- Struktur database FinMate (dibuat otomatis saat aplikasi dijalankan)

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    nama          TEXT NOT NULL,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    dibuat        TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS login_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    waktu   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS transaksi (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL REFERENCES users(id),
    jenis    TEXT NOT NULL CHECK (jenis IN ('masuk', 'keluar')),
    kategori TEXT NOT NULL,
    jumlah   INTEGER NOT NULL CHECK (jumlah > 0),
    catatan  TEXT NOT NULL DEFAULT '',
    tanggal  TEXT NOT NULL DEFAULT (date('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS anggaran (
    user_id  INTEGER NOT NULL REFERENCES users(id),
    kategori TEXT NOT NULL,
    batas    INTEGER NOT NULL CHECK (batas > 0),
    PRIMARY KEY (user_id, kategori)
);

CREATE TABLE IF NOT EXISTS target (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER NOT NULL REFERENCES users(id),
    nama      TEXT NOT NULL,
    jumlah    INTEGER NOT NULL CHECK (jumlah > 0),
    terkumpul INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chat (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL REFERENCES users(id),
    pengirim TEXT NOT NULL CHECK (pengirim IN ('user', 'bot')),
    pesan    TEXT NOT NULL,
    waktu    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
