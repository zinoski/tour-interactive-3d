# Tour interactive 3D — visite d'appartements

Prototype 3D DOUR : une tour résidentielle en 3D réaliste. On clique sur un appartement pour voir sa fiche et lancer la visite Matterport de l'appartement témoin.

> Dimensions de la tour **estimées** d'après une photo. Lots, types, surfaces et statuts **fictifs** : à remplacer par la grille du promoteur.

## Contenu

| Fichier | Rôle |
|---|---|
| `visite3d.html` | Page 3D interactive (Three.js) : tour réaliste, disponibilités, découpage par étage, fiche lot, visite Matterport |
| `index.html` + `tour.png` | Version légère : appartements cliquables posés sur la photo |
| `blender/tour_pro.py` | Script Blender : construit la scène réaliste, la rend (Cycles) ou l'exporte pour le web |
| `blender/post.py` | Finition photo du rendu (halo, contraste, vignettage, grain) |
| `blender/tour.py` | Première maquette blanche (style dollhouse) |
| `blender/rendu_final.jpg` | Rendu photoréaliste final 1080×1920 |
| `blender/tour_web.glb` | Scène exportée pour la page web |
| `blender/assets/` | Ciel HDRI, textures et arbre — [Poly Haven](https://polyhaven.com), licence CC0 |

## Lancer la page

La page doit être servie par un petit serveur (elle ne s'ouvre pas en double-cliquant) :

```
python -m http.server 8765
```

puis ouvrir `http://localhost:8765/visite3d.html`.

## Refaire les rendus (Blender 5.x)

```
blender --background --python blender/tour_pro.py -- blender           # rendu photo -> rendu_pro.png
python blender/post.py blender/rendu_pro.png blender/rendu_final       # finition photo
blender --background --python blender/tour_pro.py -- blender web       # export web -> tour_web.glb
blender --background --python blender/tour_pro.py -- blender test      # aperçu rapide
```

## À compléter

- Grille réelle des lots (n°, étage, type, surface, statut) — `visite3d.html`, constante `STAT` / `demoStatus`
- Numéro WhatsApp du promoteur — constante `WHATSAPP`
- Compression de `tour_web.glb` (81 Mo) avant mise en ligne
