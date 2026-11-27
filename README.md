# Le portrait des communes du Parc national des Pyrénées

Carte en ligne pour le conseil d'administration du Parc national des Pyrénées (TP UE902-1 Webmapping, Master SIGMA, séances 3 et 4). Pour chaque commune qui a du territoire dans le Parc, elle montre la part de ce territoire en cœur de parc et le nombre d'habitants. Elle est faite pour être lue sur téléphone.

Contenu du dépôt :

| Fichier | Rôle |
|---|---|
| `index.html` | la carte (MapLibre GL JS 6.16.0 et pmtiles 4.5.0, comme aux TD S3 et S4) |
| `donnees/communes.pmtiles` | polygones des 69 communes retenues, avec tous les chiffres des fiches |
| `donnees/centres.pmtiles` | un point représentatif par commune, pour les cercles |
| `donnees/coeur.pmtiles` | le cœur du Parc, pour tracer sa limite |
| `donnees/communes_parc.csv` | le tableau des chiffres affichés, pour les retrouver sans la carte |
| `prepare.py` | le script qui produit tous les fichiers de `donnees/` à partir du zip du TP |
| `serveur.py` | le serveur de test des séances 3 et 4 (il gère les requêtes par plage d'octets) |

Pour tout reproduire : `python prepare.py` (le script télécharge le zip s'il manque), puis `python serveur.py 5000` et ouvrir `http://localhost:5000/index.html`. Il faut geopandas et pyogrio. Le pilote PMTiles de GDAL (3.8 ou plus) est déjà inclus dans pyogrio : ni tippecanoe, ni WSL, ni ogr2ogr à installer.

## 1. Choix

### Quelles communes ?

**Règle : une commune est retenue si au moins 1 % de sa surface est dans le Parc (cœur ou aire d'adhésion), surface calculée sur le tracé à pleine précision.**

- Le GeoPackage contient deux couches de communes. D'après le LISEZMOI, `communes` est généralisée pour la cartographie et `communes_precis` est à pleine précision. Les surfaces sont donc calculées sur `communes_precis`, et on affiche `communes`, qui porte aussi la population.
- Le choix change le résultat. Avec le tracé généralisé, 112 communes touchent le Parc et 90 dépassent 1 %. Avec le tracé précis, 107 le touchent et 69 dépassent 1 %. Les 21 communes en plus (Sailhan, Soulom, Sassis, Bourisp, etc.) ont jusqu'à 18 % de leur surface dans le Parc sur le tracé généralisé, contre moins de 0,01 % sur le tracé précis. C'est le contour simplifié qui déborde.
- Pourquoi 1 % : rangées par ordre croissant, les parts dans le Parc passent d'au plus **0,0094 %** (38 communes) à au moins **11,8 %**, sans aucune valeur entre les deux. Les 38 premières ne font que toucher la limite (deux tracés qui ne coïncident pas exactement). Le seuil de 1 % se trouve au milieu de ce vide : 0,1 % ou 5 % donneraient exactement les mêmes 69 communes.
- Même raisonnement pour le cœur. Saint-Lary-Soulan avait 6 m² « en cœur » (0,00003 % de sa surface). C'est un défaut de contour, ramené à 0 : la commune est classée en aire d'adhésion seule.
- Résultat : **69 communes, dont 14 ont du territoire en cœur et 55 sont en aire d'adhésion seule.**

### Part du territoire en cœur : un taux, donc un aplat en classes

Une part (un taux) se représente par une couleur sur la surface de la commune. Une taille de symbole ne conviendrait pas : elle suggérerait une quantité.

- Les 55 communes sans cœur ont une part de 0 %. Avec des quantiles sur les 69 communes, plusieurs bornes tomberaient toutes à 0. Les communes sans cœur forment donc **une classe à part**.
- Les 14 parts restantes vont de 2,4 % à 60,8 % : 2,4 · 5,7 · 11,8 · 14,7 · 15,3 · 20,4 · 29,0 · 31,4 · 35,2 · 44,2 · 45,6 · 49,2 · 53,3 · 60,8.
- **Méthode : quatre intervalles égaux de 15 points** (moins de 15 %, 15 à 30, 30 à 45, 45 à 61). Les bornes sont rondes et faciles à lire pour des élus. Elles tombent dans des creux de la distribution (14,7 / 15,3 et 44,2 / 45,6 restent de part et d'autre), et chaque classe compte 3 ou 4 communes.
- Palette séquentielle de verts (ColorBrewer *Greens*) : plus c'est foncé, plus la part en cœur est grande. Les communes en aire d'adhésion seule sont presque blanches, pour rester visibles comme membres du Parc sans être confondues avec la première classe.

### Population : un effectif, donc des cercles proportionnels

Un nombre d'habitants est un effectif : il se représente par la taille d'un symbole, pas par une couleur.

- L'œil compare des surfaces. La **surface** du cercle est donc proportionnelle à la population : rayon = facteur(zoom) × racine carrée de la population.
- Le facteur suit le zoom, pour que les cercles grossissent avec la carte. La légende redessine ses trois cercles de référence (100, 1 000 et 5 000 habitants) à chaque zoom avec la même formule, donc elle correspond toujours à ce qui est affiché.
- Les cercles sont posés sur un point calculé avec `representative_point()`, qui est forcément à l'intérieur de la commune. Un centroïde serait tombé hors de sa commune dans 3 cas sur 69.
- Les cercles sont orange brun et semi-transparents, pour se distinguer des verts. Les plus grands sont dessinés en dessous.

### Le reste de la carte

- Fond Plan IGN en version grise (discret), avec les écritures du fond au-dessus des aplats, comme au TD S3. Limite du cœur en trait vert foncé.
- Une fiche s'ouvre quand on touche une commune : nom, code INSEE, statut, population, surface totale, surface en cœur, part en cœur, surface en aire d'adhésion, et l'origine des chiffres.
- Sur téléphone (largeur jusqu'à 600 px), la légende démarre repliée derrière un bouton de 44 px de haut. Les crédits sont repliés derrière le bouton (i) de MapLibre. Ils sont aussi écrits en entier dans la légende.
- Tuiles : zooms 6 à 12. À 6, on voit les deux départements. À 12, le tracé généralisé n'a plus de détail à montrer et MapLibre agrandit les tuiles du zoom 12 au-delà.
- Le pilote PMTiles de GDAL n'écrit qu'une couche par fichier : il y a donc trois petits fichiers (206 Ko en tout) plutôt qu'un seul.

## 2. Contrôles

Chiffres affichés par `python prepare.py` (dernière exécution) :

| Contrôle | Résultat |
|---|---|
| Systèmes de coordonnées d'origine | communes : EPSG:2154 ; cœur et aire : EPSG:4326 ; tout est reprojeté en EPSG:2154 pour les calculs |
| Géométries invalides ou vides | 0 dans les quatre couches |
| Doublons de `code_insee` | 0 (généralisé comme précis) ; mêmes 1 014 codes dans les deux couches |
| Valeurs manquantes | 0 dans tous les champs ; une seule date de population : 2022-01-01 |
| Recouvrement cœur / aire d'adhésion | 0,014 km², retiré de l'aire pour ne pas compter deux fois |
| Communes qui touchent le Parc | 107 (tracé précis) ; 38 écartées par le seuil (part maximale 0,0094 %) |
| Communes retenues | 69 : 14 avec du cœur, 55 en aire d'adhésion seule |
| Somme des surfaces en cœur | 457,30 km² pour un cœur de 458,06 km² (99,83 %). Les 0,76 km² manquants sont 611 liserés hors de toute commune des deux départements, le long de la frontière |
| Somme des surfaces en aire d'adhésion | 1 366,77 km² pour 1 366,78 km² (100,00 %) |
| Surface calculée et champ `surface_km2` | écart maximal 0,005 km² |
| Population totale des 69 communes | 31 164 habitants |
| Population mini / maxi | 19 (Viey) / 7 060 (Bagnères-de-Bigorre) |
| Part en cœur | de 2,36 % à 60,78 % pour les 14 communes avec du cœur |
| Part dans le Parc | 100,0000 % au plus (aucun dépassement) |
| Points représentatifs | 69 sur 69 dans leur commune (contre 3 centroïdes dehors) |
| Relecture des PMTiles | 69 communes distinctes dans `communes.pmtiles` et `centres.pmtiles` au zoom 12 |
| Carte | console vide (ni erreur ni avertissement) ; PMTiles servis en 206 par `serveur.py` ; fiche de Gavarnie-Gèdre identique à sa ligne du CSV (341 hab., 226,97 km², 111,73 km² en cœur, 49,2 %) ; affichage vérifié en 375 × 812 px |

## 3. Limites

- **La population est celle de toute la commune, pas celle qui vit dans le Parc.** Bagnères-de-Bigorre compte 7 060 habitants, mais sa ville est loin du cœur. Additionner les cercles ne donne pas la population du Parc.
- **La part en cœur est une part de surface, pas une part d'habitants.** Gavarnie-Gèdre a 49 % de son territoire en cœur, mais presque aucun habitant n'y vit : le cœur est une zone de haute montagne sans village.
- La population est celle du 1er janvier 2022 (population municipale INSEE reprise d'ADMIN EXPRESS), pas celle de l'année en cours.
- Les polygones affichés sont généralisés alors que les chiffres viennent du tracé précis. Au zoom fort, un contour affiché peut s'écarter un peu de la limite du cœur alors que la fiche est juste.
- Les 38 communes écartées touchent bien la limite du Parc sur le papier. Les écarter est un choix, justifié par le vide dans les valeurs et écrit ici.
- Une commune en aire d'adhésion est une commune qui a adhéré à la charte du Parc. La carte ne dit rien des engagements que cela implique.

## 4. Journal de bord

1. Le premier calcul sur la couche généralisée donnait 90 communes au-dessus de 1 %. En comparant avec le tracé précis (69), j'ai vu que 21 communes « débordaient » à cause de la simplification. J'ai donc calculé les surfaces sur `communes_precis`.
2. Dans la console Windows, les noms à accents s'affichaient mal (Ab�re). Réparé avec `sys.stdout.reconfigure(encoding="utf-8")` en tête du script.
3. Pour écrire les points dans le même PMTiles que les polygones, `pyogrio.write_dataframe(..., append=True)` a échoué avec « CreateLayer() not supported by this dataset ». Le pilote PMTiles n'accepte qu'une couche par fichier : j'écris un fichier par couche.
4. Le pilote refuse aussi d'écrire sur un fichier existant. Pour que le script se relance sans erreur, il supprime d'abord ses anciennes sorties (`unlink(missing_ok=True)`).
5. À la relecture des PMTiles : `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xe9`. Sous Windows, pyogrio avait écrit les textes en cp1252. Réparé avec `encoding="UTF-8"` dans `write_dataframe`.
6. Saint-Lary-Soulan sortait avec 6 m² en cœur : un défaut de contour, pas du territoire en cœur. Je l'ai ramené à 0 avec le même seuil de 1 %.
7. La somme des surfaces en cœur faisait 99,83 % du cœur. J'ai cherché où étaient les 0,76 km² manquants : 611 liserés hors de toute commune, le long de la frontière. J'ai ajouté ce contrôle au script.
8. Première légende des cercles : au zoom de départ (7,8), les trois cercles emboîtés étaient minuscules et leurs étiquettes se chevauchaient. Je les ai placés côte à côte, étiquette dessous, et j'ai grossi le facteur de taille.
9. En largeur téléphone, les crédits déployés de MapLibre couvraient le bas de la carte sur quatre lignes. Je les replie derrière le bouton (i) sur petit écran, et ils restent écrits dans la légende.
10. La fiche d'une commune du haut de la carte s'ouvrait sous le panneau de légende. Réparé en passant `.maplibregl-popup` au-dessus (`z-index: 3`).

## Pour aller plus loin : combien d'habitants vivent dans le Parc ?

Cette carte ne répond pas à cette question, parce que son unité est la commune. Une seconde carte pourrait y répondre avec **le carroyage de l'INSEE (Filosofi), à 200 m de côté**, qui donne le nombre d'habitants de chaque carreau habité. Il suffirait de croiser les carreaux avec le cœur et l'aire d'adhésion pour additionner les habitants à l'intérieur de chaque zone. On pourrait alors afficher par commune la population qui vit vraiment dans le Parc, ou montrer directement les carreaux. Attention : les carreaux de moins de 11 ménages sont regroupés pour respecter le secret statistique, et ce sont justement eux qui dominent en montagne. Une autre piste est la BD TOPO de l'IGN (bâtiments à usage d'habitation), qui permet de répartir la population communale sur les bâtiments, mais au prix d'une hypothèse sur le nombre d'habitants par bâtiment.

## Sources et licences

- Communes : IGN, ADMIN EXPRESS COG CARTO PE 2026 (tracé généralisé) et ADMIN EXPRESS COG 2026 (tracé précis), Licence Ouverte 2.0.
- Population : INSEE, population municipale, reprise d'ADMIN EXPRESS, Licence Ouverte 2.0.
- Cœur et aire d'adhésion : DREAL Nouvelle-Aquitaine, WFS SIGENA, couche n_enp_pn_s_r75, validation du 15/09/2024, Licence Ouverte 2.0.
- Fond de carte : Plan IGN © IGN (Géoplateforme).
