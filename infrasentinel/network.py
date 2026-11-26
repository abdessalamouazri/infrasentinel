"""The water network as a graph, plus small geometry helpers."""
import networkx as nx
import numpy as np
import pandas as pd

M_PER_DEG_LAT = 111_000


class Network:
    def __init__(self, nodes: pd.DataFrame, pipes: pd.DataFrame):
        self.nodes = nodes
        self.pos = nodes.set_index("node_id")[["lat", "lon"]]
        self.pipes = pipes.copy()
        a = self.pos.loc[self.pipes["from_node"]].to_numpy()
        b = self.pos.loc[self.pipes["to_node"]].to_numpy()
        self.pipes["mid_lat"] = (a[:, 0] + b[:, 0]) / 2
        self.pipes["mid_lon"] = (a[:, 1] + b[:, 1]) / 2
        self.pipe = self.pipes.set_index("pipe_id")

        self.graph = nx.Graph()
        for p in self.pipes.itertuples():
            self.graph.add_edge(p.from_node, p.to_node, pipe_id=p.pipe_id, length_m=p.length_m)

        self.m_per_deg_lon = M_PER_DEG_LAT * np.cos(np.radians(nodes["lat"].mean()))

    def shortest_path(self, a: str, b: str) -> tuple[list[str], float]:
        path = nx.shortest_path(self.graph, a, b, weight="length_m")
        return path, nx.path_weight(self.graph, path, weight="length_m")

    def distances_from(self, node: str) -> dict[str, float]:
        return nx.single_source_dijkstra_path_length(self.graph, node, weight="length_m")

    def metres(self, lat1, lon1, lat2, lon2):
        return np.hypot((lat1 - lat2) * M_PER_DEG_LAT, (lon1 - lon2) * self.m_per_deg_lon)

    def near(self, node: str, north_m: float = 0, east_m: float = 0) -> tuple[float, float]:
        """A position a few metres away from a junction."""
        return (self.pos.loc[node, "lat"] + north_m / M_PER_DEG_LAT,
                self.pos.loc[node, "lon"] + east_m / self.m_per_deg_lon)

    def distance_to_segment(self, lat, lon, a, b) -> float:
        """Distance (m) from a point to the segment a-b, both given as (lat, lon)."""
        px, py = (lon - a[1]) * self.m_per_deg_lon, (lat - a[0]) * M_PER_DEG_LAT
        bx, by = (b[1] - a[1]) * self.m_per_deg_lon, (b[0] - a[0]) * M_PER_DEG_LAT
        t = np.clip((px * bx + py * by) / (bx ** 2 + by ** 2), 0, 1)
        return float(np.hypot(px - t * bx, py - t * by))
