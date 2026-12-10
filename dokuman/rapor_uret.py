"""Proje raporunu (Word) üretir.  Çalıştırma: python rapor_uret.py  ->  Proje_Raporu.docx"""
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

KLASOR = Path(__file__).resolve().parent
d = Document()

# ---- sayfa / stil -------------------------------------------------------
for s in d.sections:
    s.left_margin = s.right_margin = Cm(2.2)
    s.top_margin = s.bottom_margin = Cm(2.0)
st = d.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for ad, boy in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)):
    h = d.styles[ad]
    h.font.name = "Calibri"
    h.font.size = Pt(boy)
    h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")


def gölge(hucre, renk):
    tcPr = hucre._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), renk)
    tcPr.append(sh)


def tablo(basliklar, satirlar, genislik=None, boy=9.5):
    t = d.add_table(rows=1, cols=len(basliklar))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, b in enumerate(basliklar):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(b)
        r.bold = True
        r.font.size = Pt(boy)
        r.font.color.rgb = RGBColor(255, 255, 255)
        gölge(c, "1F3A5F")
    for satir in satirlar:
        cells = t.add_row().cells
        for i, v in enumerate(satir):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(boy)
    if genislik:
        for row in t.rows:
            for i, g in enumerate(genislik):
                row.cells[i].width = Cm(g)
    d.add_paragraph()
    return t


def p(metin, kalın=False, italik=False, hiza=None):
    par = d.add_paragraph()
    r = par.add_run(metin)
    r.bold, r.italic = kalın, italik
    if hiza:
        par.alignment = hiza
    return par


def madde(metin, seviye=0):
    par = d.add_paragraph(style="List Bullet")
    par.paragraph_format.left_indent = Cm(0.6 + seviye * 0.6)
    if "**" in metin:
        parcalar = metin.split("**")
        for i, parca in enumerate(parcalar):
            r = par.add_run(parca)
            r.bold = i % 2 == 1
    else:
        par.add_run(metin)
    return par


def kod(metin):
    par = d.add_paragraph()
    r = par.add_run(metin)
    r.font.name = "Consolas"
    r.font.size = Pt(9)
    par.paragraph_format.left_indent = Cm(0.5)
    return par


# ======================================================================
# KAPAK
# ======================================================================
for _ in range(5):
    d.add_paragraph()
p("TRABZON ÜNİVERSİTESİ", True, hiza=WD_ALIGN_PARAGRAPH.CENTER).runs[0].font.size = Pt(18)
p("Bilgisayar ve Bilişim Bilimleri Fakültesi", hiza=WD_ALIGN_PARAGRAPH.CENTER).runs[0].font.size = Pt(13)
p("Veritabanı Uygulamaları Dönem Projesi", hiza=WD_ALIGN_PARAGRAPH.CENTER).runs[0].font.size = Pt(13)
d.add_paragraph()
t = p("AKILLI SENSÖR VE ZAMAN SERİSİ\nVERİ YÖNETİM SİSTEMİ (IoT)", True, hiza=WD_ALIGN_PARAGRAPH.CENTER)
t.runs[0].font.size = Pt(24)
t.runs[0].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
d.add_paragraph()
p("PROJE RAPORU", True, hiza=WD_ALIGN_PARAGRAPH.CENTER).runs[0].font.size = Pt(14)
for _ in range(6):
    d.add_paragraph()
tablo(["Hazırlayan(lar)", "Numara", "Bölüm"],
      [["[Ad Soyad]", "[Öğrenci No]", "[Bilgisayar / Yapay Zeka Mühendisliği]"]], [6.5, 4, 6])
p("Konu: Akıllı Sensör ve Zaman Serisi Veri Yönetimi (IoT)   ·   Veritabanı: MySQL 8   ·   Arayüz: Python Flask",
  italik=True, hiza=WD_ALIGN_PARAGRAPH.CENTER)
d.add_page_break()

# ======================================================================
# 1. GİRİŞ
# ======================================================================
d.add_heading("1. Proje Tanımı ve Amaç", 1)
p("Bu proje, bir kampüs / tesis içinde farklı mekânlara yerleştirilmiş IoT cihazlarındaki sensörlerden "
  "(sıcaklık, nem, basınç, CO2, PM2.5, ışık şiddeti) gelen zaman serisi ölçümlerini saklayan, eşik değer "
  "aşımlarında otomatik alarm üreten, cihaz durumunu ve bakım süreçlerini izleyen ve saatlik/günlük "
  "istatistik raporları sunan bir veritabanı sistemidir.")
