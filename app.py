"""
Web dashboard untuk sistem deteksi uang (kertas & logam) berbasis YOLO.

Jalankan:
    pip install -r requirements.txt
    python app.py

Lalu buka http://localhost:5000
"""
import time

from flask import Flask, Response, jsonify, render_template

import config
from detector import MoneyDetector

app = Flask(__name__)
detector = MoneyDetector()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/video_feed")
def video_feed():
    def generate():
        while True:
            jpg = detector.get_jpeg()
            if jpg is not None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
                )
            time.sleep(0.03)

    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/stats")
def api_stats():
    return jsonify(detector.get_state())


@app.route("/api/reset", methods=["POST"])
def api_reset():
    detector.reset()
    return jsonify({"ok": True})


if __name__ == "__main__":
    detector.start()
    app.run(host=config.HOST, port=config.PORT, threaded=True, debug=False)
