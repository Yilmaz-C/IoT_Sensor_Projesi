-- =====================================================================
--  Dosya 4/5 : GÖRÜNÜMLER (VIEWS) - Çoklu tablo birleştiren raporlar
-- =====================================================================
USE iot_sensor_db;

-- ---------------------------------------------------------------------
-- V1) vw_sensor_detay : Sensör + ölçüm tipi + cihaz + model + lokasyon
--     + UYARI/KRITIK eşikleri tek satırda   (7 tablo JOIN)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_sensor_detay AS
SELECT s.sensor_id,
       s.kanal_no,
       s.aktif,
       s.ornekleme_saniye,
       s.kalibrasyon_ofseti,
       t.tip_id,
       t.tip_adi,
       t.birim,
       c.cihaz_id,
       c.cihaz_adi,
       c.seri_no,
       c.durum           AS cihaz_durum,
       m.uretici,
       m.model_adi,
       l.lokasyon_id,
       l.lokasyon_adi,
       l.bina,
       eu.alt_limit      AS uyari_alt,
       eu.ust_limit      AS uyari_ust,
       ek.alt_limit      AS kritik_alt,
       ek.ust_limit      AS kritik_ust
  FROM sensor s
  JOIN olcum_tipi   t ON t.tip_id      = s.tip_id
  JOIN cihaz        c ON c.cihaz_id    = s.cihaz_id
  JOIN cihaz_modeli m ON m.model_id    = c.model_id
  JOIN lokasyon     l ON l.lokasyon_id = c.lokasyon_id
  LEFT JOIN esik_degeri eu ON eu.sensor_id = s.sensor_id AND eu.seviye = 'UYARI'
  LEFT JOIN esik_degeri ek ON ek.sensor_id = s.sensor_id AND ek.seviye = 'KRITIK';

-- ---------------------------------------------------------------------
-- V2) vw_son_olcumler : Her sensörün en son ölçümü ve eşik durumu
--     (fn_esik_durumu fonksiyonunu kullanır)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_son_olcumler AS
SELECT s.sensor_id,
       c.cihaz_adi,
       l.lokasyon_adi,
       t.tip_adi,
       t.birim,
       o.olcum_zamani,
       o.deger,
       o.kalite,
       CASE WHEN o.kalite = 'HATALI' THEN 'HATALI'
            ELSE fn_esik_durumu(o.sensor_id, o.deger) END AS esik_durumu,
       TIMESTAMPDIFF(MINUTE, o.olcum_zamani, NOW())       AS dakika_once
  FROM (SELECT sensor_id, MAX(olcum_zamani) AS son_zaman
          FROM olcum
         GROUP BY sensor_id) son
  JOIN olcum      o ON o.sensor_id   = son.sensor_id AND o.olcum_zamani = son.son_zaman
  JOIN sensor     s ON s.sensor_id   = o.sensor_id
  JOIN olcum_tipi t ON t.tip_id      = s.tip_id
  JOIN cihaz      c ON c.cihaz_id    = s.cihaz_id
  JOIN lokasyon   l ON l.lokasyon_id = c.lokasyon_id;

-- ---------------------------------------------------------------------
-- V3) vw_alarm_detay : Alarmın tüm bağlamı (7 tablo JOIN)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_alarm_detay AS
SELECT a.alarm_id,
       a.durum,
       e.seviye,
       a.ihlal_yonu,
       a.olusma_zamani,
       a.kapanma_zamani,
       TIMESTAMPDIFF(MINUTE, a.olusma_zamani, COALESCE(a.kapanma_zamani, NOW())) AS sure_dakika,
       o.olcum_id,
       o.deger,
       t.birim,
       IF(a.ihlal_yonu = 'ALT', e.alt_limit, e.ust_limit) AS asilan_limit,
       t.tip_adi,
       s.sensor_id,
       c.cihaz_id,
       c.cihaz_adi,
       l.lokasyon_id,
       l.lokasyon_adi
  FROM alarm a
  JOIN olcum       o ON o.olcum_id    = a.olcum_id
  JOIN esik_degeri e ON e.esik_id     = a.esik_id
  JOIN sensor      s ON s.sensor_id   = o.sensor_id
  JOIN olcum_tipi  t ON t.tip_id      = s.tip_id
  JOIN cihaz       c ON c.cihaz_id    = s.cihaz_id
  JOIN lokasyon    l ON l.lokasyon_id = c.lokasyon_id;

-- ---------------------------------------------------------------------
-- V4) vw_aktif_alarmlar : Henüz kapatılmamış alarmlar (kritik önce)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_aktif_alarmlar AS
SELECT *
  FROM vw_alarm_detay
 WHERE durum <> 'KAPANDI';

