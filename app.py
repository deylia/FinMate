"""FinMate - asisten keuangan pribadi. Jalankan: python app.py"""
import os
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ai import tanya_ai
from chatbot import balas, rupiah

BASE = Path(__file__).resolve().parent
DB = Path(os.environ.get("FINMATE_DB", BASE / "finmate.db"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.jinja_env.filters["rupiah"] = rupiah

KATEGORI_KELUAR = ["Makan", "Transportasi", "Belanja", "Tagihan", "Lainnya"]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def tutup_db(_):
    if "db" in g:
        g.pop("db").close()


with sqlite3.connect(DB) as con:
    con.executescript((BASE / "schema.sql").read_text(encoding="utf-8"))
con.close()


@app.before_request
def cek_csrf():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400, "Sesi kedaluwarsa, muat ulang halaman.")


def wajib_login(f):
    @wraps(f)
    def dalam(*a, **k):
        if "uid" not in session:
            return redirect(url_for("login"))
        return f(*a, **k)
    return dalam


def angka(nama):
    """Baca input nominal positif; titik ribuan boleh."""
    teks = request.form.get(nama, "").replace(".", "").replace(" ", "")
    if teks.isascii() and teks.isdigit() and 0 < int(teks) <= 10**12:
        return int(teks)
    flash("Nominal harus angka lebih dari 0.")
    return None


def ringkasan(uid):
    total = dict(db().execute(
        "SELECT jenis, SUM(jumlah) FROM transaksi WHERE user_id=? GROUP BY jenis",
        (uid,)
    ).fetchall())

    masuk, keluar = total.get("masuk", 0), total.get("keluar", 0)

    terbesar = db().execute(
        "SELECT kategori, SUM(jumlah) FROM transaksi WHERE user_id=? AND jenis='keluar' "
        "GROUP BY kategori ORDER BY 2 DESC",
        (uid,)
    ).fetchall()

    return {
        "masuk": masuk,
        "keluar": keluar,
        "saldo": masuk - keluar,
        "terbesar": [tuple(r) for r in terbesar]
    }


def simpan_transaksi(uid, jenis, kategori, jumlah, catatan):
    db().execute(
        "INSERT INTO transaksi (user_id, jenis, kategori, jumlah, catatan) VALUES (?,?,?,?,?)",
        (uid, jenis, kategori, jumlah, catatan)
    )


def batalkan(uid):
    """Hapus transaksi yang terakhir dicatat lewat chat."""
    ids = session.pop("terakhir", [])

    for i in ids:
        db().execute(
            "DELETE FROM transaksi WHERE id=? AND user_id=?",
            (i, uid)
        )

    return "Oke, catatan terakhir sudah dibatalkan." if ids else "Tidak ada catatan chat yang bisa dibatalkan."


@app.route("/daftar", methods=["GET", "POST"])
def daftar():
    if request.method == "POST":
        nama = request.form.get("nama", "").strip()
        user = request.form.get("username", "").strip().lower()
        sandi = request.form.get("password", "")

        if not nama or not user or len(sandi) < 6:
            flash("Isi semua kolom. Password minimal 6 karakter.")
        else:
            try:
                db().execute(
                    "INSERT INTO users (nama, username, password_hash) VALUES (?,?,?)",
                    (nama, user, generate_password_hash(sandi))
                )
                db().commit()
                flash("Akun dibuat, silakan masuk.")
                return redirect(url_for("login"))

            except sqlite3.IntegrityError:
                flash("Username sudah dipakai.")

    return render_template("login.html", daftar=True)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute(
            "SELECT * FROM users WHERE username=?",
            (request.form.get("username", "").strip().lower(),)
        ).fetchone()

        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session.clear()
            session.update(uid=u["id"], nama=u["nama"])

            db().execute(
                "INSERT INTO login_log (user_id) VALUES (?)",
                (u["id"],)
            )
            db().commit()

            return redirect(url_for("dashboard"))

        flash("Username atau password salah.")

    return render_template("login.html", daftar=False)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard"))


@app.route("/")
def dashboard():
    if "uid" not in session:
        return render_template("welcome.html")

    uid = session["uid"]
    hari_ini = date.today()

    per_hari = dict(db().execute(
        "SELECT tanggal, SUM(jumlah) FROM transaksi WHERE user_id=? AND jenis='keluar' "
        "AND tanggal >= ? GROUP BY tanggal",
        (uid, str(hari_ini - timedelta(days=6)))
    ).fetchall())

    minggu = []

    for i in range(6, -1, -1):
        tgl = hari_ini - timedelta(days=i)
        minggu.append((
            ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"][tgl.weekday()],
            per_hari.get(str(tgl), 0)
        ))

    terbaru = db().execute(
        "SELECT * FROM transaksi WHERE user_id=? ORDER BY id DESC LIMIT 4",
        (uid,)
    ).fetchall()

    target = db().execute(
        "SELECT * FROM target WHERE user_id=? ORDER BY id DESC LIMIT 3",
        (uid,)
    ).fetchall()

    return render_template(
        "dashboard.html",
        r=ringkasan(uid),
        minggu=minggu,
        tertinggi=max(j for _, j in minggu) or 1,
        total_minggu=sum(j for _, j in minggu),
        terbaru=terbaru,
        target=target
    )


@app.route("/chat", methods=["GET", "POST"])
@wajib_login
def chat():
    uid = session["uid"]

    if request.method == "POST":
        pesan = request.form.get("pesan", "").strip()[:500]

        if pesan:
            lama = db().execute(
                "SELECT pengirim, pesan FROM (SELECT * FROM chat WHERE user_id=? ORDER BY id DESC LIMIT 20) "
                "ORDER BY id",
                (uid,)
            ).fetchall()

            r = ringkasan(uid)

            if pesan.lower() in ("batal", "hapus terakhir"):
                jawab = batalkan(uid)

            else:
                jawab, trx = balas(
                    pesan,
                    r,
                    [c["pesan"] for c in lama if c["pengirim"] == "user"]
                )

                for x in trx:
                    simpan_transaksi(uid, **x)

                if trx:
                    session["terakhir"] = [
                        x[0] for x in db().execute(
                            "SELECT id FROM transaksi WHERE user_id=? ORDER BY id DESC LIMIT ?",
                            (uid, len(trx))
                        )
                    ]

                else:
                    jawab = tanya_ai(
                        pesan,
                        [tuple(c) for c in lama],
                        r
                    ) or jawab

            db().executemany(
                "INSERT INTO chat (user_id, pengirim, pesan) VALUES (?,?,?)",
                [(uid, "user", pesan), (uid, "bot", jawab)]
            )
            db().commit()

        return redirect(url_for("chat"))

    riwayat = db().execute(
        "SELECT * FROM (SELECT * FROM chat WHERE user_id=? ORDER BY id DESC LIMIT 50) ORDER BY id",
        (uid,)
    ).fetchall()

    return render_template("chat.html", riwayat=riwayat)


@app.route("/catatan", methods=["GET", "POST"])
@wajib_login
def catatan():
    uid = session["uid"]

    if request.method == "POST":
        jumlah = angka("jumlah")
        jenis = request.form.get("jenis")
        kategori = request.form.get("kategori")

        if jumlah and jenis in ("masuk", "keluar") and kategori in KATEGORI_KELUAR:
            simpan_transaksi(
                uid,
                jenis,
                "Pemasukan" if jenis == "masuk" else kategori,
                jumlah,
                request.form.get("catatan", "").strip()[:100]
            )
            db().commit()

        return redirect(url_for("catatan"))

    data = db().execute(
        "SELECT * FROM transaksi WHERE user_id=? ORDER BY id DESC LIMIT 100",
        (uid,)
    ).fetchall()

    return render_template(
        "catatan.html",
        data=data,
        kategori=KATEGORI_KELUAR
    )


@app.post("/hapus/<int:tid>")
@wajib_login
def hapus(tid):
    db().execute(
        "DELETE FROM transaksi WHERE id=? AND user_id=?",
        (tid, session["uid"])
    )
    db().commit()

    return redirect(url_for("catatan"))


@app.route("/rencana", methods=["GET", "POST"])
@wajib_login
def rencana():
    uid = session["uid"]

    if request.method == "POST":
        aksi = request.form.get("aksi")
        jumlah = angka("jumlah")

        if jumlah and aksi == "anggaran" and request.form.get("kategori") in KATEGORI_KELUAR:
            db().execute(
                "INSERT OR REPLACE INTO anggaran VALUES (?,?,?)",
                (uid, request.form["kategori"], jumlah)
            )

        elif jumlah and aksi == "target" and request.form.get("nama", "").strip():
            db().execute(
                "INSERT INTO target (user_id, nama, jumlah) VALUES (?,?,?)",
                (uid, request.form["nama"].strip()[:60], jumlah)
            )

        elif jumlah and aksi == "nabung":
            db().execute(
                "UPDATE target SET terkumpul = terkumpul + ? WHERE id=? AND user_id=?",
                (jumlah, request.form.get("id"), uid)
            )

        db().commit()

        return redirect(url_for("rencana"))

    anggaran = db().execute(
        "SELECT a.kategori, a.batas, COALESCE(SUM(t.jumlah),0) AS terpakai FROM anggaran a "
        "LEFT JOIN transaksi t ON t.user_id=a.user_id AND t.kategori=a.kategori AND t.jenis='keluar' "
        "AND strftime('%Y-%m', t.tanggal)=strftime('%Y-%m','now','localtime') "
        "WHERE a.user_id=? GROUP BY a.kategori, a.batas",
        (uid,)
    ).fetchall()

    target = db().execute(
        "SELECT * FROM target WHERE user_id=?",
        (uid,)
    ).fetchall()

    return render_template(
        "rencana.html",
        anggaran=anggaran,
        target=target,
        kategori=KATEGORI_KELUAR
    )


@app.route("/laporan")
@wajib_login
def laporan():
    return render_template(
        "laporan.html",
        r=ringkasan(session["uid"])
    )


if __name__ == "__main__":
    app.run(port=5000)