p("Sistemin çözdüğü temel problemler:")
madde("**Veri hacmi:** her sensör dakikalar mertebesinde ölçüm üretir; ölçüm tablosu sistemin en büyük tablosudur "
      "ve (sensör, zaman) üzerinde bileşik benzersiz indeks ile hızlı sorgulanır.")
madde("**Veri kalitesi:** fiziksel olarak imkânsız (ör. -127 °C) veya ani sıçrama içeren ölçümler trigger ile "
      "HATALI / SUPHELI işaretlenir; böylece raporlar bozuk veriden etkilenmez.")
madde("**Otomatik alarm:** ölçüm eklendiği anda eşik kontrolü yapılır, alarm kaydı otomatik oluşur "
      "(alarm fırtınasını önleyen tekrar bastırma kuralıyla).")
madde("**İzlenebilirlik:** cihaz durum değişiklikleri, eşik/kalibrasyon değişiklikleri ve alarm yaşam döngüsü "
      "trigger'larla denetim tablolarına yazılır.")
madde("**Zaman serisi analitiği:** saatlik / günlük ortalama, min, maks, standart sapma, veri tamlık oranı "
      "fonksiyon ve saklı yordamlarla hesaplanır.")

d.add_heading("1.1. Gereksinim – Karşılama Tablosu", 2)
tablo(["Proje şartı (PDF 5. bölüm)", "İstenen", "Bu projede"],
      [["E-R diyagramı, 1-N ve N-M ilişkiler, 3NF", "Açıkça belirtilmeli", "16 tablo; 1-N ilişkiler, 1 adet N-M (kullanici_lokasyon); bkz. Bölüm 3-4"],
       ["Tablo sayısı", "En az 7-8", "16 tablo"],
       ["Stored Procedure", "En az 2-3", "8 adet (sp_olcum_ekle, sp_alarm_islem, sp_saatlik_rapor, sp_gunluk_ozet_olustur, sp_bakim_baslat, sp_bakim_bitir, sp_donemsel_lokasyon_raporu, sp_iletisim_kontrol)"],
       ["SQL Fonksiyonu", "En az 1-2", "5 adet (fn_saatlik_ortalama, fn_gunluk_ortalama, fn_esik_durumu, fn_cihaz_cevrimici, fn_veri_tamlik_orani)"],
       ["Trigger", "En az 2", "10 adet (kontrol, otomatik alarm ve log amaçlı)"],
       ["View (JOIN'li)", "En az 2-3", "9 adet; çoğu 4-8 tabloyu birleştirir"],
       ["Çalışan arayüz", "Veri ekleyen, listeleyen, güncelleyen", "Flask web uygulaması: 9 sayfa, ekleme / güncelleme / silme / listeleme / grafik"],
       ["Teslim", "Rapor + .sql + kaynak kod", "Proje_Raporu.docx, iot_sensor_db_kurulum.sql, uygulama/ klasörü"]],
      [5.2, 3.6, 8.2])

# ======================================================================
# 2. MİMARİ
# ======================================================================
d.add_heading("2. Sistem Mimarisi ve Teknolojiler", 1)
tablo(["Katman", "Teknoloji", "Açıklama"],
      [["Veritabanı", "MySQL 8.x (InnoDB, utf8mb4)", "Tüm iş kuralları (doğrulama, alarm, loglama, raporlama) veritabanı katmanında; uygulama yalnızca çağırır"],
       ["Uygulama", "Python 3 + Flask + PyMySQL", "Parametreli sorgular (SQL injection'a karşı güvenli); MySQL hata kodları Türkçe mesaja çevrilir"],
       ["Arayüz", "Jinja2 şablonları, Bootstrap 5, Chart.js", "Kütüphaneler projeyle birlikte gelir; internet bağlantısı gerekmez"],
       ["Örnek veri", "Python üretici (veri_uret.py)", "Gerçekçi senaryolu ~25.000 ölçüm; trigger'lar veriyi gerçek akıştaki gibi işler"]],
      [3, 5.2, 8.8])
p("Tasarım ilkesi: iş mantığı uygulamada değil veritabanında tutulmuştur. Böylece verilere hangi istemciden "
  "(web arayüzü, SQL konsolu, başka bir servis) erişilirse erişilsin aynı kurallar uygulanır.")

