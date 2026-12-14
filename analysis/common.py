"""Shared helpers: load extracted rounds, cluster plant spots into sites, nearest site."""
import glob
import json

import numpy as np
from sklearn.cluster import KMeans

N_SITES = {"haven": 3, "lotus": 3}


def load(out_dir):
    rounds, names = [], {}
    for fn in glob.glob(f"{out_dir}/*.json"):
        try:
            d = json.load(open(fn, encoding="utf-8"))
        except ValueError:
            continue
        for gid, gm in d["games"].items():
            names.update(gm["teams"])
        for r in d["rounds"]:
            if r["t0"] is None or not r["att"] or not r["def"]:
                continue
            r["date"] = d["date"]
            r["event"] = d["event"]
            rounds.append(r)
    return rounds, names


def site_model(rounds):
    """Cluster plant positions per map into sites; return {map: (centroids, sizes)}."""
    by_map = {}
    for r in rounds:
        p = r["plant"]
        if p and p["x"] is not None:
            by_map.setdefault(r["map"], []).append((p["x"], p["y"]))
    models = {}
    for m, pts in by_map.items():
        k = N_SITES.get(m, 2)
        X = np.array(pts)
        km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(X)
        # spread: 95th percentile distance to own centroid
        d = np.linalg.norm(X - km.cluster_centers_[km.labels_], axis=1)
        models[m] = {"c": km.cluster_centers_, "n": np.bincount(km.labels_).tolist(), "p95_cm": float(np.percentile(d, 95))}
    return models


def nearest(models, m, x, y):
    c = models[m]["c"]
    d = np.hypot(c[:, 0] - x, c[:, 1] - y)
    return int(np.argmin(d)), float(d.min())
