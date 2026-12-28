"""Build a portable page with embedded station statistics."""
from cycles.db import ROOT


def build(flows, output=ROOT / "outputs/map.html"):
    template = (ROOT / "cycles/map.html").read_text(encoding="utf-8")
    basemap = (ROOT / "data/london.json").read_text(encoding="utf-8").replace("<", r"\u003c")
    records = flows.to_json(orient="records").replace("<", r"\u003c")
    output.write_text(template.replace("__BASEMAP__", basemap).replace("__DATA__", records), encoding="utf-8")
