-- =====================================================================
--  Dosya 2/5 : SQL FONKSİYONLARI ve SAKLI YORDAMLAR (Stored Procedure)
-- =====================================================================
USE iot_sensor_db;

DELIMITER $$

-- =====================================================================
--  FONKSİYONLAR
-- =====================================================================

-- ---------------------------------------------------------------------
-- F1) fn_saatlik_ortalama : Verilen sensörün, verilen zamanın içinde
--     bulunduğu saatteki ortalama değeri (HATALI ölçümler hariç)
--     Örn: SELECT fn_saatlik_ortalama(1, '2026-12-10 14:37:00');
-- ---------------------------------------------------------------------
DROP FUNCTION IF EXISTS fn_saatlik_ortalama $$
CREATE FUNCTION fn_saatlik_ortalama(p_sensor_id INT UNSIGNED, p_zaman DATETIME)
RETURNS DECIMAL(10,3)
READS SQL DATA
BEGIN
    DECLARE v_baslangic DATETIME;
    DECLARE v_ortalama  DECIMAL(10,3);

    SET v_baslangic = DATE_FORMAT(p_zaman, '%Y-%m-%d %H:00:00');

    SELECT AVG(deger) INTO v_ortalama
      FROM olcum
     WHERE sensor_id    = p_sensor_id
       AND kalite      <> 'HATALI'
       AND olcum_zamani >= v_baslangic
       AND olcum_zamani <  v_baslangic + INTERVAL 1 HOUR;

    RETURN v_ortalama;
END $$

-- ---------------------------------------------------------------------
-- F2) fn_gunluk_ortalama : Verilen sensörün verilen gündeki ortalaması
-- ---------------------------------------------------------------------
DROP FUNCTION IF EXISTS fn_gunluk_ortalama $$
CREATE FUNCTION fn_gunluk_ortalama(p_sensor_id INT UNSIGNED, p_tarih DATE)
RETURNS DECIMAL(10,3)
READS SQL DATA
BEGIN
    DECLARE v_ortalama DECIMAL(10,3);

    SELECT AVG(deger) INTO v_ortalama
      FROM olcum
     WHERE sensor_id    = p_sensor_id
       AND kalite      <> 'HATALI'
       AND olcum_zamani >= p_tarih
       AND olcum_zamani <  p_tarih + INTERVAL 1 DAY;

    RETURN v_ortalama;
END $$

-- ---------------------------------------------------------------------
-- F3) fn_esik_durumu : Bir değerin sensör eşiklerine göre durumu
--     Dönüş: 'NORMAL' | 'UYARI' | 'KRITIK'
-- ---------------------------------------------------------------------
DROP FUNCTION IF EXISTS fn_esik_durumu $$
CREATE FUNCTION fn_esik_durumu(p_sensor_id INT UNSIGNED, p_deger DECIMAL(10,3))
RETURNS VARCHAR(10)
READS SQL DATA
BEGIN
    DECLARE v_seviye VARCHAR(10) DEFAULT NULL;

    SELECT seviye INTO v_seviye
      FROM esik_degeri
     WHERE sensor_id = p_sensor_id
       AND aktif = 1
       AND (   (alt_limit IS NOT NULL AND p_deger < alt_limit)
            OR (ust_limit IS NOT NULL AND p_deger > ust_limit))
     ORDER BY FIELD(seviye, 'KRITIK', 'UYARI')
     LIMIT 1;

    RETURN COALESCE(v_seviye, 'NORMAL');
END $$

-- ---------------------------------------------------------------------
-- F4) fn_cihaz_cevrimici : Cihaz son iletişimine göre çevrimiçi mi?
--     Kural: Son iletişim, cihazdaki en yavaş sensörün örnekleme
--     periyodunun 2 katından (en az 10 dk) daha eski değilse çevrimiçi.
-- ---------------------------------------------------------------------
DROP FUNCTION IF EXISTS fn_cihaz_cevrimici $$
CREATE FUNCTION fn_cihaz_cevrimici(p_cihaz_id INT UNSIGNED)
RETURNS TINYINT
READS SQL DATA
BEGIN
    DECLARE v_son    DATETIME;
    DECLARE v_periyot INT;

    SELECT c.son_iletisim, COALESCE(MAX(s.ornekleme_saniye), 900)
      INTO v_son, v_periyot
      FROM cihaz c
      LEFT JOIN sensor s ON s.cihaz_id = c.cihaz_id AND s.aktif = 1
     WHERE c.cihaz_id = p_cihaz_id
     GROUP BY c.cihaz_id, c.son_iletisim;

    IF v_son IS NULL THEN
        RETURN 0;
    END IF;

    RETURN IF(v_son >= NOW() - INTERVAL GREATEST(2 * v_periyot, 600) SECOND, 1, 0);
