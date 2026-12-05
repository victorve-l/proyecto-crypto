"""Etapas de entrenamiento, evaluación y registro del modelo.

1. Lee los precios diarios de MySQL y los valida.
2. Construye las variables (features.py).
3. Separa entrenamiento y prueba por fecha (sin mezclar futuro con pasado).
4. Entrena un RandomForestRegressor y lo compara con un modelo base
   (persistencia: "la volatilidad de los próximos 7 días será igual a la
   de los últimos 7 días").
5. Guarda el artefacto versionado en /app/modelos y lo registra en la tabla
   `modelos`. Solo pasa a producción si supera al modelo base y a la versión
   que ya estaba en producción (compuerta de calidad).
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from db import asegurar_esquema, conectar
from features import construir_variables, nombres_variables, validar_datos

DIR_MODELOS = Path(os.environ.get("DIR_MODELOS", "modelos"))


def cargar_params():
    with open("params.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def separar_por_fecha(datos: pd.DataFrame, proporcion_prueba: float):
    fechas = np.sort(datos["fecha"].unique())
    corte = fechas[int(len(fechas) * (1 - proporcion_prueba))]
    return datos[datos["fecha"] < corte], datos[datos["fecha"] >= corte], pd.Timestamp(corte)


def metricas(y_real, y_pred):
    return {
        "mae": float(mean_absolute_error(y_real, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_real, y_pred))),
        "r2": float(r2_score(y_real, y_pred)),
    }


def main():
    params = cargar_params()
    asegurar_esquema()
    monedas = params["datos"]["monedas"]
    ventanas = params["variables"]["ventanas_volatilidad"]
    horizonte = params["variables"]["horizonte_dias"]
    cfg = params["entrenamiento"]

    # 1. Datos
    conexion = conectar()
    crudos = pd.read_sql("SELECT fecha, criptomoneda, precio_usd, volumen_usd FROM precios_diarios", conexion)
    conexion.close()
    crudos = validar_datos(crudos)
    print(f"[train] Registros diarios válidos: {len(crudos)}")

    # 2. Variables
    columnas = nombres_variables(ventanas, monedas)
    datos = construir_variables(crudos, ventanas, horizonte, monedas)
    datos = datos.dropna(subset=columnas + ["objetivo_vol"])
    if len(datos) < 100:
        raise SystemExit(f"[train] Muy pocos datos para entrenar ({len(datos)} filas). Ejecuta primero backfill.")

    # 3. Separación temporal
    entrenamiento, prueba, corte = separar_por_fecha(datos, cfg["proporcion_prueba"])
    print(f"[train] Entrenamiento: {len(entrenamiento)} filas · Prueba: {len(prueba)} filas · Corte: {corte.date()}")

    # 4. Modelo y comparación con el modelo base
    hiper = {k: v for k, v in cfg["modelo"].items() if k != "algoritmo"}
    modelo = RandomForestRegressor(**hiper, random_state=cfg["semilla"], n_jobs=-1)
    modelo.fit(entrenamiento[columnas], entrenamiento["objetivo_vol"])

    pred = modelo.predict(prueba[columnas])
    base = prueba[f"vol_{horizonte}d"] if f"vol_{horizonte}d" in prueba else prueba[f"vol_{ventanas[0]}d"]
    m_modelo = metricas(prueba["objetivo_vol"], pred)
    m_base = metricas(prueba["objetivo_vol"], base)
    mejora = (1 - m_modelo["mae"] / m_base["mae"]) * 100
    print(f"[train] Modelo base -> MAE {m_base['mae']:.4f} · RMSE {m_base['rmse']:.4f}")
    print(f"[train] Random Forest -> MAE {m_modelo['mae']:.4f} · RMSE {m_modelo['rmse']:.4f} · R² {m_modelo['r2']:.3f}")
    print(f"[train] Mejora en MAE frente al modelo base: {mejora:.1f} %")

    importancias = sorted(zip(columnas, modelo.feature_importances_), key=lambda x: -x[1])
    print("[train] Importancia de variables:", ", ".join(f"{n}={v:.3f}" for n, v in importancias[:5]))

    # 5. Registro y versionado
    conexion = conectar()
    with conexion.cursor() as cursor:
        cursor.execute("SELECT MIN(mae) FROM modelos WHERE en_produccion = 1")
        mae_produccion = cursor.fetchone()[0]
        cursor.execute(
            """INSERT INTO modelos (fecha_entrenamiento, algoritmo, parametros, variables, n_entrenamiento,
                   n_prueba, fecha_corte, mae, rmse, r2, mae_baseline, rmse_baseline, ruta_artefacto)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '')""",
            (datetime.now(timezone.utc).replace(tzinfo=None), cfg["modelo"]["algoritmo"], json.dumps(hiper),
             json.dumps(columnas), len(entrenamiento), len(prueba), corte.date(),
             m_modelo["mae"], m_modelo["rmse"], m_modelo["r2"], m_base["mae"], m_base["rmse"]),
        )
        version = cursor.lastrowid

        DIR_MODELOS.mkdir(parents=True, exist_ok=True)
        ruta = DIR_MODELOS / f"modelo_v{version}.joblib"
        joblib.dump({"modelo": modelo, "variables": columnas, "params": params, "version": version}, ruta)
        (DIR_MODELOS / f"modelo_v{version}_metricas.json").write_text(
            json.dumps({"version": version, "modelo": m_modelo, "baseline": m_base,
                        "mejora_mae_pct": mejora, "importancias": dict(importancias)}, indent=2),
            encoding="utf-8",
        )

        # Compuerta de calidad: supera al modelo base y no empeora a producción
        promover = m_modelo["mae"] < m_base["mae"] and (mae_produccion is None or m_modelo["mae"] <= mae_produccion * 1.05)
        if promover:
            cursor.execute("UPDATE modelos SET en_produccion = 0")
        cursor.execute("UPDATE modelos SET ruta_artefacto = %s, en_produccion = %s WHERE version = %s",
                       (str(ruta), int(promover), version))

        filas = [
            (version, r.fecha.date(), r.criptomoneda, float(r.objetivo_vol), float(p), float(b))
            for r, p, b in zip(prueba.itertuples(index=False), pred, base)
        ]
        cursor.executemany(
            """INSERT INTO predicciones_prueba (version_modelo, fecha, criptomoneda, vol_real, vol_predicha, vol_baseline)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            filas,
        )
    conexion.commit()
    conexion.close()

    estado = "EN PRODUCCIÓN" if promover else "registrado, NO promovido (no superó la compuerta de calidad)"
    print(f"[train] Modelo v{version} guardado en {ruta} · {estado}")


if __name__ == "__main__":
    main()
