"""
Funciones comunes de las pruebas: registro de resultados con ID de ejecucion,
lectura del .env (solo para probar rechazos) y acceso de lectura a MongoDB para
verificar persistencia de forma independiente de la respuesta HTTP.
"""
import json
import os
import subprocess
from datetime import datetime

from pymongo import MongoClient

GW = "http://127.0.0.1:8000"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_RESULTADOS = os.path.join(BASE, "tests", "resultados")


def leer_env():
    valores = {}
    ruta = os.path.join(BASE, ".env")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                if "=" in linea and not linea.startswith("#"):
                    k, v = linea.strip().split("=", 1)
                    valores[k] = v
    return valores


def mongo():
    return MongoClient(leer_env().get("MONGODB_URI", "mongodb://localhost:27017"))


def stock_de(db, sku):
    """Lee el stock de un producto directo en MongoDB. Si no existe devuelve None."""
    doc = db["ofiexpress_inventory"]["productos"].find_one({"sku": sku})
    return doc["stock"] if doc else None


def commit_actual():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=BASE,
                                       text=True).strip()
    except Exception:
        return "desconocido"


class Registro:
    """Imprime cada resultado y lo guarda en tests/resultados/<RUN>.txt"""

    def __init__(self, nombre):
        ahora = datetime.now().astimezone()
        self.run_id = f"RUN-{ahora:%Y%m%d-%H%M%S}"
        self.lineas = [
            f"Ejecucion: {self.run_id} ({nombre})",
            f"Fecha y hora: {ahora:%Y-%m-%d %H:%M:%S %z}",
            f"Commit: {commit_actual()}",
            "Entorno: local Windows, servicios en 127.0.0.1, MongoDB local",
            "",
        ]
        self.resultados = []
        for linea in self.lineas:
            print(linea)

    def check(self, pid, nombre, condicion, detalle=""):
        estado = "PASS" if condicion else "FALLA"
        self.resultados.append(condicion)
        linea = f"[{estado}] {pid} {nombre}" + (f" -> {detalle}" if detalle else "")
        self.lineas.append(linea)
        print(linea)

    def nota(self, texto):
        self.lineas.append(texto)
        print(texto)

    def cerrar(self, datos_extra=None):
        ok = sum(self.resultados)
        total = len(self.resultados)
        self.nota(f"\nResumen: {ok}/{total} PASS, {total - ok} FALLA")
        os.makedirs(CARPETA_RESULTADOS, exist_ok=True)
        ruta = os.path.join(CARPETA_RESULTADOS, f"{self.run_id}.txt")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lineas) + "\n")
        if datos_extra is not None:
            with open(os.path.join(CARPETA_RESULTADOS, "ultima_ejecucion.json"), "w", encoding="utf-8") as f:
                json.dump({"run_id": self.run_id, **datos_extra}, f, indent=2)
        print(f"Resultado guardado en tests/resultados/{self.run_id}.txt")
