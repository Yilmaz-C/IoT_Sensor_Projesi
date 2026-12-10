"""
Akıllı Sensör ve Zaman Serisi Veri Yönetim Sistemi (IoT) - Web Arayüzü
Flask + PyMySQL

Çalıştırma:  python app.py   ->  http://127.0.0.1:5000
"""
import random
from datetime import datetime, timedelta

from flask import Flask, flash, redirect, render_template, request, session, url_for

import config
import db

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

ROZET = {  # durum -> bootstrap rengi
    "AKTIF": "success", "PASIF": "secondary", "BAKIMDA": "warning", "ARIZALI": "danger",
    "NORMAL": "success", "UYARI": "warning", "KRITIK": "danger", "HATALI": "dark",
    "GECERLI": "success", "SUPHELI": "warning",
    "ACIK": "danger", "ONAYLANDI": "warning", "KAPANDI": "secondary",
    "ONAY": "warning", "KAPATMA": "secondary", "YORUM": "info",
    "INSERT": "success", "UPDATE": "primary", "DELETE": "danger",
}
app.jinja_env.globals["ROZET"] = ROZET  # makrolardan erişilebilsin
CIHAZ_DURUMLARI = ["AKTIF", "PASIF", "BAKIMDA", "ARIZALI"]
BAKIM_TIPLERI = ["PERIYODIK", "ARIZA", "KALIBRASYON", "PIL_DEGISIMI"]
HABERLESME = ["WiFi", "LoRaWAN", "Zigbee", "Ethernet", "NB-IoT"]
GUC = ["PIL", "SEBEKE", "GUNES"]


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def alan(ad, tip=str):
    """Formdan alan oku; boşsa None döndür."""
    v = request.form.get(ad, "").strip()
    if v == "":
        return None
    return tip(v.replace(",", ".")) if tip in (float, int) else tip(v)


def arg(ad, varsayilan=None, tip=str):
    v = request.args.get(ad, "").strip()
    if v == "":
        return varsayilan
    try:
        return tip(v)
    except ValueError:
        return varsayilan


def aktif_kullanici():
    return session.get("kullanici_id")


def guvenli(islem, basari=None):
    """DB işlemini çalıştır, hatayı flash mesajı olarak göster."""
    try:
        sonuc = islem()
        if basari:
            flash(basari, "success")
        return sonuc, True
    except db.MySQLError as e:
        flash(db.hata_mesaji(e), "danger")
    except (ValueError, TypeError) as e:
        flash(f"Geçersiz giriş: {e}", "danger")
    return None, False


def dt_input(d):
    return d.strftime("%Y-%m-%dT%H:%M")


@app.context_processor
def ortak():
    try:
        acik = db.tek("SELECT COUNT(*) n FROM alarm WHERE durum <> 'KAPANDI'")["n"]
        kullanicilar = db.sorgu(
            "SELECT k.kullanici_id, CONCAT(k.ad,' ',k.soyad) ad, r.rol_adi "
            "FROM kullanici k JOIN rol r ON r.rol_id = k.rol_id WHERE k.aktif = 1 ORDER BY k.ad")
    except db.MySQLError:
        acik, kullanicilar = 0, []
    return {"ROZET": ROZET, "acik_alarm": acik, "nav_kullanicilar": kullanicilar,
            "aktif_kullanici": aktif_kullanici()}


@app.template_filter("tarih")
def tarih_filtre(v, bicim="%d.%m.%Y %H:%M"):
    return v.strftime(bicim) if v else "-"


@app.template_filter("sayi")
def sayi_filtre(v, basamak=2):
    if v is None:
        return "-"
    return f"{float(v):,.{basamak}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@app.errorhandler(db.MySQLError)
def db_hatasi(e):
    return render_template("hata.html", mesaj=db.hata_mesaji(e)), 500


@app.post("/kullanici-sec")
def kullanici_sec():
    kid = request.form.get("kullanici_id")
    if kid:
        session["kullanici_id"] = int(kid)
    else:
        session.pop("kullanici_id", None)
    return redirect(request.referrer or url_for("panel"))


