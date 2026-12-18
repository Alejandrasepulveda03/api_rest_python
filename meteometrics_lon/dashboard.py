import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots


CITY_URLS = {
    "Madrid": "https://meteometrics.rlopez.org/clean-historical-data/MAD",
    "Londres": "https://meteometrics.rlopez.org/clean-historical-data/LON",
}
CITY_COLORS = {"Madrid": "#D62728", "Londres": "#1F77B4"}
MONTH_NAMES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}
TEMPERATURE_COLUMNS = [
    "metrics.temperature.max",
    "metrics.temperature.avg",
    "metrics.temperature.min",
]


@st.cache_data(ttl=3600)
def load_weather_data() -> pd.DataFrame:
    """Descarga, normaliza y unifica los datos meteorológicos de ambas ciudades."""
    city_dataframes = []

    for city, url in CITY_URLS.items():
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        raw_data = response.json()
        if not isinstance(raw_data, list) or not raw_data:
            raise ValueError(f"La API no devolvió datos válidos para {city}.")

        city_df = pd.json_normalize(raw_data)
        city_df["city"] = city
        city_dataframes.append(city_df)

    data = pd.concat(city_dataframes, ignore_index=True, sort=False)
    required_columns = [
        "year",
        "month",
        "city",
        *TEMPERATURE_COLUMNS,
        "metrics.temperature.unit",
        "metrics.precipitation.avg",
        "metrics.precipitation.unit",
    ]
    missing_columns = [column for column in required_columns if column not in data]
    if missing_columns:
        raise ValueError(
            "Faltan columnas necesarias en los datos: " + ", ".join(missing_columns)
        )

    numeric_columns = [
        "year",
        "month",
        *TEMPERATURE_COLUMNS,
        "metrics.precipitation.avg",
    ]
    data[numeric_columns] = data[numeric_columns].apply(
        pd.to_numeric, errors="raise"
    )

    fahrenheit_rows = data["metrics.temperature.unit"].eq("F")
    data.loc[fahrenheit_rows, TEMPERATURE_COLUMNS] = (
        data.loc[fahrenheit_rows, TEMPERATURE_COLUMNS].sub(32).mul(5 / 9)
    )
    data.loc[fahrenheit_rows, "metrics.temperature.unit"] = "C"

    inches_rows = data["metrics.precipitation.unit"].eq("inches")
    data.loc[inches_rows, "metrics.precipitation.avg"] = (
        data.loc[inches_rows, "metrics.precipitation.avg"].mul(25.4)
    )
    data.loc[inches_rows, "metrics.precipitation.unit"] = "mm"

    data = data.dropna(subset=["year", "month"]).copy()
    data["year"] = data["year"].astype(int)
    data["month"] = data["month"].astype(int)
    data = data[data["month"].between(1, 12)].copy()
    data["date"] = pd.to_datetime(
        {"year": data["year"], "month": data["month"], "day": 1}
    )
    return data.sort_values(["city", "date"]).reset_index(drop=True)


def format_metric(value: float, unit: str) -> str:
    """Muestra un valor o un indicador si la API no dispone de ese dato."""
    return f"{value:.1f} {unit}" if pd.notna(value) else "Sin datos"


st.set_page_config(page_title="Clima: Madrid y Londres", layout="wide")
st.title("Comparativa climática: Madrid y Londres")
st.caption("Temperaturas en °C y precipitación en mm.")

try:
    df_total = load_weather_data()
except (requests.exceptions.RequestException, KeyError, TypeError, ValueError) as error:
    st.error(f"No se pudieron cargar los datos meteorológicos: {error}")
    st.stop()

if df_total.empty:
    st.error("No hay datos meteorológicos para mostrar.")
    st.stop()

st.header("Resumen instantáneo")
st.caption("Último registro mensual disponible para cada ciudad.")
latest_records = (
    df_total.sort_values("date")
    .groupby("city", sort=False)
    .tail(1)
    .set_index("city")
)
city_columns = st.columns(len(CITY_URLS))
for city, column in zip(CITY_URLS, city_columns):
    with column:
        st.subheader(city)
        if city not in latest_records.index:
            st.info(f"No hay registros disponibles para {city}.")
            continue

        latest = latest_records.loc[city]
        st.caption(f"{MONTH_NAMES[latest['month']]} {latest['year']}")
        metric_columns = st.columns(2)
        metric_columns[0].metric(
            "Temperatura media",
            format_metric(latest["metrics.temperature.avg"], "°C"),
        )
        metric_columns[1].metric(
            "Precipitación media",
            format_metric(latest["metrics.precipitation.avg"], "mm"),
        )

st.header("Evolución: banda de rango de temperatura")
st.write(
    "La banda representa las temperaturas mínimas y máximas de cada mes; "
    "la línea central muestra la temperatura media."
)

