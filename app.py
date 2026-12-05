import os
import dash
from dash import dcc, html, Input, Output
import mysql.connector
import pandas as pd
import plotly.graph_objects as go
import requests

# Conexión a MySQL
DB_HOST = os.getenv("DB_HOST", "mysql")
DB_USER = os.getenv("DB_USER", "dash_user")
DB_PASSWORD = os.environ["DB_PASSWORD"]  # Se define en .env; no hay contraseñas en el código
DB_NAME = os.getenv("DB_NAME", "agricultura")
API_URL = os.getenv("API_URL", "http://api:8000")

# 1. Importar la tipografía "Plus Jakarta Sans" y "Inter" directamente de Google Fonts
GOOGLE_FONTS = (
    "https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap"
)

app = dash.Dash(
    __name__,
    title="Crypto Monitor Pro",
    external_stylesheets=[GOOGLE_FONTS],
)
server = app.server

# Colores de identidad por moneda
CRYPTO_THEME = {
    "bitcoin": {"color": "#F7931A", "label": "Bitcoin (BTC)"},
    "ethereum": {"color": "#627EEA", "label": "Ethereum (ETH)"},
    "solana": {"color": "#14F195", "label": "Solana (SOL)"},
}

CARD_STYLE = {
    "maxWidth": "1100px",
    "margin": "20px auto 0 auto",
    "backgroundColor": "#161b22",
    "padding": "24px",
    "borderRadius": "14px",
    "border": "1px solid #30363d",
    "boxShadow": "0 8px 24px rgba(0,0,0,0.3)",
}


def stat_box(titulo, valor_id):
    return html.Div(
        style={"flex": "1", "minWidth": "200px", "backgroundColor": "#0d1117", "border": "1px solid #30363d",
               "borderRadius": "10px", "padding": "14px 16px"},
        children=[
            html.Div(titulo, style={"color": "#8b949e", "fontSize": "0.82rem", "fontWeight": "600"}),
            html.Div(id=valor_id, style={"fontSize": "1.45rem", "fontWeight": "700", "marginTop": "6px"}),
        ],
    )


app.layout = html.Div(
    style={
        "backgroundColor": "#0d1117",
        "minHeight": "100vh",
        # 2. Definir la nueva tipografía como regla global
        "fontFamily": "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif",
        "padding": "30px",
        "color": "#e6edf3",
    },
    children=[
        # Encabezado
        html.Div(
            style={"textAlign": "center", "marginBottom": "28px"},
            children=[
                html.H1(
                    "Monitor de Criptomonedas en Vivo",
                    style={
                        "margin": "0",
                        "fontWeight": "700",
                        "fontSize": "2.1rem",
                        "letterSpacing": "-0.5px",
                    },
                ),
                html.P(
                    "Arquitectura Desacoplada: Docker + CoinGecko + MySQL 8.4 + Dash",
                    style={
                        "color": "#8b949e",
                        "marginTop": "8px",
                        "fontSize": "0.95rem",
                        "fontWeight": "500",
                    },
                ),
            ],
        ),
        # Tarjeta de Filtros
        html.Div(
            style={
                "maxWidth": "850px",
                "margin": "0 auto 20px auto",
                "backgroundColor": "#161b22",
                "padding": "18px 24px",
                "borderRadius": "12px",
                "border": "1px solid #30363d",
                "boxShadow": "0 8px 24px rgba(0,0,0,0.25)",
            },
            children=[
                html.Label(
                    "Selecciona el activo:",
                    style={
                        "fontWeight": "600",
                        "fontSize": "0.9rem",
                        "display": "block",
                        "marginBottom": "8px",
                        "color": "#c9d1d9",
                    },
                ),
                dcc.Dropdown(
                    id="crypto-selector",
                    options=[
                        {"label": "Bitcoin (BTC)", "value": "bitcoin"},
                        {"label": "Ethereum (ETH)", "value": "ethereum"},
                        {"label": "Solana (SOL)", "value": "solana"},
                    ],
                    value="bitcoin",
                    clearable=False,
                    style={
                        "color": "#161b22",
                        "fontFamily": "'Plus Jakarta Sans', sans-serif",
                        "fontWeight": "500",
                    },
                ),
            ],
        ),
        # Tarjeta principal del Gráfico
        html.Div(
            style={
                "maxWidth": "1100px",
                "margin": "0 auto",
                "backgroundColor": "#161b22",
                "padding": "24px",
                "borderRadius": "14px",
                "border": "1px solid #30363d",
                "boxShadow": "0 8px 24px rgba(0,0,0,0.3)",
            },
            children=[
                dcc.Graph(id="crypto-graph", config={"displayModeBar": False}),
                html.Div(
                    id="stats-footer",
                    style={
                        "textAlign": "center",
                        "marginTop": "16px",
                        "fontSize": "0.92rem",
                        "fontWeight": "500",
                        "letterSpacing": "0.2px",
                        "color": "#8b949e",
                        "borderTop": "1px solid #21262d",
                        "paddingTop": "14px",
                    },
                ),
            ],
        ),
        # Sección del modelo de volatilidad (MLOps)
        html.Div(
            style=CARD_STYLE,
            children=[
                html.H2("Modelo de volatilidad (MLOps)", style={"margin": "0 0 4px 0", "fontSize": "1.3rem", "fontWeight": "700"}),
                html.P(
                    "Random Forest que predice la volatilidad de los próximos 7 días. Servido por la API (FastAPI) y monitoreado en MySQL.",
                    style={"color": "#8b949e", "margin": "0 0 16px 0", "fontSize": "0.9rem"},
                ),
                html.Div(
                    style={"display": "flex", "gap": "12px", "flexWrap": "wrap", "marginBottom": "16px"},
                    children=[
                        stat_box("Volatilidad predicha (próx. 7 días)", "kpi-prediccion"),
                        stat_box("Volatilidad últimos 7 días", "kpi-actual"),
                        stat_box("Modelo en producción", "kpi-version"),
                        stat_box("MAE prueba: modelo vs. base", "kpi-mae"),
                    ],
                ),
                dcc.Graph(id="model-graph", config={"displayModeBar": False}),
                html.Div(id="monitor-footer", style={"textAlign": "center", "marginTop": "12px", "fontSize": "0.88rem",
                                                     "color": "#8b949e", "borderTop": "1px solid #21262d", "paddingTop": "12px"}),
            ],
        ),
        dcc.Interval(id="model-interval", interval=60 * 1000, n_intervals=0),
        # Polling cada 10 segundos
        dcc.Interval(id="interval-component", interval=10 * 1000, n_intervals=0),
    ],
)


