"""Collecte Overpass -> roads.gpkg / facilities.gpkg (même schéma que extract_osm.py). Collecte FICTIVE minimale."""
import gzip
import json
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]


def test_collecte_overpass(tmp_path):
    col = {"format": "rifaccess-overpass-v1", "endpoint": "test", "osm_base": ["2026-12-08T00:00:00Z"],
           "roads": [[1, {"highway": "track", "surface": "gravel"}, [[-5.30, 35.10], [-5.29, 35.11]]],
                     [1, {"highway": "track", "surface": "gravel"}, [[-5.30, 35.10], [-5.29, 35.11]]],   # doublon de tuiles
                     [2, {"highway": "primary", "name": "N2"}, [[-4.00, 35.50], [-3.99, 35.51]]],       # hors emprise
                     [3, {"highway": "tertiary"}, [[-5.28, 35.12]]]],                                      # un seul sommet
           "facilities": [{"type": "node", "id": 10, "tags": {"amenity": "school", "name": "École"}, "lat": 35.105, "lon": -5.295},
                          {"type": "way", "id": 11, "tags": {"healthcare": "centre"}, "lat": 35.106, "lon": -5.296},
                          {"type": "node", "id": 12, "tags": {"amenity": "pharmacy"}, "lat": 35.107, "lon": -5.297},
                          {"type": "node", "id": 10, "tags": {"amenity": "school"}, "lat": 35.105, "lon": -5.295}]}
    src = tmp_path / "collecte.json.gz"
    src.write_bytes(gzip.compress(json.dumps(col).encode()))
    gpd.GeoDataFrame(geometry=[box(-5.32, 35.08, -5.26, 35.14)], crs="EPSG:4326").to_file(tmp_path / "area.gpkg", driver="GPKG")
    subprocess.run([sys.executable, str(ROOT / "ingestion/osm/from_overpass.py"), str(src), "--area", str(tmp_path / "area.gpkg"),
                    "--buffer-m", "0", "--out", str(tmp_path / "osm")], check=True, capture_output=True)
    roads = gpd.read_file(tmp_path / "osm/roads.gpkg")
    fac = gpd.read_file(tmp_path / "osm/facilities.gpkg")
    assert list(roads["road_segment_id"]) == ["way/1"] and roads.loc[0, "surface"] == "gravel"
    assert sorted(fac["facility_id"]) == ["node/10", "way/11"]
    assert set(fac["facility_type"]) == {"school", "health"} and (fac["source"] == "osm").all()
    meta = json.loads((tmp_path / "osm/osm_extract_metadata.json").read_text(encoding="utf-8"))
    assert meta["n_roads"] == 1 and meta["osm_base_max"] == "2026-12-08T00:00:00Z"


def test_collecte_par_tuiles(tmp_path):
    """collect_overpass : une tuile saturée est découpée en quatre ; la sortie est lisible par from_overpass.py."""
    sys.path.insert(0, str(ROOT / "ingestion/osm"))
    import collect_overpass as co

    road = {"type": "way", "id": 1, "tags": {"highway": "track"}, "geometry": [{"lat": 35.10, "lon": -5.30}, {"lat": 35.11, "lon": -5.29}]}
    calls = []

    def get(b):   # instance fictive : la grande tuile ouest échoue, ses quarts répondent
        calls.append(b)
        if b == (-5.4, 35.0, -5.3, 35.1):
            return None
        els = [road] if b[0] <= -5.30 <= b[2] and b[1] <= 35.10 <= b[3] else []
        return {"elements": els, "osm3s": {"timestamp_osm_base": "2026-12-08T00:00:00Z"}}

    els, bases = co.collect(get, (-5.4, 35.0, -5.2, 35.1), 0.1)
    assert len(calls) == 2 + 4 and len(set(bases)) == 1
    fac = [{"type": "way", "id": 11, "tags": {"healthcare": "centre"}, "center": {"lat": 35.106, "lon": -5.296}},
           {"type": "node", "id": 10, "tags": {"amenity": "school"}, "lat": 35.105, "lon": -5.295}]
    col = co.build(els, fac, bases, endpoint="test")
    assert len(col["roads"]) == 1 and col["roads"][0][2] == [[-5.30, 35.10], [-5.29, 35.11]]
    src = tmp_path / "collecte.json.gz"
    src.write_bytes(gzip.compress(json.dumps(col).encode()))
    gpd.GeoDataFrame(geometry=[box(-5.32, 35.08, -5.26, 35.14)], crs="EPSG:4326").to_file(tmp_path / "area.gpkg", driver="GPKG")
    subprocess.run([sys.executable, str(ROOT / "ingestion/osm/from_overpass.py"), str(src), "--area", str(tmp_path / "area.gpkg"),
                    "--buffer-m", "0", "--out", str(tmp_path / "osm")], check=True, capture_output=True)
    assert sorted(gpd.read_file(tmp_path / "osm/facilities.gpkg")["facility_id"]) == ["node/10", "way/11"]
    assert list(gpd.read_file(tmp_path / "osm/roads.gpkg")["road_segment_id"]) == ["way/1"]