# ======================================================================
# 3. E-R DİYAGRAMI
# ======================================================================
d.add_heading("3. E-R Diyagramı", 1)
d.add_picture(str(KLASOR / "er_diyagrami.png"), width=Cm(16.8))
d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
p("Şekil 1 – iot_sensor_db E-R diyagramı (PK: birincil anahtar, FK: yabancı anahtar, UQ: benzersiz).",
  italik=True, hiza=WD_ALIGN_PARAGRAPH.CENTER)

d.add_heading("3.1. İlişkiler", 2)
tablo(["#", "Üst (1) tarafı", "Alt (N) tarafı", "Tür", "Yabancı anahtar / anlam"],
      [["1", "rol", "kullanici", "1-N", "kullanici.rol_id – bir rolde çok kullanıcı"],
       ["2", "kullanici ⟷ lokasyon", "kullanici_lokasyon", "N-M", "Bir kullanıcı birden çok lokasyondan, bir lokasyon birden çok kullanıcıdan sorumlu; bileşik PK (kullanici_id, lokasyon_id)"],
       ["3", "lokasyon", "cihaz", "1-N", "cihaz.lokasyon_id"],
       ["4", "cihaz_modeli", "cihaz", "1-N", "cihaz.model_id"],
       ["5", "cihaz", "sensor", "1-N", "sensor.cihaz_id – bir cihazda çok ölçüm kanalı"],
       ["6", "olcum_tipi", "sensor", "1-N", "sensor.tip_id"],
       ["7", "sensor", "esik_degeri", "1-N", "esik_degeri.sensor_id; (sensor, seviye) benzersiz → sensör başına en fazla bir UYARI, bir KRITIK"],
       ["8", "sensor", "olcum", "1-N", "olcum.sensor_id; (sensor, zaman) benzersiz"],
       ["9", "sensor", "gunluk_ozet", "1-N", "bileşik PK (sensor_id, tarih)"],
       ["10", "olcum", "alarm", "1-0..1", "alarm.olcum_id UNIQUE – bir ölçüm en fazla bir alarm üretir"],
       ["11", "esik_degeri", "alarm", "1-N", "alarm.esik_id – hangi eşik aşıldı"],
       ["12", "alarm", "alarm_islem", "1-N", "alarm_islem.alarm_id – onay/kapatma/yorum geçmişi"],
       ["13", "kullanici", "alarm_islem", "1-N", "işlemi yapan kullanıcı"],
       ["14", "cihaz", "bakim_kaydi", "1-N", "bakim_kaydi.cihaz_id"],
       ["15", "kullanici", "bakim_kaydi", "1-N", "bakımı yapan teknisyen"],
       ["16", "cihaz", "cihaz_durum_gecmisi", "1-N", "durum değişim logu (trigger doldurur)"]],
      [0.8, 3.4, 3.6, 1.4, 7.8], boy=9)
p("sistem_log tablosu, birden çok tablodan gelen genel denetim kayıtlarını (tablo adı + kayıt no metin olarak) "
  "tuttuğundan bilinçli olarak yabancı anahtar içermez; silinen kayıtların izi de korunur.")

