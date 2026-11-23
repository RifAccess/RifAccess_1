"""Profilage LOCAL du classeur HCP (RGPH 2024) — Phase 1 de la documentation.

Le classeur n'est jamais modifié ni copié. Par défaut le rapport ne contient AUCUNE valeur
de cellule : uniquement structure (feuilles, colonnes, types), comptages, unicité et
agrégats numériques. Utiliser --examples N pour ajouter N valeurs d'exemple par colonne
texte (à n'activer que si c'est permis).

Usage :
    python ingestion/hcp/profile_hcp.py chemin/vers/classeur.xlsx
    python ingestion/hcp/profile_hcp.py chemin/vers/classeur.xlsx --out docs/hcp_data_profile.generated.md
"""
import argparse
import hashlib
import itertools
import re
from datetime import datetime
from pathlib import Path

import pandas as pd


def detect_header_row(raw, max_scan=15):
    """Première ligne dont >= 50 % des cellules non vides sont du texte (hypothèse, à vérifier)."""
    for i in range(min(max_scan, len(raw))):
        row = raw.iloc[i].dropna()
        if len(row) >= 2 and sum(isinstance(v, str) for v in row) / len(row) >= 0.5 \
                and len(row) >= 0.5 * raw.shape[1]:
            return i
    return 0


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def profile_sheet(name, raw, n_examples):
    L = [f"## Feuille « {name} »", ""]
    L.append(f"- Dimensions brutes (lignes × colonnes) : {raw.shape[0]} × {raw.shape[1]}")
    h = detect_header_row(raw)
    L.append(f"- Ligne d'en-tête détectée (index 0) : {h}  *(hypothèse — à vérifier à la main ; "
             f"en-têtes sur plusieurs lignes possibles)*")
    cols = [str(c).strip() if pd.notna(c) else f"<sans_nom_{j}>" for j, c in enumerate(raw.iloc[h])]
    df = raw.iloc[h + 1:].copy()
    df.columns = cols
    df = df.dropna(how="all")
    L.append(f"- Lignes de données (hors lignes totalement vides) : {len(df)}")
    dup_cols = pd.Series(cols)[pd.Series(cols).duplicated(keep=False)].unique().tolist()
    if dup_cols:
        L.append(f"- ⚠ Noms de colonnes dupliqués : {dup_cols}")
    L.append(f"- Lignes entièrement identiques (doublons exacts) : {int(df.duplicated().sum())}")

    # lignes de total / sous-total (risque de double comptage de la population)
    text_cols = [c for c in df.columns if df[c].map(lambda v: isinstance(v, str)).mean() > 0.5]
    tot = pd.Series(False, index=df.index)
    for c in text_cols[:4]:
        tot |= df[c].astype(str).str.contains(r"\btotal\b|ensemble|مجموع", case=False, regex=True, na=False)
    L.append(f"- Lignes ressemblant à un total/sous-total (premières colonnes texte) : {int(tot.sum())}"
             + ("  ⚠ *à exclure avant toute somme de population*" if tot.any() else ""))
    L.append("")
    full = df
    df = df[~tot]          # toutes les statistiques ci-dessous EXCLUENT les lignes de total détectées
    L.append(f"*Statistiques calculées sur {len(df)} lignes (lignes de total détectées exclues).*")
    L.append("")
    L.append("| # | Colonne | Type inféré | Non nuls | Nuls | Valeurs distinctes | Min | Max | Somme |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    num_cols = []
    for j, c in enumerate(df.columns):
        s = df[c]
        conv = pd.to_numeric(s, errors="coerce")
        nn = int(s.notna().sum())
        is_num = nn > 0 and conv.notna().sum() >= 0.9 * nn
        kind = "numérique" if is_num else ("texte" if nn else "vide")
        if is_num:
            num_cols.append(c)
            mn, mx, sm = conv.min(), conv.max(), conv.sum()
            stats = f"{mn:g} | {mx:g} | {sm:,.0f}"
        else:
            stats = " |  | "
        L.append(f"| {j} | {c} | {kind} | {nn} | {len(s) - nn} | {s.nunique(dropna=True)} | {stats} |")
    neg = [c for c in num_cols if (pd.to_numeric(df[c], errors='coerce') < 0).any()]
    if neg:
        L.append(f"\n- ⚠ Valeurs négatives dans : {neg}")
    L.append("")

    # grain : unicité des colonnes texte et des paires (hypothèse de clé)
    cand = [c for c in text_cols if df[c].nunique() > 1][:6]
    L.append("**Grain / clés candidates** *(le nom d'un douar n'est pas supposé unique)*")
    L.append("")
    L.append("| Colonne(s) | Lignes uniques / lignes non nulles | Clé unique ? |")
    L.append("|---|---|---|")
    n = len(df)
    for c in cand:
        u = df[c].nunique()
        L.append(f"| {c} | {u} / {int(df[c].notna().sum())} | {'oui' if u == n else 'non'} |")
    for a, b in itertools.combinations(cand, 2):
        sub = df[[a, b]].dropna()
        u = len(sub.drop_duplicates())
        L.append(f"| {a} + {b} | {u} / {len(sub)} | {'oui' if u == len(sub) == n else 'non'} |")
    L.append("")

    # indices de géolocalisation
    geo_re = re.compile(r"(^|[^a-z])(lat|latitude|lon|lng|long|longitude|x|y)([^a-z]|$)|coord|geom|إحداث", re.I)
    geo = [c for c in df.columns if geo_re.search(c)]
    L.append(f"**Colonnes évoquant des coordonnées (par nom) :** {geo if geo else 'aucune'}")
    L.append("")

    if n_examples:
        L.append(f"**Exemples ({n_examples} valeurs par colonne texte)**")
        for c in text_cols:
            L.append(f"- {c} : {df[c].dropna().astype(str).head(n_examples).tolist()}")
        L.append("")
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("--out", default="docs/hcp_data_profile.generated.md")
    ap.add_argument("--examples", type=int, default=0, help="valeurs d'exemple par colonne texte (défaut : 0)")
    a = ap.parse_args()
    p = Path(a.xlsx)
    sheets = pd.read_excel(p, sheet_name=None, header=None)
    L = ["# Profil du classeur HCP (généré automatiquement)", "",
         f"- Fichier : `{p.name}`  |  taille : {p.stat().st_size / 1e6:.2f} Mo  |  SHA-256 : `{sha256(p)}`",
         f"- Généré le : {datetime.now().isoformat(timespec='seconds')}",
         f"- Feuilles : {list(sheets)}",
         "- Contenu : structure et agrégats uniquement" + (" + exemples" if a.examples else " (aucune valeur de cellule)"),
         "- À compléter à la main : source officielle, date de téléchargement, licence/conditions de réutilisation.", ""]
    for name, raw in sheets.items():
        L += profile_sheet(name, raw, a.examples)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8")
    print(f"Profil écrit dans {out}")


if __name__ == "__main__":
    main()
