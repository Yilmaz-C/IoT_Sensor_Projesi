"""
Örnek veri üreteci  ->  05_ornek_veri.sql  ve  iot_sensor_db_kurulum.sql (tam kurulum)

Ölçümler mutlak tarih yerine kurulum anına GÖRELİ üretilir:
    @t0 = (bugün - 7 gün) 00:00   ve   olcum_zamani = @t0 + dk dakika
Böylece script ne zaman çalıştırılırsa çalıştırılsın son 7 günün + bugünün
verisi oluşur (gelecekteki zamanlar filtrelenir), cihazlar çevrimiçi görünür.

Ölçüm değerleri; gün içi döngü (güneş, mesai/doluluk), gürültü ve
senaryolu olaylarla (klima arızası, soğuk depo kapısı açık kalması, fırtına,
nem kaçağı, hatalı sensör, ani sıçrama) gerçekçi biçimde üretilir.

Çalıştırma:  python veri_uret.py
"""
import math
import random
from pathlib import Path

random.seed(2026)
KLASOR = Path(__file__).resolve().parent
GUN_DK = 1440

# ---------------------------------------------------------------------------
# Tanım verileri
# ---------------------------------------------------------------------------
ROLLER = [
    ("Yönetici", "Tüm tanımları ve kullanıcıları yönetir"),
    ("Operatör", "Alarmları izler, onaylar ve kapatır"),
    ("Teknisyen", "Cihaz kurulum, bakım ve kalibrasyon işlemlerini yapar"),
    ("İzleyici", "Sadece raporları görüntüler"),
]

KULLANICILAR = [  # ad, soyad, eposta, telefon, rol_id
    ("Samet", "Aymaz", "samet.aymaz@iot-kampus.com", "05321112233", 1),
    ("Ramazan Özgür", "Doğan", "ramazan.dogan@iot-kampus.com", "05332223344", 2),
    ("Leo", "Messi", "leo.messi@iot-kampus.com", "05343334455", 2),
    ("Ali", "Pekin", "ali.pekin@iot-kampus.com", "05354445566", 3),
    ("Oğuzhan", "Topal", "oguzhan.topal@iot-kampus.com", "05365556677", 3),
    ("Eşref", "Melih", "esref.melih@iot-kampus.com", "05376667788", 4),
    ("Yılmaz", "Çolak", "yilmaz.colak@iot-kampus.com", "05387778899", 2),
    ("Cristiano", "Ronaldo", "cristiano.ronaldo@iot-kampus.com", "05398889900", 3),
]

LOKASYONLAR = [  # ad, bina, kat, oda, enlem, boylam
    ("Sunucu Odası", "Bilgi İşlem Binası", -1, "B-01", 40.995512, 39.771204),
    ("Soğuk Hava Deposu", "Merkez Yemekhane", 0, "D-02", 40.996120, 39.773010),
    ("Seminer Salonu", "Mühendislik Fakültesi", 1, "S-101", 40.994870, 39.769950),
    ("Bilgisayar Laboratuvarı", "Mühendislik Fakültesi", 2, "L-204", 40.994901, 39.770012),
    ("Araştırma Serası", "Uygulama Alanı", 0, "SERA-1", 40.997803, 39.776540),
    ("Meteoroloji İstasyonu", "Rektörlük Binası", 5, "ÇATI", 40.995980, 39.772460),
    ("Okuma Salonu", "Merkez Kütüphane", 1, "K-110", 40.995201, 39.774432),
    ("Arşiv Odası", "İdari Bina", -1, "A-03", 40.996654, 39.771880),
]

KULLANICI_LOKASYON = [  # kullanici_id, lokasyon_id, kaç gün önce atandı
    (1, 1, 300), (2, 1, 250), (2, 2, 250), (3, 3, 200), (3, 4, 200), (3, 7, 180),
    (4, 1, 240), (4, 2, 240), (4, 5, 210), (5, 6, 190), (5, 8, 150), (7, 5, 120),
    (7, 6, 120), (8, 4, 90), (8, 7, 90), (1, 8, 60),
]

