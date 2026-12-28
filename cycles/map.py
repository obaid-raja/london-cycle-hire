"""Build a portable page with embedded station statistics."""
from cycles.db import ROOT


def build(flows):
    template = (ROOT / "cycles/map.html").read_text(encoding="utf-8")
    records = flows.to_json(orient="records").replace("<", r"\u003c")
    (ROOT / "outputs/map.html").write_text(template.replace("__DATA__", records), encoding="utf-8")
