"""E-R diyagramını (PNG + SVG) üretir.  Çalıştırma: python er_diyagrami_uret.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

KLASOR = Path(__file__).resolve().parent
plt.rcParams["font.family"] = "DejaVu Sans"

# tablo: (x, y, başlık_rengi, [(alan, etiket)])   etiket: PK / FK / PK,FK / ""
TABLOLAR = {
    "rol": (0.5, 17.8, "#6c757d", [("rol_id", "PK"), ("rol_adi", "UQ"), ("aciklama", "")]),
    "kullanici": (0.5, 12.5, "#6c757d", [("kullanici_id", "PK"), ("rol_id", "FK"), ("ad, soyad", ""),
                                         ("eposta", "UQ"), ("telefon", ""), ("aktif", "")]),
    "kullanici_lokasyon": (7.6, 16.0, "#6c757d", [("kullanici_id", "PK,FK"), ("lokasyon_id", "PK,FK"),
                                                   ("atama_tarihi", "")]),
    "lokasyon": (14.2, 17.5, "#0d6efd", [("lokasyon_id", "PK"), ("lokasyon_adi", ""), ("bina, kat, oda", "UQ"),
                                         ("enlem, boylam", "")]),
    "cihaz_modeli": (21.3, 17.8, "#0d6efd", [("model_id", "PK"), ("uretici, model_adi", "UQ"),
                                             ("haberlesme", ""), ("guc_kaynagi", "")]),
    "cihaz": (14.2, 11.8, "#0d6efd", [("cihaz_id", "PK"), ("seri_no", "UQ"), ("cihaz_adi", ""), ("model_id", "FK"),
                                      ("lokasyon_id", "FK"), ("firmware_surumu", ""), ("kurulum_tarihi", ""),
                                      ("durum", ""), ("son_iletisim", "")]),
    "bakim_kaydi": (0.5, 6.6, "#fd7e14", [("bakim_id", "PK"), ("cihaz_id", "FK"), ("kullanici_id", "FK"),
                                          ("bakim_tipi", ""), ("baslangic, bitis", ""), ("maliyet", "")]),
    "cihaz_durum_gecmisi": (7.6, 4.0, "#fd7e14", [("gecmis_id", "PK"), ("cihaz_id", "FK"), ("eski_durum", ""),
                                                  ("yeni_durum", ""), ("degisim_zamani", "")]),
    "sensor": (21.3, 12.2, "#198754", [("sensor_id", "PK"), ("cihaz_id", "FK"), ("tip_id", "FK"),
                                       ("kanal_no", "UQ"), ("ornekleme_saniye", ""), ("kalibrasyon_ofseti", ""),
                                       ("aktif", "")]),
    "olcum_tipi": (28.0, 17.8, "#198754", [("tip_id", "PK"), ("tip_adi", "UQ"), ("birim", ""),
                                           ("fiziksel_min", ""), ("fiziksel_max", "")]),
    "esik_degeri": (21.3, 7.0, "#dc3545", [("esik_id", "PK"), ("sensor_id", "FK"), ("seviye", "UQ"),
                                           ("alt_limit", ""), ("ust_limit", ""), ("aktif", "")]),
    "olcum": (28.0, 12.2, "#198754", [("olcum_id", "PK"), ("sensor_id", "FK"), ("olcum_zamani", "UQ"),
                                     ("deger", ""), ("kalite", ""), ("kayit_zamani", "")]),
    "alarm": (28.0, 7.0, "#dc3545", [("alarm_id", "PK"), ("olcum_id", "FK,UQ"), ("esik_id", "FK"),
                                     ("ihlal_yonu", ""), ("durum", ""), ("olusma_zamani", ""),
                                     ("kapanma_zamani", "")]),
    "alarm_islem": (21.3, 1.8, "#dc3545", [("islem_id", "PK"), ("alarm_id", "FK"), ("kullanici_id", "FK"),
                                          ("islem_tipi", ""), ("aciklama", ""), ("islem_zamani", "")]),
    "gunluk_ozet": (14.2, 5.2, "#198754", [("sensor_id", "PK,FK"), ("tarih", "PK"), ("olcum_sayisi", ""),
                                           ("ortalama, minimum, maksimum", ""), ("std_sapma", ""),
                                           ("alarm_sayisi", "")]),
    "sistem_log": (0.5, 1.3, "#6c757d", [("log_id", "PK"), ("tablo_adi", ""), ("islem", ""), ("kayit_id", ""),
                                         ("detay", ""), ("log_zamani", "")]),
}

# (ana tablo, N tarafı, ilişki etiketi)  -> 1 --- N
ILISKILER = [  # (bir, çok, etiket[, ara noktalar])
    ("rol", "kullanici", "1:N"),
    ("kullanici", "kullanici_lokasyon", "1:N"),
    ("lokasyon", "kullanici_lokasyon", "1:N"),
    ("lokasyon", "cihaz", "1:N"),
    ("cihaz_modeli", "cihaz", "1:N"),
    ("cihaz", "sensor", "1:N"),
    ("olcum_tipi", "sensor", "1:N"),
    ("sensor", "esik_degeri", "1:N"),
    ("sensor", "olcum", "1:N"),
    ("sensor", "gunluk_ozet", "1:N"),
    ("olcum", "alarm", "1:0..1"),
    ("esik_degeri", "alarm", "1:N"),
    ("alarm", "alarm_islem", "1:N"),
    ("kullanici", "alarm_islem", "1:N", [(6.85, 10.0), (6.85, -0.2)]),
    ("cihaz", "bakim_kaydi", "1:N"),
    ("kullanici", "bakim_kaydi", "1:N"),
    ("cihaz", "cihaz_durum_gecmisi", "1:N"),
]

GENISLIK = 5.6
SATIR = 0.5
BASLIK = 0.6


def kutu(ad):
    x, y, _, alanlar = TABLOLAR[ad]
    h = BASLIK + SATIR * len(alanlar)
    return x, y - h, GENISLIK, h  # sol-alt köşe, w, h  (y = üst kenar)


def merkez(ad):
    x, y, w, h = kutu(ad)
    return x + w / 2, y + h / 2


def kenar_noktasi(ad, hedef):
    """Kutu merkezinden hedefe giden doğrunun kutu kenarıyla kesişimi."""
    x, y, w, h = kutu(ad)
    cx, cy = x + w / 2, y + h / 2
    dx, dy = hedef[0] - cx, hedef[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    tx = (w / 2) / abs(dx) if dx else float("inf")
    ty = (h / 2) / abs(dy) if dy else float("inf")
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


fig, ax = plt.subplots(figsize=(25, 17.5))
ax.set_xlim(0, 34.2)
ax.set_ylim(-3.6, 19.2)
ax.axis("off")
ax.set_title("Akıllı Sensör ve Zaman Serisi Veri Yönetim Sistemi — E-R Diyagramı (iot_sensor_db, 16 tablo, 3NF)",
             fontsize=17, fontweight="bold", pad=10)

# İlişki çizgileri (kutuların altında kalsın)
def kutu_icinde(p, ad, pay=0.02):
    x, y, w, h = kutu(ad)
    return x + pay < p[0] < x + w - pay and y + pay < p[1] < y + h - pay


sorunlar = []
for iliski in ILISKILER:
    bir, cok, etiket = iliski[:3]
    ara = iliski[3] if len(iliski) > 3 else []
    ilk_hedef = ara[0] if ara else merkez(cok)
    son_hedef = ara[-1] if ara else merkez(bir)
    p1 = kenar_noktasi(bir, ilk_hedef)
    p2 = kenar_noktasi(cok, son_hedef)
    yol = [p1] + list(ara) + [p2]
    xs, ys = zip(*yol)
    ax.plot(xs, ys, color="#495057", lw=1.4, zorder=1, ls="-" if not ara else (0, (6, 3)))
    # çizgi, ilişkiye katılmayan bir kutunun içinden geçiyor mu?
    for (a, b) in zip(yol, yol[1:]):
        for i in range(1, 200):
            nokta = (a[0] + (b[0] - a[0]) * i / 200, a[1] + (b[1] - a[1]) * i / 200)
            for ad in TABLOLAR:
                if ad not in (bir, cok) and kutu_icinde(nokta, ad):
                    sorunlar.append(f"{bir}-{cok} çizgisi {ad} kutusundan geçiyor")
    for p, q, txt in ((yol[0], yol[1], "1"), (yol[-1], yol[-2], "N" if etiket != "1:0..1" else "0..1")):
        t = 0.09 if abs(q[0] - p[0]) + abs(q[1] - p[1]) > 2 else 0.3
        lx, ly = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        ax.text(lx, ly + 0.18, txt, fontsize=11, fontweight="bold", color="#c92a2a", ha="center", zorder=5,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))

print("Kutu-çizgi kesişimleri:", sorted(set(sorunlar)) or "yok")

# Tablolar
for ad, (x, ytop, renk, alanlar) in TABLOLAR.items():
    bx, by, w, h = kutu(ad)
    ax.add_patch(FancyBboxPatch((bx, by), w, h, boxstyle="round,pad=0,rounding_size=0.12", fc="white",
                                ec=renk, lw=2, zorder=3))
    ax.add_patch(Rectangle((bx, by + h - BASLIK), w, BASLIK, fc=renk, ec=renk, zorder=4))
    ax.text(bx + w / 2, by + h - BASLIK / 2, ad, color="white", fontsize=12.5, fontweight="bold",
            ha="center", va="center", zorder=5)
    for i, (alan, etiket) in enumerate(alanlar):
        yy = by + h - BASLIK - SATIR * (i + 0.5)
        pk = "PK" in etiket
        ax.text(bx + 0.18, yy, alan, fontsize=10.5, va="center", zorder=5,
                fontweight="bold" if pk else "normal", color="#212529")
        if etiket:
            ax.text(bx + w - 0.15, yy, etiket, fontsize=9, va="center", ha="right", zorder=5,
                    color="#c92a2a" if "FK" in etiket else ("#1971c2" if "PK" in etiket else "#868e96"),
                    fontweight="bold")

# Gösterim açıklaması
ax.text(8.0, -2.4, "PK: birincil anahtar   FK: yabancı anahtar   UQ: benzersiz (tek / bileşik)   "
                   "1 — N: bire-çok ilişki   (kullanici — lokasyon ilişkisi N-M, ara tablo: kullanici_lokasyon)",
        fontsize=11, color="#343a40")
ax.text(8.0, -3.1, "Renkler:  mavi = varlık/envanter · yeşil = ölçüm hattı · kırmızı = alarm · "
                  "turuncu = bakım/geçmiş · gri = kullanıcı/denetim", fontsize=11, color="#343a40")

fig.savefig(KLASOR / "er_diyagrami.png", dpi=110, bbox_inches="tight", facecolor="white")
fig.savefig(KLASOR / "er_diyagrami.svg", bbox_inches="tight", facecolor="white")
print("er_diyagrami.png / .svg üretildi")