# ---------------------------------------------------------------------------
# Gösterge paneli
# ---------------------------------------------------------------------------
@app.get("/")
def panel():
    ist = db.tek("""
        SELECT (SELECT COUNT(*) FROM cihaz)                                            AS cihaz,
               (SELECT COUNT(*) FROM vw_cihaz_ozet WHERE cevrimici = 1)                AS cevrimici,
               (SELECT COUNT(*) FROM sensor WHERE aktif = 1)                            AS sensor,
               (SELECT COUNT(*) FROM olcum WHERE olcum_zamani >= NOW() - INTERVAL 1 DAY) AS olcum24,
               (SELECT COUNT(*) FROM olcum)                                             AS olcum_toplam,
               (SELECT COUNT(*) FROM vw_aktif_alarmlar WHERE seviye = 'KRITIK')         AS kritik
    """)
    alarmlar = db.sorgu("SELECT * FROM vw_aktif_alarmlar "
                        "ORDER BY FIELD(seviye,'KRITIK','UYARI'), olusma_zamani DESC LIMIT 10")
    son = db.sorgu("SELECT * FROM vw_son_olcumler "
                   "ORDER BY FIELD(esik_durumu,'KRITIK','HATALI','UYARI','NORMAL'), lokasyon_adi, sensor_id")
    lokasyonlar = db.sorgu("SELECT * FROM vw_lokasyon_alarm_ozeti ORDER BY acik_alarm DESC, lokasyon_adi")
    return render_template("panel.html", ist=ist, alarmlar=alarmlar, son=son, lokasyonlar=lokasyonlar)


@app.post("/simulasyon")
def simulasyon():
    """Aktif cihazlardaki tüm aktif sensörlerden anlık ölçüm üretir (sp_olcum_ekle)."""
    anomali = request.form.get("anomali") == "1"
    sensorler = db.sorgu("""
        SELECT sd.sensor_id, sd.tip_adi, sd.kalibrasyon_ofseti, sd.uyari_ust, sd.kritik_ust,
               sd.kritik_alt, t.fiziksel_min, t.fiziksel_max,
               (SELECT o.deger FROM olcum o WHERE o.sensor_id = sd.sensor_id AND o.kalite = 'GECERLI'
                 ORDER BY o.olcum_zamani DESC LIMIT 1) AS son_deger
          FROM vw_sensor_detay sd
          JOIN olcum_tipi t ON t.tip_id = sd.tip_id
         WHERE sd.aktif = 1 AND sd.cihaz_durum = 'AKTIF'""")
    if not sensorler:
        flash("Ölçüm alınabilecek aktif sensör yok.", "warning")
        return redirect(url_for("panel"))
    hedef = random.choice([s for s in sensorler if s["kritik_ust"] is not None] or sensorler) if anomali else None
    eklenen, alarm_sayisi, hatalar = 0, 0, []
    for s in sensorler:
        aralik = float(s["fiziksel_max"] - s["fiziksel_min"])
        taban = float(s["son_deger"]) if s["son_deger"] is not None else float(s["fiziksel_min"]) + aralik / 4
        ham = taban + random.gauss(0, aralik * 0.002) - float(s["kalibrasyon_ofseti"])
        if hedef and s["sensor_id"] == hedef["sensor_id"]:
            ham = float(s["kritik_ust"]) + aralik * 0.01 - float(s["kalibrasyon_ofseti"])
        ham = max(ham, 0.0) if float(s["fiziksel_min"]) >= 0 else ham
        try:
            _, out = db.prosedur("CALL sp_olcum_ekle(%s, NOW(), %s, @id, @durum, @alarm)",
                                 (s["sensor_id"], round(ham, 2)), "SELECT @alarm AS alarm")
            eklenen += 1
            alarm_sayisi += 1 if out.get("alarm") else 0
        except db.MySQLError as e:
            hatalar.append(f"Sensör {s['sensor_id']}: {db.hata_mesaji(e)}")
    flash(f"Simülasyon: {eklenen} sensörden ölçüm alındı, {alarm_sayisi} yeni alarm üretildi."
          + (f" (Anomali: sensör #{hedef['sensor_id']} - {hedef['tip_adi']})" if hedef else ""),
          "success" if not alarm_sayisi else "warning")
    for h in hatalar[:3]:
        flash(h, "danger")
    return redirect(url_for("panel"))


# ---------------------------------------------------------------------------
# Cihazlar
# ---------------------------------------------------------------------------
def cihaz_secenekleri():
    return {
        "modeller": db.sorgu("SELECT model_id, CONCAT(uretici,' ',model_adi) ad FROM cihaz_modeli ORDER BY ad"),
        "lokasyonlar": db.sorgu("SELECT lokasyon_id, lokasyon_adi, bina FROM lokasyon ORDER BY lokasyon_adi"),
        "durumlar": CIHAZ_DURUMLARI,
    }


