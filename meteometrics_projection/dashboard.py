from io import BytesIO

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from app import load_weather_data


NUMERIC_COLUMNS = [
    "year",
    "month",
    "max",
    "monthly_avg_max",
    "max_temp_difference",
]
DATA_TYPE_COLORS = {"real": "#1f77b4", "estimado": "#ff7f0e"}


@st.cache_data(ttl=3600)
def get_dashboard_data() -> pd.DataFrame:
    data = load_weather_data()
    data[NUMERIC_COLUMNS] = data[NUMERIC_COLUMNS].apply(
        pd.to_numeric, errors="coerce"
    )
    data[NUMERIC_COLUMNS] = data[NUMERIC_COLUMNS].mask(
        data[NUMERIC_COLUMNS].eq(-999.0), np.nan
    )
    return data


st.set_page_config(page_title="Temperaturas máximas", layout="wide")
st.title("Temperaturas máximas mensuales")
st.caption("Se muestran los registros reales y los estimados.")

try:
    df = get_dashboard_data()
except (
    OSError,
    KeyError,
    TypeError,
    ValueError,
    requests.exceptions.RequestException,
) as error:
    st.error(f"No se pudieron cargar los datos meteorológicos: {error}")
    st.stop()

if df.empty:
    st.error("No hay datos meteorológicos para mostrar.")
    st.stop()

cities = sorted(df["city_name"].dropna().unique().tolist())
selected_city = st.selectbox("Ciudad", cities)
city_data = df.loc[df["city_name"].eq(selected_city)].copy()
city_data["date"] = pd.to_datetime(
    {
        "year": city_data["year"],
        "month": city_data["month"],
        "day": 1,
    },
    errors="coerce",
)
chart_data = (
    city_data.dropna(subset=["date", "max"])
    .sort_values("date")
    .copy()
)

st.subheader(f"Evolución mensual: {selected_city}")
st.caption(
    "La tendencia lineal se ajusta manualmente con NumPy usando todos los "
    "registros disponibles, incluidos los estimados."
)

if chart_data.empty:
    st.warning("No hay temperaturas máximas válidas para graficar esta ciudad.")
else:
    line_figure = go.Figure()
    for data_type, color in DATA_TYPE_COLORS.items():
        series = chart_data.loc[chart_data["data_type"].eq(data_type)]
        if not series.empty:
            line_figure.add_trace(
                go.Scatter(
                    x=series["date"],
                    y=series["max"],
                    mode="lines+markers",
                    name=data_type.capitalize(),
                    line={"color": color},
                    marker={"color": color, "size": 5},
                    hovertemplate=(
                        "%{x|%b %Y}<br>Máxima: %{y:.1f} °C"
                        f"<extra>{data_type.capitalize()}</extra>"
                    ),
                )
            )

    trend_x = (
        chart_data["year"].to_numpy(dtype=float)
        + (chart_data["month"].to_numpy(dtype=float) - 1) / 12
    )
    trend_y = chart_data["max"].to_numpy(dtype=float)
    mean_x = np.mean(trend_x)
    mean_y = np.mean(trend_y)
    variance_x = np.sum((trend_x - mean_x) ** 2)

    if len(trend_x) > 1 and variance_x > 0:
        slope = np.sum((trend_x - mean_x) * (trend_y - mean_y)) / variance_x
        intercept = mean_y - slope * mean_x
        line_figure.add_trace(
            go.Scatter(
                x=chart_data["date"],
                y=intercept + slope * trend_x,
                mode="lines",
                name=f"Tendencia ({slope:.2f} °C/año)",
                line={"color": "#222222", "dash": "dash", "width": 2},
            )
        )

    line_figure.update_layout(
        xaxis_title="Mes",
        yaxis_title="Temperatura máxima (°C)",
        hovermode="x unified",
        legend_title="Tipo de dato",
        margin={"t": 25, "b": 20},
    )
    st.plotly_chart(line_figure, width="stretch")

st.subheader("Anomalía de temperatura máxima")
st.caption(
    "Cada barra parte del promedio histórico de su ciudad y mes; rojo indica "
    "una máxima superior y azul una máxima inferior."
)
anomaly_data = chart_data.dropna(
    subset=["monthly_avg_max", "max_temp_difference"]
)
if anomaly_data.empty:
    st.warning("No hay promedios históricos válidos para mostrar anomalías.")
else:
    positive = anomaly_data.loc[anomaly_data["max_temp_difference"].ge(0)]
    negative = anomaly_data.loc[anomaly_data["max_temp_difference"].lt(0)]
    anomaly_figure = go.Figure()
    anomaly_figure.add_trace(
        go.Bar(
            x=positive["date"],
            y=positive["max_temp_difference"],
            base=positive["monthly_avg_max"],
            name="Por encima del promedio",
            marker_color="#d62728",
            customdata=positive[["max", "monthly_avg_max", "data_type"]],
            hovertemplate=(
                "%{x|%b %Y}<br>Máxima: %{customdata[0]:.1f} °C"
                "<br>Promedio: %{customdata[1]:.1f} °C"
                "<br>Anomalía: %{y:+.1f} °C"
                "<extra>%{customdata[2]}</extra>"
            ),
        )
    )
    anomaly_figure.add_trace(
        go.Bar(
            x=negative["date"],
            y=negative["max_temp_difference"],
            base=negative["monthly_avg_max"],
            name="Por debajo del promedio",
            marker_color="#1f77b4",
            customdata=negative[["max", "monthly_avg_max", "data_type"]],
            hovertemplate=(
                "%{x|%b %Y}<br>Máxima: %{customdata[0]:.1f} °C"
                "<br>Promedio: %{customdata[1]:.1f} °C"
                "<br>Anomalía: %{y:+.1f} °C"
                "<extra>%{customdata[2]}</extra>"
            ),
        )
    )
    anomaly_figure.add_trace(
        go.Scatter(
            x=anomaly_data["date"],
            y=anomaly_data["monthly_avg_max"],
            mode="lines",
            name="Promedio mensual histórico",
            line={"color": "#555555", "dash": "dot"},
        )
    )
    anomaly_figure.update_layout(
        barmode="overlay",
        xaxis_title="Mes",
        yaxis_title="Temperatura máxima (°C)",
        hovermode="x unified",
        legend_title="Anomalía",
        margin={"t": 25, "b": 20},
    )
    st.plotly_chart(anomaly_figure, width="stretch")

st.subheader("Tabla de datos")
st.caption(
    "Ordena haciendo clic en los encabezados y arrastra sus bordes para "
    "redimensionar columnas."
)
search_text = st.text_input("Buscar texto en los datos")
table_data = df
if search_text:
    matches = table_data.astype("string").apply(
        lambda column: column.str.contains(
            search_text,
            case=False,
            na=False,
            regex=False,
        )
    )
    table_data = table_data.loc[matches.any(axis=1)]

st.dataframe(table_data, hide_index=True, height=550, width="stretch")

csv_data = table_data.to_csv(index=False).encode("utf-8-sig")
excel_buffer = BytesIO()
with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
    table_data.to_excel(writer, index=False, sheet_name="Datos")

csv_column, excel_column = st.columns(2)
with csv_column:
    st.download_button(
        "Descargar CSV",
        data=csv_data,
        file_name="datos_meteorologicos.csv",
        mime="text/csv",
    )
with excel_column:
    st.download_button(
        "Descargar Excel",
        data=excel_buffer.getvalue(),
        file_name="datos_meteorologicos.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