# ======================================================================
# 4. TABLO AÇIKLAMALARI
# ======================================================================
d.add_heading("4. Tablo Yapıları (Veri Sözlüğü)", 1)
TAB = [
    ("rol", "Kullanıcı rolleri (Yönetici, Operatör, Teknisyen, İzleyici).",
     "rol_id PK · rol_adi UQ · aciklama"),
    ("kullanici", "Sistem kullanıcıları.",
     "kullanici_id PK · rol_id FK · ad · soyad · eposta UQ (CHECK biçim) · telefon · aktif · kayit_tarihi"),
    ("lokasyon", "Cihazların kurulu olduğu fiziksel konum.",
     "lokasyon_id PK · lokasyon_adi · bina · kat · oda · enlem · boylam; (bina, kat, oda) UQ; enlem/boylam CHECK aralığı"),
    ("kullanici_lokasyon", "N-M ara tablosu: kullanıcı–lokasyon sorumluluğu.",
     "(kullanici_id, lokasyon_id) PK, ikisi de FK · atama_tarihi"),
    ("cihaz_modeli", "Üretici/model, haberleşme (WiFi, LoRaWAN, Zigbee, Ethernet, NB-IoT) ve güç kaynağı.",
     "model_id PK · uretici · model_adi · haberlesme · guc_kaynagi; (uretici, model_adi) UQ"),
    ("cihaz", "Sahadaki IoT cihazı (gateway/düğüm).",
     "cihaz_id PK · seri_no UQ · cihaz_adi · model_id FK · lokasyon_id FK · firmware_surumu · kurulum_tarihi · durum (AKTIF/PASIF/BAKIMDA/ARIZALI) · son_iletisim"),
    ("olcum_tipi", "Ölçüm büyüklüğü + birim + fiziksel geçerlilik aralığı (veri doğrulamada kullanılır).",
     "tip_id PK · tip_adi UQ · birim · fiziksel_min · fiziksel_max; CHECK min < max"),
    ("sensor", "Cihaz üzerindeki ölçüm kanalı.",
     "sensor_id PK · cihaz_id FK · tip_id FK · kanal_no · ornekleme_saniye · kalibrasyon_ofseti · aktif; (cihaz_id, kanal_no) UQ"),
    ("esik_degeri", "Sensör bazlı UYARI / KRITIK alt-üst limitleri.",
     "esik_id PK · sensor_id FK · seviye · alt_limit · ust_limit · aktif; (sensor_id, seviye) UQ"),
    ("olcum", "Zaman serisi ölçüm kayıtları (en büyük tablo).",
     "olcum_id PK · sensor_id FK · olcum_zamani · deger · kalite (GECERLI/SUPHELI/HATALI) · kayit_zamani; (sensor_id, olcum_zamani) UQ; olcum_zamani üzerinde indeks"),
    ("alarm", "Eşik aşımında trigger'ın ürettiği alarm.",
     "alarm_id PK · olcum_id FK UQ · esik_id FK · ihlal_yonu (ALT/UST) · durum (ACIK/ONAYLANDI/KAPANDI) · olusma_zamani · kapanma_zamani"),
    ("alarm_islem", "Alarm üzerindeki onay / kapatma / yorum geçmişi.",
     "islem_id PK · alarm_id FK · kullanici_id FK · islem_tipi · aciklama · islem_zamani"),
    ("bakim_kaydi", "Periyodik bakım, arıza, kalibrasyon, pil değişimi kayıtları.",
     "bakim_id PK · cihaz_id FK · kullanici_id FK · bakim_tipi · baslangic · bitis · aciklama · maliyet; CHECK bitis ≥ baslangic, maliyet ≥ 0"),
    ("cihaz_durum_gecmisi", "Cihaz durum değişiklik logu (trigger yazar).",
     "gecmis_id PK · cihaz_id FK · eski_durum · yeni_durum · degisim_zamani"),
    ("gunluk_ozet", "Sensör başına günlük istatistik (agregasyon / özet tablosu).",
     "(sensor_id, tarih) PK · olcum_sayisi · ortalama · minimum · maksimum · std_sapma · alarm_sayisi · hesaplanma"),
    ("sistem_log", "Trigger'ların tuttuğu denetim kaydı.",
     "log_id PK · tablo_adi · islem (INSERT/UPDATE/DELETE) · kayit_id · detay · log_zamani (ms)"),
]
tablo(["Tablo", "Amaç", "Sütunlar ve kısıtlar"], TAB, [3.2, 5.0, 8.8], boy=9)

d.add_heading("4.1. Normalizasyon (3NF) Gerekçesi", 2)
madde("**1NF:** Tüm sütunlar tek değerlidir (liste/virgüllü alan yok). Ölçüm tipi, birim ve haberleşme gibi tekrarlı gruplar ayrı tablolara alınmıştır.")
madde("**2NF:** Bileşik anahtarlı tablolarda (kullanici_lokasyon, gunluk_ozet) anahtar dışı her sütun anahtarın tamamına bağlıdır; kısmi bağımlılık yoktur.")
madde("**3NF:** Geçişli bağımlılık yoktur. Örnekler: birim ve fiziksel aralık sensor tablosunda değil olcum_tipi'nde; üretici/haberleşme/güç cihaz'da değil cihaz_modeli'nde; bina/kat/oda ve koordinat cihaz'da değil lokasyon'da; rol adı kullanici'de değil rol'de tutulur.")
madde("**Bilinçli denormalizasyonlar** (performans, belgelenmiş): (a) cihaz.son_iletisim – her sorguda MAX(olcum_zamani) taramak yerine olcum trigger'ı tarafından güncellenir; (b) gunluk_ozet – saklı yordamla üretilen, yeniden hesaplanabilir özet tablosu; ham veriden türetildiği için kaynak veri kaybı yoktur.")

