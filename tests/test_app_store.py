"""Routes de l'API sur un jeu de test fictif passé par le pipeline (aucun fichier de data/ n'est lu)."""
import gzip
import json

import geopandas as gpd
import pandas as pd
import pytest
from fastapi.encoders import jsonable_encoder
from shapely.geometry import box

from app.api import main, store
from rifaccess.config import load_config
from rifaccess.pipeline import run

from jeu_de_test import write_config

COMMUNE = "0130100"


@pytest.fixture
def test_store(tmp_path, monkeypatch):
    # codes à 13 chiffres de la forme HCP : la commune se lit dans le préfixe, comme pour les vrais douars
    cp = write_config(tmp_path, seed=42, id_prefix=COMMUNE + "101",
                      paths={k: str(tmp_path / "data" / k.removesuffix("_dir")) for k in
                             ("staging_dir", "core_dir", "analytics_dir")})
    cfg = load_config(cp)
    run(cp)
    ids = pd.read_csv(tmp_path / "entrees" / "douars.csv", dtype={"douar_id": str})["douar_id"].drop_duplicates()

    processed = tmp_path / "data" / "processed"
    processed.mkdir()
    pd.DataFrame({"douar_id": ids, "commune_code_7": COMMUNE,
                  "province_ar": "شفشاون", "cercle_ar": "Cercle"}).to_csv(processed / "douars.csv", index=False)
    pd.DataFrame({"douar_id": ids.iloc[:1], "dist_paved_road_km": [1]}).to_csv(
        processed / "hcp_declared_distances.csv", index=False)
    boundaries = gpd.GeoDataFrame({"commune_code_7": [COMMUNE], "commune_ar": ["Commune"],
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


def test_dashboard_routes(test_store):
    s = test_store
    assert payload(main.meta())["run"]["data_mode"] == "REEL"
    for endpoint in (main.summary, main.region, main.communes, main.provinces,
                     main.douars, main.facilities, main.roads, main.quality):
        payload(endpoint())
    payload(main.search("fictif"))
    assert len(payload(main.facilities())["features"]) == 12
    assert all(f["properties"]["src"] == "osm" for f in payload(main.facilities())["features"])
    located = s.douars[s.douars.analysable.astype(bool)]
    assert (located["province"] == "Chefchaouen").all()
    assert (located["commune_code_7"] == "0130100").all()
    assert payload(main.meta())["provinces"] == ["Chefchaouen"]
    commune = payload(main.communes())["features"][0]["properties"]
    assert commune["n_located"] == len(located)
    assert commune["school_med_km"] == payload(main.meta())["region"]["school"]["median_net_km"]
    # la commune se lit dans le code HCP, y compris pour le douar sans coordonnées (jamais placé)
    assert (s.douars["commune_code_7"] == COMMUNE).all()
    no_xy = s.douars[s.douars.douar_key == COMMUNE + "101005"]
    assert len(no_xy) == 1 and not bool(no_xy["analysable"].iloc[0]) and no_xy.geometry.isna().all()
    for key in s.douars["douar_key"]:
        detail = payload(main.douar(key))
        assert detail["households"] is None
        assert detail["declared"]["suppressed"] is None
    missing_pop = s.douars.loc[s.douars.population.isna(), "douar_key"].iloc[0]
    assert payload(main.douar(missing_pop))["population"] is None
    for i in s.roads.index:
        assert payload(main.road(int(i)))["name"] is None


def test_existing_facility_metadata_is_preserved(test_store):
    path = store.ROOT / "data" / "core" / "dim_facility.gpkg"
    fac = gpd.read_file(path).assign(category="primaire", source="official", geoloc_status="confirmed")
    fac.to_file(path, driver="GPKG")
    s = store.Store()
    assert (s.facilities["source"] == "official").all()
    assert (s.facilities["geoloc_status"] == "confirmed").all()
    assert (s.facilities.loc[s.facilities.facility_type == "school", "group"] == "primaire").all()