@app.callback(
    [Output("crypto-graph", "figure"), Output("stats-footer", "children")],
    [Input("crypto-selector", "value"), Input("interval-component", "n_intervals")],
)
def update_graph(selected_crypto, n):
    try:
        conn = mysql.connector.connect(
            host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME
        )
# 1. Traer los 500 registros MÁS RECIENTES (DESC)
        query = """
            SELECT fecha, precio_usd, volumen_24h, cambio_24h 
            FROM precios_crypto 
            WHERE criptomoneda = %s 
            ORDER BY fecha DESC 
            LIMIT 500
        """
        df = pd.read_sql(query, conn, params=[selected_crypto])
        conn.close()

        # 2. Reordenar de pasado a presente para que la gráfica avance hacia la derecha
        if not df.empty:
          df = df.sort_values("fecha").reset_index(drop=True)

          df["fecha"] = (pd.to_datetime(df["fecha"])
                         .dt.tz_localize("UTC")
                         .dt.tz_convert("America/Hermosillo")
          )
    except Exception:
        df = pd.DataFrame()

    if df.empty:
        fig = go.Figure()
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#161b22",
            plot_bgcolor="#161b22",
            font=dict(family="'Plus Jakarta Sans', sans-serif"),
            annotations=[
                {
                    "text": "Esperando lecturas de ingesta en la base de datos...",
                    "showarrow": False,
                    "font": {
                        "size": 15,
                        "color": "#8b949e",
                        "family": "'Plus Jakarta Sans', sans-serif",
                    },
                }
            ],
        )
        return fig, "Sin datos disponibles."

    theme = CRYPTO_THEME.get(selected_crypto, {"color": "#58a6ff", "label": selected_crypto})
    accent_color = theme["color"]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["fecha"],
            y=df["precio_usd"],
            mode="lines",
            line=dict(color=accent_color, width=2.5),
            fill="tozeroy",
            fillcolor=f"rgba({int(accent_color[1:3], 16)}, {int(accent_color[3:5], 16)}, {int(accent_color[5:7], 16)}, 0.08)",
            hovertemplate="<b>Hora:</b> %{x|%H:%M:%S}<br><b>Precio:</b> $%{y:,.2f} USD<extra></extra>",
        )
    )

    # 3. Aplicar la misma fuente a los títulos y ejes del gráfico Plotly
    fig.update_layout(
        template="plotly_dark",
        font=dict(family="'Plus Jakarta Sans', sans-serif", color="#c9d1d9"),
        paper_bgcolor="#161b22",
        plot_bgcolor="#161b22",
        margin=dict(l=40, r=30, t=35, b=40),
        title=dict(
            text=f"Histórico de Cotización: {theme['label']}",
            font=dict(size=17, color="#f0f6fc", family="'Plus Jakarta Sans', sans-serif"),
        ),
        xaxis=dict(
            gridcolor="#21262d",
            linecolor="#30363d",
            showgrid=True,
            tickfont=dict(family="'Plus Jakarta Sans', sans-serif", size=11),
        ),
        yaxis=dict(
            gridcolor="#21262d",
            linecolor="#30363d",
            showgrid=True,
            tickformat="$,.2f",
            tickfont=dict(family="'Plus Jakarta Sans', sans-serif", size=11),
        ),
    )

    precio_actual = df["precio_usd"].iloc[-1]
    ultima_fecha = pd.to_datetime(df["fecha"].iloc[-1]).strftime("%H:%M:%S")
    total_registros = len(df)

    footer_text = (
        f"Última consulta: {ultima_fecha}  •  "
        f"Precio Spot: ${precio_actual:,.2f} USD  •  "
        f"Muestras registradas: {total_registros}"
    )

    return fig, footer_text