# ======================================================================
# 5. VERİTABANI NESNELERİ
# ======================================================================
d.add_heading("5. SQL Nesneleri", 1)

d.add_heading("5.1. Fonksiyonlar", 2)
tablo(["Fonksiyon", "Parametre → Dönüş", "Açıklama"],
      [["fn_saatlik_ortalama", "(sensor_id, zaman) → DECIMAL", "Verilen zamanın içinde bulunduğu saatin ortalaması (HATALI ölçümler hariç)."],
       ["fn_gunluk_ortalama", "(sensor_id, tarih) → DECIMAL", "Verilen günün ortalaması."],
       ["fn_esik_durumu", "(sensor_id, değer) → 'NORMAL' | 'UYARI' | 'KRITIK'", "Değeri sensörün aktif eşiklerine göre sınıflandırır; KRITIK öncelikli. View ve prosedürlerde kullanılır."],
       ["fn_cihaz_cevrimici", "(cihaz_id) → 0/1", "Son iletişim, cihazdaki en yavaş sensör periyodunun 2 katından (en az 10 dk) eskiyse çevrimdışı."],
       ["fn_veri_tamlik_orani", "(sensor_id, tarih) → %", "Gelen ölçüm sayısı / beklenen ölçüm sayısı (periyoda göre); bugün için geçen süre esas alınır."]],
      [3.6, 5.2, 8.2])

d.add_heading("5.2. Saklı Yordamlar (Stored Procedures)", 2)
tablo(["Yordam", "Açıklama ve iş kuralları"],
      [["sp_olcum_ekle(sensor, zaman, ham_değer, OUT olcum_id, OUT durum, OUT alarm_id)",
        "Ölçüm giriş noktası. Sensör var mı/aktif mi, cihaz AKTIF mi, tarih geleceğe ait mi kontrol eder; ham değere kalibrasyon ofsetini ekler; ölçümü yazar. Eşik durumunu ve (trigger üretmişse) alarm numarasını OUT ile döner."],
       ["sp_alarm_islem(alarm, kullanıcı, işlem, açıklama)",
        "TRANSACTION + FOR UPDATE ile alarm durum makinesi: ACIK → ONAYLANDI → KAPANDI (ACIK → KAPANDI da olur). Geçersiz geçişleri SIGNAL ile reddeder, her işlemi alarm_islem'e yazar, hata olursa ROLLBACK."],
       ["sp_saatlik_rapor(sensor, başlangıç, bitiş)",
        "Aralık için saat bazında ölçüm sayısı, ortalama, min, maks, sorunlu ölçüm sayısı (GROUP BY). En fazla 31 gün."],
       ["sp_gunluk_ozet_olustur(tarih)",
        "Tüm sensörlerin günlük ort/min/maks/std/alarm sayısını gunluk_ozet'e INSERT … ON DUPLICATE KEY UPDATE (upsert) ile yazar; yeniden çalıştırılabilir."],
       ["sp_bakim_baslat(cihaz, kullanıcı, tip, açıklama, OUT bakim_id)",
        "Transaction içinde bakım kaydı açar ve cihazı BAKIMDA yapar; zaten bakımda veya açık kaydı olan cihaz reddedilir."],
       ["sp_bakim_bitir(bakim_id, maliyet, not)",
        "Bakımı kapatır, maliyeti yazar, cihazı tekrar AKTIF yapar (transaction)."],
       ["sp_donemsel_lokasyon_raporu(başlangıç, bitiş)",
        "Lokasyon × ölçüm tipi bazında sensör sayısı, ölçüm sayısı, ort/min/maks, alarm ve kritik alarm sayısı (6 tablo JOIN)."],
       ["sp_iletisim_kontrol(dakika, OUT işaretlenen)",
        "Belirtilen süredir veri göndermeyen AKTIF cihazları ARIZALI işaretler (toplu UPDATE)."]],
      [6.0, 11.0], boy=9)