@app.get("/cihazlar")
def cihazlar():
    kosul, p = [], []
    if arg("durum"):
        kosul.append("durum = %s"); p.append(arg("durum"))
    if arg("lokasyon", tip=int):
        kosul.append("lokasyon_id = %s"); p.append(arg("lokasyon", tip=int))
    sql = "SELECT * FROM vw_cihaz_ozet" + (" WHERE " + " AND ".join(kosul) if kosul else "") + " ORDER BY cihaz_id"
    return render_template("cihazlar.html", cihazlar=db.sorgu(sql, p), **cihaz_secenekleri())


@app.route("/cihazlar/yeni", methods=["GET", "POST"])
@app.route("/cihazlar/<int:cid>/duzenle", methods=["GET", "POST"])
def cihaz_form(cid=None):
    if request.method == "POST":
        veri = (alan("seri_no"), alan("cihaz_adi"), alan("model_id", int), alan("lokasyon_id", int),
                alan("firmware_surumu"), alan("kurulum_tarihi"))
        if cid:
            _, ok = guvenli(lambda: db.calistir(
                "UPDATE cihaz SET seri_no=%s, cihaz_adi=%s, model_id=%s, lokasyon_id=%s, "
                "firmware_surumu=%s, kurulum_tarihi=%s, durum=%s WHERE cihaz_id=%s",
                veri + (alan("durum"), cid)), "Cihaz güncellendi.")
            if ok:
                return redirect(url_for("cihaz_detay", cid=cid))
        else:
            sonuc, ok = guvenli(lambda: db.calistir(
                "INSERT INTO cihaz (seri_no, cihaz_adi, model_id, lokasyon_id, firmware_surumu, kurulum_tarihi) "
                "VALUES (%s,%s,%s,%s,%s,%s)", veri), "Cihaz eklendi. Şimdi sensör ekleyebilirsiniz.")
            if ok:
                return redirect(url_for("cihaz_detay", cid=sonuc[0]))
        cihaz = dict(request.form)
    else:
        cihaz = db.tek("SELECT * FROM cihaz WHERE cihaz_id=%s", (cid,)) if cid else \
            {"kurulum_tarihi": datetime.now().date(), "durum": "AKTIF"}
    return render_template("cihaz_form.html", cihaz=cihaz, cid=cid, **cihaz_secenekleri())


@app.get("/cihazlar/<int:cid>")
def cihaz_detay(cid):
    cihaz = db.tek("SELECT * FROM vw_cihaz_ozet WHERE cihaz_id=%s", (cid,))
    if not cihaz:
        flash("Cihaz bulunamadı.", "warning")
        return redirect(url_for("cihazlar"))
    return render_template(
        "cihaz_detay.html", c=cihaz,
        sensorler=db.sorgu("""SELECT sd.*, so.deger son_deger, so.olcum_zamani son_zaman, so.esik_durumu
                                FROM vw_sensor_detay sd
                                LEFT JOIN vw_son_olcumler so ON so.sensor_id = sd.sensor_id
                               WHERE sd.cihaz_id=%s ORDER BY sd.kanal_no""", (cid,)),
        gecmis=db.sorgu("SELECT * FROM cihaz_durum_gecmisi WHERE cihaz_id=%s ORDER BY degisim_zamani DESC", (cid,)),
        bakimlar=db.sorgu("SELECT * FROM vw_bakim_gecmisi WHERE cihaz_id=%s ORDER BY baslangic DESC", (cid,)),
    )


@app.post("/cihazlar/<int:cid>/sil")
def cihaz_sil(cid):
    _, ok = guvenli(lambda: db.calistir("DELETE FROM cihaz WHERE cihaz_id=%s", (cid,)), "Cihaz silindi.")
    return redirect(url_for("cihazlar") if ok else url_for("cihaz_detay", cid=cid))


@app.post("/cihazlar/iletisim-kontrol")
def iletisim_kontrol():
    dk = alan("dakika", int) or 60
    sonuc, ok = guvenli(lambda: db.prosedur("CALL sp_iletisim_kontrol(%s, @n)", (dk,), "SELECT @n AS n"))
    if ok:
        flash(f"İletişim kontrolü: {dk} dakikadır veri göndermeyen {sonuc[1]['n']} cihaz ARIZALI işaretlendi.",
              "info")
    return redirect(url_for("cihazlar"))


