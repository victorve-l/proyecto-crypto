"""Etapa de despliegue: API REST que sirve el modelo en producción.

Endpoints:
  GET /health                 Estado del servicio y versión del modelo cargado.
  GET /modelo                 Métricas de la versión en producción.
  GET /predict?moneda=bitcoin Predicción de la volatilidad de los próximos 7 días.

Cada predicción se guarda en la tabla `predicciones` para monitorearla.
Documentación interactiva: http://localhost:8000/docs
"""
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from db import conectar
from features import construir_variables, validar_datos

app = FastAPI(title="API de volatilidad de criptomonedas", version="1.0")
_cache = {"version": None, "artefacto": None}


def modelo_en_produccion():
    """Carga la versión marcada en producción (o la más reciente) y la guarda en memoria."""
    conexion = conectar()
    fila = pd.read_sql(
        """SELECT version, ruta_artefacto, mae, rmse, r2, mae_baseline, rmse_baseline, fecha_entrenamiento
           FROM modelos ORDER BY en_produccion DESC, version DESC LIMIT 1""",
        conexion,
    )
    conexion.close()
    if fila.empty:
        raise HTTPException(status_code=503, detail="Todavía no hay un modelo entrenado.")
    info = fila.iloc[0].to_dict()
    if _cache["version"] != info["version"]:
        ruta = Path(info["ruta_artefacto"])
        if not ruta.exists():
            raise HTTPException(status_code=503, detail=f"No se encontró el artefacto {ruta}.")
        _cache["artefacto"] = joblib.load(ruta)
        _cache["version"] = int(info["version"])
    return info, _cache["artefacto"]


@app.get("/health")
def health():
    try:
        info, _ = modelo_en_produccion()
        return {"estado": "ok", "version_modelo": int(info["version"])}
    except HTTPException as e:
        return {"estado": "sin_modelo", "detalle": e.detail}


@app.get("/modelo")
def modelo():
    info, _ = modelo_en_produccion()
    return {
        "version": int(info["version"]),
        "fecha_entrenamiento": str(info["fecha_entrenamiento"]),
        **{k: float(info[k]) for k in ("mae", "rmse", "r2", "mae_baseline", "rmse_baseline")},
    }


@app.get("/predict")
def predict(moneda: str = Query("bitcoin", description="bitcoin, ethereum o solana")):
    info, art = modelo_en_produccion()
    params = art["params"]
    monedas = params["datos"]["monedas"]
    if moneda not in monedas:
        raise HTTPException(status_code=400, detail=f"Moneda no soportada. Usa una de: {monedas}")
    ventanas = params["variables"]["ventanas_volatilidad"]
    horizonte = params["variables"]["horizonte_dias"]

    conexion = conectar()
    crudos = pd.read_sql(
        "SELECT fecha, criptomoneda, precio_usd, volumen_usd FROM precios_diarios "
        "WHERE criptomoneda = %s ORDER BY fecha DESC LIMIT 90",
        conexion, params=[moneda],
    )
    conexion.close()
    datos = construir_variables(validar_datos(crudos), ventanas, horizonte, monedas, con_objetivo=False)
    datos = datos.dropna(subset=art["variables"])
    if datos.empty:
        raise HTTPException(status_code=503, detail="No hay suficientes datos recientes para predecir.")

    ultima = datos.sort_values("fecha").iloc[[-1]]
    vol_predicha = float(art["modelo"].predict(ultima[art["variables"]])[0])
    vol_actual = float(ultima[f"vol_{horizonte}d"].iloc[0]) if f"vol_{horizonte}d" in ultima else float("nan")
    fecha_base = ultima["fecha"].iloc[0].date()

    # Se registra una predicción por moneda, fecha base y versión (evita duplicados si el dashboard refresca)
    conexion = conectar()
    with conexion.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM predicciones WHERE criptomoneda = %s AND fecha_base = %s AND version_modelo = %s",
            (moneda, fecha_base, int(info["version"])),
        )
        ya_registrada = cursor.fetchone()[0] > 0
    if not ya_registrada:
        with conexion.cursor() as cursor:
            cursor.execute(
                """INSERT INTO predicciones (fecha_solicitud, version_modelo, criptomoneda, fecha_base,
                       vol_predicha, vol_actual_7d) VALUES (%s, %s, %s, %s, %s, %s)""",
                (datetime.now(timezone.utc).replace(tzinfo=None), int(info["version"]), moneda,
                 fecha_base, vol_predicha, vol_actual),
            )
    conexion.commit()
    conexion.close()

    return {
        "moneda": moneda,
        "fecha_base": str(fecha_base),
        "horizonte_dias": horizonte,
        "volatilidad_predicha_pct": round(vol_predicha, 4),
        "volatilidad_ultimos_7d_pct": round(vol_actual, 4),
        "version_modelo": int(info["version"]),
    }