d.add_heading("5.3. Trigger'lar", 2)
tablo(["Trigger", "Olay", "Amaç"],
      [["trg_olcum_once_ekle", "BEFORE INSERT olcum", "OTOMATİK KONTROL: pasif sensörü reddeder; fiziksel aralık dışı değeri HATALI, önceki geçerli ölçüme göre ani sıçramayı (aralığın %15'inden büyük) SUPHELI işaretler."],
       ["trg_olcum_sonra_ekle", "AFTER INSERT olcum", "cihaz.son_iletisim'i günceller; eşik aşıldıysa (KRITIK öncelikli) otomatik ALARM üretir. Aynı eşik için son 3 saatte kapatılmamış alarm varsa yenisini üretmez."],
       ["trg_cihaz_sonra_ekle", "AFTER INSERT cihaz", "LOG: yeni cihazı sistem_log'a yazar."],
       ["trg_cihaz_sonra_guncelle", "AFTER UPDATE cihaz", "LOG: durum değişikliğini cihaz_durum_gecmisi'ne, durum/lokasyon değişikliklerini sistem_log'a yazar."],
       ["trg_cihaz_once_sil", "BEFORE DELETE cihaz", "KONTROL: ölçüm verisi olan cihazın silinmesini engeller; silme girişimini loglar."],
       ["trg_esik_once_ekle", "BEFORE INSERT esik_degeri", "KONTROL: en az bir limit; alt < üst; limitler olcum_tipi fiziksel aralığında."],
       ["trg_esik_once_guncelle", "BEFORE UPDATE esik_degeri", "Aynı doğrulamalar + eski/yeni limiti sistem_log'a yazar (LOG)."],
       ["trg_alarm_once_guncelle", "BEFORE UPDATE alarm", "KONTROL: kapanmış alarm yeniden açılamaz; KAPANDI olunca kapanma_zamani otomatik atanır."],
       ["trg_alarm_sonra_guncelle", "AFTER UPDATE alarm", "LOG: alarm durum değişimini sistem_log'a yazar."],
       ["trg_sensor_sonra_guncelle", "AFTER UPDATE sensor", "LOG: kalibrasyon ofseti / aktiflik / periyot değişikliklerini yazar."]],
      [4.2, 3.6, 9.2], boy=9)

d.add_heading("5.4. View'lar (JOIN'li raporlar)", 2)
tablo(["View", "Birleştirilen tablolar", "İçerik"],
      [["vw_sensor_detay", "sensor, olcum_tipi, cihaz, cihaz_modeli, lokasyon, esik_degeri ×2 (7 tablo)", "Sensörün tüm bağlamı ve UYARI/KRITIK limitleri tek satırda"],
       ["vw_son_olcumler", "olcum (alt sorgu), sensor, olcum_tipi, cihaz, lokasyon", "Her sensörün son ölçümü + fn_esik_durumu ile durum"],
       ["vw_alarm_detay", "alarm, olcum, esik_degeri, sensor, olcum_tipi, cihaz, lokasyon (7 tablo)", "Alarmın değeri, aşılan limit, süre, cihaz ve lokasyon"],
       ["vw_aktif_alarmlar", "vw_alarm_detay üzerine", "Kapanmamış alarmlar"],
       ["vw_cihaz_ozet", "cihaz, cihaz_modeli, lokasyon + alt sorgular", "Çevrimiçi bilgisi, sensör sayısı, açık alarm sayısı"],
       ["vw_gunluk_istatistik", "olcum, sensor, olcum_tipi, cihaz, lokasyon", "Sensör/gün bazında canlı ort/min/maks"],
       ["vw_lokasyon_alarm_ozeti", "lokasyon, alarm, esik_degeri, sensor, cihaz", "Lokasyon bazında toplam / açık / kritik / son 24 saat alarm"],
       ["vw_bakim_gecmisi", "bakim_kaydi, cihaz, lokasyon, kullanici", "Bakım süresi, maliyet, teknisyen"],
       ["vw_lokasyon_sorumlulari", "kullanici_lokasyon, kullanici, rol, lokasyon", "N-M ilişkinin okunabilir raporu"]],
      [3.8, 6.4, 6.8], boy=9)

# ======================================================================
# 6. ARAYÜZ
# ======================================================================
d.add_heading("6. Uygulama Arayüzü", 1)
p("Flask tabanlı web arayüzüdür (python app.py → http://127.0.0.1:5000). Sağ üstteki \"İşlemi yapan\" "
  "listesinden kullanıcı seçilir; alarm onay/kapatma ve bakım başlatma işlemleri bu kullanıcı adına yapılır.")
