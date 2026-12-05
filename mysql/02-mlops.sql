USE agricultura;

-- Precios diarios históricos (un registro por moneda y día), cargados por backfill.py
CREATE TABLE IF NOT EXISTS precios_diarios (
    fecha DATE NOT NULL,
    criptomoneda VARCHAR(50) NOT NULL,
    precio_usd DOUBLE NOT NULL,
    volumen_usd DOUBLE NOT NULL,
    market_cap_usd DOUBLE NULL,
    PRIMARY KEY (fecha, criptomoneda),
    INDEX idx_pd_crypto (criptomoneda)
);

-- Registro de modelos: cada entrenamiento genera una versión con sus métricas
CREATE TABLE IF NOT EXISTS modelos (
    version INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    fecha_entrenamiento DATETIME NOT NULL,
    algoritmo VARCHAR(80) NOT NULL,
    parametros JSON NOT NULL,
    variables JSON NOT NULL,
    n_entrenamiento INT NOT NULL,
    n_prueba INT NOT NULL,
    fecha_corte DATE NOT NULL,
    mae DOUBLE NOT NULL,
    rmse DOUBLE NOT NULL,
    r2 DOUBLE NOT NULL,
    mae_baseline DOUBLE NOT NULL,
    rmse_baseline DOUBLE NOT NULL,
    ruta_artefacto VARCHAR(255) NOT NULL,
    en_produccion TINYINT(1) NOT NULL DEFAULT 0
);

-- Predicciones del conjunto de prueba (evaluación fuera de muestra de cada versión)
CREATE TABLE IF NOT EXISTS predicciones_prueba (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version_modelo INT UNSIGNED NOT NULL,
    fecha DATE NOT NULL,
    criptomoneda VARCHAR(50) NOT NULL,
    vol_real DOUBLE NOT NULL,
    vol_predicha DOUBLE NOT NULL,
    vol_baseline DOUBLE NOT NULL,
    INDEX idx_pp_version (version_modelo, criptomoneda),
    FOREIGN KEY (version_modelo) REFERENCES modelos(version)
);

-- Predicciones servidas por la API (monitoreo en producción)
CREATE TABLE IF NOT EXISTS predicciones (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    fecha_solicitud DATETIME NOT NULL,
    version_modelo INT UNSIGNED NOT NULL,
    criptomoneda VARCHAR(50) NOT NULL,
    fecha_base DATE NOT NULL,
    vol_predicha DOUBLE NOT NULL,
    vol_actual_7d DOUBLE NOT NULL,
    vol_real DOUBLE NULL,          -- Se llena cuando ya pasaron los 7 días
    INDEX idx_pred_crypto (criptomoneda, fecha_base),
    FOREIGN KEY (version_modelo) REFERENCES modelos(version)
);
