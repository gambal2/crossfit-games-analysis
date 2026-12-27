"""Interactive CrossFit Games 2019 dashboard (Dash).

Run with:  python crossfit_dashboard.py   then open http://127.0.0.1:8050
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html

FOLDER = Path(__file__).parent
ALL = "all"
SEXES = ["Men", "Women"]
GROUPS = ["Open", "35-39", "40-44", "45-49", "50-54", "55-59", "60+"]
AGE_BANDS = [f"{start}-{start + 4}" for start in range(15, 65, 5)]
STATUS = {"ACT": "Finished", "CUT": "Cut", "WD": "Withdrew"}
KG_TO_LB, M_TO_IN = 1 / 0.45359237, 1 / 0.0254

INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COLORS = {"Men": "#257de0", "Women": "#f47230"}
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"


# ---------- data ----------
def fix_encoding(value):
    """Repair UTF-8 names that were decoded as Windows-1252 or Latin-1."""
    for encoding in ("cp1252", "latin-1"):
        try:
            return value.encode(encoding).decode("utf-8")
        except UnicodeError:
            continue
    return value


def read_athletes(filename):
    """Skip the title block and blank rows above the field names."""
    raw = pd.read_excel(FOLDER / filename, header=None, keep_default_na=False, na_values=[""]).dropna(how="all")
    header = raw.index[raw.eq("competitorid").any(axis=1)][0]
    names, body = raw.loc[header], raw.loc[header + 1:]
    return body.loc[:, names.notna()].set_axis(names.dropna().tolist(), axis=1).infer_objects()


def load_data():
    """Return one row per athlete, and one row per athlete per workout."""
    athletes = pd.concat([read_athletes(f"CrossFit_Games_Athletes_{sex}_2019.xlsx") for sex in SEXES],
                         ignore_index=True)
    division = athletes["division"].str.extract(r"^(\w+)(?: \((.+)\))?$")
    height = athletes["height"].astype(float)
    athletes = pd.DataFrame({
        "competitorid": athletes["competitorid"], "name": athletes["competitorname"].map(fix_encoding),
        "country": athletes["countryoforiginname"], "division": athletes["division"],
        "sex": division[0], "group": division[1].fillna("Open"), "age": athletes["age"],
        "rank": athletes["overallrank"].astype(str), "status": athletes["status"].map(STATUS),
        "weight": athletes["weight"].astype(float) * KG_TO_LB,
        "height": (height * M_TO_IN).where(height >= 1)})  # nine heights are impossible (3 to 18 cm)
    start = athletes["age"] // 5 * 5
    athletes["band"] = start.astype(str) + "-" + (start + 4).astype(str)

    scores = pd.read_excel(FOLDER / "CrossFit_Games_Scores_2019.xlsx",
                           usecols=["competitorid", "ordinal", "rank", "points"])
    scores["competing"] = ~scores["rank"].isin(["CUT", "WD"])
    scores = scores.drop(columns="rank").merge(
        athletes[["competitorid", "country", "sex", "group"]], on="competitorid", validate="many_to_one")
    athletes["points"] = athletes["competitorid"].map(scores.groupby("competitorid")["points"].sum())
    return athletes, scores


ATHLETES, SCORES = load_data()


def select(df, sex, group, country=ALL):
    for column, value in {"sex": sex, "group": group, "country": country}.items():
        if value != ALL:
            df = df[df[column] == value]
    return df


def by_sex(df, column, index=None):
    """Count athletes by `column`, split into men and women."""
    counts = pd.crosstab(df[column], df["sex"]).reindex(columns=SEXES, fill_value=0)
    return counts if index is None else counts.reindex(index, fill_value=0)


def number(value, digits=1):
    return "n/a" if pd.isna(value) else f"{value:,.{digits}f}"


# ---------- charts ----------
def style(fig, height):
    return fig.update_layout(
        template="plotly_white", height=height, font=dict(family=FONT, size=12, color=MUTED), showlegend=False,
        margin=dict(l=8, r=8, t=24, b=8), hoverlabel=dict(bgcolor="white", font_color=INK))


def empty_figure(height):
    fig = style(go.Figure(), height).add_annotation(text="No athletes match this selection.", showarrow=False,
                                                    font_size=15)
    return fig.update_xaxes(visible=False).update_yaxes(visible=False)


def count_axis(fig, top):
    """A y-axis for athlete counts: starts at zero and only labels whole numbers."""
    top = max(top, 1)
    return fig.update_yaxes(range=[0, top * 1.12], dtick=1 if top <= 5 else None, nticks=6, tickformat="d",
                            gridcolor=GRID, zerolinecolor=AXIS, ticksuffix="  ")


def country_figure(counts, picked):
    """Top 10 countries. A selected country is highlighted, and added if it is outside the top 10."""
    if counts.empty:
        return empty_figure(330)
    counts = counts.assign(total=counts.sum(axis=1)).sort_index().sort_values("total", ascending=False, kind="stable")
    rows = counts.head(10)
    if picked in counts.index and picked not in rows.index:
        rows = pd.concat([rows, counts.loc[[picked]]])
    opacity = [1 if picked in (ALL, name) else 0.35 for name in rows.index]
    fig = go.Figure([go.Bar(
        x=rows[sex], y=rows.index, orientation="h", marker=dict(color=COLORS[sex], opacity=opacity, cornerradius=4,
                                                               line=dict(color="white", width=1)),
        hovertemplate=f"%{{y}}<br><b>%{{x}}</b> {sex.lower()}<extra></extra>") for sex in SEXES])
    fig.add_trace(go.Scatter(x=rows["total"], y=rows.index, mode="text", text=[f" {n}" for n in rows["total"]], cliponaxis=False,
                             textposition="middle right", textfont_color=INK, hoverinfo="skip"))
    style(fig, 330).update_layout(barmode="stack", bargap=0.45, margin_r=40, margin_t=0)
    fig.update_xaxes(visible=False)
    return fig.update_yaxes(autorange="reversed", ticksuffix="  ", tickfont_color=INK)


def weight_figure(weights):
    if weights.empty:
        return empty_figure(330)
    fig = go.Figure([go.Bar(
        x=weights[sex], y=weights.index, orientation="h", marker_color=COLORS[sex], marker_cornerradius=4,
        text=[number(v, 0) if pd.notna(v) else "" for v in weights[sex]], textposition="outside", textfont_color=INK,
        cliponaxis=False, hovertemplate=f"{sex}, %{{y}}<br><b>%{{x:.1f}} lbs</b> average<extra></extra>")
        for sex in weights])
    style(fig, 36 + 42 * len(weights)).update_layout(barmode="group", bargap=0.28, bargroupgap=0.12, margin_r=40, margin_t=0)
    fig.update_xaxes(visible=False, rangemode="tozero")
    return fig.update_yaxes(type="category", autorange="reversed", ticksuffix="  ", tickfont_color=INK)


def cut_figure(competing):
    if competing.empty:
        return empty_figure(300)
    fig = go.Figure()
    last = len(competing) - 1
    for sex in competing:
        values = competing[sex]
        others = competing.drop(columns=sex)
        labels, positions = [""] * len(values), ["top center"] * len(values)
        for i in (0, last):
            other = others.iloc[i, 0] if others.shape[1] else None
            if values.iloc[i] == other and sex == "Women":
                continue  # one label is enough when both lines end on the same number
            labels[i] = str(values.iloc[i])
            low = other is not None and values.iloc[i] < other
            positions[i] = ("bottom " if low else "top ") + ("left" if i == 0 else "center")
        fig.add_trace(go.Scatter(
            x=competing.index, y=values, mode="lines+markers+text", text=labels, textposition=positions,
            textfont_color=INK, cliponaxis=False, line=dict(color=COLORS[sex], width=2),
            marker=dict(size=8, line=dict(color="white", width=2)),
            hovertemplate=f"<b>%{{y}}</b> {sex.lower()} still competing<extra></extra>"))
    style(fig, 300).update_layout(hovermode="x unified")
    fig.update_xaxes(title="Workout", dtick=1, range=[0.2, last + 1.3], showgrid=False, unifiedhovertitle_text="Workout %{x}")
    return count_axis(fig, competing.max().max())


def age_figure(counts):
    if not counts.to_numpy().sum():
        return empty_figure(300)
    fig = go.Figure([go.Bar(
        x=counts.index, y=counts[sex], marker=dict(color=COLORS[sex], cornerradius=4, line=dict(color="white", width=1)),
        hovertemplate=f"<b>%{{y}}</b> {sex.lower()}<extra></extra>") for sex in SEXES])
    total = counts.sum(axis=1)
    fig.add_trace(go.Scatter(x=[total.idxmax()], y=[total.max()], mode="text", text=[str(total.max())],
                             textposition="top center", textfont_color=INK, hoverinfo="skip", cliponaxis=False))
    style(fig, 300).update_layout(barmode="stack", bargap=0.35, hovermode="x unified")
    fig.update_xaxes(title="Age", type="category", categoryorder="array", categoryarray=AGE_BANDS)
    return count_axis(fig, total.max())


# ---------- layout ----------
CARD = {"background": "white", "border": f"1px solid {GRID}", "borderRadius": 10, "padding": 20,
        "boxSizing": "border-box", "minWidth": 0}
SMALL = {"fontSize": 13, "color": MUTED}
ROW = {"display": "flex", "flexWrap": "wrap", "gap": 16, "marginBottom": 16}


def table(headings, rows, left=1):
    def cell(tag, value, i, **extra):
        return tag(value, style={"padding": "6px 12px", "textAlign": "left" if i < left else "right",
                                 "borderBottom": f"1px solid {GRID}", "fontVariantNumeric": "tabular-nums"}, **extra)
    return html.Table(style={"borderCollapse": "collapse", "flex": "1 1 380px", "alignSelf": "flex-start"}, children=[
        html.Thead(html.Tr([cell(html.Th, h, i, scope="col") for i, h in enumerate(headings)])),
        html.Tbody([html.Tr([cell(html.Td, v, i) for i, v in enumerate(row)]) for row in rows])])


def slicer(label, id_, options, width):
    return html.Div(style={"width": width, "maxWidth": "100%"}, children=[
        html.Label(label, htmlFor=id_, style={**SMALL, "display": "block", "marginBottom": 6}),
        dcc.Dropdown(id=id_, options=options, value=ALL, clearable=False, searchable=id_ == "country")])


def tile(label, id_):
    return html.Div(style={**CARD, "flex": "1 1 200px"}, children=[
        html.Div(label, style=SMALL),
        html.Div(id=id_, style={"fontSize": 30, "fontWeight": 600, "lineHeight": 1.3}),
        html.Div(id=f"{id_}-note", style=SMALL)])


def chart(id_):
    return html.Div(style={**CARD, "flex": "1 1 440px"}, children=[
        html.H2(id=f"{id_}-title", style={"fontSize": 16, "margin": "0 0 12px"}),
        dcc.Graph(id=id_, config={"displayModeBar": False})])


def drawer(label, id_):
    return html.Details(style={**CARD, "marginBottom": 16}, children=[
        html.Summary(label, style={"cursor": "pointer", "fontWeight": 600}),
        html.Div(id=id_, style={"display": "flex", "flexWrap": "wrap", "gap": "24px 32px", "marginTop": 12,
                                "maxHeight": 460, "overflow": "auto"})])


def legend_key(sex):
    return html.Span([html.Span(style={"display": "inline-block", "width": 12, "height": 12, "borderRadius": 3,
                                       "marginRight": 6, "background": COLORS[sex]}), sex])


COUNTRY_COUNTS = ATHLETES["country"].value_counts().sort_index()
TILES = {"athletes": "Athletes", "weight": "Average weight (lbs)", "age": "Average age",
         "points": "Average points per workout"}
CHARTS = ["countries", "weights", "cuts", "ages"]

app = Dash(__name__, title="CrossFit Games 2019 Dashboard")
app.index_string = app.index_string.replace("<body>", '<body style="margin:0">')
app.layout = html.Div(
    style={"fontFamily": FONT, "color": INK, "background": "#f9f9f9", "padding": 24, "minHeight": "100vh",
           "boxSizing": "border-box"},
    children=html.Div(style={"maxWidth": 1160, "margin": "0 auto"}, children=[
        html.H1("CrossFit Games 2019 Dashboard", style={"margin": "0 0 4px", "fontSize": 28}),
        html.Div(id="scope", style={"color": MUTED, "marginBottom": 20}),
        html.Div(style={**ROW, "alignItems": "flex-end"}, children=[
            slicer("Gender", "sex", [{"label": "Men and women", "value": ALL}] + SEXES, 200),
            slicer("Age group", "group", [{"label": "All age groups", "value": ALL}] + GROUPS, 200),
            slicer("Country", "country", [{"label": "All countries", "value": ALL}] + [
                {"label": f"{name} ({n})", "value": name} for name, n in COUNTRY_COUNTS.items()], 280),
            html.Div([legend_key(sex) for sex in SEXES],
                     style={"display": "flex", "gap": 16, "marginLeft": "auto", "fontSize": 13, "paddingBottom": 9})]),
        html.Div(style=ROW, children=[tile(label, id_) for id_, label in TILES.items()]),
        html.Div(style=ROW, children=[chart(id_) for id_ in CHARTS]),
        drawer("View the athletes", "people"),
        drawer("View the chart data as tables", "tables"),
        html.P("Points count every workout, with 0 for workouts after an athlete was cut or withdrew. "
               "The first open workout also gave some athletes negative points. Only one "
               "age-group athlete was cut, so age-group averages run much higher than the open divisions. The men's and women's "
               "open fields were cut to the same sizes, so their lines overlap. Heights are shown as recorded and "
               "are unreliable: the source appears to have read feet and inches as decimal feet (5'10\" became "
               "5'1\"). Nine impossible heights are blank.", style=SMALL),
    ]))


@app.callback(
    Output("scope", "children"),
    *[Output(id_, "children") for id_ in TILES], *[Output(f"{id_}-note", "children") for id_ in TILES],
    *[Output(f"{id_}-title", "children") for id_ in CHARTS], *[Output(id_, "figure") for id_ in CHARTS],
    Output("people", "children"), Output("tables", "children"),
    Input("sex", "value"), Input("group", "value"), Input("country", "value"))
def update_dashboard(sex, group, country):
    field = select(ATHLETES, sex, group)
    people = field if country == ALL else field[field["country"] == country]
    scores = select(SCORES, sex, group, country)
    shown = SEXES if sex == ALL else [sex]

    group_label = {ALL: "all age groups", "Open": "open division"}.get(group, f"ages {group}")
    scope = ", ".join(["Men and women" if sex == ALL else sex, group_label,
                       "all countries" if country == ALL else country])

    nations = people["country"].nunique()
    sex_weights = people.groupby("sex")["weight"].mean()
    values = [f"{len(people):,}", number(people["weight"].mean()), number(people["age"].mean()),
              number(scores["points"].mean())]
    low, high = people["age"].min(), people["age"].max()
    notes = [f"from {nations} {'country' if nations == 1 else 'countries'}",
             ", ".join(f"{name} {number(v)}" for name, v in sex_weights.items()) or "\u00a0",
             "\u00a0" if people.empty else f"everyone is {low}" if low == high else f"from {low} to {high}", "out of 100"]

    countries = by_sex(field, "country")
    weights = people.pivot_table(index="group", columns="sex", values="weight") if len(people) else pd.DataFrame()
    weights = weights.reindex([g for g in GROUPS if g in weights.index])
    cut_group = "Open" if group == ALL else group
    cuts = scores[scores["group"] == cut_group]
    cuts = cuts.pivot_table(index="ordinal", columns="sex", values="competing", aggfunc="sum").astype(int) \
        if len(cuts) else pd.DataFrame()
    ages = by_sex(people, "band", AGE_BANDS)

    titles = ["Athletes by country (top 10)" if country == ALL else f"Athletes by country ({country} highlighted)",
              "Average weight by division (lbs)",
              "Athletes still competing, by workout "
              f"({'open division' if cut_group == 'Open' else 'ages ' + cut_group})", "Athletes by age"]
    figures = [country_figure(countries, country), weight_figure(weights), cut_figure(cuts), age_figure(ages)]

    ordered = people.assign(g=people["group"].map(GROUPS.index), r=people["rank"].str.extract(r"(\d+)")[0].astype(float))
    ordered = ordered.sort_values(["g", "sex", "r"], kind="stable")
    roster = table(["Athlete", "Country", "Division", "Rank", "Status", "Points", "Age", "Weight (lbs)", "Height (in)"],
                   [[p.name, p.country, p.division, p.rank, p.status, p.points, p.age, number(p.weight),
                     "" if pd.isna(p.height) else number(p.height)] for p in ordered.itertuples(index=False)], left=3)
    by_country = people.groupby("country").size().sort_values(ascending=False, kind="stable")
    avg_points = scores.groupby("country")["points"].mean()
    tables = [
        table(["Country", "Athletes", "Avg points"], [[c, n, number(avg_points[c])] for c, n in by_country.items()]),
        table(["Avg weight (lbs)", *weights.columns],
              [[g, *("" if pd.isna(v) else number(v) for v in row)] for g, row in zip(weights.index, weights.values)]),
        table(["Workout", *(f"{s} competing" for s in cuts.columns)],
              [[i, *row] for i, row in zip(cuts.index, cuts.values)]),
        table(["Age", *shown], [[band, *row] for band, row in zip(ages.index, ages[shown].values) if row.sum()])]
    return scope, *values, *notes, *titles, *figures, roster, tables


if __name__ == "__main__":
    app.run(debug=False)
