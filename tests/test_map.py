import pandas as pd

from cycles.db import ROOT
from cycles.map import build


def test_offline_map_matches_published_data(tmp_path):
    flows = pd.read_csv(ROOT / "outputs/tables/station_flows.csv", dtype={"station_id": str})
    page = tmp_path / "map.html"
    build(flows, page)
    html = page.read_text(encoding="utf-8")
    assert html == (ROOT / "outputs/map.html").read_text(encoding="utf-8")
    assert "__BASEMAP__" not in html and "__DATA__" not in html
    assert "default-src 'none'" in html
    assert "tile.openstreetmap.org" not in html and "<script src=" not in html
    assert '"river":"M' in html and '"roads":"M' in html
    assert "OpenStreetMap contributors" in html
    assert html.count('"net_per_day":') == len(flows)