# ---------------------------------------------------------------------------
# Sensörler + eşik değerleri
# ---------------------------------------------------------------------------
def sensor_secenekleri():
    return {
        "cihaz_listesi": db.sorgu("SELECT cihaz_id, cihaz_adi, seri_no FROM cihaz ORDER BY cihaz_adi"),
        "tipler": db.sorgu("SELECT * FROM olcum_tipi ORDER BY tip_adi"),
    }


def esikleri_kaydet(cur, sid):
    for seviye in ("UYARI", "KRITIK"):
        alt, ust = alan(f"{seviye.lower()}_alt", float), alan(f"{seviye.lower()}_ust", float)
        if alt is None and ust is None:
            cur.execute("DELETE FROM esik_degeri WHERE sensor_id=%s AND seviye=%s", (sid, seviye))
        else:
            cur.execute("INSERT INTO esik_degeri (sensor_id, seviye, alt_limit, ust_limit) VALUES (%s,%s,%s,%s) "
                        "AS yeni ON DUPLICATE KEY UPDATE alt_limit = yeni.alt_limit, ust_limit = yeni.ust_limit",
                        (sid, seviye, alt, ust))


@app.get("/sensorler")
def sensorler():
    kosul, p = [], []
    if arg("tip", tip=int):
        kosul.append("tip_id=%s"); p.append(arg("tip", tip=int))
    if arg("cihaz", tip=int):
        kosul.append("cihaz_id=%s"); p.append(arg("cihaz", tip=int))
    sql = "SELECT * FROM vw_sensor_detay" + (" WHERE " + " AND ".join(kosul) if kosul else "") + \
          " ORDER BY cihaz_id, kanal_no"
    return render_template("sensorler.html", sensorler=db.sorgu(sql, p), **sensor_secenekleri())


@app.route("/sensorler/yeni", methods=["GET", "POST"])
@app.route("/sensorler/<int:sid>/duzenle", methods=["GET", "POST"])
def sensor_form(sid=None):
    if request.method == "POST":
        def kaydet():  # sensör + eşikler tek transaction içinde
            with db.islem() as cur:
                if sid:
                    cur.execute("UPDATE sensor SET ornekleme_saniye=%s, kalibrasyon_ofseti=%s, aktif=%s "
                                "WHERE sensor_id=%s",
                                (alan("ornekleme_saniye", int), alan("kalibrasyon_ofseti", float) or 0,
                                 1 if request.form.get("aktif") else 0, sid))
                    hedef = sid
                else:
                    cur.execute("INSERT INTO sensor (cihaz_id, tip_id, kanal_no, ornekleme_saniye, "
                                "kalibrasyon_ofseti) VALUES (%s,%s,%s,%s,%s)",
                                (alan("cihaz_id", int), alan("tip_id", int), alan("kanal_no", int),
                                 alan("ornekleme_saniye", int), alan("kalibrasyon_ofseti", float) or 0))
                    hedef = cur.lastrowid
                esikleri_kaydet(cur, hedef)
        _, ok = guvenli(kaydet, "Sensör ve eşik değerleri kaydedildi.")
        if ok:
            return redirect(url_for("sensorler"))
        sensor = dict(request.form)
        if sid:
            sensor.update({k: v for k, v in db.tek("SELECT * FROM vw_sensor_detay WHERE sensor_id=%s",
                                                   (sid,)).items() if k not in sensor})
    elif sid:
        sensor = db.tek("SELECT * FROM vw_sensor_detay WHERE sensor_id=%s", (sid,))
    else:
        sensor = {"ornekleme_saniye": 900, "kalibrasyon_ofseti": 0, "aktif": 1,
                  "cihaz_id": arg("cihaz", tip=int)}
    return render_template("sensor_form.html", s=sensor, sid=sid, **sensor_secenekleri())


