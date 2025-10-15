"""Interactief dashboard voor gecombineerde peilingsdata."""
from datetime import datetime
from pathlib import Path

from dash import Dash, Input, Output, State, dash_table, dcc, html, no_update
import pandas as pd
import plotly.express as px

from utils.data_loader import (
    compute_leaderboard,
    compute_summary,
    filter_data,
    load_sources,
)


CONFIG_PATH = Path(__file__).parent / "config" / "sources.yaml"


def create_app() -> Dash:
    df = load_sources(CONFIG_PATH)
    races = sorted(df["race"].dropna().unique()) if not df.empty else []
    sources = sorted(df["source"].dropna().unique()) if not df.empty else []

    app = Dash(__name__)
    app.title = "Peilingen Overzicht"

    data_store = df.to_json(date_format="iso", orient="records") if not df.empty else "[]"

    app.layout = html.Div(
        className="container",
        children=[
            dcc.Store(id="poll-data", data=data_store),
            html.H1("Peilingen Overzicht"),
            html.P(
                "Combineer meerdere peilingswebsites in één overzicht en filter op"
                " periode, race en bron."
            ),
            html.Div(
                className="controls",
                children=[
                    html.Div(
                        children=[
                            html.Label("Kies race"),
                            dcc.Dropdown(
                                id="race-dropdown",
                                options=[{"label": race, "value": race} for race in races],
                                value=races[0] if races else None,
                                placeholder="Selecteer een race",
                                clearable=True,
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("Selecteer bronnen"),
                            dcc.Dropdown(
                                id="source-dropdown",
                                options=[{"label": source, "value": source} for source in sources],
                                value=sources,
                                multi=True,
                                placeholder="Alle bronnen",
                            ),
                        ]
                    ),
                    html.Div(
                        children=[
                            html.Label("Periode"),
                            dcc.DatePickerRange(
                                id="date-picker",
                                min_date_allowed=df["date"].min() if not df.empty else datetime(2023, 1, 1),
                                max_date_allowed=df["date"].max() if not df.empty else datetime.today(),
                                start_date=df["date"].min() if not df.empty else None,
                                end_date=df["date"].max() if not df.empty else None,
                                display_format="YYYY-MM-DD",
                            ),
                        ]
                    ),
                    html.Div(
                        className="download",
                        children=[
                            html.Button("Download dataset", id="download-button", n_clicks=0),
                            dcc.Download(id="download-data"),
                        ],
                    ),
                ],
            ),
            html.Div(id="summary-cards", className="summary-cards"),
            html.Div(
                className="content",
                children=[
                    html.Div(
                        className="chart",
                        children=[
                            html.H2("Gemiddelde steun per partij"),
                            dcc.Graph(id="support-chart"),
                        ],
                    ),
                    html.Div(
                        className="table",
                        children=[
                            html.H2("Laatste peilingen"),
                            html.Div(id="poll-table"),
                        ],
                    ),
                ],
            ),
        ],
    )

    @app.callback(
        Output("support-chart", "figure"),
        Output("poll-table", "children"),
        Output("summary-cards", "children"),
        Input("race-dropdown", "value"),
        Input("source-dropdown", "value"),
        Input("date-picker", "start_date"),
        Input("date-picker", "end_date"),
        Input("poll-data", "data"),
    )
    def update_dashboard(selected_race, selected_sources, start_date, end_date, data_json):
        current_df = pd.read_json(data_json, orient="records") if data_json else pd.DataFrame()

        if not current_df.empty:
            current_df["date"] = pd.to_datetime(current_df["date"])

        filtered_df = filter_data(
            current_df,
            race=selected_race,
            sources=selected_sources,
            start_date=pd.to_datetime(start_date) if start_date else None,
            end_date=pd.to_datetime(end_date) if end_date else None,
        )

        summary = compute_summary(filtered_df)
        summary_cards = _render_summary_cards(filtered_df, selected_race)

        if filtered_df.empty:
            figure = px.line(title="Geen data beschikbaar voor de huidige selectie")
            table = html.P("Geen resultaten gevonden.")
            return figure, table, summary_cards

        figure = px.line(
            filtered_df,
            x="date",
            y="support",
            color="candidate",
            line_dash="source",
            hover_data={"pollster": True, "sample_size": True},
            markers=True,
            title="Steun per partij over tijd",
        )
        figure.update_layout(legend_title_text="Partij", hovermode="x unified")

        summary_formatted = summary.copy()
        if not summary_formatted.empty:
            summary_formatted["last_poll"] = summary_formatted["last_poll"].dt.strftime("%Y-%m-%d")

        summary_table = dash_table.DataTable(
            columns=[
                {"name": "Race", "id": "race"},
                {"name": "Partij", "id": "candidate"},
                {"name": "Gem. steun", "id": "support_mean"},
                {"name": "Mediaan steun", "id": "support_median"},
                {"name": "Laatste peiling", "id": "last_poll"},
                {"name": "Aantal peilingen", "id": "polls"},
                {"name": "Gem. steekproef", "id": "avg_sample_size"},
            ],
            data=summary_formatted.to_dict("records"),
            style_table={"overflowX": "auto"},
            style_cell={"textAlign": "left"},
            sort_action="native",
            page_size=10,
        )

        latest_table_df = filtered_df.copy()
        latest_table_df["date"] = latest_table_df["date"].dt.strftime("%Y-%m-%d")

        latest_table = dash_table.DataTable(
            columns=[
                {"name": "Race", "id": "race"},
                {"name": "Peiler", "id": "pollster"},
                {"name": "Datum", "id": "date"},
                {"name": "Bron", "id": "source"},
                {"name": "Partij", "id": "candidate"},
                {"name": "Steun", "id": "support"},
                {"name": "Steekproef", "id": "sample_size"},
            ],
            data=latest_table_df.sort_values("date", ascending=False).to_dict("records"),
            style_table={"overflowX": "auto"},
            style_cell={"textAlign": "left"},
            page_size=15,
        )

        table = html.Div(
            [html.H3("Samenvatting"), summary_table, html.H3("Alle waarnemingen"), latest_table]
        )

        return figure, table, summary_cards

    @app.callback(
        Output("download-data", "data"),
        Input("download-button", "n_clicks"),
        State("poll-data", "data"),
        prevent_initial_call=True,
    )
    def download_dataset(n_clicks, data_json):
        if not data_json:
            return no_update
        dataset = pd.read_json(data_json, orient="records")
        csv_data = dataset.to_csv(index=False)
        return dict(content=csv_data, filename="gecombineerde_peilingen.csv")

    return app


def _render_summary_cards(filtered_df: pd.DataFrame, selected_race: str | None):
    """Render overview cards with quick statistics for the current selection."""

    total_observations = len(filtered_df)
    required_cols = {"race", "pollster", "date", "source"}
    if not filtered_df.empty and required_cols.issubset(filtered_df.columns):
        unique_polls = filtered_df.drop_duplicates(subset=list(required_cols)).shape[0]
        active_sources = filtered_df["source"].nunique()
        latest_date = filtered_df["date"].max().strftime("%Y-%m-%d")
    else:
        unique_polls = 0
        active_sources = 0
        latest_date = "-"

    leader_text = "-"
    lead_value = "-"
    leaderboard = compute_leaderboard(filtered_df)
    if selected_race and not leaderboard.empty:
        leader_row = leaderboard[leaderboard["race"] == selected_race]
        if not leader_row.empty:
            leader_text = leader_row.iloc[0]["leader"]
            lead_value = f"{leader_row.iloc[0]['lead']}%"
    elif not leaderboard.empty:
        top_row = leaderboard.iloc[0]
        leader_text = f"{top_row['race']}: {top_row['leader']}"
        lead_value = f"{top_row['lead']}%"

    cards = [
        html.Div(
            className="summary-card",
            children=[
                html.Span("Waarnemingen"),
                html.H3(f"{total_observations}"),
            ],
        ),
        html.Div(
            className="summary-card",
            children=[
                html.Span("Unieke peilingen"),
                html.H3(f"{unique_polls}"),
            ],
        ),
        html.Div(
            className="summary-card",
            children=[
                html.Span("Actieve bronnen"),
                html.H3(f"{active_sources}"),
            ],
        ),
        html.Div(
            className="summary-card",
            children=[
                html.Span("Laatste peiling"),
                html.H3(latest_date),
            ],
        ),
        html.Div(
            className="summary-card highlight",
            children=[
                html.Span("Koploper"),
                html.H3(leader_text),
                html.P(lead_value),
            ],
        ),
    ]

    return cards


if __name__ == "__main__":
    app = create_app()
    app.run_server(debug=True)
