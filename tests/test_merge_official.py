"""Fusion listes officielles / OSM, sur données FICTIVES."""
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, box

from ingestion.services.merge_official import merge, read_official

AREA = box(-5.5, 35.0, -5.0, 35.3)          # province fictive couverte par l'officiel


def _official(tmp_path):
    pd.DataFrame({"school_id": ["SCH-1", "SCH-2"], "nom_fr": ["Ecole A", "Ecole B"], "cycle": ["primaire", "college"],
                  "geoloc_status": ["confirme", "non_trouve"], "lat": ["35.1", None], "lon": ["-5.2", None]}
                 ).to_csv(tmp_path / "s.csv", index=False)
    pd.DataFrame({"facility_id": ["HLT-1"], "nom": ["CSR X"], "categorie_libelle": ["Dispensaire rural"],
                  "geoloc_status": ["approximatif"], "lat": ["35.2"], "lon": ["-5.3"]}).to_csv(tmp_path / "h.csv", index=False)
    s, s_miss = read_official(tmp_path / "s.csv", "school")
    h, h_miss = read_official(tmp_path / "h.csv", "health")
    return s, s_miss, h, h_miss


def test_official_replaces_osm_only_inside_province(tmp_path):
    s, s_miss, h, h_miss = _official(tmp_path)
    osm = gpd.GeoDataFrame({"facility_id": ["node/1", "node/2", "node/3"], "facility_type": ["school", "health", "school"],
                            "name": ["osm in", "osm in", "osm out"], "validation_status": "unverified"},
                           geometry=[Point(-5.2, 35.1), Point(-5.1, 35.2), Point(-4.5, 35.1)], crs="EPSG:4326")
    out, removed = merge(osm, s, h, AREA)
    assert removed == 2                                            # OSM retiré dans la province officielle
    assert set(out.facility_id) == {"SCH-1", "HLT-1", "node/3"}    # OSM gardé hors de la province
    assert s_miss == 1 and "SCH-2" not in set(out.facility_id)     # « non_trouve » compté, jamais placé
    assert out.set_index("facility_id").loc["node/3", "source"] == "osm"
    assert out.set_index("facility_id").loc["HLT-1", "geoloc_status"] == "approximatif"
    assert set(out.facility_type) == {"school", "health"}
