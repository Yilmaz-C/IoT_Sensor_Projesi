-- =====================================================================
--  Dosya 3/5 : TETİKLEYİCİLER (TRIGGERS)
-- =====================================================================
USE iot_sensor_db;

DELIMITER $$

-- ---------------------------------------------------------------------
-- T1) trg_olcum_once_ekle  (BEFORE INSERT ON olcum)  - OTOMATİK KONTROL
--     * Pasif sensörden ölçüm girişini engeller
--     * Fiziksel ölçüm aralığı dışındaki değeri 'HATALI' işaretler
--       (ör. -40..125 °C aralığındaki sensörden 999 °C gelmesi)
--     * Bir önceki ölçüme göre ani sıçrama (fiziksel aralığın %15'inden
--       büyük) varsa 'SUPHELI' işaretler (spike detection)
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_olcum_once_ekle $$
CREATE TRIGGER trg_olcum_once_ekle
BEFORE INSERT ON olcum
FOR EACH ROW
BEGIN
    DECLARE v_aktif  TINYINT       DEFAULT NULL;
    DECLARE v_min    DECIMAL(10,3);
    DECLARE v_max    DECIMAL(10,3);
    DECLARE v_onceki DECIMAL(10,3) DEFAULT NULL;

    SELECT s.aktif, t.fiziksel_min, t.fiziksel_max
      INTO v_aktif, v_min, v_max
      FROM sensor s
      JOIN olcum_tipi t ON t.tip_id = s.tip_id
     WHERE s.sensor_id = NEW.sensor_id;

    IF v_aktif = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Pasif sensör için ölçüm kaydedilemez.';
    END IF;

    IF NEW.deger < v_min OR NEW.deger > v_max THEN
        SET NEW.kalite = 'HATALI';
    ELSE
        SELECT deger INTO v_onceki
          FROM olcum
         WHERE sensor_id    = NEW.sensor_id
           AND olcum_zamani <  NEW.olcum_zamani
           AND olcum_zamani >= NEW.olcum_zamani - INTERVAL 1 HOUR
           AND kalite       = 'GECERLI'
         ORDER BY olcum_zamani DESC
         LIMIT 1;

        IF v_onceki IS NOT NULL
           AND ABS(NEW.deger - v_onceki) > (v_max - v_min) * 0.15 THEN
            SET NEW.kalite = 'SUPHELI';
        END IF;
    END IF;
END $$

-- ---------------------------------------------------------------------
-- T2) trg_olcum_sonra_ekle  (AFTER INSERT ON olcum)  - OTOMATİK ALARM
--     * Cihazın son_iletisim zamanını günceller
--     * Değer eşik dışındaysa (KRITIK öncelikli) alarm kaydı oluşturur.
--       Aynı eşik için son 3 saat içinde kapatılmamış alarm varsa tekrar üretmez
--       (alarm fırtınasını önleme).
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_olcum_sonra_ekle $$
CREATE TRIGGER trg_olcum_sonra_ekle
AFTER INSERT ON olcum
FOR EACH ROW
BEGIN
    DECLARE v_esik_id INT UNSIGNED DEFAULT NULL;
    DECLARE v_yon     VARCHAR(3)   DEFAULT NULL;

    UPDATE cihaz c
      JOIN sensor s ON s.cihaz_id = c.cihaz_id
       SET c.son_iletisim = NEW.olcum_zamani
     WHERE s.sensor_id = NEW.sensor_id
       AND (c.son_iletisim IS NULL OR c.son_iletisim < NEW.olcum_zamani);

    IF NEW.kalite <> 'HATALI' THEN
        SELECT esik_id,
               IF(alt_limit IS NOT NULL AND NEW.deger < alt_limit, 'ALT', 'UST')
          INTO v_esik_id, v_yon
          FROM esik_degeri
         WHERE sensor_id = NEW.sensor_id
           AND aktif = 1
           AND (   (alt_limit IS NOT NULL AND NEW.deger < alt_limit)
                OR (ust_limit IS NOT NULL AND NEW.deger > ust_limit))
         ORDER BY FIELD(seviye, 'KRITIK', 'UYARI')
         LIMIT 1;

        IF v_esik_id IS NOT NULL AND NOT EXISTS (
               SELECT 1 FROM alarm
                WHERE esik_id = v_esik_id
                  AND durum  <> 'KAPANDI'
                  AND olusma_zamani BETWEEN NEW.olcum_zamani - INTERVAL 3 HOUR
                                        AND NEW.olcum_zamani)
        THEN
            INSERT INTO alarm (olcum_id, esik_id, ihlal_yonu, olusma_zamani)
            VALUES (NEW.olcum_id, v_esik_id, v_yon, NEW.olcum_zamani);
        END IF;
    END IF;
