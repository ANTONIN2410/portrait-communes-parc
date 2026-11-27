"""Prépare la couche « Portrait des communes du Parc » (UE902-1, TP séances 3 et 4).

Ce script part des données du zip du TP et produit :
  donnees/communes.pmtiles   les polygones des communes retenues (aplat : part en cœur)
  donnees/centres.pmtiles    un point par commune retenue (cercle : population)
  donnees/communes_parc.csv  le tableau des chiffres affichés dans les fiches (traçabilité)

Il se relance sans erreur : il télécharge le zip s'il manque et écrase ses propres sorties.
Usage : python prepare.py
"""
import sys
import urllib.request
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio

# La console Windows n'affiche pas bien les accents par défaut : on force l'UTF-8.
sys.stdout.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------------------
# 1. Paramètres : tous les choix chiffrés sont ici, en un seul endroit
# ---------------------------------------------------------------------------
ICI = Path(__file__).resolve().parent
URL_ZIP = "https://nicolaslagarrigue.fr/sigma/data/902-1-tp-communes.zip"
ZIP = ICI / "902-1-tp-communes.zip"
BRUT = ICI / "902-1-tp-communes" / "donnees"
SORTIE = ICI / "donnees"

# Seuil de sélection : une commune est retenue si au moins 1 % de sa surface est dans le Parc
# (cœur ou aire d'adhésion). Les valeurs observées sautent de moins de 0,01 % à plus de 11 % :
# tout ce qui est sous 0,01 % est un artefact de limites (deux tracés qui ne coïncident pas
# exactement), et 1 % se place au milieu de ce vide.
SEUIL_PARC_PCT = 1.0
# Même logique pour le cœur : sous 1 %, la surface « en cœur » est un artefact de limites.
SEUIL_COEUR_PCT = 1.0

ZOOM_MIN, ZOOM_MAX = 6, 12  # zooms des tuiles (voir le README)


def titre(texte):
    print(f"\n=== {texte} ===")


# ---------------------------------------------------------------------------
# 2. Données brutes : téléchargement et décompression si besoin
# ---------------------------------------------------------------------------
if not BRUT.exists():
    if not ZIP.exists():
        print(f"Téléchargement de {URL_ZIP}")
        urllib.request.urlretrieve(URL_ZIP, ZIP)
    with zipfile.ZipFile(ZIP) as archive:
        archive.extractall(ICI)
SORTIE.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 3. Lecture et contrôle des quatre couches
# ---------------------------------------------------------------------------
gpkg = BRUT / "communes_64_65.gpkg"
titre("Couches du GeoPackage")
for nom, type_geom in pyogrio.list_layers(gpkg):
    print(f"  {nom} ({type_geom}) : {pyogrio.read_info(gpkg, layer=nom)['fields'].tolist()}")

communes = gpd.read_file(gpkg, layer="communes")           # tracé généralisé + population
precis = gpd.read_file(gpkg, layer="communes_precis")      # tracé pleine précision
coeur = gpd.read_file(BRUT / "pnp_coeur.geojson")
aire = gpd.read_file(BRUT / "pnp_aire_adhesion.geojson")

titre("Systèmes de coordonnées d'origine")
for nom, couche in [("communes", communes), ("communes_precis", precis),
                    ("cœur", coeur), ("aire d'adhésion", aire)]:
    print(f"  {nom:16s} EPSG:{couche.crs.to_epsg()}  {len(couche)} entité(s)")

# Tout en Lambert 93 (mètres) pour calculer des surfaces justes.
communes, precis = communes.to_crs(2154), precis.to_crs(2154)
coeur, aire = coeur.to_crs(2154), aire.to_crs(2154)

titre("Qualité des données")
for nom, couche in [("communes", communes), ("communes_precis", precis),
                    ("cœur", coeur), ("aire d'adhésion", aire)]:
    print(f"  {nom:16s} géométries invalides : {(~couche.is_valid).sum()}, vides : {couche.is_empty.sum()}")
print(f"  doublons de code_insee : généralisé {communes.code_insee.duplicated().sum()}, "
      f"précis {precis.code_insee.duplicated().sum()}")
print(f"  valeurs manquantes (généralisé) : {communes.drop(columns='geometry').isna().sum().to_dict()}")
print(f"  dates de population : {sorted(communes.date_population.unique())}")
print(f"  codes présents dans une seule couche : "
      f"{len(set(communes.code_insee) ^ set(precis.code_insee))}")

