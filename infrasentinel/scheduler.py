"""Step 6b: the weekly plan for the teams (greedy EDF + nearest neighbour, notebook 6)."""
import pandas as pd

from infrasentinel.config import Settings
from infrasentinel.network import Network

N_DAYS = 5


class Scheduler:
    def __init__(self, net: Network, cfg: Settings, start: pd.Timestamp):
        self.net, self.cfg, self.start = net, cfg, start
        self._cache: dict[tuple, float] = {}

    def travel_min(self, a: str, b: str) -> float:
        if (a, b) not in self._cache:
            self._cache[(a, b)] = self.net.shortest_path(a, b)[1] / self.cfg.speed_m_per_min
        return self._cache[(a, b)]

    def _day_start(self, day: int) -> pd.Timestamp:
        return self.start.normalize() + pd.Timedelta(days=day, hours=self.cfg.work_hours[0])

    def _try(self, state: dict, job: dict) -> dict | None:
        """When would this team do the job? Moves to the next day if it does not fit."""
        day, clock, at = state["day"], state["clock"], state["at"]
        while day < N_DAYS:
            begin = clock + pd.Timedelta(minutes=self.travel_min(at, job["node"]))
            end = begin + pd.Timedelta(hours=job["hours"])
            back = pd.Timedelta(minutes=self.travel_min(job["node"], self.cfg.depot))
            if end + back <= self.start.normalize() + pd.Timedelta(days=day, hours=self.cfg.work_hours[1]):
                return {"day": day, "start": begin, "end": end}
            day, at = day + 1, self.cfg.depot
            clock = self._day_start(day)
        return None

    def plan(self, jobs: list[dict]) -> pd.DataFrame:
        state = {t: {"day": 0, "clock": self._day_start(0), "at": self.cfg.depot} for t in self.cfg.teams}
        rows = []
        for job in sorted(jobs, key=lambda j: (j["deadline"], -j["risk"])):     # Earliest Deadline First
            options = {t: o for t in self.cfg.teams if (o := self._try(state[t], job))}
            if not options:
                continue
            team = min(options, key=lambda t: options[t]["end"])
            o = options[team]
            state[team] = {"day": o["day"], "clock": o["end"], "at": job["node"]}
            rows.append({**job, "team": team, "date": o["start"].date()})
        plan = pd.DataFrame(rows)
        if plan.empty:
            return plan
        days = [self._reorder(day) for _, day in plan.groupby(["team", "date"])]
        plan = pd.concat(days).reset_index(drop=True)
        plan["deadline_met"] = plan["end"] <= plan["deadline"]
        return plan

    def driven_m(self, nodes: list[str]) -> float:
        stops = [self.cfg.depot, *nodes, self.cfg.depot]
        return sum(self.travel_min(a, b) * self.cfg.speed_m_per_min for a, b in zip(stops, stops[1:], strict=False))

    def _reorder(self, day: pd.DataFrame) -> pd.DataFrame:
        """Inside one day, visit the closest job next (nearest neighbour), then set the times."""
        left, at, order = list(day.index), self.cfg.depot, []
        while left:
            nxt = min(left, key=lambda i: self.travel_min(at, day.loc[i, "node"]))
            order.append(nxt)
            left.remove(nxt)
            at = day.loc[nxt, "node"]
        better = day.loc[order]
        if self.driven_m(list(better["node"])) >= self.driven_m(list(day["node"])):
            better = day
        clock, at, rows = self._day_start((pd.Timestamp(day["date"].iloc[0]) - self.start.normalize()).days), self.cfg.depot, []
        for job in better.to_dict("records"):
            drive = self.travel_min(at, job["node"])
            begin = clock + pd.Timedelta(minutes=drive)
            clock = begin + pd.Timedelta(hours=job["hours"])
            rows.append({**job, "drive_min": round(drive), "start": begin.round("min"), "end": clock.round("min")})
            at = job["node"]
        return pd.DataFrame(rows)
