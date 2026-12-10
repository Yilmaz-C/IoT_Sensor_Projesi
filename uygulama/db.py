"""MySQL erişim katmanı (PyMySQL).

Tüm sorgular parametreli (%s) çalıştırılır; SQL injection'a karşı güvenlidir.
"""
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

import config


def baglan():
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
    )


def sorgu(sql, params=None):
    """SELECT -> satır listesi (dict)."""
    with baglan() as con, con.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def tek(sql, params=None):
    """SELECT -> ilk satır ya da None."""
    satirlar = sorgu(sql, params)
    return satirlar[0] if satirlar else None


def calistir(sql, params=None):
    """INSERT/UPDATE/DELETE -> (lastrowid, etkilenen satır sayısı)."""
    with baglan() as con, con.cursor() as cur:
        etkilenen = cur.execute(sql, params)
        return cur.lastrowid, etkilenen


def prosedur(cagri, params=None, cikti=None):
    """Stored procedure çağırır.

    cagri : "CALL sp_x(%s, %s, @a, @b)"
    cikti : "SELECT @a AS a, @b AS b"  (OUT parametreleri için, aynı oturumda)
    Dönüş : (ilk sonuç kümesi, OUT değerleri dict'i)
    """
    with baglan() as con, con.cursor() as cur:
        cur.execute(cagri, params)
        sonuc = cur.fetchall() if cur.description else []
        while cur.nextset():  # CALL'un ek sonuç kümelerini tüket
            pass
        out = {}
        if cikti:
            cur.execute(cikti)
            out = cur.fetchone() or {}
        return list(sonuc), out


@contextmanager
def islem():
    """Transaction: blok hatasız biterse COMMIT, hata olursa ROLLBACK."""
    con = baglan()
    con.autocommit(False)
    try:
        with con.cursor() as cur:
            yield cur
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def hata_mesaji(e):
    """MySQL hatasını kullanıcıya gösterilecek Türkçe mesaja çevirir."""
    kod = e.args[0] if e.args else None
    mesaj = e.args[1] if len(e.args) > 1 else str(e)
    if kod == 1644:  # SIGNAL SQLSTATE '45000' (trigger / procedure iş kuralı)
        return mesaj
    if kod == 1062:
        return "Bu kayıt zaten mevcut (benzersizlik kuralı ihlali): " + mesaj
    if kod in (1451, 1217):
        return "Bu kayda bağlı başka kayıtlar olduğu için silinemez/değiştirilemez."
    if kod in (1452, 1216):
        return "İlişkili kayıt bulunamadı (yabancı anahtar hatası)."
    if kod == 3819:
        return "Kontrol kısıtı (CHECK) ihlali: " + mesaj
    if kod in (2003, 1045, 1049):
        return "Veritabanına bağlanılamadı. config.py ayarlarını kontrol edin. (" + mesaj + ")"
    return f"Veritabanı hatası ({kod}): {mesaj}"


MySQLError = pymysql.MySQLError
