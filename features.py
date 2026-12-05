"""Ingeniería de variables y validación de datos para el modelo de volatilidad.

Se usa igual en el entrenamiento (train.py) y en la API (api.py), para que el
modelo reciba en producción exactamente las mismas variables con que se entrenó.
"""
import numpy as np
import pandas as pd


def validar_datos(df: pd.DataFrame) -> pd.DataFrame:
    """Revisa y limpia los precios diarios. Devuelve un DataFrame ordenado."""
    columnas = {"fecha", "criptomoneda", "precio_usd", "volumen_usd"}
    faltantes = columnas - set(df.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas en los datos: {faltantes}")

    df = df.copy()
    df["fecha"] = pd.to_datetime(df["fecha"])
    antes = len(df)
    df = df.drop_duplicates(subset=["fecha", "criptomoneda"])
    df = df.dropna(subset=["precio_usd", "volumen_usd"])
    df = df[(df["precio_usd"] > 0) & (df["volumen_usd"] >= 0)]
    eliminados = antes - len(df)
    if eliminados:
        print(f"[validación] Se eliminaron {eliminados} filas duplicadas, nulas o inválidas.")
    return df.sort_values(["criptomoneda", "fecha"]).reset_index(drop=True)


def nombres_variables(ventanas, monedas):
    nombres = ["ret_1d", "abs_ret_1d", "ret_7d", "volumen_rel_30d"]
    nombres += [f"vol_{v}d" for v in ventanas]
    nombres += [f"moneda_{m}" for m in monedas]
    return nombres


def construir_variables(df: pd.DataFrame, ventanas, horizonte, monedas, con_objetivo=True):
    """Calcula variables a partir de los precios diarios.

    - Rendimientos logarítmicos diarios y su volatilidad en varias ventanas.
    - Volumen relativo a su promedio de 30 días.
    - Codificación one-hot de la moneda (un solo modelo para las tres).
    - Objetivo: desviación estándar (en %) de los rendimientos de los
      próximos `horizonte` días.
    """
    partes = []
    for moneda, g in df.groupby("criptomoneda"):
        g = g.sort_values("fecha").copy()
        ret = np.log(g["precio_usd"] / g["precio_usd"].shift(1)) * 100
        g["ret_1d"] = ret
        g["abs_ret_1d"] = ret.abs()
        g["ret_7d"] = ret.rolling(7).sum()
        g["volumen_rel_30d"] = np.log(g["volumen_usd"] / g["volumen_usd"].rolling(30).mean())
        for v in ventanas:
            g[f"vol_{v}d"] = ret.rolling(v).std()
        if con_objetivo:
            # Volatilidad futura: rendimientos de t+1 a t+horizonte
            futuros = pd.concat([ret.shift(-k) for k in range(1, horizonte + 1)], axis=1)
            g["objetivo_vol"] = futuros.std(axis=1, ddof=1)
            g.loc[futuros.isna().any(axis=1), "objetivo_vol"] = np.nan
        for m in monedas:
            g[f"moneda_{m}"] = int(moneda == m)
        partes.append(g)

    datos = pd.concat(partes, ignore_index=True)
    datos = datos.replace([np.inf, -np.inf], np.nan)
    return datos
