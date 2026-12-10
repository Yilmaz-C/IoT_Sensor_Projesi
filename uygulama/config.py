"""Veritabanı bağlantı ayarları.

Değerler ortam değişkenleriyle de verilebilir (ör. DB_PASSWORD).
Kendi MySQL kurulumunuza göre DB_PASSWORD'ü düzenleyin.
"""
import os

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "1907")
DB_NAME = os.getenv("DB_NAME", "iot_sensor_db")

SECRET_KEY = os.getenv("SECRET_KEY", "iot-sensor-db-gizli-anahtar")
