"""Pruebas automáticas del pipeline (se ejecutan en GitHub Actions en cada push)."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from features import construir_variables, nombres_variables, validar_datos
from train import metricas, separar_por_fecha

MONEDAS = ["bitcoin", "ethereum", "solana"]
VENTANAS = [7, 14, 30]
HORIZONTE = 7


def datos_simulados(dias=200, semilla=0):
    rng = np.random.default_rng(semilla)
    filas = []
    for i, moneda in enumerate(MONEDAS):
        precio = 100.0 * (i + 1)
        for d in pd.date_range("2025-01-01", periods=dias, freq="D"):
            precio *= float(np.exp(rng.normal(0, 0.03)))
            filas.append({"fecha": d, "criptomoneda": moneda, "precio_usd": precio,
                          "volumen_usd": float(rng.uniform(1e6, 2e6))})
    return pd.DataFrame(filas)


def test_validacion_elimina_duplicados_y_nulos():
    df = datos_simulados(40)
    sucio = pd.concat([df, df.head(5), pd.DataFrame([{"fecha": "2025-01-01", "criptomoneda": "bitcoin",
                                                      "precio_usd": None, "volumen_usd": 1.0}])])
    limpio = validar_datos(sucio)
    assert len(limpio) == len(df)
    assert not limpio.duplicated(["fecha", "criptomoneda"]).any()


def test_variables_y_objetivo_sin_fuga_de_informacion():
    datos = construir_variables(validar_datos(datos_simulados()), VENTANAS, HORIZONTE, MONEDAS)
    columnas = nombres_variables(VENTANAS, MONEDAS)
    assert set(columnas) <= set(datos.columns)
    g = datos[datos["criptomoneda"] == "bitcoin"].reset_index(drop=True)
    # El objetivo en t debe ser la volatilidad de t+1..t+7 (usa solo rendimientos futuros)
    t = 50
    esperado = g["ret_1d"].iloc[t + 1:t + 1 + HORIZONTE].std(ddof=1)
    assert np.isclose(g["objetivo_vol"].iloc[t], esperado)
    # Los últimos 7 días no tienen objetivo (aún no ocurre el futuro)
    assert g["objetivo_vol"].tail(HORIZONTE).isna().all()


def test_separacion_temporal_y_entrenamiento():
    datos = construir_variables(validar_datos(datos_simulados()), VENTANAS, HORIZONTE, MONEDAS)
    columnas = nombres_variables(VENTANAS, MONEDAS)
    datos = datos.dropna(subset=columnas + ["objetivo_vol"])
    entrenamiento, prueba, corte = separar_por_fecha(datos, 0.2)
    assert entrenamiento["fecha"].max() < prueba["fecha"].min()
    modelo = RandomForestRegressor(n_estimators=20, random_state=42).fit(entrenamiento[columnas], entrenamiento["objetivo_vol"])
    m = metricas(prueba["objetivo_vol"], modelo.predict(prueba[columnas]))
    assert m["mae"] > 0 and np.isfinite(m["rmse"])
