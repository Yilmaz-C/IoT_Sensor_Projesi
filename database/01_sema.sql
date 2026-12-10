-- =====================================================================
--  AKILLI SENSÖR VE ZAMAN SERİSİ VERİ YÖNETİM SİSTEMİ (IoT)
--  Dosya 1/5 : Veritabanı ve tablo tanımları (3NF)
--  DBMS      : MySQL 8.x  (InnoDB, utf8mb4)
-- =====================================================================

DROP DATABASE IF EXISTS iot_sensor_db;
CREATE DATABASE iot_sensor_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_turkish_ci;
USE iot_sensor_db;

-- ---------------------------------------------------------------------
-- 1) ROL : Sistem kullanıcılarının yetki rolleri
-- ---------------------------------------------------------------------
CREATE TABLE rol (
    rol_id      TINYINT UNSIGNED NOT NULL AUTO_INCREMENT,
    rol_adi     VARCHAR(30)      NOT NULL,
    aciklama    VARCHAR(150)     NULL,
    PRIMARY KEY (rol_id),
    UNIQUE KEY uq_rol_adi (rol_adi)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2) KULLANICI : Operatör, teknisyen, yönetici vb.   (rol 1 - N kullanici)
-- ---------------------------------------------------------------------
CREATE TABLE kullanici (
    kullanici_id INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    rol_id       TINYINT UNSIGNED NOT NULL,
    ad           VARCHAR(50)      NOT NULL,
    soyad        VARCHAR(50)      NOT NULL,
    eposta       VARCHAR(100)     NOT NULL,
    telefon      VARCHAR(15)      NULL,
    aktif        TINYINT(1)       NOT NULL DEFAULT 1,
    kayit_tarihi DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (kullanici_id),
    UNIQUE KEY uq_kullanici_eposta (eposta),
    CONSTRAINT fk_kullanici_rol FOREIGN KEY (rol_id) REFERENCES rol (rol_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_eposta CHECK (eposta LIKE '%_@_%._%')
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3) LOKASYON : Cihazların kurulu olduğu fiziksel konum
-- ---------------------------------------------------------------------
CREATE TABLE lokasyon (
    lokasyon_id  SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    lokasyon_adi VARCHAR(80)       NOT NULL,
    bina         VARCHAR(60)       NOT NULL,
    kat          SMALLINT          NOT NULL DEFAULT 0,
    oda          VARCHAR(30)       NOT NULL,
    enlem        DECIMAL(9,6)      NULL,
    boylam       DECIMAL(9,6)      NULL,
    PRIMARY KEY (lokasyon_id),
    UNIQUE KEY uq_lokasyon_konum (bina, kat, oda),
    CONSTRAINT chk_enlem  CHECK (enlem  IS NULL OR enlem  BETWEEN -90  AND 90),
    CONSTRAINT chk_boylam CHECK (boylam IS NULL OR boylam BETWEEN -180 AND 180)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4) KULLANICI_LOKASYON : Hangi kullanıcı hangi lokasyondan sorumlu
--    (kullanici N - M lokasyon ilişkisinin ara tablosu)
-- ---------------------------------------------------------------------
CREATE TABLE kullanici_lokasyon (
    kullanici_id INT UNSIGNED      NOT NULL,
    lokasyon_id  SMALLINT UNSIGNED NOT NULL,
    atama_tarihi DATE              NOT NULL,
    PRIMARY KEY (kullanici_id, lokasyon_id),
    CONSTRAINT fk_kl_kullanici FOREIGN KEY (kullanici_id) REFERENCES kullanici (kullanici_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_kl_lokasyon  FOREIGN KEY (lokasyon_id)  REFERENCES lokasyon (lokasyon_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 5) CIHAZ_MODELI : Üretici / model / haberleşme bilgisi
-- ---------------------------------------------------------------------
CREATE TABLE cihaz_modeli (
    model_id     SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT,
    uretici      VARCHAR(60)       NOT NULL,
    model_adi    VARCHAR(60)       NOT NULL,
    haberlesme   ENUM('WiFi','LoRaWAN','Zigbee','Ethernet','NB-IoT') NOT NULL,
    guc_kaynagi  ENUM('PIL','SEBEKE','GUNES')                         NOT NULL,
    PRIMARY KEY (model_id),
    UNIQUE KEY uq_model (uretici, model_adi)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 6) CIHAZ : Sahadaki IoT cihazı (gateway / düğüm)
--    (cihaz_modeli 1 - N cihaz,  lokasyon 1 - N cihaz)
-- ---------------------------------------------------------------------
CREATE TABLE cihaz (
    cihaz_id        INT UNSIGNED      NOT NULL AUTO_INCREMENT,
    seri_no         VARCHAR(30)       NOT NULL,
    cihaz_adi       VARCHAR(80)       NOT NULL,
    model_id        SMALLINT UNSIGNED NOT NULL,
    lokasyon_id     SMALLINT UNSIGNED NOT NULL,
    firmware_surumu VARCHAR(20)       NULL,
    kurulum_tarihi  DATE              NOT NULL,
    durum           ENUM('AKTIF','PASIF','BAKIMDA','ARIZALI') NOT NULL DEFAULT 'AKTIF',
    son_iletisim    DATETIME          NULL COMMENT 'Trigger tarafından güncellenir',
    PRIMARY KEY (cihaz_id),
    UNIQUE KEY uq_cihaz_seri (seri_no),
    KEY idx_cihaz_durum (durum),
    CONSTRAINT fk_cihaz_model    FOREIGN KEY (model_id)    REFERENCES cihaz_modeli (model_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_cihaz_lokasyon FOREIGN KEY (lokasyon_id) REFERENCES lokasyon (lokasyon_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 7) OLCUM_TIPI : Sıcaklık, nem, basınç ... ve fiziksel geçerlilik aralığı
-- ---------------------------------------------------------------------
CREATE TABLE olcum_tipi (
    tip_id        TINYINT UNSIGNED NOT NULL AUTO_INCREMENT,
    tip_adi       VARCHAR(40)      NOT NULL,
    birim         VARCHAR(15)      NOT NULL,
    fiziksel_min  DECIMAL(10,3)    NOT NULL,
    fiziksel_max  DECIMAL(10,3)    NOT NULL,
    PRIMARY KEY (tip_id),
    UNIQUE KEY uq_tip_adi (tip_adi),
    CONSTRAINT chk_fiziksel_aralik CHECK (fiziksel_min < fiziksel_max)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 8) SENSOR : Bir cihaz üzerindeki ölçüm kanalı
--    (cihaz 1 - N sensor,  olcum_tipi 1 - N sensor)
-- ---------------------------------------------------------------------
CREATE TABLE sensor (
    sensor_id          INT UNSIGNED     NOT NULL AUTO_INCREMENT,
    cihaz_id           INT UNSIGNED     NOT NULL,
    tip_id             TINYINT UNSIGNED NOT NULL,
    kanal_no           TINYINT UNSIGNED NOT NULL,
    ornekleme_saniye   INT UNSIGNED     NOT NULL DEFAULT 900,
    kalibrasyon_ofseti DECIMAL(8,3)     NOT NULL DEFAULT 0,
    aktif              TINYINT(1)       NOT NULL DEFAULT 1,
    PRIMARY KEY (sensor_id),
    UNIQUE KEY uq_sensor_kanal (cihaz_id, kanal_no),
    CONSTRAINT fk_sensor_cihaz FOREIGN KEY (cihaz_id) REFERENCES cihaz (cihaz_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sensor_tip   FOREIGN KEY (tip_id)   REFERENCES olcum_tipi (tip_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_ornekleme CHECK (ornekleme_saniye BETWEEN 1 AND 86400)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 9) ESIK_DEGERI : Sensör bazlı UYARI / KRITIK alt-üst limitleri
--    (sensor 1 - N esik_degeri ; her seviyeden en fazla 1 kayıt)
-- ---------------------------------------------------------------------
CREATE TABLE esik_degeri (
    esik_id    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    sensor_id  INT UNSIGNED  NOT NULL,
    seviye     ENUM('UYARI','KRITIK') NOT NULL,
    alt_limit  DECIMAL(10,3) NULL,
    ust_limit  DECIMAL(10,3) NULL,
    aktif      TINYINT(1)    NOT NULL DEFAULT 1,
    PRIMARY KEY (esik_id),
    UNIQUE KEY uq_esik_sensor_seviye (sensor_id, seviye),
    CONSTRAINT fk_esik_sensor FOREIGN KEY (sensor_id) REFERENCES sensor (sensor_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 10) OLCUM : Zaman serisi verisi (sistemin en büyük tablosu)
--     (sensor 1 - N olcum)
-- ---------------------------------------------------------------------
CREATE TABLE olcum (
    olcum_id      BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    sensor_id     INT UNSIGNED    NOT NULL,
    olcum_zamani  DATETIME        NOT NULL,
    deger         DECIMAL(10,3)   NOT NULL,
    kalite        ENUM('GECERLI','SUPHELI','HATALI') NOT NULL DEFAULT 'GECERLI',
    kayit_zamani  DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (olcum_id),
    UNIQUE KEY uq_olcum_sensor_zaman (sensor_id, olcum_zamani),
    KEY idx_olcum_zaman (olcum_zamani),
    CONSTRAINT fk_olcum_sensor FOREIGN KEY (sensor_id) REFERENCES sensor (sensor_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 11) ALARM : Eşik aşımında trigger tarafından üretilir
--     (olcum 1 - 0..1 alarm,  esik_degeri 1 - N alarm)
-- ---------------------------------------------------------------------
CREATE TABLE alarm (
    alarm_id       INT UNSIGNED    NOT NULL AUTO_INCREMENT,
    olcum_id       BIGINT UNSIGNED NOT NULL,
    esik_id        INT UNSIGNED    NOT NULL,
    ihlal_yonu     ENUM('ALT','UST') NOT NULL,
    durum          ENUM('ACIK','ONAYLANDI','KAPANDI') NOT NULL DEFAULT 'ACIK',
    olusma_zamani  DATETIME        NOT NULL,
    kapanma_zamani DATETIME        NULL,
    PRIMARY KEY (alarm_id),
    UNIQUE KEY uq_alarm_olcum (olcum_id),
    KEY idx_alarm_durum (durum),
    KEY idx_alarm_esik_zaman (esik_id, olusma_zamani),
    CONSTRAINT fk_alarm_olcum FOREIGN KEY (olcum_id) REFERENCES olcum (olcum_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_alarm_esik  FOREIGN KEY (esik_id)  REFERENCES esik_degeri (esik_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 12) ALARM_ISLEM : Alarm üzerinde yapılan onay / kapatma / yorum geçmişi
--     (alarm 1 - N alarm_islem,  kullanici 1 - N alarm_islem)
-- ---------------------------------------------------------------------
CREATE TABLE alarm_islem (
    islem_id     INT UNSIGNED NOT NULL AUTO_INCREMENT,
    alarm_id     INT UNSIGNED NOT NULL,
    kullanici_id INT UNSIGNED NOT NULL,
    islem_tipi   ENUM('ONAY','KAPATMA','YORUM') NOT NULL,
    aciklama     VARCHAR(255) NULL,
    islem_zamani DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (islem_id),
    KEY idx_islem_alarm (alarm_id),
    CONSTRAINT fk_islem_alarm     FOREIGN KEY (alarm_id)     REFERENCES alarm (alarm_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_islem_kullanici FOREIGN KEY (kullanici_id) REFERENCES kullanici (kullanici_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 13) BAKIM_KAYDI : Cihaz bakım / kalibrasyon / arıza müdahaleleri
--     (cihaz 1 - N bakim_kaydi,  kullanici 1 - N bakim_kaydi)
-- ---------------------------------------------------------------------
CREATE TABLE bakim_kaydi (
    bakim_id     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    cihaz_id     INT UNSIGNED  NOT NULL,
    kullanici_id INT UNSIGNED  NOT NULL,
    bakim_tipi   ENUM('PERIYODIK','ARIZA','KALIBRASYON','PIL_DEGISIMI') NOT NULL,
    baslangic    DATETIME      NOT NULL,
    bitis        DATETIME      NULL,
    aciklama     VARCHAR(255)  NULL,
    maliyet      DECIMAL(10,2) NOT NULL DEFAULT 0,
    PRIMARY KEY (bakim_id),
    KEY idx_bakim_cihaz (cihaz_id),
    CONSTRAINT fk_bakim_cihaz     FOREIGN KEY (cihaz_id)     REFERENCES cihaz (cihaz_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_bakim_kullanici FOREIGN KEY (kullanici_id) REFERENCES kullanici (kullanici_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_bakim_tarih   CHECK (bitis IS NULL OR bitis >= baslangic),
    CONSTRAINT chk_bakim_maliyet CHECK (maliyet >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 14) CIHAZ_DURUM_GECMISI : Cihaz durum değişikliklerinin logu (trigger)
--     (cihaz 1 - N cihaz_durum_gecmisi)
-- ---------------------------------------------------------------------
CREATE TABLE cihaz_durum_gecmisi (
    gecmis_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
    cihaz_id       INT UNSIGNED NOT NULL,
    eski_durum     ENUM('AKTIF','PASIF','BAKIMDA','ARIZALI') NOT NULL,
    yeni_durum     ENUM('AKTIF','PASIF','BAKIMDA','ARIZALI') NOT NULL,
    degisim_zamani DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (gecmis_id),
    KEY idx_gecmis_cihaz (cihaz_id),
    CONSTRAINT fk_gecmis_cihaz FOREIGN KEY (cihaz_id) REFERENCES cihaz (cihaz_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 15) GUNLUK_OZET : Sensör başına günlük istatistik (stored procedure ile
--     doldurulan özet/agregasyon tablosu - büyük ölçüm tablosunu tekrar
--     taramamak için)       (sensor 1 - N gunluk_ozet)
-- ---------------------------------------------------------------------
CREATE TABLE gunluk_ozet (
    sensor_id      INT UNSIGNED  NOT NULL,
    tarih          DATE          NOT NULL,
    olcum_sayisi   INT UNSIGNED  NOT NULL,
    ortalama       DECIMAL(10,3) NULL,
    minimum        DECIMAL(10,3) NULL,
    maksimum       DECIMAL(10,3) NULL,
    std_sapma      DECIMAL(10,3) NULL,
    alarm_sayisi   INT UNSIGNED  NOT NULL DEFAULT 0,
    hesaplanma     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sensor_id, tarih),
    CONSTRAINT fk_ozet_sensor FOREIGN KEY (sensor_id) REFERENCES sensor (sensor_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 16) SISTEM_LOG : Trigger'lar tarafından tutulan denetim (audit) kaydı
-- ---------------------------------------------------------------------
CREATE TABLE sistem_log (
    log_id     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    tablo_adi  VARCHAR(40)     NOT NULL,
    islem      ENUM('INSERT','UPDATE','DELETE') NOT NULL,
    kayit_id   BIGINT UNSIGNED NULL,
    detay      VARCHAR(500)    NULL,
    log_zamani DATETIME(3)     NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (log_id),
    KEY idx_log_tablo (tablo_adi, log_zamani)
) ENGINE=InnoDB;