MODELLER = [  # uretici, model, haberlesme, guc
    ("Sensora", "TH-200", "WiFi", "SEBEKE"),
    ("Sensora", "AQ-500", "WiFi", "SEBEKE"),
    ("KaradenizTek", "LR-10", "LoRaWAN", "PIL"),
    ("MeteoLink", "WS-3", "LoRaWAN", "GUNES"),
    ("NodeX", "ZB-7", "Zigbee", "PIL"),
    ("IndusNet", "EP-1", "Ethernet", "SEBEKE"),
]

TIPLER = [  # tip_adi, birim, fiziksel_min, fiziksel_max
    ("Sıcaklık", "°C", -40, 125),
    ("Bağıl Nem", "%RH", 0, 100),
    ("Hava Basıncı", "hPa", 300, 1100),
    ("CO2", "ppm", 0, 5000),
    ("PM2.5", "µg/m³", 0, 1000),
    ("Işık Şiddeti", "lux", 0, 100000),
]
T, H, P, CO2, PM, LUX = 1, 2, 3, 4, 5, 6

# cihaz: seri, ad, model_id, lokasyon_id, firmware, kurulum (gün önce),
#        sensörler [(tip, profil, periyot_sn, ofset, uyari(alt,ust), kritik(alt,ust))]
#        baslangic_dk / bitis_dk (None = tüm aralık)
CIHAZLAR = [
    ("IND-EP1-0001", "Sunucu Odası Ana Düğüm", 6, 1, "3.2.1", 420, [
        (T, "sunucu_T", 300, 0.0, (16, 27), (10, 32)),
        (H, "sunucu_H", 300, 0.0, (30, 60), (20, 70)),
    ], None, None),
    ("NDX-ZB7-0101", "Sunucu Odası Rack-2", 5, 1, "1.8.0", 380, [
        (T, "rack_T", 300, -0.3, (16, 29), (10, 34)),
    ], None, None),
    ("KRT-LR10-0007", "Soğuk Depo Ana Sensör", 3, 2, "2.0.4", 365, [
        (T, "depo_T", 900, 0.0, (1, 6), (-2, 8)),
        (H, "depo_H", 900, 0.0, (70, 95), None),
    ], None, None),
    ("SNS-AQ5-0012", "Seminer Salonu Hava Kalitesi", 2, 3, "4.1.0", 300, [
        (T, "ofis_T", 900, 0.0, (18, 26), (15, 30)),
        (H, "ofis_H", 900, 0.0, (30, 60), None),
        (CO2, "seminer_CO2", 900, 0.0, (None, 1000), (None, 1500)),
        (PM, "pm_ic", 900, 0.0, (None, 25), (None, 50)),
    ], None, None),
    ("SNS-TH2-0044", "Lab-204 Ortam İzleme", 1, 4, "4.0.7", 280, [
        (T, "ofis_T", 900, 0.2, (18, 26), (15, 30)),
        (H, "ofis_H", 900, 0.0, (30, 60), None),
        (CO2, "lab_CO2", 900, 0.0, (None, 1000), (None, 1500)),
    ], None, None),
    ("MTL-WS3-0003", "Sera İklim İstasyonu", 4, 5, "1.4.2", 250, [
        (T, "sera_T", 900, 0.0, (12, 32), (8, 38)),
        (H, "sera_H", 900, 0.0, (50, 95), None),
        (LUX, "sera_L", 900, 0.0, None, None),
    ], None, None),
    ("MTL-WS3-0004", "Çatı Meteoroloji İstasyonu", 4, 6, "1.4.2", 250, [
        (T, "dis_T", 900, 0.0, (-5, 35), None),
        (H, "dis_H", 900, 0.0, None, None),
        (P, "dis_P", 900, 0.0, (995, 1035), (980, 1045)),
        (PM, "dis_PM", 900, 0.0, (None, 35), (None, 75)),
    ], None, None),
    ("SNS-AQ5-0019", "Okuma Salonu Hava Kalitesi", 2, 7, "4.1.0", 200, [
        (T, "kutup_T", 900, 0.0, (18, 26), (15, 30)),
        (H, "ofis_H", 900, 0.0, (30, 60), None),
        (CO2, "kutup_CO2", 900, 0.0, (None, 1000), (None, 1500)),
    ], None, None),
    ("NDX-ZB7-0102", "Arşiv Nem İzleme", 5, 8, "1.8.0", 180, [
        (T, "arsiv_T", 900, 0.0, (15, 22), None),
        (H, "arsiv_H", 900, -1.5, (40, 60), (30, 65)),
    ], None, None),
    ("SNS-TH2-0045", "Lab-204 Yedek Sensör", 1, 4, "3.9.9", 160, [
        (T, "ofis_T", 900, 0.0, (18, 26), (15, 30)),
        (H, "ofis_H", 900, 0.0, (30, 60), None),
    ], None, 5 * GUN_DK + 720),          # 5. gün 12:00'de iletişim kesiliyor
    ("KRT-LR10-0008", "Soğuk Depo Kapı Sensörü", 3, 2, "2.0.4", 150, [
        (T, "depo_kapi_T", 900, 0.0, (1, 8), (-2, 12)),
    ], None, None),
    ("NDX-ZB7-0110", "Okuma Salonu Giriş", 5, 7, "1.9.1", 2, [
        (T, "kutup_T", 900, 0.0, (18, 26), (15, 30)),
        (H, "ofis_H", 900, 0.0, (30, 60), None),
    ], 5 * GUN_DK + 600, None),          # 2 gün önce kuruldu
]