END $$

-- ---------------------------------------------------------------------
-- F5) fn_veri_tamlik_orani : Bir sensörün bir gündeki veri tamlık oranı (%)
--     Beklenen ölçüm sayısı = geçen süre / örnekleme periyodu
-- ---------------------------------------------------------------------
DROP FUNCTION IF EXISTS fn_veri_tamlik_orani $$
CREATE FUNCTION fn_veri_tamlik_orani(p_sensor_id INT UNSIGNED, p_tarih DATE)
RETURNS DECIMAL(5,2)
READS SQL DATA
BEGIN
    DECLARE v_periyot  INT;
    DECLARE v_saniye   INT;
    DECLARE v_beklenen INT;
    DECLARE v_gelen    INT;

    SELECT ornekleme_saniye INTO v_periyot FROM sensor WHERE sensor_id = p_sensor_id;
    IF v_periyot IS NULL OR p_tarih > CURDATE() THEN
        RETURN NULL;
    END IF;

    -- Bugün için sadece şu ana kadar geçen süre dikkate alınır
    SET v_saniye = IF(p_tarih = CURDATE(),
                      TIMESTAMPDIFF(SECOND, CAST(CURDATE() AS DATETIME), NOW()),
                      86400);
    SET v_beklenen = GREATEST(FLOOR(v_saniye / v_periyot), 1);

    SELECT COUNT(*) INTO v_gelen
      FROM olcum
     WHERE sensor_id    = p_sensor_id
       AND kalite      <> 'HATALI'
       AND olcum_zamani >= p_tarih
       AND olcum_zamani <  p_tarih + INTERVAL 1 DAY;

    RETURN LEAST(100, ROUND(v_gelen * 100 / v_beklenen, 2));
END $$


-- =====================================================================
--  SAKLI YORDAMLAR (STORED PROCEDURES)
-- =====================================================================

-- ---------------------------------------------------------------------
-- P1) sp_olcum_ekle : Cihazdan / arayüzden gelen ölçümü doğrulayıp ekler.
--     - Sensör var mı, aktif mi, cihaz AKTIF mi kontrol eder
--     - Gelecek tarihli ölçümü reddeder
--     - Kalibrasyon ofsetini ham değere uygular
--     - Eşik kontrolünü trigger yapar, sonucu OUT parametresiyle döner
--     - Trigger alarm ürettiyse alarm_id'yi döner (yoksa NULL)
--   Kullanım: CALL sp_olcum_ekle(1, NOW(), 23.4, @id, @durum, @alarm);
--             SELECT @id, @durum, @alarm;
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_olcum_ekle $$
CREATE PROCEDURE sp_olcum_ekle(
    IN  p_sensor_id  INT UNSIGNED,
    IN  p_zaman      DATETIME,
    IN  p_ham_deger  DECIMAL(10,3),
    OUT p_olcum_id   BIGINT UNSIGNED,
    OUT p_durum      VARCHAR(10),
    OUT p_alarm_id   INT UNSIGNED
)
BEGIN
    DECLARE v_sensor_aktif TINYINT     DEFAULT NULL;
    DECLARE v_cihaz_durum  VARCHAR(10) DEFAULT NULL;
    DECLARE v_ofset        DECIMAL(8,3);
    DECLARE v_deger        DECIMAL(10,3);
    DECLARE v_kalite       VARCHAR(10);
    DECLARE v_mesaj        VARCHAR(200);

    SELECT s.aktif, c.durum, s.kalibrasyon_ofseti
      INTO v_sensor_aktif, v_cihaz_durum, v_ofset
      FROM sensor s
      JOIN cihaz  c ON c.cihaz_id = s.cihaz_id
     WHERE s.sensor_id = p_sensor_id;

    IF v_sensor_aktif IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sensör bulunamadı.';
    END IF;
    IF v_sensor_aktif = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sensör pasif durumda, ölçüm kabul edilmez.';
    END IF;
    IF v_cihaz_durum <> 'AKTIF' THEN
        SET v_mesaj = CONCAT('Cihaz durumu "', v_cihaz_durum, '" olduğu için ölçüm kabul edilmez.');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_mesaj;
    END IF;

    SET p_zaman = COALESCE(p_zaman, NOW());
    IF p_zaman > NOW() + INTERVAL 5 MINUTE THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Gelecek tarihli ölçüm girilemez.';
    END IF;

    SET v_deger = p_ham_deger + v_ofset;

    INSERT INTO olcum (sensor_id, olcum_zamani, deger)
    VALUES (p_sensor_id, p_zaman, v_deger);

    SET p_olcum_id = LAST_INSERT_ID();

    SELECT kalite INTO v_kalite FROM olcum WHERE olcum_id = p_olcum_id;
    SET p_durum = IF(v_kalite = 'HATALI', 'HATALI', fn_esik_durumu(p_sensor_id, v_deger));

    SET p_alarm_id = NULL;
    SELECT alarm_id INTO p_alarm_id FROM alarm WHERE olcum_id = p_olcum_id;