# ---------------------------------------------------------------------------
# Ölçümler
# ---------------------------------------------------------------------------
@app.route("/olcumler", methods=["GET", "POST"])
def olcumler():
    if request.method == "POST":
        zaman = alan("olcum_zamani")
        zaman = zaman.replace("T", " ") if zaman else None
        sonuc, ok = guvenli(lambda: db.prosedur(
            "CALL sp_olcum_ekle(%s, %s, %s, @id, @durum, @alarm)",
            (alan("sensor_id", int), zaman, alan("deger", float)),
            "SELECT @id AS id, @durum AS durum, @alarm AS alarm"))
        if ok:
            out = sonuc[1]
            renk = {"NORMAL": "success", "UYARI": "warning", "KRITIK": "danger"}.get(out["durum"], "dark")
            mesaj = f"Ölçüm #{out['id']} kaydedildi. Eşik durumu: {out['durum']}."
            if out["alarm"]:
                mesaj += f" Trigger tarafından ALARM #{out['alarm']} oluşturuldu."
            elif out["durum"] in ("UYARI", "KRITIK"):
                mesaj += " (Bu eşik için son 3 saatte açık alarm olduğundan yeni alarm üretilmedi.)"
            elif out["durum"] == "HATALI":
                mesaj += " Değer fiziksel ölçüm aralığı dışında olduğu için trigger HATALI işaretledi."
            flash(mesaj, renk)
        return redirect(url_for("olcumler", sensor=request.form.get("sensor_id")))

    simdi = datetime.now()
    sensor_id = arg("sensor", tip=int)
    bas = arg("bas", dt_input(simdi - timedelta(days=1)))
    bit = arg("bit", dt_input(simdi + timedelta(minutes=5)))
    kalite = arg("kalite")
    kosul, p = ["o.olcum_zamani >= %s", "o.olcum_zamani < %s"], [bas.replace("T", " "), bit.replace("T", " ")]
    if sensor_id:
        kosul.append("o.sensor_id = %s"); p.append(sensor_id)
    if kalite:
        kosul.append("o.kalite = %s"); p.append(kalite)
    liste = db.sorgu(f"""
        SELECT o.olcum_id, o.olcum_zamani, o.deger, o.kalite, o.kayit_zamani, sd.sensor_id, sd.tip_adi,
               sd.birim, sd.cihaz_adi, sd.lokasyon_adi, a.alarm_id
          FROM olcum o
          JOIN vw_sensor_detay sd ON sd.sensor_id = o.sensor_id
          LEFT JOIN alarm a ON a.olcum_id = o.olcum_id
         WHERE {' AND '.join(kosul)}
         ORDER BY o.olcum_zamani DESC, o.sensor_id
         LIMIT 500""", p)
    sensor_listesi = db.sorgu("SELECT sensor_id, cihaz_adi, tip_adi, birim, aktif, cihaz_durum "
                              "FROM vw_sensor_detay ORDER BY cihaz_adi, kanal_no")
    return render_template("olcumler.html", liste=liste, sensor_listesi=sensor_listesi, sensor_id=sensor_id,
                           bas=bas, bit=bit, kalite=kalite, simdi=dt_input(simdi))


# ---------------------------------------------------------------------------
# Alarmlar
# ---------------------------------------------------------------------------
@app.get("/alarmlar")
def alarmlar():
    durum = arg("durum", "AKTIF")
    kosul, p = [], []
    if durum == "AKTIF":
        kosul.append("durum <> 'KAPANDI'")
    elif durum != "HEPSI":
        kosul.append("durum = %s"); p.append(durum)
    if arg("seviye"):
        kosul.append("seviye = %s"); p.append(arg("seviye"))
    if arg("lokasyon", tip=int):
        kosul.append("lokasyon_id = %s"); p.append(arg("lokasyon", tip=int))
    sql = "SELECT * FROM vw_alarm_detay" + (" WHERE " + " AND ".join(kosul) if kosul else "") + \
          " ORDER BY olusma_zamani DESC LIMIT 300"
    return render_template("alarmlar.html", alarmlar=db.sorgu(sql, p), durum=durum,
                           lokasyonlar=db.sorgu("SELECT lokasyon_id, lokasyon_adi FROM lokasyon ORDER BY 2"))


@app.get("/alarmlar/<int:aid>")
def alarm_detay(aid):
    a = db.tek("SELECT * FROM vw_alarm_detay WHERE alarm_id=%s", (aid,))
    if not a:
        flash("Alarm bulunamadı.", "warning")
        return redirect(url_for("alarmlar"))
    islemler = db.sorgu("""SELECT ai.*, CONCAT(k.ad,' ',k.soyad) kullanici
                             FROM alarm_islem ai JOIN kullanici k ON k.kullanici_id = ai.kullanici_id
                            WHERE ai.alarm_id=%s ORDER BY ai.islem_zamani""", (aid,))
    cevre = db.sorgu("""SELECT olcum_zamani, deger, kalite FROM olcum
                         WHERE sensor_id=%s AND olcum_zamani BETWEEN %s - INTERVAL 3 HOUR AND %s + INTERVAL 3 HOUR
                         ORDER BY olcum_zamani""", (a["sensor_id"], a["olusma_zamani"], a["olusma_zamani"]))
    esik = db.tek("SELECT * FROM vw_sensor_detay WHERE sensor_id=%s", (a["sensor_id"],))
    return render_template("alarm_detay.html", a=a, islemler=islemler, cevre=cevre, esik=esik)


