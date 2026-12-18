from pathlib import Path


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


def main() -> None:
    try:
        import matplotlib.pyplot as plt
        import pandas as pd
        import requests
        import seaborn as sns

        api_url = "https://meteometrics.rlopez.org/clean-historical-data/MAD"
        response = requests.get(api_url, timeout=30)
        response.raise_for_status()

        raw_data = response.json()
        if not isinstance(raw_data, list) or not raw_data:
            raise ValueError("La API no devolvió una lista de datos meteorológicos.")

        df = pd.json_normalize(raw_data)
        required_columns = [
            "year",
            "month",
            "metrics.temperature.max",
            "metrics.temperature.avg",
            "metrics.precipitation.avg",
            "metrics.uv_index_max",
        ]
        missing_columns = [column for column in required_columns if column not in df.columns]
        if missing_columns:
            raise ValueError(
                "Faltan columnas requeridas en la respuesta: "
                + ", ".join(missing_columns)
            )

        numeric_columns = [
            "year",
            "month",
            "metrics.temperature.max",
            "metrics.temperature.avg",
            "metrics.precipitation.avg",
            "metrics.uv_index_max",
        ]
        for column in numeric_columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

        df = df.dropna(subset=["year", "month"])
        df["year"] = df["year"].astype(int)
        df["month"] = df["month"].astype(int)
        df = df[df["month"].between(1, 12)].copy()
        df["month_name"] = df["month"].map(MONTH_NAMES)

        output_dir = Path(__file__).resolve().parent / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        sns.set_theme(style="whitegrid")

        august = df[df["month"] == 8].sort_values("year").copy()
        august["year_label"] = august["year"].astype(str)

        august_max = august.dropna(subset=["metrics.temperature.max"])
        if august_max.empty:
            raise ValueError("No hay temperaturas máximas disponibles para agosto.")
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.lineplot(
            data=august_max,
            x="year",
            y="metrics.temperature.max",
            marker="o",
            color="red",
            ax=ax,
        )
        ax.set(
            title="Temperatura máxima en agosto a lo largo de los años",
            xlabel="Año",
            ylabel="Temperatura máxima (°C)",
        )
        fig.tight_layout()
        fig.savefig(output_dir / "temperatura_maxima_agosto.png", dpi=300)
        plt.close(fig)

        august_climate = august.dropna(
            subset=["metrics.temperature.avg", "metrics.precipitation.avg"]
        )
        if august_climate.empty:
            raise ValueError(
                "No hay datos de temperatura media y precipitación para agosto."
            )
        fig, temperature_ax = plt.subplots(figsize=(10, 6))
        sns.barplot(
            data=august_climate,
            x="year_label",
            y="metrics.temperature.avg",
            color="cornflowerblue",
            ax=temperature_ax,
        )
        temperature_ax.set(
            title="Climograma de agosto: temperatura media y precipitación",
            xlabel="Año",
            ylabel="Temperatura media (°C)",
        )
        precipitation_ax = temperature_ax.twinx()
        sns.lineplot(
            data=august_climate,
            x="year_label",
            y="metrics.precipitation.avg",
            marker="o",
            color="darkorange",
            ax=precipitation_ax,
            label="Precipitación media",
        )
        precipitation_ax.set_ylabel("Precipitación media (mm)")
        temperature_ax.legend(
            ["Temperatura media"],
            loc="upper left",
        )
        precipitation_ax.legend(loc="upper right")
        fig.tight_layout()
        fig.savefig(output_dir / "climograma_agosto.png", dpi=300)
        plt.close(fig)

        heatmap_data = df.dropna(
            subset=["metrics.temperature.avg"]
        ).pivot_table(
            index="year",
            columns="month",
            values="metrics.temperature.avg",
            aggfunc="mean",
        )
        heatmap_data = heatmap_data.reindex(columns=range(1, 13))
        if heatmap_data.empty:
            raise ValueError("No hay temperaturas medias para crear el mapa de calor.")
        heatmap_data.columns = [MONTH_NAMES[month] for month in heatmap_data.columns]
        fig, ax = plt.subplots(figsize=(14, 8))
        sns.heatmap(
            heatmap_data,
            cmap="coolwarm",
            annot=True,
            fmt=".1f",
            mask=heatmap_data.isna(),
            cbar_kws={"label": "Temperatura media (°C)"},
            ax=ax,
        )
        ax.set(
            title="Temperatura media por mes y año",
            xlabel="Mes",
            ylabel="Año",
        )
        fig.tight_layout()
        fig.savefig(output_dir / "mapa_calor_temperatura.png", dpi=300)
        plt.close(fig)

        scatter_data = df.dropna(
            subset=["metrics.temperature.max", "metrics.uv_index_max"]
        )
        if scatter_data.empty:
            raise ValueError(
                "No hay datos coincidentes de temperatura máxima e índice UV."
            )
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.scatterplot(
            data=scatter_data,
            x="metrics.temperature.max",
            y="metrics.uv_index_max",
            hue="month_name",
            hue_order=list(MONTH_NAMES.values()),
            palette="husl",
            alpha=0.8,
            ax=ax,
        )
        ax.set(
            title="Temperatura máxima e índice UV máximo",
            xlabel="Temperatura máxima (°C)",
            ylabel="Índice UV máximo",
        )
        ax.legend(title="Mes", bbox_to_anchor=(1.02, 1), loc="upper left")
        fig.tight_layout()
        fig.savefig(output_dir / "dispersion_temperatura_indice_uv.png", dpi=300)
        plt.close(fig)

        print(f"Las cuatro gráficas se crearon correctamente en: {output_dir}")
    except (
        ImportError,
        KeyError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as error:
        print(f"Error al crear las gráficas: {error}")


if __name__ == "__main__":
    main()