END $$

-- ---------------------------------------------------------------------
-- P2) sp_alarm_islem : Alarmı ONAYlar / KAPATır ya da YORUM ekler.
--     Durum makinesi:  ACIK -> ONAYLANDI -> KAPANDI   (ACIK -> KAPANDI da olur)
--     İşlem geçmişi alarm_islem tablosuna yazılır (transaction ile).
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_alarm_islem $$
CREATE PROCEDURE sp_alarm_islem(
    IN p_alarm_id     INT UNSIGNED,
    IN p_kullanici_id INT UNSIGNED,
    IN p_islem        VARCHAR(10),
    IN p_aciklama     VARCHAR(255)
)
BEGIN
    DECLARE v_durum VARCHAR(10) DEFAULT NULL;
    DECLARE v_kullanici_aktif TINYINT DEFAULT NULL;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT durum INTO v_durum FROM alarm WHERE alarm_id = p_alarm_id FOR UPDATE;
    SELECT aktif INTO v_kullanici_aktif FROM kullanici WHERE kullanici_id = p_kullanici_id;

    IF v_durum IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Alarm bulunamadı.';
    END IF;
    IF v_kullanici_aktif IS NULL OR v_kullanici_aktif = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Geçersiz veya pasif kullanıcı.';
    END IF;

    IF p_islem = 'ONAY' THEN
        IF v_durum <> 'ACIK' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sadece ACIK durumdaki alarm onaylanabilir.';
        END IF;
        UPDATE alarm SET durum = 'ONAYLANDI' WHERE alarm_id = p_alarm_id;

    ELSEIF p_islem = 'KAPATMA' THEN
        IF v_durum = 'KAPANDI' THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Alarm zaten kapatılmış.';
        END IF;
        UPDATE alarm SET durum = 'KAPANDI' WHERE alarm_id = p_alarm_id;

    ELSEIF p_islem <> 'YORUM' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'İşlem tipi ONAY, KAPATMA veya YORUM olmalıdır.';
    END IF;

    INSERT INTO alarm_islem (alarm_id, kullanici_id, islem_tipi, aciklama)
    VALUES (p_alarm_id, p_kullanici_id, p_islem, p_aciklama);

    COMMIT;
END $$

-- ---------------------------------------------------------------------
-- P3) sp_saatlik_rapor : Bir sensör için verilen aralıkta saatlik
--     ortalama / min / max / ölçüm sayısı (zaman serisi agregasyonu)
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_saatlik_rapor $$
CREATE PROCEDURE sp_saatlik_rapor(
    IN p_sensor_id  INT UNSIGNED,
    IN p_baslangic  DATETIME,
    IN p_bitis      DATETIME
)
BEGIN
    IF p_bitis <= p_baslangic THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bitiş zamanı başlangıçtan sonra olmalıdır.';
    END IF;
    IF TIMESTAMPDIFF(DAY, p_baslangic, p_bitis) > 31 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Saatlik rapor en fazla 31 günlük aralık için alınabilir.';
    END IF;

    SELECT DATE_FORMAT(olcum_zamani, '%Y-%m-%d %H:00')               AS saat,
           COUNT(*)                                                    AS olcum_sayisi,
           ROUND(AVG(CASE WHEN kalite <> 'HATALI' THEN deger END), 2)  AS ortalama,
           MIN(CASE WHEN kalite <> 'HATALI' THEN deger END)            AS minimum,
           MAX(CASE WHEN kalite <> 'HATALI' THEN deger END)            AS maksimum,
           SUM(kalite <> 'GECERLI')                                    AS sorunlu_olcum
      FROM olcum
     WHERE sensor_id    = p_sensor_id
       AND olcum_zamani >= p_baslangic
       AND olcum_zamani <  p_bitis
     GROUP BY DATE_FORMAT(olcum_zamani, '%Y-%m-%d %H:00')
     ORDER BY saat;