@app.post("/alarmlar/<int:aid>/islem")
def alarm_islem(aid):
    kid = aktif_kullanici()
    if not kid:
        flash("İşlem için sağ üstten işlemi yapan kullanıcıyı seçiniz.", "warning")
    else:
        islem = request.form.get("islem")
        guvenli(lambda: db.prosedur("CALL sp_alarm_islem(%s,%s,%s,%s)",
                                    (aid, kid, islem, alan("aciklama"))),
                {"ONAY": "Alarm onaylandı.", "KAPATMA": "Alarm kapatıldı.", "YORUM": "Yorum eklendi."}.get(islem))
    return redirect(request.referrer or url_for("alarmlar"))


# ---------------------------------------------------------------------------
# Bakım
# ---------------------------------------------------------------------------
@app.route("/bakim", methods=["GET", "POST"])
def bakim():
    if request.method == "POST":
        kid = aktif_kullanici()
        if not kid:
            flash("Bakım başlatmak için sağ üstten teknisyeni (kullanıcıyı) seçiniz.", "warning")
        else:
            sonuc, ok = guvenli(lambda: db.prosedur(
                "CALL sp_bakim_baslat(%s,%s,%s,%s,@bid)",
                (alan("cihaz_id", int), kid, alan("bakim_tipi"), alan("aciklama")), "SELECT @bid AS bid"))
            if ok:
                flash(f"Bakım #{sonuc[1]['bid']} başlatıldı, cihaz BAKIMDA durumuna alındı.", "success")
        return redirect(url_for("bakim"))
    return render_template(
        "bakim.html",
        bakimlar=db.sorgu("SELECT * FROM vw_bakim_gecmisi ORDER BY bitis IS NULL DESC, baslangic DESC"),
        cihaz_listesi=db.sorgu("SELECT cihaz_id, cihaz_adi, seri_no, durum FROM cihaz "
                               "WHERE durum <> 'BAKIMDA' ORDER BY cihaz_adi"),
        tipler=BAKIM_TIPLERI,
        ozet=db.sorgu("""SELECT bakim_tipi, COUNT(*) adet, SUM(maliyet) toplam, ROUND(AVG(sure_saat),1) ort_sure
                           FROM vw_bakim_gecmisi GROUP BY bakim_tipi ORDER BY toplam DESC"""))


@app.post("/bakim/<int:bid>/bitir")
def bakim_bitir(bid):
    guvenli(lambda: db.prosedur("CALL sp_bakim_bitir(%s,%s,%s)", (bid, alan("maliyet", float), alan("not"))),
            "Bakım tamamlandı, cihaz tekrar AKTIF.")
    return redirect(url_for("bakim"))


