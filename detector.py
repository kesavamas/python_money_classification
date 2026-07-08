"""
Logika inti: capture kamera, inferensi YOLO, publish MQTT, dan state untuk
dashboard. Dipisah dari Flask supaya gampang ditest / dipakai ulang.
"""
import threading
import time
from collections import deque
from datetime import datetime

import cv2
from ultralytics import YOLO
import paho.mqtt.client as mqtt

import config


class MoneyDetector:
    def __init__(self):
        self.lock = threading.Lock()

        self.latest_frame = None      # frame mentah terbaru dari kamera
        self.annotated_frame = None   # frame terbaru + hasil deteksi (untuk stream)

        self.cap = None
        self.model = None
        self.mqttc = None
        self.running = False

        self.camera_connected = False
        self.mqtt_connected = False

        # status sensor magnet dari ESP32 + apakah kamera sedang diizinkan
        # mendeteksi (blocking gate)
        self.magnet_state = None  # "on" / "off" / None (belum ada data)
        self.camera_active = False

        self.names = {}
        self.kertas_val = {
            "kertas_1000": 1000,
            "kertas_2000": 2000,
            "kertas_5000": 5000,
            "kertas_10000": 10000,
            "kertas_20000": 20000,
            "kertas_50000": 50000,
            "kertas_100000": 100000,
        }
        self.logam_val = {
            "logam_100": 100,
            "logam_200": 200,
            "logam_500": 500,
            "logam_1000": 1000,
        }
        self.kertas_cls = list(self.kertas_val.keys())
        self.logam_cls = list(self.logam_val.keys())

        # statistik yang ditampilkan di dashboard
        self.total_value = 0
        self.total_kertas = 0
        self.total_logam = 0
        self.current_label = None
        self.history = deque(maxlen=50)

        self._last_publish = {"kertas": 0.0, "logam": 0.0}
        self._cooldown = {
            "kertas": config.KERTAS_COOLDOWN,
            "logam": config.LOGAM_COOLDOWN,
        }

    # ------------------------------------------------------------------ #
    # setup
    # ------------------------------------------------------------------ #
    def start(self):
        if self.running:
            return
        self.running = True

        self._connect_mqtt()

        print(f"[MODEL] loading {config.WEIGHTS_PATH} ...")
        self.model = YOLO(config.WEIGHTS_PATH)
        self.names = self.model.names
        print("[MODEL] ready")

        self.cap = cv2.VideoCapture(config.STREAM_URL)

        threading.Thread(target=self._capture_loop, daemon=True).start()
        threading.Thread(target=self._inference_loop, daemon=True).start()

    def _connect_mqtt(self):
        try:
            self.mqttc = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            self.mqttc.username_pw_set(username=config.MQTT_USER, password=config.MQTT_PASS)
            self.mqttc.on_connect = self._on_mqtt_connect
            self.mqttc.on_disconnect = self._on_mqtt_disconnect
            self.mqttc.on_message = self._on_mqtt_message
            self.mqttc.connect(config.MQTT_HOST, config.MQTT_PORT)
            self.mqttc.loop_start()
        except Exception as exc:  # noqa: BLE001
            print(f"[MQTT] gagal konek: {exc}")
            self.mqtt_connected = False

    def _on_mqtt_connect(self, client, userdata, flags, reason_code, properties=None):
        ok = reason_code == 0 or str(reason_code) == "Success"
        self.mqtt_connected = bool(ok)
        print(f"[MQTT] connected: {ok}")
        # subscribe ke sensor hall/magnet dari ESP32 begitu tersambung
        client.subscribe(config.MQTT_TOPIC_MAGNET)

    def _on_mqtt_disconnect(self, client, userdata, *args):
        self.mqtt_connected = False
        print("[MQTT] disconnected")

    def _on_mqtt_message(self, client, userdata, msg):
        if msg.topic != config.MQTT_TOPIC_MAGNET:
            return
        state = msg.payload.decode(errors="ignore").strip().lower()
        with self.lock:
            self.magnet_state = state
            self.camera_active = state == config.CAMERA_ACTIVE_WHEN
        print(f"[MAGNET] {state} -> camera_active={self.camera_active}")

    # ------------------------------------------------------------------ #
    # background loops
    # ------------------------------------------------------------------ #
    def _capture_loop(self):
        """Terus menarik frame terbaru dari stream, reconnect kalau putus."""
        while self.running:
            if self.cap is None or not self.cap.isOpened():
                self.camera_connected = False
                time.sleep(1)
                self.cap = cv2.VideoCapture(config.STREAM_URL)
                continue

            ok, frame = self.cap.read()
            if not ok:
                self.camera_connected = False
                time.sleep(0.5)
                continue

            self.camera_connected = True
            with self.lock:
                self.latest_frame = frame

    def _inference_loop(self):
        """Jalankan YOLO di frame terbaru lalu publish MQTT bila perlu.

        Loop ini di-gate oleh sensor magnet ESP32: selama camera_active
        False (sensor belum dalam kondisi CAMERA_ACTIVE_WHEN), YOLO TIDAK
        dijalankan sama sekali -- hanya frame mentah yang diteruskan ke
        stream, supaya CPU/GPU tidak terbebani saat tidak dibutuhkan.
        """
        while self.running:
            with self.lock:
                frame = None if self.latest_frame is None else self.latest_frame.copy()
                active = self.camera_active

            if frame is None:
                time.sleep(0.05)
                continue

            if not active:
                # blocked: tampilkan frame mentah (tanpa deteksi) di stream
                with self.lock:
                    self.annotated_frame = frame
                    self.current_label = None
                time.sleep(0.1)
                continue

            result = self.model(frame, conf=config.CONF_THRESHOLD, verbose=False)
            annotated = result[0].plot()

            with self.lock:
                self.annotated_frame = annotated

            label = None
            if len(result[0].boxes.cls) >= 1:
                label = self.names[int(result[0].boxes.cls[0])]
            self.current_label = label

            if label in self.kertas_cls:
                self._maybe_publish(
                    "kertas", config.MQTT_TOPIC_KERTAS, 1, label, self.kertas_val[label]
                )
            elif label in self.logam_cls:
                self._maybe_publish(
                    "logam", config.MQTT_TOPIC_LOGAM, 2, label, self.logam_val[label]
                )

    def _maybe_publish(self, kind, topic, payload, label, value):
        now = time.time()
        if now - self._last_publish[kind] < self._cooldown[kind]:
            return
        self._last_publish[kind] = now

        if self.mqttc is not None:
            try:
                self.mqttc.publish(topic, payload)
            except Exception as exc:  # noqa: BLE001
                print(f"[MQTT] publish gagal: {exc}")

        with self.lock:
            self.total_value += value
            if kind == "kertas":
                self.total_kertas += 1
            else:
                self.total_logam += 1
            self.history.appendleft(
                {
                    "label": label,
                    "kind": kind,
                    "value": value,
                    "time": datetime.now().strftime("%H:%M:%S"),
                }
            )

    # ------------------------------------------------------------------ #
    # accessors dipakai Flask
    # ------------------------------------------------------------------ #
    def get_jpeg(self):
        with self.lock:
            frame = self.annotated_frame if self.annotated_frame is not None else self.latest_frame
        if frame is None:
            return None
        ok, buf = cv2.imencode(".jpg", frame)
        return buf.tobytes() if ok else None

    def get_state(self):
        with self.lock:
            return {
                "total_value": self.total_value,
                "total_kertas": self.total_kertas,
                "total_logam": self.total_logam,
                "current_label": self.current_label,
                "camera_connected": self.camera_connected,
                "mqtt_connected": self.mqtt_connected,
                "magnet_state": self.magnet_state,
                "camera_active": self.camera_active,
                "history": list(self.history),
            }

    def reset(self):
        with self.lock:
            self.total_value = 0
            self.total_kertas = 0
            self.total_logam = 0
            self.history.clear()