END $$

-- ---------------------------------------------------------------------
-- P4) sp_gunluk_ozet_olustur : Verilen gün için tüm sensörlerin günlük
--     istatistiklerini gunluk_ozet tablosuna yazar (varsa günceller - UPSERT)
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_gunluk_ozet_olustur $$
CREATE PROCEDURE sp_gunluk_ozet_olustur(IN p_tarih DATE)
BEGIN
    DECLARE v_sensor_sayisi INT DEFAULT 0;

    INSERT INTO gunluk_ozet (sensor_id, tarih, olcum_sayisi, ortalama, minimum,
                             maksimum, std_sapma, alarm_sayisi, hesaplanma)
    SELECT * FROM (
        SELECT o.sensor_id              AS sid,
               p_tarih                  AS gun,
               COUNT(*)                 AS adet,
               AVG(o.deger)             AS ort,
               MIN(o.deger)             AS mn,
               MAX(o.deger)             AS mx,
               STDDEV_SAMP(o.deger)     AS sd,
               COUNT(a.alarm_id)        AS alr,
               NOW()                    AS ts
          FROM olcum o
          LEFT JOIN alarm a ON a.olcum_id = o.olcum_id
         WHERE o.olcum_zamani >= p_tarih
           AND o.olcum_zamani <  p_tarih + INTERVAL 1 DAY
           AND o.kalite <> 'HATALI'
         GROUP BY o.sensor_id
    ) AS yeni
    ON DUPLICATE KEY UPDATE
        olcum_sayisi = yeni.adet,
        ortalama     = yeni.ort,
        minimum      = yeni.mn,
        maksimum     = yeni.mx,
        std_sapma    = yeni.sd,
        alarm_sayisi = yeni.alr,
        hesaplanma   = yeni.ts;

    SELECT COUNT(*) INTO v_sensor_sayisi FROM gunluk_ozet WHERE tarih = p_tarih;
    SELECT p_tarih AS tarih, v_sensor_sayisi AS islenen_sensor_sayisi;
END $$

-- ---------------------------------------------------------------------
-- P5) sp_bakim_baslat : Cihazı BAKIMDA durumuna alır ve bakım kaydı açar.
--     (Durum değişikliği trigger ile cihaz_durum_gecmisi'ne loglanır)
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_bakim_baslat $$
CREATE PROCEDURE sp_bakim_baslat(
    IN  p_cihaz_id     INT UNSIGNED,
    IN  p_kullanici_id INT UNSIGNED,
    IN  p_bakim_tipi   VARCHAR(20),
    IN  p_aciklama     VARCHAR(255),
    OUT p_bakim_id     INT UNSIGNED
)
BEGIN
    DECLARE v_durum VARCHAR(10) DEFAULT NULL;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT durum INTO v_durum FROM cihaz WHERE cihaz_id = p_cihaz_id FOR UPDATE;

    IF v_durum IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cihaz bulunamadı.';
    END IF;
    IF v_durum = 'BAKIMDA' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cihaz zaten bakımda.';
    END IF;
    IF EXISTS (SELECT 1 FROM bakim_kaydi WHERE cihaz_id = p_cihaz_id AND bitis IS NULL) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cihazın kapatılmamış bir bakım kaydı var.';
    END IF;

    INSERT INTO bakim_kaydi (cihaz_id, kullanici_id, bakim_tipi, baslangic, aciklama)
    VALUES (p_cihaz_id, p_kullanici_id, p_bakim_tipi, NOW(), p_aciklama);
    SET p_bakim_id = LAST_INSERT_ID();

    UPDATE cihaz SET durum = 'BAKIMDA' WHERE cihaz_id = p_cihaz_id;

    COMMIT;
END $$

-- ---------------------------------------------------------------------
-- P6) sp_bakim_bitir : Açık bakım kaydını kapatır, maliyeti yazar ve
--     cihazı tekrar AKTIF duruma getirir.
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_bakim_bitir $$
CREATE PROCEDURE sp_bakim_bitir(
    IN p_bakim_id INT UNSIGNED,
    IN p_maliyet  DECIMAL(10,2),
    IN p_not      VARCHAR(255)
)
BEGIN
    DECLARE v_cihaz_id INT UNSIGNED DEFAULT NULL;
    DECLARE v_bitis    DATETIME;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    SELECT cihaz_id, bitis INTO v_cihaz_id, v_bitis
      FROM bakim_kaydi WHERE bakim_id = p_bakim_id FOR UPDATE;

    IF v_cihaz_id IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bakım kaydı bulunamadı.';
    END IF;
    IF v_bitis IS NOT NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bu bakım kaydı zaten kapatılmış.';
    END IF;

    UPDATE bakim_kaydi
       SET bitis    = NOW(),
           maliyet  = COALESCE(p_maliyet, 0),
           aciklama = CONCAT_WS(' | ', aciklama, NULLIF(p_not, ''))
     WHERE bakim_id = p_bakim_id;

    UPDATE cihaz SET durum = 'AKTIF' WHERE cihaz_id = v_cihaz_id;

    COMMIT;