# ---------------------------------------------------------------------------
# Raporlar
# ---------------------------------------------------------------------------
@app.get("/raporlar")
def raporlar():
    simdi = datetime.now()
    sensor_listesi = db.sorgu("SELECT sensor_id, cihaz_adi, tip_adi, birim, lokasyon_adi "
                              "FROM vw_sensor_detay ORDER BY lokasyon_adi, cihaz_adi, kanal_no")
    sensor_id = arg("sensor", sensor_listesi[0]["sensor_id"] if sensor_listesi else None, int)
    bas = arg("bas", dt_input(simdi - timedelta(days=2)))
    bit = arg("bit", dt_input(simdi))
    d_bas = arg("d_bas", (simdi - timedelta(days=7)).strftime("%Y-%m-%d"))
    d_bit = arg("d_bit", simdi.strftime("%Y-%m-%d"))

    saatlik, gunluk, donemsel, sensor = [], [], [], None
    if sensor_id:
        sensor = db.tek("SELECT * FROM vw_sensor_detay WHERE sensor_id=%s", (sensor_id,))
        saatlik, _ = guvenli(lambda: db.prosedur("CALL sp_saatlik_rapor(%s,%s,%s)",
                                                 (sensor_id, bas.replace("T", " "), bit.replace("T", " "))))
        saatlik = (saatlik or ([], {}))[0]
        gunluk = db.sorgu("""
            SELECT g.tarih, g.olcum_sayisi, g.ortalama, g.minimum, g.maksimum, g.std_sapma, g.alarm_sayisi,
                   g.hesaplanma,
                   fn_gunluk_ortalama(g.sensor_id, g.tarih)   AS fn_ortalama,
                   fn_veri_tamlik_orani(g.sensor_id, g.tarih) AS tamlik
              FROM gunluk_ozet g
             WHERE g.sensor_id = %s
             ORDER BY g.tarih DESC LIMIT 14""", (sensor_id,))
    donemsel_sonuc, _ = guvenli(lambda: db.prosedur("CALL sp_donemsel_lokasyon_raporu(%s,%s)", (d_bas, d_bit)))
    if donemsel_sonuc:
        donemsel = donemsel_sonuc[0]

    grafik = {
        "etiket": [r["saat"][5:] for r in saatlik],
        "ort": [float(r["ortalama"]) if r["ortalama"] is not None else None for r in saatlik],
        "min": [float(r["minimum"]) if r["minimum"] is not None else None for r in saatlik],
        "max": [float(r["maksimum"]) if r["maksimum"] is not None else None for r in saatlik],
    }
    return render_template("raporlar.html", sensor_listesi=sensor_listesi, sensor_id=sensor_id, sensor=sensor,
                           bas=bas, bit=bit, d_bas=d_bas, d_bit=d_bit, saatlik=saatlik, gunluk=gunluk,
                           donemsel=donemsel, grafik=grafik)


@app.post("/raporlar/gunluk-ozet")
def gunluk_ozet_hesapla():
    tarih = alan("tarih") or datetime.now().strftime("%Y-%m-%d")
    sonuc, ok = guvenli(lambda: db.prosedur("CALL sp_gunluk_ozet_olustur(%s)", (tarih,)))
    if ok and sonuc[0]:
        flash(f"{tarih} için günlük özet hesaplandı ({sonuc[0][0]['islenen_sensor_sayisi']} sensör).", "success")
    return redirect(request.referrer or url_for("raporlar"))


# ---------------------------------------------------------------------------
# Tanımlar: lokasyon, model, ölçüm tipi, kullanıcı, sorumluluk (N-M)
# ---------------------------------------------------------------------------
@app.get("/tanimlar")
def tanimlar():
    return render_template(
        "tanimlar.html",
        lokasyonlar=db.sorgu("SELECT l.*, (SELECT COUNT(*) FROM cihaz c WHERE c.lokasyon_id=l.lokasyon_id) cihaz "
                             "FROM lokasyon l ORDER BY lokasyon_adi"),
        modeller=db.sorgu("SELECT m.*, (SELECT COUNT(*) FROM cihaz c WHERE c.model_id=m.model_id) cihaz "
                          "FROM cihaz_modeli m ORDER BY uretici, model_adi"),
        tipler=db.sorgu("SELECT t.*, (SELECT COUNT(*) FROM sensor s WHERE s.tip_id=t.tip_id) sensor "
                        "FROM olcum_tipi t ORDER BY tip_adi"),
        kullanicilar=db.sorgu("SELECT k.*, r.rol_adi FROM kullanici k JOIN rol r ON r.rol_id=k.rol_id "
                              "ORDER BY k.ad, k.soyad"),
        roller=db.sorgu("SELECT * FROM rol ORDER BY rol_id"),
        sorumlular=db.sorgu("SELECT * FROM vw_lokasyon_sorumlulari ORDER BY lokasyon_adi, sorumlu"),
        haberlesme=HABERLESME, guc=GUC)