END $$

-- ---------------------------------------------------------------------
-- T3) trg_cihaz_sonra_guncelle  (AFTER UPDATE ON cihaz)  - LOG
--     Durum değişikliğini cihaz_durum_gecmisi'ne, lokasyon/durum
--     değişikliklerini sistem_log'a yazar.
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_cihaz_sonra_guncelle $$
CREATE TRIGGER trg_cihaz_sonra_guncelle
AFTER UPDATE ON cihaz
FOR EACH ROW
BEGIN
    IF NOT (OLD.durum <=> NEW.durum) THEN
        INSERT INTO cihaz_durum_gecmisi (cihaz_id, eski_durum, yeni_durum)
        VALUES (NEW.cihaz_id, OLD.durum, NEW.durum);

        INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
        VALUES ('cihaz', 'UPDATE', NEW.cihaz_id,
                CONCAT(NEW.seri_no, ' durum: ', OLD.durum, ' -> ', NEW.durum));
    END IF;

    IF NOT (OLD.lokasyon_id <=> NEW.lokasyon_id) THEN
        INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
        VALUES ('cihaz', 'UPDATE', NEW.cihaz_id,
                CONCAT(NEW.seri_no, ' lokasyon: ', OLD.lokasyon_id, ' -> ', NEW.lokasyon_id));
    END IF;
END $$

-- ---------------------------------------------------------------------
-- T4) trg_cihaz_sonra_ekle  (AFTER INSERT ON cihaz)  - LOG
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_cihaz_sonra_ekle $$
CREATE TRIGGER trg_cihaz_sonra_ekle
AFTER INSERT ON cihaz
FOR EACH ROW
BEGIN
    INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
    VALUES ('cihaz', 'INSERT', NEW.cihaz_id,
            CONCAT('Yeni cihaz: ', NEW.seri_no, ' (', NEW.cihaz_adi, ')'));
END $$

