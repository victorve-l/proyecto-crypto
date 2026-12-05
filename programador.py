"""Automatización del ciclo de MLOps: reentrenamiento periódico.

Cada INTERVALO_HORAS (24 por defecto) ejecuta:
  1. backfill.py -> agrega los días nuevos y evalúa predicciones que ya maduraron.
  2. train.py    -> entrena una nueva versión; solo pasa a producción si supera
                    la compuerta de calidad.
La primera ejecución ocurre al cumplirse el intervalo, porque al arrancar
compose ya ejecutó backfill y train.
"""
import os
import subprocess
import time
from datetime import datetime, timezone

INTERVALO_HORAS = float(os.environ.get("INTERVALO_HORAS", "24"))


def ejecutar(script: str) -> bool:
    print(f"[programador] {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · ejecutando {script}", flush=True)
    resultado = subprocess.run(["python", script])
    return resultado.returncode == 0


if __name__ == "__main__":
    print(f"[programador] Reentrenamiento automático cada {INTERVALO_HORAS} h.", flush=True)
    while True:
        time.sleep(INTERVALO_HORAS * 3600)
        if ejecutar("backfill.py"):
            ejecutar("train.py")
        else:
            print("[programador] backfill falló; se conserva el modelo actual.", flush=True)