@app.post("/tanimlar/<tur>")
def tanim_ekle(tur):
    sorgular = {
        "lokasyon": ("INSERT INTO lokasyon (lokasyon_adi, bina, kat, oda, enlem, boylam) VALUES (%s,%s,%s,%s,%s,%s)",
                     lambda: (alan("lokasyon_adi"), alan("bina"), alan("kat", int) or 0, alan("oda"),
                              alan("enlem", float), alan("boylam", float))),
        "model": ("INSERT INTO cihaz_modeli (uretici, model_adi, haberlesme, guc_kaynagi) VALUES (%s,%s,%s,%s)",
                  lambda: (alan("uretici"), alan("model_adi"), alan("haberlesme"), alan("guc_kaynagi"))),
        "tip": ("INSERT INTO olcum_tipi (tip_adi, birim, fiziksel_min, fiziksel_max) VALUES (%s,%s,%s,%s)",
                lambda: (alan("tip_adi"), alan("birim"), alan("fiziksel_min", float), alan("fiziksel_max", float))),
        "kullanici": ("INSERT INTO kullanici (ad, soyad, eposta, telefon, rol_id) VALUES (%s,%s,%s,%s,%s)",
                      lambda: (alan("ad"), alan("soyad"), alan("eposta"), alan("telefon"), alan("rol_id", int))),
        "sorumlu": ("INSERT INTO kullanici_lokasyon (kullanici_id, lokasyon_id, atama_tarihi) VALUES (%s,%s,CURDATE())",
                    lambda: (alan("kullanici_id", int), alan("lokasyon_id", int))),
    }
    if tur not in sorgular:
        return redirect(url_for("tanimlar"))
    sql, parametre = sorgular[tur]
    guvenli(lambda: db.calistir(sql, parametre()), "Kayıt eklendi.")
    return redirect(url_for("tanimlar") + "#" + tur)


@app.post("/tanimlar/sorumlu/<int:kid>/<int:lid>/sil")
def sorumlu_sil(kid, lid):
    guvenli(lambda: db.calistir("DELETE FROM kullanici_lokasyon WHERE kullanici_id=%s AND lokasyon_id=%s",
                                (kid, lid)), "Sorumluluk ataması kaldırıldı.")
    return redirect(url_for("tanimlar") + "#sorumlu")


@app.route("/tanimlar/lokasyon/<int:lid>", methods=["GET", "POST"])
def lokasyon_duzenle(lid):
    if request.method == "POST":
        _, ok = guvenli(lambda: db.calistir(
            "UPDATE lokasyon SET lokasyon_adi=%s, bina=%s, kat=%s, oda=%s, enlem=%s, boylam=%s WHERE lokasyon_id=%s",
            (alan("lokasyon_adi"), alan("bina"), alan("kat", int) or 0, alan("oda"),
             alan("enlem", float), alan("boylam", float), lid)), "Lokasyon güncellendi.")
        if ok:
            return redirect(url_for("tanimlar") + "#lokasyon")
    l = db.tek("SELECT * FROM lokasyon WHERE lokasyon_id=%s", (lid,))
    return render_template("lokasyon_form.html", l=l)


@app.route("/tanimlar/kullanici/<int:kid>", methods=["GET", "POST"])
def kullanici_duzenle(kid):
    if request.method == "POST":
        _, ok = guvenli(lambda: db.calistir(
            "UPDATE kullanici SET ad=%s, soyad=%s, eposta=%s, telefon=%s, rol_id=%s, aktif=%s WHERE kullanici_id=%s",
            (alan("ad"), alan("soyad"), alan("eposta"), alan("telefon"), alan("rol_id", int),
             1 if request.form.get("aktif") else 0, kid)), "Kullanıcı güncellendi.")
        if ok:
            return redirect(url_for("tanimlar") + "#kullanici")
    k = db.tek("SELECT * FROM kullanici WHERE kullanici_id=%s", (kid,))
    return render_template("kullanici_form.html", k=k, roller=db.sorgu("SELECT * FROM rol ORDER BY rol_id"))


# ---------------------------------------------------------------------------
# Sistem logu
# ---------------------------------------------------------------------------
@app.get("/loglar")
def loglar():
    tablo = arg("tablo")
    loglar_ = db.sorgu("SELECT * FROM sistem_log" + (" WHERE tablo_adi=%s" if tablo else "") +
                       " ORDER BY log_id DESC LIMIT 300", (tablo,) if tablo else None)
    gecmis = db.sorgu("""SELECT g.*, c.cihaz_adi, c.seri_no FROM cihaz_durum_gecmisi g
                           JOIN cihaz c ON c.cihaz_id = g.cihaz_id ORDER BY g.degisim_zamani DESC LIMIT 100""")
    tablolar = db.sorgu("SELECT tablo_adi, COUNT(*) n FROM sistem_log GROUP BY tablo_adi ORDER BY tablo_adi")
    return render_template("loglar.html", loglar=loglar_, gecmis=gecmis, tablolar=tablolar, tablo=tablo)


if __name__ == "__main__":
    app.run(debug=True)
