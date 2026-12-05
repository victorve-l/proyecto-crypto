# Evidencias de las etapas de MLOps y del modelo desplegado

Capturas tomadas al ejecutar el proyecto desde cero (`docker compose down -v` y `docker compose up -d --build`) el 4 de diciembre de 2026. Las imágenes están en [`docs/evidencias/`](docs/evidencias/).

**Documentos en LaTeX (PDF):** [Evidencias de la aplicación de las etapas de MLOps](docs/latex/evidencias_mlops.pdf) y [Evidencias del funcionamiento del modelo desplegado](docs/latex/evidencias_modelo_desplegado.pdf). Su código fuente está en [`docs/latex/`](docs/latex/) y se compila con `xelatex`.

**Artículo en Medium:** [Predicción de volatilidad de criptomonedas con Random Forest, FastAPI y Docker](https://medium.com/@8772victorandre/predicci%C3%B3n-de-volatilidad-de-criptomonedas-con-random-forest-fastapi-y-docker-b30511e19173)

## Resumen

| Etapa de MLOps | Evidencia |
|---|---|
| Obtención de datos | [1. Logs de backfill](#1-obtención-de-datos-entrenamiento-y-evaluación) |
| Validación, entrenamiento y evaluación | [1. Logs de train](#1-obtención-de-datos-entrenamiento-y-evaluación) y [Resultados](#resultados) |
| Versionado y registro del modelo | [2. Tabla `modelos` en MySQL](#2-versionado-y-registro-del-modelo) |
| Despliegue | [3. Respuesta de la API](#3-despliegue-api-de-predicción) |
| Monitoreo | [4. Sección del modelo en el dashboard](#4-monitoreo-dashboard) |
| Automatización e integración continua | [5. GitHub Actions](#5-automatización-e-integración-continua) |
| Reproducibilidad y contenerización | [6. Servicios activos](#6-reproducibilidad-servicios-en-ejecución) y [Arquitectura](#arquitectura) |

## Arquitectura

Siete servicios orquestados con Docker Compose. `backfill` y `train` se ejecutan una vez y terminan; los demás permanecen activos.

![Diagrama de arquitectura](docs/evidencias/diagrama_arquitectura.png)

## 1. Obtención de datos, entrenamiento y evaluación

`docker compose logs backfill train`: se descargan 365 días por moneda (1,095 registros), se entrena el Random Forest con separación temporal (786 observaciones de entrenamiento y 198 de prueba), se compara con el modelo base y la versión 1 pasa a producción.

![Logs de backfill y train](docs/evidencias/captura1_logs_backfill_train.png)

## Resultados

Métricas en el periodo de prueba. El Random Forest reduce el MAE en 13.2 % frente al modelo base.

![Tabla de resultados](docs/evidencias/tabla_resultados.png)

## 2. Versionado y registro del modelo

`SELECT version, fecha_entrenamiento, mae, mae_baseline, en_produccion FROM modelos;`: cada entrenamiento queda registrado con sus métricas. La versión 1 supera al modelo base (MAE 1.011 contra 1.165) y está en producción (`en_produccion = 1`).

![Tabla modelos en MySQL](docs/evidencias/captura5_mysql_modelos.png)

Después de un reentrenamiento (`docker compose run --rm train`), la versión 2 obtuvo un MAE de 1.002 frente a 1.156 del modelo base, superó a la versión 1 y la compuerta de calidad la promovió a producción. La versión 1 queda en el historial con `en_produccion = 0`.

![Registro tras el reentrenamiento](docs/evidencias/versionado_modelos_v2.png)

## 3. Despliegue: API de predicción

`GET /predict?moneda=bitcoin` desde la documentación interactiva de FastAPI (`http://localhost:8000/docs`). La API responde con código 200 y una volatilidad esperada de 5.38 % para los próximos 7 días, usando la versión 1 del modelo.

![Respuesta de la API](docs/evidencias/captura4_api_predict.png)

`GET /health` confirma que el servicio está activo y qué versión del modelo tiene cargada:

![Respuesta de /health](docs/evidencias/despliegue_health.png)

La API responde igual para las demás monedas (`GET /predict?moneda=solana`):

![Predicción para Solana](docs/evidencias/despliegue_predict_solana.png)

Registros del servicio (`docker compose logs api`): todas las solicitudes se respondieron con `200 OK`.

![Registros de la API](docs/evidencias/despliegue_logs_api.png)

## 4. Monitoreo: dashboard

Sección "Modelo de volatilidad (MLOps)" en `http://localhost:8050`: predicción en vivo obtenida de la API, versión en producción, comparación del MAE contra el modelo base, gráfica de valor real contra modelo contra modelo base en el periodo de prueba, y contador de predicciones servidas y evaluadas.

![Dashboard con la sección del modelo](docs/evidencias/captura3_dashboard_modelo.png)

Tabla `predicciones`: cada predicción servida queda registrada; `vol_real` se completa cuando transcurren los 7 días del horizonte.

![Tabla predicciones](docs/evidencias/monitoreo_predicciones.png)

## 5. Automatización e integración continua

GitHub Actions ejecuta las pruebas automáticas (`pytest`) y construye la imagen de Docker en cada push; las seis ejecuciones se completaron con éxito. El reentrenamiento diario lo realiza el servicio `programador`.

![GitHub Actions](docs/evidencias/captura6_github_actions.png)

## 6. Reproducibilidad: servicios en ejecución

`docker compose ps` después de `docker compose up -d --build`: los servicios permanentes están activos y MySQL está *healthy*.

![docker compose ps](docs/evidencias/captura2_docker_compose_ps.png)
