# Veille mondiale

Tableau de bord mondial en français, gratuit et sans compte : points chauds,
séismes, catastrophes naturelles, alertes météo, régimes de sanctions et
actualités sourcées, sur une seule carte.

**En ligne :** https://leandrebasso.github.io/veille-mondiale/

## Ce que contient la page

- **Points chauds** — douze zones de tension, avec un repère factuel et un lien de suivi.
- **Séismes** — magnitude 2,5 et plus sur les dernières 24 heures (USGS).
- **Catastrophes** — cyclones, inondations, éruptions suivis par GDACS (Commission européenne).
- **Météo** — alertes simples (canicule, grand froid, vent, pluies, orages) sur quatorze villes.
- **Sanctions** — dix régimes de sanctions, avec renvoi vers la carte européenne et l'OFAC.
- **À la une** — titres en français, par thème, via Google News, média cité.

## Comment ça marche

La page est statique. Un robot GitHub Actions exécute `scripts/collect.py` toutes les
trente minutes, écrit `data/events.json` et le commit. Aucun serveur, aucune clé d'API,
aucun pisteur.

## Modifier les repères

Les points chauds et les sanctions sont dans `data/reperes.json`. Ce sont des repères
éditoriaux : ils situent un conflit ou un régime de sanctions, ils ne remplacent pas une dépêche.

## En local

    python3 -m http.server 8000
    # puis http://localhost:8000

Pour régénérer les données :

    pip install feedparser
    python3 scripts/collect.py