END $$

-- ---------------------------------------------------------------------
-- P7) sp_donemsel_lokasyon_raporu : Verilen dönem için lokasyon ve ölçüm
--     tipi bazında ortalama/min/max değer ve alarm sayıları
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_donemsel_lokasyon_raporu $$
CREATE PROCEDURE sp_donemsel_lokasyon_raporu(
    IN p_baslangic DATE,
    IN p_bitis     DATE
)
BEGIN
    IF p_bitis < p_baslangic THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bitiş tarihi başlangıçtan önce olamaz.';
    END IF;

    SELECT l.lokasyon_adi,
           t.tip_adi,
           t.birim,
           COUNT(DISTINCT s.sensor_id)   AS sensor_sayisi,
           COUNT(o.olcum_id)             AS olcum_sayisi,
           ROUND(AVG(o.deger), 2)        AS ortalama,
           MIN(o.deger)                  AS minimum,
           MAX(o.deger)                  AS maksimum,
           COUNT(a.alarm_id)             AS alarm_sayisi,
           SUM(e.seviye = 'KRITIK')      AS kritik_alarm
      FROM olcum o
      JOIN sensor      s ON s.sensor_id   = o.sensor_id
      JOIN olcum_tipi  t ON t.tip_id      = s.tip_id
      JOIN cihaz       c ON c.cihaz_id    = s.cihaz_id
      JOIN lokasyon    l ON l.lokasyon_id = c.lokasyon_id
      LEFT JOIN alarm       a ON a.olcum_id = o.olcum_id
      LEFT JOIN esik_degeri e ON e.esik_id  = a.esik_id
     WHERE o.olcum_zamani >= p_baslangic
       AND o.olcum_zamani <  p_bitis + INTERVAL 1 DAY
       AND o.kalite <> 'HATALI'
     GROUP BY l.lokasyon_id, l.lokasyon_adi, t.tip_id, t.tip_adi, t.birim
     ORDER BY l.lokasyon_adi, t.tip_adi;
END $$

-- ---------------------------------------------------------------------
-- P8) sp_iletisim_kontrol : Belirtilen dakikadan uzun süredir veri
--     göndermeyen AKTIF cihazları ARIZALI olarak işaretler.
-- ---------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_iletisim_kontrol $$
CREATE PROCEDURE sp_iletisim_kontrol(
    IN  p_dakika        INT,
    OUT p_isaretlenen   INT
)
BEGIN
    IF p_dakika IS NULL OR p_dakika < 5 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Süre en az 5 dakika olmalıdır.';
    END IF;

    UPDATE cihaz
       SET durum = 'ARIZALI'
     WHERE durum = 'AKTIF'
       AND (son_iletisim IS NULL OR son_iletisim < NOW() - INTERVAL p_dakika MINUTE);

    SET p_isaretlenen = ROW_COUNT();
END $$

DELIMITER ;
