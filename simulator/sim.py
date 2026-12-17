import time
import json
import random
import threading
import os
import paho.mqtt.client as mqtt

BROKER = "localhost"
PORT = 1883
USER = "iot_user"
PASS = "iot_pass"

ROUTE = [
    (50.4501, 30.5234),
    (50.4520, 30.5250),
    (50.4560, 30.5300),
    (50.4600, 30.5350),
    (50.4550, 30.5290),
    (50.4510, 30.5240),
]

target_temp = 21.0
eco_mode = False
current_temp = 20.8
trigger_anomaly = False
trigger_invalid = False

def on_connect(client, userdata, flags, rc):
    print(f"[MQTT] Підключено до брокера (код {rc})")
    client.publish("apartment/tracker/status", "ONLINE", retain=True)
    client.subscribe("apartment/climate/target_temp")
    client.subscribe("apartment/mode/eco")

def on_message(client, userdata, msg):
    global target_temp, eco_mode
    payload = msg.payload.decode()
    if msg.topic == "apartment/climate/target_temp":
        target_temp = float(payload)
        print(f"  [ACTUATOR] Нова цільова температура: {target_temp} °C")
    elif msg.topic == "apartment/mode/eco":
        eco_mode = (payload == "ON")
        print(f"  [ACTUATOR] Режим Економ: {'УВІМКНЕНО' if eco_mode else 'ВИМКНЕНО'}")

client = mqtt.Client()
client.username_pw_set(USER, PASS)
client.will_set("apartment/tracker/status", payload="OFFLINE", qos=1, retain=True)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT, 60)
client.loop_start()

def keyboard_listener():
    global trigger_anomaly, trigger_invalid
    while True:
        cmd = input("\nКоманди: [a] - аномалія | [e] - помилкове значення | [q] - аварійний вихід (LWT)\n> ")
        if cmd.strip().lower() == 'a':
            trigger_anomaly = True
            print(">>> Заплановано сплеск потужності!")
        elif cmd.strip().lower() == 'e':
            trigger_invalid = True
            print(">>> Заплановано відправку некоректного значення (-999 Вт)!")
        elif cmd.strip().lower() == 'q':
            print(">>> Аварійне завершення (імітація втрати зв'язку)...")
            os._exit(1)

threading.Thread(target=keyboard_listener, daemon=True).start()

step = 0
try:
    while True:
        if trigger_invalid:
            power = -999.0
            trigger_invalid = False
        elif trigger_anomaly:
            power = random.uniform(4500.0, 5800.0)
            trigger_anomaly = False
        else:
            base_power = 150.0 if eco_mode else 450.0
            power = round(base_power + random.uniform(-25.0, 25.0), 1)

        current_temp += (target_temp - current_temp) * 0.1 + random.uniform(-0.05, 0.05)
        current_temp = round(current_temp, 2)

        lat, lon = ROUTE[step % len(ROUTE)]
        gps_payload = json.dumps({"lat": lat, "lon": lon, "device": "resident_phone"})

        client.publish("apartment/energy/power", str(power))
        client.publish("apartment/climate/temp", str(current_temp))
        client.publish("apartment/tracker/location", gps_payload)

        print(f"[DATA] Power: {power}W | Temp: {current_temp}°C (Target: {target_temp}°C) | GPS: {lat},{lon}")
        step += 1
        time.sleep(5)
except KeyboardInterrupt:
    client.publish("apartment/tracker/status", "OFFLINE", retain=True)
    client.disconnect()
