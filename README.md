# Akıllı Sensör ve Zaman Serisi Veri Yönetim Sistemi (IoT)

Veritabanı Uygulamaları Dönem Projesi — MySQL 8 + Python Flask

## Klasör yapısı

| Yol | İçerik |
|---|---|
| `database/iot_sensor_db_kurulum.sql` | **Teslim edilecek tam kurulum scripti** (şema + fonksiyon/yordam + trigger + view + örnek veri) |
| `database/01_sema.sql … 05_ornek_veri.sql` | Aynı scriptin bölümlere ayrılmış hali (okunabilirlik için) |
| `database/veri_uret.py` | Örnek veriyi üretir (`05_ornek_veri.sql` + tam kurulum dosyasını yeniden oluşturur) |
| `uygulama/` | Flask web arayüzü (`app.py`, `db.py`, `config.py`, `templates/`, `static/`) |
| `dokuman/Proje_Raporu.docx` | Proje raporu (E-R diyagramı + açıklamalar) — kapak ve iş bölümünü doldurun |
| `dokuman/er_diyagrami.png/.svg` | E-R diyagramı |

## Kurulum

```bash
# 1) Veritabanı (MySQL 8.x çalışıyor olmalı)
mysql -u root -p --default-character-set=utf8mb4 < database/iot_sensor_db_kurulum.sql

# 2) Uygulama
cd uygulama
pip install -r requirements.txt
# config.py içindeki DB_PASSWORD'ü düzenleyin (veya ortam değişkeni: set DB_PASSWORD=...)
python app.py          # http://127.0.0.1:5000
```

Örnek veri kurulum anına göre üretilir (son 7 gün + bugün). Savunmadan hemen önce scripti yeniden
çalıştırırsanız veriler "taze" olur, cihazlar çevrimiçi görünür.

## Savunmada gösterilecek akış (öneri)

1. **Panel** → açık alarmlar, son ölçümler. "Anlık ölçüm al" + "anomali" ile canlı alarm üretin.
2. **Ölçümler** → sensör #1'e `40` girin → *KRITIK* + trigger alarm üretti mesajı; `999` girin → *HATALI* (trigger).
3. **Alarmlar → detay** → Onayla → Kapat (sp_alarm_islem); kapalı alarmı tekrar onaylamayı deneyin (hata).
4. **Bakım** → bir cihazda bakım başlat → cihaz BAKIMDA; o cihaza ölçüm girmeyi deneyin (reddedilir) → bakımı bitir.
5. **Raporlar** → sensör seçin → saatlik grafik, günlük özet, veri tamlığı, dönemsel lokasyon raporu.
6. **Sistem Logu** → trigger'ların yazdığı kayıtlar.
7. MySQL Workbench'te: `SHOW TRIGGERS; SHOW PROCEDURE STATUS WHERE Db='iot_sensor_db';` ve
   `SELECT * FROM vw_alarm_detay;`

## Sık sorulabilecek sorular

- **Neden iş mantığı veritabanında?** Hangi istemciden erişilirse erişilsin aynı kurallar çalışır.
- **`cihaz.son_iletisim` 3NF'yi bozmuyor mu?** Türetilmiş bir değer; performans için bilinçli denormalizasyon, trigger tutarlı tutar (rapor Bölüm 4.1).
- **`gunluk_ozet` neden var?** Büyük ölçüm tablosunu her raporda taramamak için; ham veriden yeniden hesaplanabilir.
- **Alarm fırtınası nasıl önleniyor?** Aynı eşik için son 3 saatte kapatılmamış alarm varsa yenisi üretilmez (`trg_olcum_sonra_ekle`).
- **N-M ilişki nerede?** `kullanici` ⟷ `lokasyon`, ara tablo `kullanici_lokasyon`.
- **Neden `olcum_zamani` ile `kayit_zamani` ayrı?** Cihazın ölçtüğü an ile sunucunun aldığı an farklıdır (gecikmeli iletim).