tablo(["Sayfa", "Ekleme", "Listeleme / rapor", "Güncelleme / silme", "Kullanılan SQL nesneleri"],
      [["Panel", "Simülasyon: anlık ölçüm üretir (isteğe bağlı anomali)", "KPI'lar, aktif alarmlar, son ölçümler, lokasyon özeti", "—", "vw_aktif_alarmlar, vw_son_olcumler, vw_lokasyon_alarm_ozeti, sp_olcum_ekle"],
       ["Cihazlar", "Yeni cihaz", "Filtreli liste, detay, durum geçmişi", "Düzenle, sil, toplu ARIZALI işaretleme", "vw_cihaz_ozet, fn_cihaz_cevrimici, sp_iletisim_kontrol, trg_cihaz_*"],
       ["Sensörler", "Sensör + UYARI/KRİTİK eşikleri (tek transaction)", "Filtreli liste", "Periyot, ofset, aktiflik, eşik düzenleme", "vw_sensor_detay, trg_esik_*, trg_sensor_*"],
       ["Ölçümler", "Elle ölçüm girişi", "Tarih/sensör/kalite filtreli zaman serisi", "—", "sp_olcum_ekle, trg_olcum_once_ekle, trg_olcum_sonra_ekle"],
       ["Alarmlar", "Yorum ekleme", "Filtreli liste, detay + ±3 saatlik grafik", "Onayla, kapat", "vw_alarm_detay, sp_alarm_islem, trg_alarm_*"],
       ["Bakım", "Bakım başlat", "Kayıtlar, tipe göre maliyet özeti", "Bakımı bitir", "vw_bakim_gecmisi, sp_bakim_baslat, sp_bakim_bitir"],
       ["Raporlar", "Günlük özet hesaplama", "Saatlik grafik, günlük özet, dönemsel lokasyon raporu", "—", "sp_saatlik_rapor, sp_gunluk_ozet_olustur, sp_donemsel_lokasyon_raporu, fn_gunluk_ortalama, fn_veri_tamlik_orani"],
       ["Tanımlar", "Lokasyon, model, ölçüm tipi, kullanıcı, sorumluluk", "Tüm tanım listeleri", "Lokasyon/kullanıcı düzenle, sorumluluk kaldır", "vw_lokasyon_sorumlulari"],
       ["Sistem Logu", "—", "Denetim kaydı, cihaz durum geçmişi", "—", "sistem_log, cihaz_durum_gecmisi"]],
      [2.2, 3.4, 3.8, 3.2, 4.6], boy=8.5)
p("[Buraya uygulamanın ekran görüntülerini ekleyiniz: Panel, Alarm detayı, Raporlar grafiği, Sensör formu.]",
  italik=True)

# ======================================================================
# 7. ÖRNEK VERİ
# ======================================================================
d.add_heading("7. Örnek Veri ve Test Senaryoları", 1)
p("Örnek veri veri_uret.py ile üretilmiş yapay ama gerçekçi veridir: 8 lokasyon, 12 cihaz, 29 sensör, "
  "yaklaşık 25.000 ölçüm (son 7 gün + bugün). Ölçüm zamanları kurulum anına göredir; script ne zaman "
  "çalıştırılırsa çalıştırılsın veriler güncel görünür. Sinyaller günlük döngü, mesai doluluğu ve gürültü "
  "içerir. Veri içine bilinçli olarak şu olaylar yerleştirilmiştir:")
