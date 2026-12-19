from pathlib import Path

import pandas as pd
import requests

URL = "https://meteometrics.rlopez.org/all"


def load_weather_data() -> pd.DataFrame:
    """Descarga, limpia y enriquece los datos reales y estimados."""
    response = requests.get(URL, timeout=30)
    response.raise_for_status()
    raw_data = response.json()
    df = pd.json_normalize(
        raw_data,
        record_path=["location", "historical_data"],
        meta=[["location", "city_name"]],
    )
    df.columns = df.columns.str.rsplit(".", n=1).str[-1]
    df = df.loc[:, ~df.columns.duplicated()]
    df = df[["city_name", "year", "month", "max", "unit"]]

    initial_records = len(df)

    # Corrige el separador decimal antes de convertir las métricas.
    df["max"] = df["max"].astype("string").str.replace(",", ".", regex=False)

    # Todas las columnas salvo ciudad y unidad deben contener números.
    numeric_columns = df.columns.difference(["city_name", "unit"]).tolist()
    df[numeric_columns] = df[numeric_columns].apply(
        pd.to_numeric, errors="coerce"
    )

    # Convierte el valor sentinela en nulo para que no afecte los análisis.
    df[numeric_columns] = df[numeric_columns].replace(-999.0, pd.NA)

    # Elimina registros repetidos usando ciudad y fecha como clave.
    df = df.drop_duplicates(
        subset=["city_name", "year", "month"],
        keep="first",
    )
    deleted_records = initial_records - len(df)

    # Ordena cronológicamente antes de presentar los datos limpios.
    df = df.sort_values(
        ["city_name", "year", "month"]
    ).reset_index(drop=True)

    # Convierte solo máximas Fahrenheit a Celsius y actualiza su unidad.
    fahrenheit_rows = df["unit"].eq("F")
    df.loc[fahrenheit_rows, "max"] = (
        df.loc[fahrenheit_rows, "max"] - 32
    ) * 5 / 9
    df.loc[fahrenheit_rows, "unit"] = "C"

    # Enriquecimientos reales: los promedios ignoran máximas nulas.
    df["monthly_avg_max"] = df.groupby(
        ["city_name", "month"]
    )["max"].transform("mean")
    df["max_temp_difference"] = df["max"] - df["monthly_avg_max"]
    df["data_type"] = "real"

    report_path = Path(__file__).resolve().parent / "informe_limpieza.txt"
    report_path.write_text(
        "Informe de limpieza de datos meteorológicos\n"
        f"Registros iniciales: {initial_records}\n"
        f"Registros borrados (duplicados): {deleted_records}\n"
        f"Registros finales: {len(df)}\n",
        encoding="utf-8",
    )

    # Solo se usan fechas y máximas reales, válidas y únicas para estimar.
    valid_history = df.dropna(
        subset=["city_name", "year", "month", "max"]
    ).copy()
    valid_history = valid_history.loc[
        valid_history["month"].between(1, 12)
    ].drop_duplicates(subset=["city_name", "year", "month"])
    if valid_history.empty:
        raise ValueError("No hay temperaturas históricas válidas para estimar.")

    def calculate_trend(data, group_columns):
        trend_data = data.assign(
            year_max=data["year"] * data["max"],
            year_squared=data["year"] ** 2,
        )
        trend = trend_data.groupby(
            group_columns, as_index=False
        ).agg(
            observations=("max", "size"),
            mean_year=("year", "mean"),
            mean_max=("max", "mean"),
            sum_year_max=("year_max", "sum"),
            sum_year_squared=("year_squared", "sum"),
        )
        covariance = (
            trend["sum_year_max"]
            - trend["observations"] * trend["mean_year"] * trend["mean_max"]
        )
        variance = (
            trend["sum_year_squared"]
            - trend["observations"] * trend["mean_year"] ** 2
        )
        trend["slope"] = covariance.div(
            variance.where(variance.ne(0))
        ).fillna(0)
        trend["intercept"] = (
            trend["mean_max"] - trend["slope"] * trend["mean_year"]
        )
        return trend

    monthly_trend = calculate_trend(
        valid_history,
        ["city_name", "month"],
    )[["city_name", "month", "mean_max", "slope", "intercept"]].rename(
        columns={
            "mean_max": "monthly_avg_max",
            "slope": "monthly_slope",
            "intercept": "monthly_intercept",
        }
    )
    city_trend = calculate_trend(
        valid_history,
        ["city_name"],
    )[["city_name", "mean_max", "slope", "intercept"]].rename(
        columns={
            "mean_max": "city_avg_max",
            "slope": "city_slope",
            "intercept": "city_intercept",
        }
    )

    latest_year = int(valid_history["year"].max())
    forecast_grid = pd.MultiIndex.from_product(
        [
            df["city_name"].dropna().unique(),
            range(1, 13),
            range(latest_year + 1, latest_year + 11),
        ],
        names=["city_name", "month", "year"],
    ).to_frame(index=False)
    forecast_grid = forecast_grid.merge(
        monthly_trend,
        on=["city_name", "month"],
        how="left",
        validate="many_to_one",
    ).merge(
        city_trend,
        on="city_name",
        how="left",
        validate="many_to_one",
    )

    # Si falta un mes histórico, se usa el promedio y la tendencia de su ciudad.
    forecast_grid["monthly_avg_max"] = forecast_grid[
        "monthly_avg_max"
    ].fillna(forecast_grid["city_avg_max"])
    forecast_slope = forecast_grid["monthly_slope"].fillna(
        forecast_grid["city_slope"]
    )
    forecast_intercept = forecast_grid["monthly_intercept"].fillna(
        forecast_grid["city_intercept"]
    )
    forecast_grid["max"] = (
        forecast_slope * forecast_grid["year"] + forecast_intercept
    )
    forecast_grid["max_temp_difference"] = (
        forecast_grid["max"] - forecast_grid["monthly_avg_max"]
    )
    forecast_grid["unit"] = "C"
    forecast_grid["data_type"] = "estimado"

    estimated_records = forecast_grid[
        [
            "city_name",
            "year",
            "month",
            "max",
            "unit",
            "monthly_avg_max",
            "max_temp_difference",
            "data_type",
        ]
    ]
    df = pd.concat([df, estimated_records], ignore_index=True)
    df = df.sort_values(
        ["city_name", "year", "month"]
    ).reset_index(drop=True)
    return df


def main() -> None:
    try:
        df = load_weather_data()
        report_path = Path(__file__).resolve().parent / "informe_limpieza.txt"
        print(df)
        print(f"\nInforme generado en: {report_path}")
    except requests.exceptions.RequestException as error:
        print(f"Error en la petición: {error}")
    except (OSError, ValueError) as error:
        print(f"Error al procesar o guardar los datos: {error}")


if __name__ == "__main__":
    main()