-- ---------------------------------------------------------------------
-- T5) trg_cihaz_once_sil  (BEFORE DELETE ON cihaz)  - KONTROL
--     Ölçüm verisi olan cihazın silinmesini anlamlı bir mesajla engeller.
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_cihaz_once_sil $$
CREATE TRIGGER trg_cihaz_once_sil
BEFORE DELETE ON cihaz
FOR EACH ROW
BEGIN
    IF EXISTS (SELECT 1
                 FROM olcum o
                 JOIN sensor s ON s.sensor_id = o.sensor_id
                WHERE s.cihaz_id = OLD.cihaz_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Ölçüm verisi bulunan cihaz silinemez. Durumunu PASIF yapınız.';
    END IF;

    INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
    VALUES ('cihaz', 'DELETE', OLD.cihaz_id, CONCAT('Silinen cihaz: ', OLD.seri_no));
END $$

-- ---------------------------------------------------------------------
-- T6 / T7) Eşik değeri doğrulama (BEFORE INSERT / BEFORE UPDATE)
--     * En az bir limit girilmeli
--     * alt_limit < ust_limit olmalı
--     * Limitler ölçüm tipinin fiziksel aralığında olmalı
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_esik_once_ekle $$
CREATE TRIGGER trg_esik_once_ekle
BEFORE INSERT ON esik_degeri
FOR EACH ROW
BEGIN
    DECLARE v_min DECIMAL(10,3);
    DECLARE v_max DECIMAL(10,3);

    IF NEW.alt_limit IS NULL AND NEW.ust_limit IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Eşik için en az bir limit (alt veya üst) girilmelidir.';
    END IF;
    IF NEW.alt_limit IS NOT NULL AND NEW.ust_limit IS NOT NULL
       AND NEW.alt_limit >= NEW.ust_limit THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Alt limit, üst limitten küçük olmalıdır.';
    END IF;

    SELECT t.fiziksel_min, t.fiziksel_max INTO v_min, v_max
      FROM sensor s JOIN olcum_tipi t ON t.tip_id = s.tip_id
     WHERE s.sensor_id = NEW.sensor_id;

    IF (NEW.alt_limit IS NOT NULL AND (NEW.alt_limit < v_min OR NEW.alt_limit > v_max))
    OR (NEW.ust_limit IS NOT NULL AND (NEW.ust_limit < v_min OR NEW.ust_limit > v_max)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Eşik değeri, ölçüm tipinin fiziksel aralığı dışında.';
    END IF;
END $$

DROP TRIGGER IF EXISTS trg_esik_once_guncelle $$
CREATE TRIGGER trg_esik_once_guncelle
BEFORE UPDATE ON esik_degeri
FOR EACH ROW
BEGIN
    DECLARE v_min DECIMAL(10,3);
    DECLARE v_max DECIMAL(10,3);

    IF NEW.alt_limit IS NULL AND NEW.ust_limit IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Eşik için en az bir limit (alt veya üst) girilmelidir.';
    END IF;
    IF NEW.alt_limit IS NOT NULL AND NEW.ust_limit IS NOT NULL
       AND NEW.alt_limit >= NEW.ust_limit THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Alt limit, üst limitten küçük olmalıdır.';
    END IF;

    SELECT t.fiziksel_min, t.fiziksel_max INTO v_min, v_max
      FROM sensor s JOIN olcum_tipi t ON t.tip_id = s.tip_id
     WHERE s.sensor_id = NEW.sensor_id;

    IF (NEW.alt_limit IS NOT NULL AND (NEW.alt_limit < v_min OR NEW.alt_limit > v_max))
    OR (NEW.ust_limit IS NOT NULL AND (NEW.ust_limit < v_min OR NEW.ust_limit > v_max)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Eşik değeri, ölçüm tipinin fiziksel aralığı dışında.';
    END IF;

    INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
    VALUES ('esik_degeri', 'UPDATE', NEW.esik_id,
            CONCAT('Sensör ', NEW.sensor_id, ' ', NEW.seviye, ' eşiği: [',
                   COALESCE(OLD.alt_limit, '-'), ', ', COALESCE(OLD.ust_limit, '-'), '] -> [',
                   COALESCE(NEW.alt_limit, '-'), ', ', COALESCE(NEW.ust_limit, '-'), ']'));
END $$

-- ---------------------------------------------------------------------
-- T8) trg_alarm_once_guncelle  (BEFORE UPDATE ON alarm) - KONTROL
--     * Kapanmış alarm tekrar açılamaz
--     * Kapanınca kapanma_zamani otomatik doldurulur
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_alarm_once_guncelle $$
CREATE TRIGGER trg_alarm_once_guncelle
BEFORE UPDATE ON alarm
FOR EACH ROW
BEGIN
    IF OLD.durum = 'KAPANDI' AND NEW.durum <> 'KAPANDI' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Kapanmış alarm yeniden açılamaz.';
    END IF;
    IF NEW.durum = 'KAPANDI' AND NEW.kapanma_zamani IS NULL THEN
        SET NEW.kapanma_zamani = NOW();
    END IF;
END $$

-- ---------------------------------------------------------------------
-- T9) trg_alarm_sonra_guncelle  (AFTER UPDATE ON alarm) - LOG
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_alarm_sonra_guncelle $$
CREATE TRIGGER trg_alarm_sonra_guncelle
AFTER UPDATE ON alarm
FOR EACH ROW
BEGIN
    IF NOT (OLD.durum <=> NEW.durum) THEN
        INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
        VALUES ('alarm', 'UPDATE', NEW.alarm_id,
                CONCAT('Alarm durumu: ', OLD.durum, ' -> ', NEW.durum));
    END IF;
END $$

-- ---------------------------------------------------------------------
-- T10) trg_sensor_sonra_guncelle  (AFTER UPDATE ON sensor) - LOG
--      Kalibrasyon ofseti / aktiflik / örnekleme değişikliklerini loglar
-- ---------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_sensor_sonra_guncelle $$
CREATE TRIGGER trg_sensor_sonra_guncelle
AFTER UPDATE ON sensor
FOR EACH ROW
BEGIN
    IF NOT (OLD.kalibrasyon_ofseti <=> NEW.kalibrasyon_ofseti)
       OR NOT (OLD.aktif <=> NEW.aktif)
       OR NOT (OLD.ornekleme_saniye <=> NEW.ornekleme_saniye) THEN
        INSERT INTO sistem_log (tablo_adi, islem, kayit_id, detay)
        VALUES ('sensor', 'UPDATE', NEW.sensor_id,
                CONCAT('ofset: ', OLD.kalibrasyon_ofseti, ' -> ', NEW.kalibrasyon_ofseti,
                       ', aktif: ', OLD.aktif, ' -> ', NEW.aktif,
                       ', periyot(sn): ', OLD.ornekleme_saniye, ' -> ', NEW.ornekleme_saniye));
    END IF;
END $$

DELIMITER ;