@app.callback(
    [Output("kpi-prediccion", "children"), Output("kpi-actual", "children"), Output("kpi-version", "children"),
     Output("kpi-mae", "children"), Output("model-graph", "figure"), Output("monitor-footer", "children")],
    [Input("crypto-selector", "value"), Input("model-interval", "n_intervals")],
)
def update_model(selected_crypto, n):
    theme = CRYPTO_THEME.get(selected_crypto, {"color": "#58a6ff", "label": selected_crypto})
    fig = go.Figure()
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="#161b22", plot_bgcolor="#161b22",
        font=dict(family="'Plus Jakarta Sans', sans-serif", color="#c9d1d9"),
        margin=dict(l=40, r=30, t=45, b=40), legend=dict(orientation="h", y=-0.15),
        title=dict(text=f"Evaluación en datos de prueba: {theme['label']}", font=dict(size=16, color="#f0f6fc")),
        xaxis=dict(gridcolor="#21262d"), yaxis=dict(gridcolor="#21262d", title="Volatilidad diaria (%)"),
    )

    # 1. Predicción en vivo desde la API
    try:
        r = requests.get(f"{API_URL}/predict", params={"moneda": selected_crypto}, timeout=10)
        r.raise_for_status()
        p = r.json()
        kpi_pred = f"{p['volatilidad_predicha_pct']:.2f} %"
        kpi_actual = f"{p['volatilidad_ultimos_7d_pct']:.2f} %"
    except Exception:
        kpi_pred, kpi_actual = "API no disponible", "—"

    # 2. Métricas del modelo y evaluación en el conjunto de prueba (MySQL)
    kpi_version, kpi_mae, footer = "—", "—", "Sin modelo registrado todavía."
    try:
        conn = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME)
        modelo = pd.read_sql(
            "SELECT version, mae, mae_baseline, fecha_entrenamiento FROM modelos "
            "ORDER BY en_produccion DESC, version DESC LIMIT 1", conn)
        if not modelo.empty:
            m = modelo.iloc[0]
            version = int(m["version"])
            mejora = (1 - m["mae"] / m["mae_baseline"]) * 100
            kpi_version = f"v{version}"
            kpi_mae = f"{m['mae']:.2f} vs {m['mae_baseline']:.2f} ({mejora:+.0f} %)"
            prueba = pd.read_sql(
                "SELECT fecha, vol_real, vol_predicha, vol_baseline FROM predicciones_prueba "
                "WHERE version_modelo = %s AND criptomoneda = %s ORDER BY fecha", conn, params=[version, selected_crypto])
            fig.add_trace(go.Scatter(x=prueba["fecha"], y=prueba["vol_real"], name="Real", line=dict(color="#f0f6fc", width=2)))
            fig.add_trace(go.Scatter(x=prueba["fecha"], y=prueba["vol_predicha"], name="Modelo (Random Forest)",
                                     line=dict(color=theme["color"], width=2.5)))
            fig.add_trace(go.Scatter(x=prueba["fecha"], y=prueba["vol_baseline"], name="Modelo base (últimos 7 días)",
                                     line=dict(color="#8b949e", width=1.5, dash="dot")))
            monitoreo = pd.read_sql(
                "SELECT COUNT(*) AS total, SUM(vol_real IS NOT NULL) AS evaluadas, "
                "AVG(ABS(vol_real - vol_predicha)) AS mae_prod FROM predicciones", conn)
            t = monitoreo.iloc[0]
            evaluadas = int(t["evaluadas"] or 0)
            mae_prod = f"{t['mae_prod']:.2f}" if evaluadas else "pendiente (se evalúan 7 días después)"
            footer = (f"Entrenado: {pd.to_datetime(m['fecha_entrenamiento']):%Y-%m-%d %H:%M} UTC  •  "
                      f"Predicciones servidas: {int(t['total'] or 0)}  •  Evaluadas: {evaluadas}  •  MAE en producción: {mae_prod}")
        conn.close()
    except Exception as e:
        footer = f"No se pudo leer el registro de modelos: {e}"

    return kpi_pred, kpi_actual, kpi_version, kpi_mae, fig, footer


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=8050)