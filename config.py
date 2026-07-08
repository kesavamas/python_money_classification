"""
Konfigurasi aplikasi. Semua nilai bisa dioverride lewat environment variable,
supaya tidak perlu ubah kode saat pindah device / jaringan.
"""
import os

# --- MQTT ---
MQTT_HOST = os.environ.get("MQTT_HOST", "localhost")
MQTT_PORT = int(os.environ.get("MQTT_PORT", 1883))
MQTT_USER = os.environ.get("MQTT_USER", "kesava")
MQTT_PASS = os.environ.get("MQTT_PASS", "101010")
MQTT_TOPIC_KERTAS = os.environ.get("MQTT_TOPIC_KERTAS", "cam/money/kertas")
MQTT_TOPIC_LOGAM = os.environ.get("MQTT_TOPIC_LOGAM", "cam/money/logam")

# Topik dari ESP32 (sensor hall/magnet) yang mem-publish "on" / "off".
# Dipakai sebagai gerbang (blocking) untuk kamera: deteksi YOLO HANYA
# berjalan saat sensor dalam kondisi CAMERA_ACTIVE_WHEN.
MQTT_TOPIC_MAGNET = os.environ.get("MQTT_TOPIC_MAGNET", "sensor/magnet")

# "on"  -> kamera aktif mendeteksi saat magnet TERDETEKSI (hall1&hall2 LOW)
# "off" -> kamera aktif mendeteksi saat magnet TIDAK terdeteksi
# Balik nilai ini kalau logikanya kebalik dari kebutuhan Anda.
CAMERA_ACTIVE_WHEN = os.environ.get("CAMERA_ACTIVE_WHEN", "on")

# --- Kamera / model ---
STREAM_URL = os.environ.get("STREAM_URL", "http://192.168.4.1:81/stream")
WEIGHTS_PATH = os.environ.get("WEIGHTS_PATH", "weights/best.pt")
CONF_THRESHOLD = float(os.environ.get("CONF_THRESHOLD", 0.5))

# Jeda (detik) sebelum kelas yang sama boleh dipublish & dihitung lagi.
# Ini menggantikan time.sleep() blocking di skrip asli supaya video tetap
# jalan mulus sambil tetap mencegah duplikasi hitungan.
KERTAS_COOLDOWN = float(os.environ.get("KERTAS_COOLDOWN", 10))
LOGAM_COOLDOWN = float(os.environ.get("LOGAM_COOLDOWN", 6))

# --- Flask ---
HOST = os.environ.get("APP_HOST", "0.0.0.0")
PORT = int(os.environ.get("APP_PORT", 5000))