# ---------------------------------------------------------------------------
# Sinyal modelleri
# ---------------------------------------------------------------------------
def g(s):
    return random.gauss(0, s)


def gunluk(h):
    """15:00'te tepe yapan günlük sinüs (-1..1)."""
    return math.sin((h - 9) / 24 * 2 * math.pi)


def doluluk(h):
    """Mesai saatlerinde (08:30-17:30) yumuşak geçişli doluluk (0..1)."""
    if h < 8 or h > 18:
        return 0.0
    yukselis = min(1.0, max(0.0, (h - 8) / 1.0))
    dusus = min(1.0, max(0.0, (18 - h) / 1.0))
    return min(yukselis, dusus)


def yamuk(T, bas, tepe1, tepe2, son, genlik):
    """Yamuk biçimli olay etkisi (mutlak dakika cinsinden)."""
    if T <= bas or T >= son:
        return 0.0
    if T < tepe1:
        return genlik * (T - bas) / (tepe1 - bas)
    if T <= tepe2:
        return genlik
    return genlik * (son - T) / (son - tepe2)


GUN_BULUT = [random.uniform(0.35, 1.0) for _ in range(9)]
GUN_SICAKLIK = [random.uniform(-2.5, 2.5) for _ in range(9)]
GUN_DOLULUK = [random.uniform(0.6, 1.1) for _ in range(9)]


