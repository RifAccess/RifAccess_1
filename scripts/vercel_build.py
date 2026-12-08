"""Build Vercel : recalcule les indicateurs à partir des données versionnées, comme le décrit le README.

Lancé par Vercel après l'installation des dépendances (voir pyproject.toml). Les étapes sont celles de la
section Utilisation du README ; les fichiers intermédiaires inutiles à l'application sont ensuite retirés
pour garder la fonction sous la taille maximale.
"""
import io
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMUNES = ROOT / "data" / "external" / "morocco-communes"
REPO = "https://github.com/zkousama/morocco-communes"
COMMIT = "4ec363333fea43e712820e20f59532bac5df0b07"


def run(*args):
    print("+", " ".join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True)


def fetch_communes():
    """Limites communales (dépôt morocco-communes, commit fixé) : seul data/v1/geometry est utilisé."""
    target = COMMUNES / "data" / "v1" / "geometry"
    if target.is_dir() and any(target.glob("*.topojson")):
        return
    try:
        run("git", "clone", "--quiet", f"{REPO}.git", COMMUNES)
        run("git", "-C", COMMUNES, "checkout", "--quiet", COMMIT)
        return
    except (OSError, subprocess.CalledProcessError):
        shutil.rmtree(COMMUNES, ignore_errors=True)
    print("+ téléchargement de l'archive morocco-communes", COMMIT[:7], flush=True)
    with urllib.request.urlopen(f"{REPO}/archive/{COMMIT}.tar.gz", timeout=120) as r:
        payload = r.read()
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as tar:
        for member in tar.getmembers():
            parts = Path(member.name).parts
            if len(parts) > 4 and parts[1:4] == ("data", "v1", "geometry") and member.isfile():
                dest = target / Path(*parts[4:])
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(tar.extractfile(member).read())


def prune():
    """Retire ce que l'application ne lit pas : fichiers intermédiaires et tests des bibliothèques."""
    for rel in ("data/raw/osm/roads.gpkg", "data/raw/osm/facilities.gpkg", "data/raw/osm/overpass_tta_20261208.json.gz",
                "data/raw/services/facilities.gpkg", "data/staging", "data/external/morocco-communes/.git",
                "docs", "tests"):
        p = ROOT / rel
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    geometry = COMMUNES / "data" / "v1" / "geometry"
    if geometry.is_dir():
        keep = ROOT / "data" / "external" / "_geometry"
        shutil.move(geometry, keep)
        shutil.rmtree(COMMUNES)
        geometry.parent.mkdir(parents=True)
        shutil.move(keep, geometry)
    site = Path(sys.prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    for pkg in ("numpy", "pandas", "scipy", "shapely", "pyproj", "pyogrio", "geopandas", "networkx"):
        base = site / pkg
        if base.is_dir():
            for tests in [p for p in base.rglob("tests") if p.is_dir()]:
                shutil.rmtree(tests, ignore_errors=True)


if __name__ == "__main__":
    fetch_communes()
    py = sys.executable
    run(py, "ingestion/osm/from_overpass.py", "data/raw/osm/overpass_tta_20261208.json.gz")
    run(py, "ingestion/services/merge_official.py")
    run(py, "-m", "rifaccess.pipeline")
    run(py, "scripts/03_synthese_resultats.py")
    prune()
    print("Build RifAccess terminé.", flush=True)
