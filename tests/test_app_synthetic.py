"""Exercise the dashboard with pipeline outputs lacking optional real-data fields."""
import gzip
import json

import geopandas as gpd
import pandas as pd
import pytest
import yaml
from fastapi.encoders import jsonable_encoder
from shapely.geometry import box

from app.api import main, store
from rifaccess.config import load_config
from rifaccess.pipeline import run


@pytest.fixture
def synthetic_store(tmp_path, monkeypatch):
    cfg = {k: v for k, v in load_config().items() if k != "_root"}
    cfg.update(data_mode="synthetic", paths={
        k: str(tmp_path / "data" / k.removesuffix("_dir")) for k in cfg["paths"]})
    cp = tmp_path / "config.yaml"
    cp.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    run(cp, seed=42)

    processed = tmp_path / "data" / "processed"
    processed.mkdir()
    pd.DataFrame({"douar_id": ["0130100101001"], "commune_code_7": ["0130100"],
                  "province_ar": ["شفشاون"], "cercle_ar": ["Cercle"]}).to_csv(processed / "douars.csv", index=False)
    pd.DataFrame({"douar_id": ["0130100101001"], "dist_paved_road_km": [1]}).to_csv(
        processed / "hcp_declared_distances.csv", index=False)
    boundaries = gpd.GeoDataFrame({"commune_code_7": ["0130100"], "commune_ar": ["Commune"],
                                  "name_osm_latin": ["Commune"], "area_km2": [100]},
                                 geometry=[box(*cfg["study_bbox"])], crs="EPSG:4326")
    boundaries.to_file(processed / "communes.gpkg", driver="GPKG")
    allc = boundaries.rename(columns={"commune_ar": "name"}).assign(code="010130100")
    read_file = gpd.read_file

    def read_layer(path, *args, **kwargs):
        if str(path).endswith("01.topojson"):
            return allc.copy()
        return read_file(path, *args, **kwargs)

    monkeypatch.setattr(store, "ROOT", tmp_path)
    monkeypatch.setattr(store, "load_config", lambda: load_config(cp))
    monkeypatch.setattr(gpd, "read_file", read_layer)
    s = store.Store()
    monkeypatch.setattr(main, "S", s)
    monkeypatch.setattr(main, "CACHE", {})
    return s


def payload(value):
    if hasattr(value, "body"):
        return json.loads(gzip.decompress(value.body))
    return json.loads(json.dumps(jsonable_encoder(value), allow_nan=False))


def test_synthetic_dashboard_routes(synthetic_store):
    s = synthetic_store
    assert payload(main.meta())["run"]["data_mode"] == "SYNTHETIQUE"
    for endpoint in (main.summary, main.region, main.communes, main.provinces,
                     main.douars, main.facilities, main.roads, main.quality):
        payload(endpoint())
    payload(main.search("fictif"))
    assert len(payload(main.facilities())["features"]) == 12
    assert all(f["properties"]["src"] == "synthetic" for f in payload(main.facilities())["features"])
    located = s.douars[s.douars.analysable.astype(bool)]
    assert (located["province"] == "Chefchaouen").all()
    assert (located["commune_code_7"] == "0130100").all()
    assert payload(main.meta())["provinces"] == ["Chefchaouen"]
    commune = payload(main.communes())["features"][0]["properties"]
    assert commune["n_located"] == len(located)
    assert commune["school_med_km"] == payload(main.meta())["region"]["school"]["median_net_km"]
    assert s.douars.loc[s.douars.douar_key == "SYN-D005", "commune_code_7"].isna().all()
    within = s.douars.geometry.within(s.communes.geometry.iloc[0])
    assert s.douars["commune_code_7"].notna().equals(within)
    for key in s.douars["douar_key"]:
        detail = payload(main.douar(key))
        assert detail["households"] is None
        assert detail["declared"]["suppressed"] is None
    missing_pop = s.douars.loc[s.douars.population.isna(), "douar_key"].iloc[0]
    assert payload(main.douar(missing_pop))["population"] is None
    for i in s.roads.index:
        assert payload(main.road(int(i)))["name"] is None


def test_existing_facility_metadata_is_preserved(synthetic_store):
    path = store.ROOT / "data" / "core" / "dim_facility.gpkg"
    fac = gpd.read_file(path).assign(category="primaire", source="official", geoloc_status="confirmed")
    fac.to_file(path, driver="GPKG")
    s = store.Store()
    assert (s.facilities["source"] == "official").all()
    assert (s.facilities["geoloc_status"] == "confirmed").all()
    assert (s.facilities.loc[s.facilities.facility_type == "school", "group"] == "primaire").all()
