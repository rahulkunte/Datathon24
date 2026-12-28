"""Dash app showing AED and emergency vehicle accessibility in Belgium."""

import ast
from functools import cache

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html
from shapely import Polygon, unary_union
from shapely.geometry.base import BaseGeometry

from aed_placement.paths import PROCESSED

VEHICLE_COLORS = {"MUG": "purple", "AMB": "green", "PIT": "red"}
VEHICLE_FILES = {"MUG": "driving_mug.csv", "AMB": "driving_ambulance.csv", "PIT": "driving_pit.csv"}
ANTWERP_POSTAL_CODES = [2000, 2018, 2020, 2030, 2040, 2050, 2170]
# Ambulance accessibility is limited to the provinces of the cities studied.
AMBULANCE_PROVINCES = ["Antwerpen", "Vlaams-Brabant", "West-Vlaanderen"]


@cache
def load_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / name)


@cache
def load_antwerp_aeds() -> pd.DataFrame:
    aeds = pd.read_parquet(PROCESSED / "aed_locations.parquet")
    return aeds[aeds["postal_code"].isin(ANTWERP_POSTAL_CODES)]


def merge_polygons(polygons: pd.Series) -> BaseGeometry:
    """Union polygons stored as text, ignoring missing ones."""
    return unary_union([Polygon(ast.literal_eval(text)) for text in polygons.dropna()])


@cache
def vehicle_coverage(vehicle: str) -> BaseGeometry:
    df = load_csv(VEHICLE_FILES[vehicle])
    if vehicle == "AMB":
        df = df[df["province"].isin(AMBULANCE_PROVINCES)]
    return merge_polygons(df["DT_6"])


@cache
def walking_coverage(name: str) -> BaseGeometry:
    return merge_polygons(load_csv(name)["WT_3m1p5"])


def points_trace(lat: pd.Series, lon: pd.Series, name: str, color: str) -> go.Scattermap:
    return go.Scattermap(
        lat=lat,
        lon=lon,
        mode="markers",
        name=name,
        marker={"size": 10, "opacity": 0.8, "color": color},
    )


def rings_trace(rings: list, name: str, **style) -> go.Scattermap:
    """Draw several rings as one trace, separated by gaps."""
    lat, lon = [], []
    for ring in rings:
        ring_lat, ring_lon = zip(*ring.coords)
        lat += [*ring_lat, None]
        lon += [*ring_lon, None]
    return go.Scattermap(lat=lat, lon=lon, name=name, text=name, hoverinfo="text", **style)


def polygons_of(area: BaseGeometry) -> list[Polygon]:
    """List the polygons of a Polygon, a MultiPolygon or an empty geometry."""
    return [part for part in getattr(area, "geoms", [area]) if not part.is_empty]


def outline_trace(area: BaseGeometry, name: str, color: str) -> go.Scattermap:
    rings = [polygon.exterior for polygon in polygons_of(area)]
    return rings_trace(rings, name, mode="lines", line={"width": 3, "color": color})


def holes_trace(area: BaseGeometry, name: str, color: str) -> go.Scattermap:
    rings = [hole for polygon in polygons_of(area) for hole in polygon.interiors]
    return rings_trace(rings, name, mode="markers", opacity=0.7, marker={"size": 3, "color": color})


def yes_no(component_id: str) -> dcc.RadioItems:
    return dcc.RadioItems(["Yes", "No"], "No", id=component_id, inline=True)


def control(label: str, component) -> html.Div:
    return html.Div([html.Label(label), component], style={"marginBottom": "10px"})


def column(*controls: html.Div) -> html.Div:
    return html.Div(
        controls, style={"width": "25%", "padding": "0 10px", "boxSizing": "border-box"}
    )


app = Dash(__name__, title="Belgium - Emergency Response")
app.layout = html.Div(
    [
        html.Div(
            [
                column(
                    control(
                        "1. Choose vector",
                        dcc.Dropdown(list(VEHICLE_COLORS), id="vehicles", multi=True),
                    ),
                    control("2. Visualize AED locations (Antwerp)?", yes_no("aeds")),
                ),
                column(
                    control(
                        "3. Vector accessibility?",
                        dcc.Dropdown(list(VEHICLE_COLORS), id="vehicle-coverage"),
                    ),
                    control("4. AED accessibility?", yes_no("aed-coverage")),
                ),
                column(
                    control("5. Historical cardiac arrest cases", yes_no("arrests")),
                    control("6. All hospitals?", yes_no("hospitals")),
                ),
                column(control("7. Check solution?", yes_no("solution"))),
            ],
            style={"display": "flex"},
        ),
        dcc.Graph(id="map", config={"displayModeBar": False}, style={"height": "650px"}),
    ]
)


@app.callback(
    Output("map", "figure"),
    Input("vehicles", "value"),
    Input("aeds", "value"),
    Input("vehicle-coverage", "value"),
    Input("aed-coverage", "value"),
    Input("arrests", "value"),
    Input("hospitals", "value"),
    Input("solution", "value"),
)
def update_map(vehicles, aeds, coverage_vehicle, aed_coverage, arrests, hospitals, solution):
    traces = []

    for vehicle in vehicles or []:
        df = load_csv(VEHICLE_FILES[vehicle])
        traces.append(points_trace(df["Lat"], df["Lon"], vehicle, VEHICLE_COLORS[vehicle]))

    if aeds == "Yes":
        df = load_antwerp_aeds()
        traces.append(points_trace(df["Lat"], df["Lon"], "AED", "orange"))

    if aed_coverage == "Yes":
        area = walking_coverage("walking_aed.csv")
        traces.append(outline_trace(area, "AED within 3 min walk", "#83C750"))

    if coverage_vehicle:
        area = vehicle_coverage(coverage_vehicle)
        traces.append(outline_trace(area, f"{coverage_vehicle} within 6 min drive", "black"))
        traces.append(holes_trace(area, f"Not reachable by {coverage_vehicle}", "blue"))

    if arrests == "Yes":
        df = load_csv("cardiac_arrest.csv")
        traces.append(points_trace(df["Lat"], df["Lon"], "Historical cardiac arrest", "purple"))

    if hospitals == "Yes":
        df = load_csv("hospitals.csv")
        traces.append(points_trace(df["Latitude"], df["Longitude"], "Hospital", "purple"))

    if solution == "Yes":
        df = load_csv("proposed_aeds.csv")
        area = walking_coverage("proposed_aeds.csv")
        traces.append(outline_trace(area, "Proposed AED within 3 min walk", "turquoise"))
        traces.append(points_trace(df["Lat"], df["Lon"], "Proposed AED", "turquoise"))

    # An empty trace makes Plotly draw the map when no layer is selected.
    return go.Figure(
        traces or [go.Scattermap()],
        layout={
            "map": {
                "style": "carto-positron",
                "zoom": 6,
                "center": {"lat": 50.5039, "lon": 4.4699},
            },
            "margin": {"r": 0, "t": 0, "l": 0, "b": 0},
            "showlegend": False,
            "uirevision": "constant",  # keep zoom and position when layers change
        },
    )


if __name__ == "__main__":
    app.run()
