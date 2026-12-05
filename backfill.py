"""Etapa de obtención de datos: descarga el histórico diario de CoinGecko.

Hace una llamada por moneda a /coins/{id}/market_chart y guarda los precios en
la tabla `precios_diarios`. Es idempotente: se puede ejecutar las veces que sea
necesario sin duplicar registros (INSERT ... ON DUPLICATE KEY UPDATE).

Además completa la columna `vol_real` de las predicciones de la API que ya
cumplieron su horizonte (monitoreo del modelo en producción).
"""
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
import yaml

from db import asegurar_esquema, conectar

API_BASE = "https://api.coingecko.com/api/v3"


def cargar_params():
    with open("params.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def descargar_moneda(moneda: str, dias: int) -> pd.DataFrame:
    headers = {"User-Agent": "proyecto-crypto-mlops/1.0"}
    api_key = os.environ.get("COINGECKO_API_KEY")
    if api_key:
        headers["x-cg-demo-api-key"] = api_key
    url = f"{API_BASE}/coins/{moneda}/market_chart"
    params = {"vs_currency": "usd", "days": dias, "interval": "daily"}

    for intento in range(1, 4):
        res = requests.get(url, params=params, headers=headers, timeout=30)
        if res.status_code == 429:  # Límite de llamadas: esperar y reintentar
            espera = 20 * intento
            print(f"[backfill] {moneda}: límite de la API, reintento en {espera} s...")
            time.sleep(espera)
            continue
        res.raise_for_status()
        break
    else:
        raise RuntimeError(f"No se pudo descargar {moneda} después de 3 intentos.")

    datos = res.json()
    precios = pd.DataFrame(datos["prices"], columns=["ts", "precio_usd"])
    volumenes = pd.DataFrame(datos["total_volumes"], columns=["ts", "volumen_usd"])
    caps = pd.DataFrame(datos.get("market_caps", []), columns=["ts", "market_cap_usd"])

    df = precios.merge(volumenes, on="ts").merge(caps, on="ts", how="left")
    df["fecha"] = pd.to_datetime(df["ts"], unit="ms", utc=True).dt.date
    df["criptomoneda"] = moneda
    # El último punto de CoinGecko es el precio "de ahora"; nos quedamos con uno por día
    df = df.drop_duplicates(subset=["fecha"], keep="last")
    return df[["fecha", "criptomoneda", "precio_usd", "volumen_usd", "market_cap_usd"]]


def guardar(df: pd.DataFrame) -> int:
    sql = """
        INSERT INTO precios_diarios (fecha, criptomoneda, precio_usd, volumen_usd, market_cap_usd)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE precio_usd = VALUES(precio_usd),
                                volumen_usd = VALUES(volumen_usd),
                                market_cap_usd = VALUES(market_cap_usd)
    """
    filas = [
        (r.fecha, r.criptomoneda, float(r.precio_usd), float(r.volumen_usd),
         None if pd.isna(r.market_cap_usd) else float(r.market_cap_usd))
        for r in df.itertuples(index=False)
    ]
    conexion = conectar()
    with conexion.cursor() as cursor:
        cursor.executemany(sql, filas)
    conexion.commit()
    conexion.close()
    return len(filas)


def actualizar_vol_real(horizonte: int):
    """Monitoreo: calcula la volatilidad real de predicciones que ya maduraron."""
    conexion = conectar()
    pendientes = pd.read_sql(
        "SELECT id, criptomoneda, fecha_base FROM predicciones WHERE vol_real IS NULL", conexion
    )
    if pendientes.empty:
        conexion.close()
        return 0
    precios = pd.read_sql("SELECT fecha, criptomoneda, precio_usd FROM precios_diarios", conexion)
    precios["fecha"] = pd.to_datetime(precios["fecha"])
    actualizadas = 0
    with conexion.cursor() as cursor:
        for p in pendientes.itertuples(index=False):
            g = precios[precios["criptomoneda"] == p.criptomoneda].set_index("fecha")["precio_usd"].sort_index()
            base = pd.Timestamp(p.fecha_base)
            ventana = g[(g.index >= base) & (g.index <= base + pd.Timedelta(days=horizonte))]
            if len(ventana) < horizonte + 1:
                continue  # Todavía no pasan los 7 días
            ret = np.log(ventana / ventana.shift(1)).dropna() * 100
            vol = float(ret.iloc[:horizonte].std(ddof=1))
            cursor.execute("UPDATE predicciones SET vol_real = %s WHERE id = %s", (vol, p.id))
            actualizadas += 1
    conexion.commit()
    conexion.close()
    return actualizadas


def main():
    params = cargar_params()
    asegurar_esquema()
    total, errores = 0, []
    for moneda in params["datos"]["monedas"]:
        try:
            df = descargar_moneda(moneda, params["datos"]["dias_historico"])
            n = guardar(df)
            total += n
            print(f"[backfill] {moneda}: {n} días guardados ({df['fecha'].min()} a {df['fecha'].max()}).")
        except Exception as e:
            errores.append(moneda)
            print(f"[backfill] Error al descargar {moneda}: {e}")
        time.sleep(params["datos"]["pausa_entre_llamadas_s"])

    maduras = actualizar_vol_real(params["variables"]["horizonte_dias"])
    print(f"[backfill] Predicciones de la API evaluadas con su valor real: {maduras}")

    # Si la API falló pero ya hay datos de una ejecución anterior, se puede continuar
    conexion = conectar()
    with conexion.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM precios_diarios")
        existentes = cursor.fetchone()[0]
    conexion.close()
    print(f"[backfill] {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC · registros en precios_diarios: {existentes}")
    if existentes == 0:
        print("[backfill] No hay datos para entrenar. Revisa tu conexión a internet "
              "(algunas redes institucionales bloquean CoinGecko con error 403).")
        sys.exit(1)


if __name__ == "__main__":
    main()