def deger(profil, T):
    d, m = divmod(T, GUN_DK)
    h = m / 60
    dol = doluluk(h) * GUN_DOLULUK[d]
    gun = gunluk(h)

    if profil == "sunucu_T":
        v = 21.0 + 0.5 * gun + g(0.25)
        v += yamuk(T, 4 * GUN_DK + 780, 4 * GUN_DK + 870, 4 * GUN_DK + 900, 4 * GUN_DK + 990, 13.5)
    elif profil == "rack_T":
        v = 24.5 + 0.6 * gun + g(0.3)
        v += yamuk(T, 4 * GUN_DK + 785, 4 * GUN_DK + 875, 4 * GUN_DK + 900, 4 * GUN_DK + 1000, 12.0)
    elif profil == "sunucu_H":
        v = 44 - 2 * gun + g(1.0)
    elif profil == "depo_T":
        v = 3.5 + (1.4 if (m % 360) < 25 else 0) + g(0.25)
        v += yamuk(T, 2 * GUN_DK + 600, 2 * GUN_DK + 650, 2 * GUN_DK + 660, 2 * GUN_DK + 720, 7.5)
    elif profil == "depo_kapi_T":
        v = 4.2 + 1.2 * doluluk(h) + g(0.35)
        v += yamuk(T, 2 * GUN_DK + 600, 2 * GUN_DK + 640, 2 * GUN_DK + 660, 2 * GUN_DK + 720, 9.0)
    elif profil == "depo_H":
        v = 86 + g(2.0)
    elif profil in ("ofis_T", "kutup_T"):
        v = 20.5 + 1.8 * dol + 0.5 * gun + g(0.3)
        if profil == "kutup_T" and T == 4 * GUN_DK + 675:
            v = 49.0                                   # ani sıçrama -> SUPHELI
    elif profil == "ofis_H":
        v = 42 - 3 * gun + 3 * dol + g(1.5)
    elif profil == "seminer_CO2":
        oturum = max(yamuk(m, 590, 640, 700, 730, 1), yamuk(m, 830, 880, 940, 970, 1))
        v = 430 + 620 * oturum * GUN_DOLULUK[d] + g(25)
        v += yamuk(T, 3 * GUN_DK + 840, 3 * GUN_DK + 900, 3 * GUN_DK + 990, 3 * GUN_DK + 1050, 950)
    elif profil == "lab_CO2":
        v = 450 + 400 * dol + g(30)
    elif profil == "kutup_CO2":
        v = 440 + 380 * dol + g(25)
    elif profil == "pm_ic":
        v = max(1.0, 7 + 3 * dol + g(2))
    elif profil == "sera_T":
        gunes = max(0.0, math.sin(math.pi * (h - 7) / 10)) if 7 <= h <= 17 else 0.0
        v = 17 + 7 * gunes * GUN_BULUT[d] + g(0.5)
        v += yamuk(T, 7 * GUN_DK + 660, 7 * GUN_DK + 720, 7 * GUN_DK + 750, 7 * GUN_DK + 800, 15.0)
    elif profil == "sera_H":
        gunes = max(0.0, math.sin(math.pi * (h - 7) / 10)) if 7 <= h <= 17 else 0.0
        v = 82 - 18 * gunes + g(2)
    elif profil == "sera_L":
        gunes = max(0.0, math.sin(math.pi * (h - 7.5) / 9)) if 7.5 <= h <= 16.5 else 0.0
        v = max(0.0, 28000 * gunes * GUN_BULUT[d] + (g(400) if gunes else 0))
    elif profil == "dis_T":
        v = 8 + 3.5 * gun + GUN_SICAKLIK[d] + g(0.5)
    elif profil == "dis_H":
        v = min(99.0, 74 - 10 * gun + g(3))
    elif profil == "dis_P":
        v = 1016 + 6 * math.sin(2 * math.pi * T / (4 * GUN_DK)) + g(0.3)
        v -= yamuk(T, 5 * GUN_DK + 180, 5 * GUN_DK + 600, 5 * GUN_DK + 780, 5 * GUN_DK + 1200, 30)
    elif profil == "dis_PM":
        v = max(1.0, 12 + 16 * math.exp(-((h - 20) / 2) ** 2) + g(3))
        v += yamuk(T, 6 * GUN_DK + 1140, 6 * GUN_DK + 1200, 6 * GUN_DK + 1290, 6 * GUN_DK + 1380, 65)
    elif profil == "arsiv_T":
        v = 18 + 0.3 * gun + g(0.2)
    elif profil == "arsiv_H":
        v = 51 + g(1.2)
        v += yamuk(T, 6 * GUN_DK + 480, 6 * GUN_DK + 840, 7 * GUN_DK + 600, 7 * GUN_DK + 720, 16)
    else:
        raise ValueError(profil)
    return round(v, 2)


