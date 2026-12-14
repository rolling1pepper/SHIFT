"""Download map metadata (named callout points with world coordinates) from the community API valorant-api.com.

Usage:  python analysis/fetch_callouts.py [--out derived/maps.json]

The callout coordinates are in the same world coordinate system as GRID positions (checked: plant spots on
Haven/Bind fall on the right "Site" callouts in 93%/97% of rounds). Callouts are POINTS, not polygons, so a
nearest-point lookup is a Voronoi approximation; on Pearl and Sunset plants land nearest to neighbouring
callouts ("A Main", "B Market"), so use superRegion letters or refine zones there.
This is public game metadata, not hackathon data, but it is still a third-party source: credit it.
"""
import argparse
import json
import os
import urllib.request

URL = "https://valorant-api.com/v1/maps"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="derived/maps.json")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with urllib.request.urlopen(URL, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f)
    maps = [m for m in data["data"] if m.get("callouts") and m.get("xMultiplier")]
    print(f"saved {a.out}: {len(maps)} maps with callouts:", ", ".join(m["displayName"] for m in maps))


if __name__ == "__main__":
    main()
