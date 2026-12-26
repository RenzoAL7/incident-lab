"""Agente dentro de la máquina: la página le habla por el puerto serie ttyS1.

Recibe y responde JSON, uno por línea. Hace tres cosas: escribir archivos, ejecutar un
script y repetir una sonda que muestra en vivo si el sistema sigue roto.
"""

import base64
import json
import os
import subprocess
import tempfile
import threading
import time
import tty

puerto = os.open("/dev/ttyS1", os.O_RDWR | os.O_NOCTTY)
tty.setraw(puerto)
candado = threading.Lock()
sonda = {"script": None, "cada": 3}


def enviar(mensaje: dict) -> None:
    datos = (json.dumps(mensaje) + "\n").encode()
    with candado:
        while datos:
            datos = datos[os.write(puerto, datos):]


def ejecutar(script: str, limite: int) -> tuple[int, str]:
    # Desde un archivo y no con `bash -c`: así el script no aparece en ps ni lo encuentra pgrep -f.
    with tempfile.NamedTemporaryFile("w", dir="/run", prefix="lab-", suffix=".sh") as archivo:
        archivo.write(script)
        archivo.flush()
        return correr(archivo.name, limite)


def correr(ruta: str, limite: int) -> tuple[int, str]:
    try:
        r = subprocess.run(
            ["bash", ruta], cwd="/root", timeout=limite, text=True, errors="replace",
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        return r.returncode, r.stdout[-4000:]
    except subprocess.TimeoutExpired:
        return 124, "La comprobación tardó demasiado."


def atender(orden: dict) -> None:
    codigo, salida = 0, ""
    if orden["tipo"] == "archivo":
        os.makedirs(os.path.dirname(orden["ruta"]), exist_ok=True)
        with open(orden["ruta"], "wb") as f:
            f.write(base64.b64decode(orden["datos"]))
        os.chmod(orden["ruta"], int(orden.get("modo", "644"), 8))
    elif orden["tipo"] == "ejecutar":
        codigo, salida = ejecutar(orden["script"], orden.get("limite", 60))
    elif orden["tipo"] == "sonda":
        sonda.update(script=orden["script"], cada=orden["cada"])
    enviar({"id": orden["id"], "codigo": codigo, "salida": salida})


def vigilar() -> None:
    while True:
        if sonda["script"]:
            _, salida = ejecutar(sonda["script"], 20)
            try:
                enviar({"sonda": json.loads(salida)})
            except ValueError:
                pass  # la sonda no pudo leer el sistema: se intenta en la siguiente vuelta
        time.sleep(sonda["cada"] if sonda["script"] else 0.5)


threading.Thread(target=vigilar, daemon=True).start()
enviar({"listo": True})
pendiente = b""
while True:
    pendiente += os.read(puerto, 4096)
    *lineas, pendiente = pendiente.split(b"\n")
    for linea in lineas:
        if linea.strip():
            threading.Thread(target=atender, args=(json.loads(linea),), daemon=True).start()
