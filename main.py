import threading

from ultralytics import YOLO
import cv2
import paho.mqtt.client as mqtt
import time


mqttc = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
mqttc.username_pw_set(username="kesava",password="101010")
mqttc.connect("localhost")
print("test2")
mqttc.loop_start()

print("test")
url = 'http://192.168.4.1:81/stream'

cap = cv2.VideoCapture(url)

model = YOLO("weights/best.pt")
kertas_cls = ["kertas_1000","kertas_2000","kertas_5000","kertas_10000","kertas_20000","kertas_50000","kertas_100000"]
logam_cls = ["logam_100","logam_200","logam_500","logam_1000"]
names= model.names
kertas_val = {
    "kertas_1000": 1000,
    "kertas_2000": 2000,
    "kertas_5000": 5000,
    "kertas_10000": 10000,
    "kertas_20000": 20000,
    "kertas_50000": 50000,
    "kertas_100000": 100000
}

logam_val = {
    "logam_100": 100,
    "logam_200": 200,
    "logam_500": 500,
    "logam_1000": 1000,
    
}
latest_frame = None
lock = threading.Lock()

def update_frames():
    global latest_frame,lock

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        with lock:
            latest_frame = frame

threading.Thread(target=update_frames,daemon=True).start()
while True:

    with lock:
        if latest_frame is None:
            continue
        frame = latest_frame.copy()

    result = model(frame,conf=0.5)
    annotated = result[0].plot()
    rname = ""
    if len(result[0].boxes.cls ) >= 1:
        rname = names[int(result[0].boxes.cls[0])]
    print(rname)
    if rname in kertas_cls:
        resmqtt = mqttc.publish('cam/money/kertas',1)
        print(resmqtt)
        # mqttc.wait
        time.sleep(10)
        print("kertas")

    if rname in logam_cls:
        resmqtt = mqttc.publish('cam/money/logam', 2)
        print(resmqtt)
        # mqttc.wait
        time.sleep(6)
        print("logam")

    # print(result[0].boxes.cls)

    cv2.imshow('frame',annotated)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()