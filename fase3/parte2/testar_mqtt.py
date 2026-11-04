"""
CardioIA - Fase 3, Parte 2: ferramenta de teste do dashboard (opcional).

Publica no broker o mesmo JSON que o ESP32 publica, para testar o Node-RED sem abrir o Wokwi
(útil porque o simulador pode ficar lento em PCs mais fracos). Também serve para "escutar"
o tópico e conferir o que o ESP32 está mandando.

Uso:
    python testar_mqtt.py publicar     # manda ~1 leitura/s, com episódios de taquicardia e febre
    python testar_mqtt.py escutar      # mostra tudo o que chega nos tópicos do CardioIA

Requer: pip install paho-mqtt
"""
import json
import random
import sys
import time

import paho.mqtt.client as mqtt

BROKER = "broker.hivemq.com"
PORTA = 1883
TOPICO_LEITURA = "cardioia/rm567562/paciente01/leitura"
TOPICO_STATUS = "cardioia/rm567562/paciente01/status"


def publicar(total=120):
    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"cardioia-teste-{random.randint(0, 99999)}")
    cliente.connect(BROKER, PORTA, keepalive=60)
    cliente.loop_start()
    cliente.publish(TOPICO_STATUS, "online", qos=1, retain=True)
    for seq in range(1, total + 1):
        # Roteiro: normal, depois taquicardia (seq 30-45) e febre (seq 60-80)
        bpm = random.randint(68, 90)
        temp = round(random.uniform(36.2, 37.2), 1)
        if 30 <= seq <= 45:
            bpm = random.randint(125, 150)
        if 60 <= seq <= 80:
            temp = round(random.uniform(38.1, 38.9), 1)
        alertas = []
        if bpm > 120:
            alertas.append("TAQUICARDIA")
        if temp >= 38:
            alertas.append("FEBRE")
        leitura = {"seq": seq, "ts": int(time.time()), "temp": temp, "umid": random.randint(50, 60),
                   "bpm": bpm, "alerta": " ".join(alertas) or "OK", "offline": 0, "buffer": 0}
        cliente.publish(TOPICO_LEITURA, json.dumps(leitura), qos=1)
        print("->", leitura)
        time.sleep(1)
    cliente.loop_stop()
    cliente.disconnect()


def escutar():
    def ao_receber(_c, _u, msg):
        print(f"{time.strftime('%H:%M:%S')} {msg.topic}: {msg.payload.decode(errors='replace')}")

    cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    cliente.on_message = ao_receber
    cliente.connect(BROKER, PORTA, keepalive=60)
    cliente.subscribe("cardioia/rm567562/#", qos=1)
    print("Escutando cardioia/rm567562/# (Ctrl+C para sair)")
    cliente.loop_forever()


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "publicar"
    if modo == "escutar":
        escutar()
    else:
        publicar(int(sys.argv[2]) if len(sys.argv) > 2 else 120)