# Le Parc vu comme deux zones qui ne se recouvrent pas : le cœur, et l'aire d'adhésion hors cœur.
zone_coeur = coeur.union_all()
zone_aire = aire.union_all().difference(zone_coeur)
recouvrement = aire.union_all().intersection(zone_coeur).area / 1e6
print(f"  recouvrement cœur / aire d'adhésion : {recouvrement:.3f} km² (retiré de l'aire)")


# ---------------------------------------------------------------------------
# 4. Surfaces par intersection
# ---------------------------------------------------------------------------
def surfaces(couche):
    """Surface totale, en cœur et en aire d'adhésion de chaque commune, en km²."""
    table = pd.DataFrame({"code_insee": couche.code_insee})
    table["surf_km2"] = couche.area / 1e6
    table["surf_coeur_km2"] = couche.intersection(zone_coeur).area / 1e6
    table["surf_aire_km2"] = couche.intersection(zone_aire).area / 1e6
    table["part_coeur"] = 100 * table.surf_coeur_km2 / table.surf_km2
    table["part_parc"] = 100 * (table.surf_coeur_km2 + table.surf_aire_km2) / table.surf_km2
    return table


# Les surfaces se calculent sur le tracé précis (le LISEZMOI : le généralisé sert à cartographier).
calc = surfaces(precis)
calc_gen = surfaces(communes)

# ---------------------------------------------------------------------------
# 5. Sélection des communes
# ---------------------------------------------------------------------------
titre("Sélection des communes")
touchent = calc[calc.part_parc > 0]
retenues_codes = set(calc.loc[calc.part_parc >= SEUIL_PARC_PCT, "code_insee"])
ecartees = touchent[touchent.part_parc < SEUIL_PARC_PCT]
print(f"  communes qui touchent le Parc (tracé précis) : {len(touchent)}")
print(f"  écartées par le seuil de {SEUIL_PARC_PCT} % : {len(ecartees)} "
      f"(part dans le Parc au plus {ecartees.part_parc.max():.4f} %)")
print(f"  retenues : {len(retenues_codes)}")
print("  les 5 plus petites parts retenues : "
      + ", ".join(f"{v:.2f} %" for v in sorted(calc.loc[calc.code_insee.isin(retenues_codes), 'part_parc'])[:5]))

# Comparaison avec le tracé généralisé (indice « Quelles communes retenir ? »).
gen_codes = set(calc_gen.loc[calc_gen.part_parc >= SEUIL_PARC_PCT, "code_insee"])
print(f"  avec le tracé généralisé : {(calc_gen.part_parc > 0).sum()} touchent, "
      f"{len(gen_codes)} au-dessus du seuil, différences avec le précis : {len(gen_codes ^ retenues_codes)}")
for code in sorted(gen_codes ^ retenues_codes):
    g = calc_gen.set_index("code_insee").loc[code]
    p = calc.set_index("code_insee").loc[code]
    nom = communes.set_index("code_insee").loc[code, "nom"]
    print(f"    {code} {nom} : généralisé {g.part_parc:.2f} %, précis {p.part_parc:.4f} %")

# ---------------------------------------------------------------------------
# 6. Table finale : attributs du généralisé + surfaces du précis
# ---------------------------------------------------------------------------
carte = communes[communes.code_insee.isin(retenues_codes)].merge(calc, on="code_insee")
# Sous le seuil, la surface en cœur est un artefact de limites : on la ramène à zéro.
artefacts_coeur = carte[(carte.part_coeur > 0) & (carte.part_coeur < SEUIL_COEUR_PCT)]
for _, c in artefacts_coeur.iterrows():
    print(f"  cœur ramené à 0 pour {c.nom} : {c.surf_coeur_km2 * 1e6:.0f} m² ({c.part_coeur:.4f} %)")
carte.loc[artefacts_coeur.index, ["surf_coeur_km2", "part_coeur"]] = 0
carte["statut"] = carte.part_coeur.gt(0).map({True: "cœur", False: "aire d'adhésion seule"})
carte = carte.sort_values("code_insee").reset_index(drop=True)

titre("Contrôles chiffrés")
n_coeur = (carte.statut == "cœur").sum()
print(f"  communes retenues : {len(carte)} (avec du cœur : {n_coeur}, aire d'adhésion seule : {len(carte) - n_coeur})")
s_coeur, s_aire = zone_coeur.area / 1e6, zone_aire.area / 1e6
print(f"  somme des surfaces en cœur : {carte.surf_coeur_km2.sum():.2f} km² "
      f"pour un cœur de {s_coeur:.2f} km² ({100 * carte.surf_coeur_km2.sum() / s_coeur:.2f} %)")
hors = zone_coeur.difference(precis.union_all())
print(f"  cœur hors de toute commune des deux départements : {hors.area / 1e6:.2f} km² "
      f"en {len(getattr(hors, 'geoms', [hors]))} morceaux (liserés le long de la frontière)")
