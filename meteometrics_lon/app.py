import pandas as pd
import requests


CITY_URLS = {
    "Madrid": "https://meteometrics.rlopez.org/clean-historical-data/MAD",
    "Londres": "https://meteometrics.rlopez.org/clean-historical-data/LON",
}


try:
    city_dataframes = []

    for city, url in CITY_URLS.items():
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        raw_data = response.json()
        if not isinstance(raw_data, list):
            raise ValueError(f"La API no devolvió una lista de datos para {city}.")

        # Aplana las métricas anidadas y conserva la ciudad de cada registro.
        city_df = pd.json_normalize(raw_data)
        city_df["city"] = city
        city_dataframes.append(city_df)

    # Une ambos conjuntos y alinea automáticamente las columnas.
    df_total = pd.concat(city_dataframes, ignore_index=True, sort=False)

    temperature_columns = [
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
    ]
    required_columns = ["year", "month", "city"] + temperature_columns + [
        "metrics.temperature.unit",
        "metrics.precipitation.avg",
        "metrics.precipitation.unit",
    ]
    missing_columns = [
        column for column in required_columns if column not in df_total.columns
    ]
    if missing_columns:
        raise ValueError(
            "Faltan columnas necesarias para unificar las unidades: "
            + ", ".join(missing_columns)
        )

    numeric_columns = [
        "year",
        "month",
        *temperature_columns,
        "metrics.precipitation.avg",
    ]
    df_total[numeric_columns] = df_total[numeric_columns].apply(
        pd.to_numeric, errors="raise"
    )

    # Convierte solo las filas en Fahrenheit: °C = (°F - 32) × 5/9.
    fahrenheit_rows = df_total["metrics.temperature.unit"].eq("F")
    fahrenheit_values = df_total.loc[fahrenheit_rows, temperature_columns].apply(
        pd.to_numeric, errors="raise"
    )
    df_total.loc[fahrenheit_rows, temperature_columns] = (
        fahrenheit_values.sub(32).mul(5 / 9)
    )
    df_total.loc[fahrenheit_rows, "metrics.temperature.unit"] = "C"

    # Convierte solo la lluvia en pulgadas: 1 inch = 25.4 mm.
    inches_rows = df_total["metrics.precipitation.unit"].eq("inches")
    inches_values = pd.to_numeric(
        df_total.loc[inches_rows, "metrics.precipitation.avg"],
        errors="raise",
    )
    df_total.loc[inches_rows, "metrics.precipitation.avg"] = inches_values.mul(
        25.4
    )
    df_total.loc[inches_rows, "metrics.precipitation.unit"] = "mm"

    # Ordena cada serie por fecha para que la suma acumulada siga los meses.
    df_total = df_total.sort_values(
        ["city", "year", "month"]
    ).reset_index(drop=True)

    # Diferencia entre temperaturas máxima y mínima del registro mensual.
    df_total["thermal_range"] = (
        df_total["metrics.temperature.max"] - df_total["metrics.temperature.min"]
    )

    # Acumulado de lluvia que comienza de nuevo en cada ciudad y año.
    df_total["cumulative_rain_year"] = df_total.groupby(
        ["city", "year"], sort=False
    )["metrics.precipitation.avg"].cumsum()

    # El KPI queda indefinido (NaN) si la lluvia media del mes es cero.
    monthly_rain = df_total["metrics.precipitation.avg"].where(
        df_total["metrics.precipitation.avg"].ne(0)
    )
    df_total["kpi.heat_stress_index"] = (
        df_total["metrics.temperature.max"] / monthly_rain
    )

    # Compara la temperatura media mensual con el histórico de cada ciudad.
    city_temperature_mean = df_total.groupby("city")[
        "metrics.temperature.avg"
    ].transform("mean")
    city_temperature_std = df_total.groupby("city")[
        "metrics.temperature.avg"
    ].transform("std")
    df_total["kpi.temp_zscore"] = (
        df_total["metrics.temperature.avg"] - city_temperature_mean
    ) / city_temperature_std

    print(df_total.head())
    print(f"\nDatos unificados: {len(df_total)} filas.")
    print("\nFilas por ciudad:")
    print(df_total["city"].value_counts())
    print("\nUnidades finales:")
    print(
        df_total[
            ["metrics.temperature.unit", "metrics.precipitation.unit"]
        ].value_counts()
    )
except requests.exceptions.RequestException as error:
    print(f"Error en la petición: {error}")
except ValueError as error:
    print(f"Error en los datos recibidos: {error}")
