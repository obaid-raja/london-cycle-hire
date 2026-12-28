"""Convert a London OpenStreetMap extract to compact drawing paths for the offline map.

Run python -m cycles.basemap extract.json on an Overpass JSON response to QUERY.
The bundled extract can be used directly. No requests are made by the pipeline.
"""
import json
import sys
from pathlib import Path

from cycles.db import ROOT

QUERY = """
[out:json][timeout:45][bbox:51.438,-0.26,51.565,0.025];
(
  way[highway~"^(motorway|trunk|primary|secondary|tertiary)$"];
  way[waterway=river][name="River Thames"];
  way[leisure=park];
  node[place~"^(suburb|quarter)$"][name];
);
out geom(51.43,-0.27,51.57,0.03);
"""


def xy(point):
    # Local equirectangular projection in metres, matching cycles/map.html.
    return round((point["lon"] + .12) * 69300), round((51.51 - point["lat"]) * 111200)


def paths(elements):
    layers = {key: [] for key in ("parks", "roads", "main", "river", "labels")}
    for feature in elements:
        tags = feature["tags"]
        if feature["type"] == "node":
            layers["labels"].append([*xy(feature), tags["name"]])
            continue
        if tags.get("leisure") == "park":
            kind = "parks"
        elif tags.get("waterway") == "river":
            kind = "river"
        else:
            kind = "roads" if tags["highway"] in ("tertiary", "secondary") else "main"
        points = feature["geometry"]
        if kind == "parks" and (None in points or points[0] != points[-1]):
            continue
        previous = None
        for point in points:
            if point is None:
                previous = None
                continue
            x, y = xy(point)
            if previous is None:
                layers[kind].append(f"M{x},{y}")
            elif previous != (x, y):
                layers[kind].append(f"l{x-previous[0]},{y-previous[1]}")
            previous = x, y
    for key in ("parks", "roads", "main", "river"):
        layers[key] = "".join(layers[key])
    return layers


if __name__ == "__main__":
    source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    layers = paths(source["elements"])
    if source.get("remark") or not all(layers.values()):
        raise ValueError("Incomplete London extract")
    layers["source"] = "© OpenStreetMap contributors, ODbL 1.0, " + source["osm3s"]["timestamp_osm_base"]
    (ROOT / "data/london.json").write_text(json.dumps(layers, separators=(",", ":")) + "\n", encoding="utf-8")
