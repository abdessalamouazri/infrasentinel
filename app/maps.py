"""Folium maps shown inside Streamlit."""
import folium
import matplotlib.pyplot as plt
import streamlit.components.v1 as components

from infrasentinel import Settings

LEVEL_COLOR = {"critical": "red", "high": "orange", "medium": "beige", "low": "green"}
STATUS_COLOR = {"ok": "green", "weak signal": "orange", "was frozen": "orange", "low battery": "orange",
                "silent (dead?)": "red"}


def base_map(r):
    net = r.network
    m = folium.Map(location=[net.nodes["lat"].mean(), net.nodes["lon"].mean()], zoom_start=15)
    cmap, top = plt.get_cmap("YlOrRd"), r.pipes_risk["preventive_risk"].max()
    for pid, p in r.pipes_risk.iterrows():
        a, b = net.pos.loc[p["from_node"]], net.pos.loc[p["to_node"]]
        rgb = cmap(0.15 + 0.85 * p["preventive_risk"] / top)[:3]
        folium.PolyLine([[a["lat"], a["lon"]], [b["lat"], b["lon"]]], weight=3 + p["diameter_mm"] / 60,
                        color=f"#{int(255 * rgb[0]):02x}{int(255 * rgb[1]):02x}{int(255 * rgb[2]):02x}",
                        tooltip=f"{pid} · {p['material']}, {p['age_years']} y · preventive risk {p['preventive_risk']}"
                        ).add_to(m)
    for pl in r.places.itertuples():
        folium.Marker([pl.lat, pl.lon], tooltip=pl.name,
                      icon=folium.Icon(color="blue", icon="plus" if pl.kind == "hospital" else "info-sign")).add_to(m)
    return m


def add_sensors(m, r):
    health = r.cleaned.health
    for s in r.data.sensors.itertuples():
        status = health.loc[s.sensor_id, "status"]
        folium.CircleMarker([s.lat, s.lon], radius=5, color=STATUS_COLOR.get(status, "gray"), fill=True,
                            fill_opacity=0.9, tooltip=f"{s.sensor_id} ({s.type}) · {status}").add_to(m)


def add_incidents(m, r):
    for inc in r.incidents.itertuples():
        for c in r.candidates[r.candidates["incident_id"] == inc.incident_id].itertuples():
            folium.CircleMarker([c.lat, c.lon], radius=6 + c.confidence_pct / 6, color=LEVEL_COLOR[inc.level],
                                fill=True, fill_opacity=0.6,
                                popup=f"<b>{inc.incident_id}</b> {inc.kind}<br>pipe {c.pipe_id} · {c.confidence_pct}%"
                                      f"<br>risk {inc.risk} ({inc.level})<br>{inc.action}").add_to(m)


def add_routes(m, r, colors=("blue", "purple")):
    net, depot = r.network, Settings().depot
    for (team, day), jobs in r.plan.groupby(["team", "date"]):
        stops = [depot, *jobs["node"], depot]
        path = [stops[0]]
        for a, b in zip(stops, stops[1:], strict=False):
            path += net.shortest_path(a, b)[0][1:]
        color = colors[sorted(r.plan["team"].unique()).index(team) % len(colors)]
        folium.PolyLine([[net.pos.loc[n, "lat"], net.pos.loc[n, "lon"]] for n in path], color=color, weight=5,
                        opacity=0.6, tooltip=f"{team} · {day:%a %d %b}").add_to(m)


def show(m, height=560):
    components.html(m.get_root().render(), height=height)