range_figure = go.Figure()
for city, city_data in df_total.groupby("city", sort=False):
    city_data = city_data.sort_values("date")
    color = CITY_COLORS[city]
    period_labels = [
        f"{MONTH_NAMES[month]} {year}"
        for month, year in zip(city_data["month"], city_data["year"])
    ]

    range_figure.add_trace(
        go.Scatter(
            x=city_data["date"],
            y=city_data["metrics.temperature.min"],
            customdata=period_labels,
            mode="lines",
            line={"color": color, "width": 0.5},
            showlegend=False,
            hoverinfo="skip",
            legendgroup=city,
        )
    )
    range_figure.add_trace(
        go.Scatter(
            x=city_data["date"],
            y=city_data["metrics.temperature.max"],
            customdata=period_labels,
            mode="lines",
            line={"color": color, "width": 0.5},
            fill="tonexty",
            fillcolor=(
                "rgba(214, 39, 40, 0.16)"
                if city == "Madrid"
                else "rgba(31, 119, 180, 0.16)"
            ),
            name=f"{city}: rango mín.–máx.",
            legendgroup=city,
            hovertemplate=(
                "%{customdata}<br>Máxima: %{y:.1f} °C<extra></extra>"
            ),
        )
    )
    range_figure.add_trace(
        go.Scatter(
            x=city_data["date"],
            y=city_data["metrics.temperature.avg"],
            customdata=period_labels,
            mode="lines",
            line={"color": color, "width": 2.5},
            name=f"{city}: media",
            legendgroup=city,
            hovertemplate=(
                "%{customdata}<br>Media: %{y:.1f} °C<extra></extra>"
            ),
        )
    )

range_figure.update_layout(
    xaxis_title="Fecha",
    yaxis_title="Temperatura (°C)",
    hovermode="x unified",
    legend_title="Ciudad y medida",
    margin={"t": 30, "b": 20},
)
st.plotly_chart(range_figure, width="stretch")

range_summary = df_total.assign(
    thermal_range=(
        df_total["metrics.temperature.max"] - df_total["metrics.temperature.min"]
    )
).groupby("city").agg(
    mean_temperature=("metrics.temperature.avg", "mean"),
    mean_range=("thermal_range", "mean"),
)
warmer_city = range_summary["mean_temperature"].idxmax()
widest_range_city = range_summary["mean_range"].idxmax()
st.markdown(
    "**Interpretación:** En el período disponible, "
    f"{warmer_city} registró la mayor temperatura media mensual "
    f"({range_summary.loc[warmer_city, 'mean_temperature']:.1f} °C). "
    f"La amplitud térmica media (máxima menos mínima) fue mayor en "
    f"{widest_range_city} "
    f"({range_summary.loc[widest_range_city, 'mean_range']:.1f} °C). "
    "La anchura de cada banda permite ver cómo cambia ese rango con el tiempo."
)

st.header("Perfil climático mensual: gráfico de radar")
st.write(
    "Cada perfil resume los meses promediando los registros disponibles de todos "
    "los años. Se muestran temperatura y precipitación en radares separados para "
    "mantener sus unidades originales."
)

monthly_profile = (
    df_total.groupby(["city", "month"], as_index=False)
    .agg(
        temperature_avg=("metrics.temperature.avg", "mean"),
        precipitation_avg=("metrics.precipitation.avg", "mean"),
    )
)
month_numbers = list(MONTH_NAMES)
month_labels = list(MONTH_NAMES.values())
radar_figure = make_subplots(
    rows=1,
    cols=2,
    specs=[[{"type": "polar"}, {"type": "polar"}]],
    subplot_titles=("Temperatura media (°C)", "Precipitación media (mm)"),
)

for city in CITY_URLS:
    city_profile = (
        monthly_profile[monthly_profile["city"].eq(city)]
        .set_index("month")
        .reindex(month_numbers)
    )
    for column_number, metric in enumerate(
        ["temperature_avg", "precipitation_avg"], start=1
    ):
        values = city_profile[metric].tolist()
        radar_figure.add_trace(
            go.Scatterpolar(
                theta=month_labels + [month_labels[0]],
                r=values + [values[0]],
                mode="lines+markers",
                fill="toself",
                name=city,
                legendgroup=city,
                showlegend=column_number == 1,
                line={"color": CITY_COLORS[city], "width": 2},
                fillcolor=(
                    "rgba(214, 39, 40, 0.10)"
                    if city == "Madrid"
                    else "rgba(31, 119, 180, 0.10)"
                ),
                hovertemplate="%{theta}<br>%{r:.1f}<extra>%{fullData.name}</extra>",
            ),
            row=1,
            col=column_number,
        )

radar_figure.update_layout(
    height=560,
    legend_title="Ciudad",
    margin={"t": 70, "b": 25},
    polar={"radialaxis": {"visible": True}},
    polar2={"radialaxis": {"visible": True}},
)
st.plotly_chart(radar_figure, width="stretch")

profile_peaks = {}
for city, city_profile in monthly_profile.groupby("city"):
    hottest_month = city_profile.loc[city_profile["temperature_avg"].idxmax()]
    wettest_month = city_profile.loc[city_profile["precipitation_avg"].idxmax()]
    profile_peaks[city] = (
        f"{city}: temperatura media más alta en "
        f"{MONTH_NAMES[int(hottest_month['month'])]} "
        f"({hottest_month['temperature_avg']:.1f} °C) y precipitación media "
        f"más alta en {MONTH_NAMES[int(wettest_month['month'])]} "
        f"({wettest_month['precipitation_avg']:.1f} mm)"
    )
st.markdown(
    "**Interpretación:** "
    + "; ".join(profile_peaks[city] for city in CITY_URLS if city in profile_peaks)
    + ". Los radares describen la estacionalidad media, no un año específico."
)