-- ---------------------------------------------------------------------
-- V5) vw_cihaz_ozet : Cihaz başına model, lokasyon, sensör sayısı,
--     açık alarm sayısı ve çevrimiçi bilgisi (fn_cihaz_cevrimici)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_cihaz_ozet AS
SELECT c.cihaz_id,
       c.seri_no,
       c.cihaz_adi,
       c.durum,
       c.firmware_surumu,
       c.kurulum_tarihi,
       c.son_iletisim,
       fn_cihaz_cevrimici(c.cihaz_id)                    AS cevrimici,
       m.model_id,
       CONCAT(m.uretici, ' ', m.model_adi)               AS model,
       m.haberlesme,
       m.guc_kaynagi,
       l.lokasyon_id,
       l.lokasyon_adi,
       (SELECT COUNT(*) FROM sensor s WHERE s.cihaz_id = c.cihaz_id)       AS sensor_sayisi,
       (SELECT COUNT(*)
          FROM alarm a
          JOIN olcum  o ON o.olcum_id  = a.olcum_id
          JOIN sensor s ON s.sensor_id = o.sensor_id
         WHERE s.cihaz_id = c.cihaz_id AND a.durum <> 'KAPANDI')           AS acik_alarm_sayisi
  FROM cihaz c
  JOIN cihaz_modeli m ON m.model_id    = c.model_id
  JOIN lokasyon     l ON l.lokasyon_id = c.lokasyon_id;

-- ---------------------------------------------------------------------
-- V6) vw_gunluk_istatistik : Sensör bazında günlük ort/min/max
--     (ham ölçüm tablosundan canlı hesap)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_gunluk_istatistik AS
SELECT DATE(o.olcum_zamani)    AS tarih,
       s.sensor_id,
       c.cihaz_adi,
       l.lokasyon_adi,
       t.tip_adi,
       t.birim,
       COUNT(*)                AS olcum_sayisi,
       ROUND(AVG(o.deger), 2)  AS ortalama,
       MIN(o.deger)            AS minimum,
       MAX(o.deger)            AS maksimum
  FROM olcum o
  JOIN sensor     s ON s.sensor_id   = o.sensor_id
  JOIN olcum_tipi t ON t.tip_id      = s.tip_id
  JOIN cihaz      c ON c.cihaz_id    = s.cihaz_id
  JOIN lokasyon   l ON l.lokasyon_id = c.lokasyon_id
 WHERE o.kalite <> 'HATALI'
 GROUP BY DATE(o.olcum_zamani), s.sensor_id, c.cihaz_adi, l.lokasyon_adi, t.tip_adi, t.birim;

-- ---------------------------------------------------------------------
-- V7) vw_lokasyon_alarm_ozeti : Lokasyon bazında cihaz ve alarm istatistiği
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_lokasyon_alarm_ozeti AS
SELECT l.lokasyon_id,
       l.lokasyon_adi,
       l.bina,
       (SELECT COUNT(*) FROM cihaz c WHERE c.lokasyon_id = l.lokasyon_id) AS cihaz_sayisi,
       COALESCE(x.toplam_alarm, 0)      AS toplam_alarm,
       COALESCE(x.acik_alarm, 0)        AS acik_alarm,
       COALESCE(x.kritik_alarm, 0)      AS kritik_alarm,
       COALESCE(x.son_24_saat_alarm, 0) AS son_24_saat_alarm
  FROM lokasyon l
  LEFT JOIN (SELECT c.lokasyon_id,
                    COUNT(*)                                        AS toplam_alarm,
                    SUM(a.durum <> 'KAPANDI')                       AS acik_alarm,
                    SUM(e.seviye = 'KRITIK')                        AS kritik_alarm,
                    SUM(a.olusma_zamani >= NOW() - INTERVAL 1 DAY)  AS son_24_saat_alarm
               FROM alarm a
               JOIN esik_degeri e ON e.esik_id   = a.esik_id
               JOIN sensor      s ON s.sensor_id = e.sensor_id
               JOIN cihaz       c ON c.cihaz_id  = s.cihaz_id
              GROUP BY c.lokasyon_id) x ON x.lokasyon_id = l.lokasyon_id;

-- ---------------------------------------------------------------------
-- V8) vw_bakim_gecmisi : Bakım kayıtları + cihaz + lokasyon + teknisyen
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_bakim_gecmisi AS
SELECT b.bakim_id,
       b.bakim_tipi,
       b.baslangic,
       b.bitis,
       ROUND(TIMESTAMPDIFF(MINUTE, b.baslangic, COALESCE(b.bitis, NOW())) / 60, 1) AS sure_saat,
       b.maliyet,
       b.aciklama,
       c.cihaz_id,
       c.seri_no,
       c.cihaz_adi,
       l.lokasyon_adi,
       CONCAT(k.ad, ' ', k.soyad) AS teknisyen
  FROM bakim_kaydi b
  JOIN cihaz     c ON c.cihaz_id     = b.cihaz_id
  JOIN lokasyon  l ON l.lokasyon_id  = c.lokasyon_id
  JOIN kullanici k ON k.kullanici_id = b.kullanici_id;

-- ---------------------------------------------------------------------
-- V9) vw_lokasyon_sorumlulari : N-M ilişki raporu (kullanıcı - lokasyon)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_lokasyon_sorumlulari AS
SELECT l.lokasyon_id,
       l.lokasyon_adi,
       k.kullanici_id,
       CONCAT(k.ad, ' ', k.soyad) AS sorumlu,
       r.rol_adi,
       k.eposta,
       k.telefon,
       kl.atama_tarihi
  FROM kullanici_lokasyon kl
  JOIN kullanici k ON k.kullanici_id = kl.kullanici_id
  JOIN rol       r ON r.rol_id       = k.rol_id
  JOIN lokasyon  l ON l.lokasyon_id  = kl.lokasyon_id;
