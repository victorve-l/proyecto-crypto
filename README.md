# Predicción de volatilidad de criptomonedas con Random Forest, FastAPI y Docker

**Autor:** Víctor De la Torre · Maestría en Ciencia de Datos, Universidad de Sonora
**Materia:** Ciencia de Datos y sus Metodologías · Proyecto final

📝 **Artículo en Medium:** [Predicción de volatilidad de criptomonedas con Random Forest, FastAPI y Docker](https://medium.com/@8772victorandre/predicci%C3%B3n-de-volatilidad-de-criptomonedas-con-random-forest-fastapi-y-docker-b30511e19173)

---

## 1. Problema

Las criptomonedas son activos muy volátiles: su precio puede moverse más de 5 % en un día. Para medir el riesgo de una inversión no basta con saber el precio actual; importa cuánto se espera que se mueva en los próximos días.

Este proyecto predice la volatilidad de los próximos 7 días (desviación estándar de los rendimientos diarios, en %) de Bitcoin, Ethereum y Solana, y lo hace como una solución completa de MLOps: obtención automática de datos, entrenamiento reproducible, registro de versiones del modelo, despliegue en una API, monitoreo y reentrenamiento automático, todo contenerizado con Docker.

Parte de un prototipo previo (monitoreo de precios en vivo con Dash + MySQL), que se conserva y se amplía.

## 2. Arquitectura

```mermaid
flowchart LR
    CG["CoinGecko API"] -->|"1 año de precios diarios"| BF["backfill<br/>(obtención de datos)"]
    CG -->|"precio en vivo cada 60 s"| ING["ingesta"]
    BF --> DB[("MySQL 8.4")]
    ING --> DB
    DB --> TR["train<br/>(entrenamiento, evaluación<br/>y registro)"]
    TR -->|"modelo_vN.joblib"| VOL[("volumen<br/>model_store")]
    TR -->|"métricas y versión"| DB
    VOL --> API["api (FastAPI)<br/>/predict"]
    API -->|"registra predicciones"| DB
    API --> DASH["dash<br/>localhost:8050"]
    DB --> DASH
    PRG["programador<br/>(cada 24 h)"] -.->|"backfill + train"| TR
```

| Servicio | Función | Se ejecuta |
|---|---|---|
| `mysql` | Base de datos: precios, registro de modelos y predicciones | Siempre |
| `backfill` | Descarga 1 año de precios diarios (3 llamadas a la API) | Una vez al arrancar |
| `train` | Valida datos, crea variables, entrena, evalúa y registra el modelo | Una vez al arrancar |
| `api` | Sirve el modelo en producción (FastAPI, puerto 8000) | Siempre |
| `dash` | Dashboard con precios en vivo, predicción y monitoreo (puerto 8050) | Siempre |
| `ingesta` | Precio en vivo cada 60 s (prototipo original) | Siempre |
| `programador` | Reentrena automáticamente cada 24 h | Siempre |

## 3. Cómo reproducirlo

**Requisitos:** [Git](https://git-scm.com/) y [Docker Desktop](https://www.docker.com/products/docker-desktop/). No necesitas Python ni MySQL instalados.

```bash
# 1. Clonar
git clone https://github.com/victorve-l/proyecto-crypto.git
cd proyecto-crypto

# 2. Crear el archivo de variables de entorno (y cambiar las contraseñas si quieres)
cp .env.example .env            # Windows PowerShell: Copy-Item .env.example .env

# 3. Construir y levantar todo
docker compose up -d --build
```

La primera vez tarda unos minutos: construye la imagen, descarga el histórico y entrena el modelo. Para seguir el avance:

```bash
docker compose logs -f backfill train
```

Cuando `train` termine, abre:

- **Dashboard:** http://localhost:8050
- **API (documentación interactiva):** http://localhost:8000/docs
- **Predicción directa:** http://localhost:8000/predict?moneda=bitcoin

> **Nota de red:** algunas redes institucionales bloquean CoinGecko (error 403). Si `backfill` falla, usa otra red. Opcionalmente puedes poner una clave gratuita de CoinGecko en `COINGECKO_API_KEY` dentro de `.env`.

### Comandos útiles

```bash
docker compose ps                                  # Estado de los servicios
docker compose run --rm backfill                   # Actualizar los datos
docker compose run --rm train                      # Reentrenar (genera una nueva versión)
docker compose logs train                          # Métricas del último entrenamiento
docker compose exec mysql mysql -u dash_user -p agricultura   # Consultar MySQL (contraseña: la de tu .env)
docker compose down                                # Apagar (conserva datos y modelos)
docker compose down -v                             # Apagar y borrar todo para empezar de cero
```

## 4. Etapas de MLOps y dónde se implementa cada una

| Etapa | Implementación | Evidencia |
|---|---|---|
| 1. Definición del problema | Predecir la volatilidad de 7 días (regresión) y compararla con un modelo base | Esta sección y el artículo |
| 2. Obtención de datos | [`backfill.py`](backfill.py): descarga idempotente desde `/coins/{id}/market_chart` | Tabla `precios_diarios`, `docker compose logs backfill` |
| 3. Validación y preparación | [`features.py`](features.py): elimina duplicados, nulos y precios inválidos; calcula rendimientos, volatilidad de 7/14/30 días, momentum y volumen relativo | Pruebas en [`tests/`](tests/test_pipeline.py) |
| 4. Entrenamiento | [`train.py`](train.py): Random Forest con separación temporal (el último 20 % de las fechas es prueba, para no usar el futuro) | `docker compose logs train` |
| 5. Evaluación | MAE, RMSE y R² contra el modelo base de persistencia (volatilidad futura = volatilidad de los últimos 7 días) | Tabla `predicciones_prueba` y gráfica del dashboard |
| 6. Versionado y registro | Cada entrenamiento guarda `modelo_vN.joblib` + métricas y se registra en la tabla `modelos`. Compuerta de calidad: solo pasa a producción si supera al modelo base y no empeora a la versión actual | `SELECT * FROM modelos;` |
| 7. Configuración reproducible | [`params.yaml`](params.yaml) (datos, variables e hiperparámetros), semilla fija, dependencias con versiones acotadas | `requirements.txt`, `params.yaml` |
| 8. Despliegue | [`api.py`](api.py): FastAPI con `/health`, `/modelo` y `/predict` | http://localhost:8000/docs |
| 9. Monitoreo | Cada predicción se guarda en `predicciones`; 7 días después `backfill` completa el valor real y el dashboard muestra el MAE en producción | Sección "Modelo" del dashboard |
| 10. Automatización | [`programador.py`](programador.py) reentrena cada 24 h; [GitHub Actions](.github/workflows/ci.yml) ejecuta pruebas y construye la imagen en cada push | Pestaña *Actions* del repositorio |

## 5. Base de datos

Base `agricultura` en MySQL 8.4 (nombre heredado del prototipo base del curso). Esquemas en [`mysql/01-init.sql`](mysql/01-init.sql) y [`mysql/02-mlops.sql`](mysql/02-mlops.sql).

| Tabla | Contenido |
|---|---|
| `precios_crypto` | Precios en vivo cada 60 s (prototipo original) |
| `precios_diarios` | Histórico diario: fecha, moneda, precio, volumen, capitalización (llave primaria compuesta) |
| `modelos` | Registro de versiones: fecha, algoritmo, hiperparámetros, métricas, ruta del artefacto, `en_produccion` |
| `predicciones_prueba` | Predicciones de cada versión en el conjunto de prueba (real, modelo y modelo base) |
| `predicciones` | Predicciones servidas por la API y su valor real cuando madura (monitoreo) |

Consultas de ejemplo:

```sql
-- Historial de versiones del modelo y su mejora frente al modelo base
SELECT version, fecha_entrenamiento, ROUND(mae, 3) AS mae, ROUND(mae_baseline, 3) AS mae_base,
       ROUND((1 - mae / mae_baseline) * 100, 1) AS mejora_pct, en_produccion
FROM modelos ORDER BY version;

-- Error del modelo en producción por moneda
SELECT criptomoneda, COUNT(*) AS evaluadas, ROUND(AVG(ABS(vol_real - vol_predicha)), 3) AS mae
FROM predicciones WHERE vol_real IS NOT NULL GROUP BY criptomoneda;
```

## 6. Estructura del repositorio

```
├── backfill.py          # Obtención de datos históricos
├── features.py          # Validación y variables (compartido por train y api)
├── train.py             # Entrenamiento, evaluación, versionado y registro
├── api.py               # API de predicción (FastAPI)
├── programador.py       # Reentrenamiento automático
├── app.py               # Dashboard (Dash)
├── ingesta.py           # Precios en vivo (prototipo original)
├── db.py                # Conexión a MySQL
├── params.yaml          # Configuración del pipeline
├── mysql/               # Esquemas SQL
├── tests/               # Pruebas automáticas (pytest)
├── .github/workflows/   # Integración continua
├── Dockerfile
├── compose.yaml
├── requirements.txt
└── .env.example         # Plantilla de variables (el .env real no se sube)
```

## 7. Seguridad

Las contraseñas solo existen en el archivo `.env`, que está en `.gitignore`. El código las lee de variables de entorno y no contiene credenciales. Los puertos se publican solo en `127.0.0.1`.