# ---------------------------------------------------------------------------
# SQL üretimi
# ---------------------------------------------------------------------------
def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def satirlar(rows):
    return ",\n".join("(" + ", ".join(q(x) for x in r) + ")" for r in rows)


def uret():
    out = []
    w = out.append
    w("-- =====================================================================")
    w("--  Dosya 5/5 : ÖRNEK VERİLER  (veri_uret.py tarafından üretilmiştir)")
    w("--  Ölçüm zamanları kurulum anına göredir: son 7 gün + bugün")
    w("-- =====================================================================")
    w("USE iot_sensor_db;")
    w("SET NAMES utf8mb4;\n")

    w("INSERT INTO rol (rol_adi, aciklama) VALUES\n" + satirlar(ROLLER) + ";\n")
    w("INSERT INTO kullanici (ad, soyad, eposta, telefon, rol_id, kayit_tarihi) VALUES")
    w(",\n".join(f"({q(a)}, {q(s)}, {q(e)}, {q(t)}, {r}, NOW() - INTERVAL {400 - i * 20} DAY)"
                 for i, (a, s, e, t, r) in enumerate(KULLANICILAR)) + ";\n")
    w("INSERT INTO lokasyon (lokasyon_adi, bina, kat, oda, enlem, boylam) VALUES\n"
      + satirlar(LOKASYONLAR) + ";\n")
    w("INSERT INTO kullanici_lokasyon (kullanici_id, lokasyon_id, atama_tarihi) VALUES")
    w(",\n".join(f"({k}, {l}, CURDATE() - INTERVAL {gun} DAY)" for k, l, gun in KULLANICI_LOKASYON) + ";\n")
    w("INSERT INTO cihaz_modeli (uretici, model_adi, haberlesme, guc_kaynagi) VALUES\n"
      + satirlar(MODELLER) + ";\n")
    w("INSERT INTO olcum_tipi (tip_adi, birim, fiziksel_min, fiziksel_max) VALUES\n"
      + satirlar(TIPLER) + ";\n")

    # Cihazlar
    w("INSERT INTO cihaz (seri_no, cihaz_adi, model_id, lokasyon_id, firmware_surumu, kurulum_tarihi) VALUES")
    w(",\n".join(f"({q(c[0])}, {q(c[1])}, {c[2]}, {c[3]}, {q(c[4])}, CURDATE() - INTERVAL {c[5]} DAY)"
                 for c in CIHAZLAR) + ";\n")

    # Sensörler + eşikler
    sensor_rows, esik_rows, sensor_list = [], [], []
    sid = 0
    for cid, c in enumerate(CIHAZLAR, start=1):
        for kanal, (tip, profil, periyot, ofset, uyari, kritik) in enumerate(c[6], start=1):
            sid += 1
            sensor_rows.append((cid, tip, kanal, periyot, ofset))
            for seviye, lim in (("UYARI", uyari), ("KRITIK", kritik)):
                if lim:
                    esik_rows.append((sid, seviye, lim[0], lim[1]))
            sensor_list.append((sid, profil, periyot, c[7], c[8]))
    w("INSERT INTO sensor (cihaz_id, tip_id, kanal_no, ornekleme_saniye, kalibrasyon_ofseti) VALUES\n"
      + satirlar(sensor_rows) + ";\n")
    w("INSERT INTO esik_degeri (sensor_id, seviye, alt_limit, ust_limit) VALUES\n"
      + satirlar(esik_rows) + ";\n")

    # Zaman serisi: önce geçici tabloya, sonra zaman sırasıyla olcum'a
    w("-- ---------------------------------------------------------------------")
    w("-- ZAMAN SERİSİ ÖLÇÜMLER")
    w("-- Geçici tabloya göreli dakika ile yüklenir, ardından zaman sırasıyla")
    w("-- olcum tablosuna aktarılır. Böylece trigger'lar (kalite kontrolü,")
    w("-- son_iletisim güncellemesi, otomatik ALARM üretimi) her satır için")
    w("-- gerçek akıştaki gibi sırayla çalışır.")
    w("-- ---------------------------------------------------------------------")
    w("SET @t0 = CAST(CURDATE() - INTERVAL 7 DAY AS DATETIME);")
    w("DROP TEMPORARY TABLE IF EXISTS tmp_olcum;")
    w("CREATE TEMPORARY TABLE tmp_olcum (sensor_id INT UNSIGNED, dk INT, deger DECIMAL(10,3));\n")

    rows = []
    for sid, profil, periyot, bas, bit in sensor_list:
        adim = periyot // 60
        for T in range(0, 8 * GUN_DK, adim):
            if bas is not None and T < bas:
                continue
            if bit is not None and T > bit:
                continue
            v = deger(profil, T)
            if bit is not None and T == bit and profil == "ofis_T":
                v = -127.0                            # sensör arızası -> HATALI
            rows.append((sid, T, v))
    for i in range(0, len(rows), 2000):
        parca = rows[i:i + 2000]
        w("INSERT INTO tmp_olcum VALUES\n" + ",".join(f"({a},{b},{c})" for a, b, c in parca) + ";")

    w("\nINSERT INTO olcum (sensor_id, olcum_zamani, deger, kayit_zamani)")
    w("SELECT sensor_id, @t0 + INTERVAL dk MINUTE, deger, @t0 + INTERVAL dk MINUTE + INTERVAL 2 SECOND")
    w("  FROM tmp_olcum")
    w(" WHERE @t0 + INTERVAL dk MINUTE <= NOW()")
    w(" ORDER BY dk, sensor_id;")
    w("DROP TEMPORARY TABLE tmp_olcum;\n")

    # Alarm geçmişi: 1 günden eski alarmlar onaylanıp kapatılmış olsun
    w("-- Geçmiş alarmların operatörlerce onaylanması ve kapatılması")
    w("""INSERT INTO alarm_islem (alarm_id, kullanici_id, islem_tipi, aciklama, islem_zamani)
SELECT alarm_id, ELT(1 + alarm_id % 3, 2, 3, 7), 'ONAY', 'Alarm görüldü, ilgili birim bilgilendirildi.',
       olusma_zamani + INTERVAL (5 + alarm_id % 20) MINUTE
  FROM alarm WHERE olusma_zamani < NOW() - INTERVAL 1 DAY;

INSERT INTO alarm_islem (alarm_id, kullanici_id, islem_tipi, aciklama, islem_zamani)
SELECT alarm_id, ELT(1 + alarm_id % 3, 2, 3, 7), 'KAPATMA', 'Değerler normale döndü, alarm kapatıldı.',
       olusma_zamani + INTERVAL (60 + alarm_id % 90) MINUTE
  FROM alarm WHERE olusma_zamani < NOW() - INTERVAL 1 DAY;

UPDATE alarm
   SET durum = 'KAPANDI',
       kapanma_zamani = olusma_zamani + INTERVAL (60 + alarm_id % 90) MINUTE
 WHERE olusma_zamani < NOW() - INTERVAL 1 DAY;

-- Son 24 saattekilerin bir kısmı onaylanmış (ONAYLANDI) olsun
INSERT INTO alarm_islem (alarm_id, kullanici_id, islem_tipi, aciklama, islem_zamani)
SELECT alarm_id, 3, 'ONAY', 'İnceleniyor.', LEAST(NOW(), olusma_zamani + INTERVAL 10 MINUTE)
  FROM alarm WHERE durum = 'ACIK' AND alarm_id % 2 = 0;
UPDATE alarm SET durum = 'ONAYLANDI' WHERE durum = 'ACIK' AND alarm_id % 2 = 0;
""")

    # Bakım geçmişi
    w("-- Geçmiş bakım kayıtları")
    w("""INSERT INTO bakim_kaydi (cihaz_id, kullanici_id, bakim_tipi, baslangic, bitis, aciklama, maliyet) VALUES
(3, 4, 'PIL_DEGISIMI', NOW() - INTERVAL 40 DAY, NOW() - INTERVAL 40 DAY + INTERVAL 30 MINUTE, 'Pil seviyesi %8, pil değiştirildi.', 120.00),
(3, 4, 'PERIYODIK',    NOW() - INTERVAL 20 DAY, NOW() - INTERVAL 20 DAY + INTERVAL 2 HOUR,    '6 aylık periyodik kontrol.', 450.00),
(1, 5, 'KALIBRASYON',  NOW() - INTERVAL 10 DAY, NOW() - INTERVAL 10 DAY + INTERVAL 90 MINUTE, 'Referans termometre ile kalibre edildi.', 300.00),
(7, 5, 'PERIYODIK',    NOW() - INTERVAL 15 DAY, NOW() - INTERVAL 15 DAY + INTERVAL 3 HOUR,    'Güneş paneli temizliği ve anten kontrolü.', 250.00),
(5, 8, 'ARIZA',        NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 29 DAY,                     'WiFi modülü değiştirildi.', 680.00),
(9, 4, 'KALIBRASYON',  NOW() - INTERVAL 5 DAY,  NOW() - INTERVAL 5 DAY + INTERVAL 1 HOUR,     'Nem sensörü -1.5 ofset ile kalibre edildi.', 200.00);
""")

    w("-- Uzun süredir veri göndermeyen cihazları ARIZALI işaretle (Lab-204 Yedek)")
    w("CALL sp_iletisim_kontrol(60, @isaretlenen);")
    w("SELECT @isaretlenen AS arizali_isaretlenen_cihaz;\n")
    w("-- Soğuk Depo Kapı Sensörü için devam eden bir bakım başlat")
    w("CALL sp_bakim_baslat(11, 4, 'KALIBRASYON', 'Kapı sensörü yeniden konumlandırılıyor.', @bakim_id);\n")

    w("-- Günlük özet tablosunu son 8 gün için doldur")
    for i in range(7, -1, -1):
        w(f"CALL sp_gunluk_ozet_olustur(CURDATE() - INTERVAL {i} DAY);")
    w("")
    return "\n".join(out), len(rows)


def main():
    sql, n = uret()
    (KLASOR / "05_ornek_veri.sql").write_text(sql, encoding="utf-8")

    parcalar = ["01_sema.sql", "02_fonksiyon_prosedur.sql", "03_trigger.sql",
                "04_view.sql", "05_ornek_veri.sql"]
    baslik = ("-- =====================================================================\n"
              "--  AKILLI SENSÖR VE ZAMAN SERİSİ VERİ YÖNETİM SİSTEMİ (IoT)\n"
              "--  TAM KURULUM SCRIPTİ  (şema + fonksiyon/prosedür + trigger + view + veri)\n"
              "--  Çalıştırma:  mysql -u root -p --default-character-set=utf8mb4 < iot_sensor_db_kurulum.sql\n"
              "-- =====================================================================\n\n")
    tam = baslik + "\n\n".join((KLASOR / p).read_text(encoding="utf-8") for p in parcalar)
    (KLASOR / "iot_sensor_db_kurulum.sql").write_text(tam, encoding="utf-8")
    print(f"05_ornek_veri.sql üretildi ({n} ham ölçüm satırı)")
    print("iot_sensor_db_kurulum.sql (tam kurulum) üretildi")


if __name__ == "__main__":
    main()
