"""Genera la copia de respaldo data/precios_diarios.csv a partir de MySQL.

Se ejecuta con:  docker compose run --rm exportar
El archivo se guarda en la carpeta data/ del proyecto y se sube al repositorio,
para que backfill.py lo use si CoinGecko no está disponible.
"""
from pathlib import Path

import pandas as pd

from db import conectar

SALIDA = Path(__file__).parent / "data" / "precios_diarios.csv"

if __name__ == "__main__":
    conexion = conectar()
    df = pd.read_sql(
        "SELECT fecha, criptomoneda, precio_usd, volumen_usd, market_cap_usd "
        "FROM precios_diarios ORDER BY criptomoneda, fecha",
        conexion,
    )
    conexion.close()
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA, index=False)
    print(f"[exportar] {len(df)} registros guardados en data/precios_diarios.csv "
          f"({df['fecha'].min()} a {df['fecha'].max()}).")