print(f"  somme des surfaces en aire d'adhésion : {carte.surf_aire_km2.sum():.2f} km² "
      f"pour une aire (hors cœur) de {s_aire:.2f} km² ({100 * carte.surf_aire_km2.sum() / s_aire:.2f} %)")
ecart = (carte.surf_km2 - carte.surface_km2).abs()
print(f"  surface calculée et champ surface_km2 : écart maximal {ecart.max():.3f} km²")
print(f"  population totale des communes retenues : {carte.population.sum():,} habitants".replace(",", " "))
print(f"  population : min {carte.population.min()} ({carte.loc[carte.population.idxmin(), 'nom']}), "
      f"max {carte.population.max()} ({carte.loc[carte.population.idxmax(), 'nom']})")
avec = carte[carte.statut == "cœur"]
print(f"  part en cœur (communes avec du cœur) : min {avec.part_coeur.min():.2f} %, max {avec.part_coeur.max():.2f} %")
print("  parts en cœur triées : " + ", ".join(f"{v:.1f}" for v in sorted(avec.part_coeur)))
print(f"  part dans le Parc des communes retenues : max {carte.part_parc.max():.4f} % (ne doit pas dépasser 100)")

# ---------------------------------------------------------------------------
# 7. Point représentatif : un point garanti dans la commune (le centroïde ne l'est pas)
# ---------------------------------------------------------------------------
points = carte[["code_insee", "nom", "population"]].copy()
points = gpd.GeoDataFrame(points, geometry=carte.geometry.representative_point(), crs=2154)
dedans = points.within(carte.geometry).sum()
centroides_dehors = (~carte.geometry.centroid.within(carte.geometry)).sum()
print(f"  points représentatifs dans leur commune : {dedans} / {len(points)} "
      f"(pour comparaison, centroïdes hors de leur commune : {centroides_dehors})")

# ---------------------------------------------------------------------------
# 8. Exports : CSV de traçabilité, puis PMTiles en EPSG:4326
# ---------------------------------------------------------------------------
attributs = ["code_insee", "nom", "departement", "population", "date_population",
             "surf_km2", "surf_coeur_km2", "surf_aire_km2", "part_coeur", "statut"]
sortie = carte[attributs + ["geometry"]].copy()
# Arrondis : ce sont exactement les chiffres affichés dans les fiches.
for champ in ["surf_km2", "surf_coeur_km2", "surf_aire_km2"]:
    sortie[champ] = sortie[champ].round(2)
sortie["part_coeur"] = sortie["part_coeur"].round(1)
sortie.drop(columns="geometry").to_csv(SORTIE / "communes_parc.csv", index=False, encoding="utf-8")

options = {"MINZOOM": ZOOM_MIN, "MAXZOOM": ZOOM_MAX}
# Le pilote PMTiles n'écrit qu'une couche par fichier : un fichier par couche.
# coeur.pmtiles sert à tracer la limite du cœur sur la carte.
limite_coeur = coeur[["nom", "geometry"]]
for fichier, couche, nom in [("communes.pmtiles", sortie, "communes"),
                             ("centres.pmtiles", points, "centres"),
                             ("coeur.pmtiles", limite_coeur, "coeur")]:
    chemin = SORTIE / fichier
    chemin.unlink(missing_ok=True)  # le pilote PMTiles refuse d'écrire sur un fichier existant
    # encoding="UTF-8" : sans lui, pyogrio écrit les noms dans l'encodage de Windows (cp1252)
    # et les accents deviennent illisibles dans les tuiles.
    pyogrio.write_dataframe(couche.to_crs(4326), chemin, layer=nom, driver="PMTiles",
                            dataset_options=options, encoding="UTF-8")

titre("Relecture des PMTiles")
for fichier, nom in [("communes.pmtiles", "communes"), ("centres.pmtiles", "centres")]:
    chemin = SORTIE / fichier
    lu = gpd.read_file(chemin, layer=nom, ZOOM_LEVEL=ZOOM_MAX)
    print(f"  {fichier} : {chemin.stat().st_size / 1024:.0f} Ko, couche « {nom} », "
          f"{lu.code_insee.nunique()} communes distinctes au zoom {ZOOM_MAX}")
print(f"  coeur.pmtiles : {(SORTIE / 'coeur.pmtiles').stat().st_size / 1024:.0f} Ko")
emprise = sortie.to_crs(4326).total_bounds.round(3)
print(f"  emprise des communes retenues (ouest, sud, est, nord) : {emprise.tolist()}")
print("\nTerminé.")