tablo(["Senaryo", "Beklenen sonuç"],
      [["Sunucu odasında klima arızası (haftanın ortasında, sıcaklık ~35 °C'ye çıkar)", "UYARI → KRITIK alarmları; rack ve ana düğümde ayrı alarm"],
       ["Soğuk depo kapısı açık kalması (2. gün)", "Soğuk depo sıcaklığı alarmı"],
       ["Seminer salonunda kalabalık oturumlar (CO2 > 1000 ppm)", "Tekrarlayan UYARI alarmları, bastırma kuralıyla sınırlı sayıda"],
       ["Meteoroloji istasyonunda basınç düşüşü ve PM2.5 yükselmesi", "Basınç UYARI, PM2.5 UYARI/KRITIK"],
       ["Arşiv odasında nem kaçağı (yaklaşık 28 saat sürer)", "Uzun süren nem alarmları; son 24 saatte açık alarmlar"],
       ["Sera sıcaklık yükselmesi (bugün öğle)", "Güncel açık UYARI alarmı"],
       ["Lab-204 yedek sensörü iletişimi kesiyor (2 gün önce), son ölçüm -127 °C", "Son ölçüm HATALI işaretlenir; sp_iletisim_kontrol cihazı ARIZALI yapar; veri tamlığı %0"],
       ["Okuma salonunda tek seferlik 49 °C sıçrama", "Kalite SUPHELI + KRITIK alarm"],
       ["Soğuk depo kapı sensörü için süren kalibrasyon bakımı", "Cihaz BAKIMDA; bu sırada ölçüm girişi reddedilir"]],
      [8.5, 8.5], boy=9)

d.add_heading("7.1. Otomatik Test Sonuçları", 2)
p("Uygulamanın tüm sayfaları ve iş kuralları otomatik bir duman testiyle (Flask test istemcisi + gerçek MySQL 8.4) "
  "çalıştırılmıştır; tüm sayfalar HTTP 200 dönmüş, aşağıdaki iş kuralları beklendiği gibi çalışmıştır:")
for m in ["Eşik üstü ölçüm → trigger otomatik alarm üretir; fiziksel aralık dışı değer (999 °C) HATALI işaretlenir.",
          "Gelecek tarihli ölçüm, pasif/arızalı/bakımdaki cihazdan ölçüm reddedilir.",
          "Alarm: ONAY → KAPATMA geçer; tekrar ONAY ve kapalı alarma işlem hataya düşer; her adım alarm_islem'e yazılır.",
          "Aynı seri numarasıyla ikinci cihaz (UNIQUE), ters sınırlı eşik (alt ≥ üst) ve fiziksel aralık dışı eşik trigger/kısıtlarla reddedilir; sensör+eşik kaydı tek transaction olduğundan hata durumunda sensör de geri alınır.",
          "Ölçümü olan cihaz silinemez (trg_cihaz_once_sil); aynı anda iki açık bakım açılamaz.",
          "Kalibrasyon ofseti uygulanır (ham 20,0 + ofset 0,2 → 20,2)."]:
    madde(m)

# ======================================================================
# 8. KURULUM
# ======================================================================
d.add_heading("8. Kurulum ve Çalıştırma", 1)
p("1) Veritabanı:", True)
kod("mysql -u root -p --default-character-set=utf8mb4 < database/iot_sensor_db_kurulum.sql")
p("Script veritabanını sıfırdan oluşturur (şema + fonksiyon/yordam + trigger + view + örnek veri), ~10 sn sürer.")
p("2) Uygulama:", True)
kod("cd uygulama\npip install -r requirements.txt\n# uygulama/config.py içinde DB_PASSWORD'ü kendi MySQL parolanıza ayarlayın\npython app.py")
p("Tarayıcıda http://127.0.0.1:5000 adresi açılır.")

d.add_heading("9. Grup İçi İş Bölümü", 1)
tablo(["Üye", "Sorumlu olduğu bölümler"],
      [["[Ad Soyad]", "[ör. şema tasarımı, E-R diyagramı, normalizasyon]"],
       ["[Ad Soyad]", "[ör. fonksiyon, saklı yordam, trigger, view]"],
       ["[Ad Soyad]", "[ör. arayüz, örnek veri, rapor]"]], [5, 12])

d.add_heading("10. Sonuç", 1)
p("Geliştirilen sistem, zaman serisi IoT verisinin saklanması, doğrulanması, alarm üretimi, bakım yönetimi ve "
  "istatistiksel raporlanması süreçlerini veritabanı katmanında (kısıt, trigger, fonksiyon, saklı yordam, view) "
  "çözmekte; web arayüzü bu nesneleri çağırarak ekleme, listeleme, güncelleme ve grafik raporlama sunmaktadır. "
  "Olası genişletmeler: ölçüm tablosunun tarihe göre bölümlenmesi (PARTITION), MQTT üzerinden canlı veri alımı, "
  "MySQL EVENT ile günlük özetin ve iletişim kontrolünün zamanlanması.")

d.save(KLASOR / "Proje_Raporu.docx")
print("Proje_Raporu.docx üretildi")
