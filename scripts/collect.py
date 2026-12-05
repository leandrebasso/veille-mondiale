#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Veille mondiale — construit data/events.json.

Sources libres, sans clé d'API :
  - USGS       : séismes de magnitude 4,5 et plus sur 24 heures
  - GDACS      : catastrophes suivies par la Commission européenne
  - Open-Meteo : alertes météo simples sur une liste de villes
  - Flux français (Le Monde, RFI, France 24, Courrier international)
    et Google News, pour les titres.

Le script ne casse jamais : chaque source est isolée, les échecs sont
consignés dans "avertissements" et le fichier est écrit malgré tout.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ENTETES = {"User-Agent": "VeilleMondiale/1.0 (+https://github.com/leandrebasso/veille-mondiale)"}
DELAI = 25
AVERTISSEMENTS = []


def telecharger(url):
    requete = urllib.request.Request(url, headers=ENTETES)
    with urllib.request.urlopen(requete, timeout=DELAI) as reponse:
        return reponse.read()


def en_json(url):
    return json.loads(telecharger(url).decode("utf-8"))


def iso_depuis_ms(millisecondes):
    try:
        return datetime.fromtimestamp(float(millisecondes) / 1000.0, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return None


def iso_depuis_rfc822(valeur):
    if not valeur:
        return None
    try:
        return parsedate_to_datetime(valeur).astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        return None


DIRECTIONS = {
    "N": "nord", "S": "sud", "E": "est", "W": "ouest",
    "NE": "nord-est", "NW": "nord-ouest", "SE": "sud-est", "SW": "sud-ouest",
    "NNE": "nord-nord-est", "ENE": "est-nord-est", "ESE": "est-sud-est",
    "SSE": "sud-sud-est", "SSW": "sud-sud-ouest", "WSW": "ouest-sud-ouest",
    "WNW": "ouest-nord-ouest", "NNW": "nord-nord-ouest",
}


def lieu_en_francais(lieu):
    """Traduit « 45 km SSE of Tokyo » en « 45 km au sud-sud-est de Tokyo »."""
    if not lieu:
        return "Localisation non précisée"
    trouve = re.match(r"^(\d+(?:[.,]\d+)?)\s*km\s+([NSEW]{1,3})\s+of\s+(.+)$", lieu.strip())
    if trouve:
        direction = DIRECTIONS.get(trouve.group(2).upper())
        if direction:
            return trouve.group(1) + " km au " + direction + " de " + trouve.group(3)
    return lieu


def seismes():
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
    donnees = en_json(url)
    sortie = []
    for objet in donnees.get("features", []):
        proprietes = objet.get("properties") or {}
        geometrie = objet.get("geometry") or {}
        coordonnees = geometrie.get("coordinates") or []
        magnitude = proprietes.get("mag")
        if magnitude is None or len(coordonnees) < 2:
            continue
        sortie.append({
            "id": "usgs-" + str(objet.get("id")),
            "cat": "seisme",
            "titre": "Séisme de magnitude " + ("%.1f" % float(magnitude)).replace(".", ","),
            "resume": lieu_en_francais(proprietes.get("place")),
            "lat": float(coordonnees[1]),
            "lon": float(coordonnees[0]),
            "temps": iso_depuis_ms(proprietes.get("time")),
            "gravite": float(magnitude),
            "url": proprietes.get("url") or "",
            "source": "USGS",
        })
    return sortie


TYPES_GDACS = [
    ("Tropical Cyclone", "Cyclone tropical"),
    ("Earthquake", "Séisme"),
    ("Flood", "Inondation"),
    ("Volcano", "Éruption volcanique"),
    ("Drought", "Sécheresse"),
    ("Wildfire", "Incendie"),
    ("Tsunami", "Tsunami"),
    ("Epidemic", "Épidémie"),
]


def type_et_titre_gdacs(titre):
    """Retire le mot anglais du début et renvoie (type français, titre nettoyé)."""
    nettoye = titre.strip()
    for mot, libelle in TYPES_GDACS:
        if nettoye.lower().startswith(mot.lower()):
            reste = nettoye[len(mot):].lstrip(" :-–")
            return libelle, reste or nettoye
    return "Catastrophe", nettoye


def point_gdacs(entree):
    latitude = entree.get("geo_lat") or entree.get("latitude")
    longitude = entree.get("geo_long") or entree.get("longitude")
    if latitude is None or longitude is None:
        return None, None
    try:
        return float(latitude), float(longitude)
    except (TypeError, ValueError):
        return None, None


PAYS_FR = {
    "United States": "États-Unis", "USA": "États-Unis", "Canada": "Canada",
    "Mexico": "Mexique", "Guatemala": "Guatemala", "Honduras": "Honduras",
    "El Salvador": "Salvador", "Nicaragua": "Nicaragua", "Costa Rica": "Costa Rica",
    "Panama": "Panama", "Cuba": "Cuba", "Haiti": "Haïti",
    "Dominican Republic": "République dominicaine", "Jamaica": "Jamaïque",
    "Bahamas": "Bahamas", "Trinidad and Tobago": "Trinité-et-Tobago",
    "Brazil": "Brésil", "Argentina": "Argentine", "Chile": "Chili",
    "Peru": "Pérou", "Bolivia": "Bolivie", "Ecuador": "Équateur",
    "Colombia": "Colombie", "Venezuela": "Venezuela", "Paraguay": "Paraguay",
    "Uruguay": "Uruguay", "Guyana": "Guyana", "Suriname": "Suriname",
    "United Kingdom": "Royaume-Uni", "Ireland": "Irlande", "France": "France",
    "Germany": "Allemagne", "Netherlands": "Pays-Bas", "Belgium": "Belgique",
    "Switzerland": "Suisse", "Austria": "Autriche", "Italy": "Italie",
    "Spain": "Espagne", "Portugal": "Portugal", "Greece": "Grèce",
    "Poland": "Pologne", "Czech Republic": "Tchéquie", "Slovakia": "Slovaquie",
    "Hungary": "Hongrie", "Romania": "Roumanie", "Bulgaria": "Bulgarie",
    "Serbia": "Serbie", "Croatia": "Croatie",
    "Bosnia and Herzegovina": "Bosnie-Herzégovine", "Albania": "Albanie",
    "North Macedonia": "Macédoine du Nord", "Slovenia": "Slovénie",
    "Sweden": "Suède", "Norway": "Norvège", "Finland": "Finlande",
    "Denmark": "Danemark", "Iceland": "Islande", "Estonia": "Estonie",
    "Latvia": "Lettonie", "Lithuania": "Lituanie", "Ukraine": "Ukraine",
    "Belarus": "Biélorussie", "Moldova": "Moldavie",
    "Russian Federation": "Russie", "Russia": "Russie",
    "Turkey": "Turquie", "Türkiye": "Turquie", "Cyprus": "Chypre", "Malta": "Malte",
    "Syria": "Syrie", "Lebanon": "Liban", "Israel": "Israël",
    "Palestine": "Palestine", "Jordan": "Jordanie", "Iraq": "Irak",
    "Iran": "Iran", "Iran, Islamic Republic of": "Iran",
    "Saudi Arabia": "Arabie saoudite", "Yemen": "Yémen", "Oman": "Oman",
    "United Arab Emirates": "Émirats arabes unis", "Qatar": "Qatar",
    "Kuwait": "Koweït", "Bahrain": "Bahreïn",
    "Afghanistan": "Afghanistan", "Pakistan": "Pakistan", "India": "Inde",
    "Nepal": "Népal", "Bhutan": "Bhoutan", "Bangladesh": "Bangladesh",
    "Sri Lanka": "Sri Lanka", "Maldives": "Maldives", "Myanmar": "Birmanie",
    "Thailand": "Thaïlande", "Vietnam": "Viêt Nam", "Viet Nam": "Viêt Nam",
    "Laos": "Laos", "Cambodia": "Cambodge", "Malaysia": "Malaisie",
    "Singapore": "Singapour", "Brunei": "Brunei", "Indonesia": "Indonésie",
    "Philippines": "Philippines", "Timor-Leste": "Timor oriental",
    "China": "Chine", "Taiwan": "Taïwan", "Japan": "Japon",
    "South Korea": "Corée du Sud", "Korea, Republic of": "Corée du Sud",
    "North Korea": "Corée du Nord",
    "Korea, Democratic People's Republic of": "Corée du Nord",
    "Mongolia": "Mongolie", "Kazakhstan": "Kazakhstan",
    "Kyrgyzstan": "Kirghizistan", "Tajikistan": "Tadjikistan",
    "Uzbekistan": "Ouzbékistan", "Turkmenistan": "Turkménistan",
    "Azerbaijan": "Azerbaïdjan", "Armenia": "Arménie", "Georgia": "Géorgie",
    "Australia": "Australie", "New Zealand": "Nouvelle-Zélande",
    "Papua New Guinea": "Papouasie-Nouvelle-Guinée", "Fiji": "Fidji",
    "Vanuatu": "Vanuatu", "Solomon Islands": "Îles Salomon", "Samoa": "Samoa",
    "Tonga": "Tonga", "New Caledonia": "Nouvelle-Calédonie",
    "French Polynesia": "Polynésie française",
    "Morocco": "Maroc", "Algeria": "Algérie", "Tunisia": "Tunisie",
    "Libya": "Libye", "Egypt": "Égypte", "Sudan": "Soudan",
    "South Sudan": "Soudan du Sud", "Ethiopia": "Éthiopie", "Eritrea": "Érythrée",
    "Djibouti": "Djibouti", "Somalia": "Somalie", "Kenya": "Kenya",
    "Uganda": "Ouganda", "Rwanda": "Rwanda", "Burundi": "Burundi",
    "Tanzania": "Tanzanie", "Mozambique": "Mozambique", "Madagascar": "Madagascar",
    "Malawi": "Malawi", "Zambia": "Zambie", "Zimbabwe": "Zimbabwe",
    "Angola": "Angola", "Namibia": "Namibie", "Botswana": "Botswana",
    "South Africa": "Afrique du Sud", "Lesotho": "Lesotho", "Eswatini": "Eswatini",
    "Nigeria": "Nigéria", "Niger": "Niger", "Mali": "Mali", "Chad": "Tchad",
    "Cameroon": "Cameroun", "Ghana": "Ghana", "Senegal": "Sénégal",
    "Côte d'Ivoire": "Côte d'Ivoire", "Guinea": "Guinée",
    "Sierra Leone": "Sierra Leone", "Liberia": "Libéria",
    "Burkina Faso": "Burkina Faso", "Benin": "Bénin", "Togo": "Togo",
    "Mauritania": "Mauritanie", "Gambia": "Gambie",
    "Guinea-Bissau": "Guinée-Bissau", "Gabon": "Gabon",
    "Equatorial Guinea": "Guinée équatoriale",
    "Central African Republic": "République centrafricaine",
    "Congo": "Congo", "Republic of the Congo": "Congo",
    "Congo, DRC": "RD Congo", "Democratic Republic of the Congo": "RD Congo",
    "Mauritius": "Maurice", "Seychelles": "Seychelles", "Comoros": "Comores",
    "Cabo Verde": "Cap-Vert", "Sao Tome and Principe": "Sao Tomé-et-Principe",
}

NIVEAUX = {"green": "vert", "orange": "orange", "red": "rouge"}

TYPES_API = {
    "EQ": "Séisme",
    "TC": "Cyclone tropical",
    "FL": "Inondation",
    "VO": "Éruption volcanique",
    "DR": "Sécheresse",
    "WF": "Incendie",
    "TS": "Tsunami",
    "EP": "Épidémie",
}


def catastrophes():
    """Événements GDACS des trente derniers jours, via l'API publique."""
    fin = datetime.now(timezone.utc)
    debut = fin - timedelta(days=10)
    url = (
        "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
        "?fromdate=" + debut.strftime("%Y-%m-%d") +
        "&todate=" + fin.strftime("%Y-%m-%d") +
        "&alertlevel=Green%3BOrange%3BRed"
    )
    donnees = en_json(url)
    vus = set()
    sortie = []
    for objet in donnees.get("features", []):
        proprietes = objet.get("properties") or {}
        geometrie = objet.get("geometry") or {}
        coordonnees = geometrie.get("coordinates") or []
        if len(coordonnees) < 2:
            continue
        identifiant = str(proprietes.get("eventid") or "")
        if identifiant and identifiant in vus:
            continue
        vus.add(identifiant)
        code = str(proprietes.get("eventtype") or "").upper()
        if code == "EQ":
            continue
        niveau = str(proprietes.get("alertlevel") or "").lower()
        # Les incendies au niveau vert sont trop nombreux et peu significatifs.
        if code == "WF" and niveau not in ("orange", "red"):
            continue
        date_debut = str(proprietes.get("fromdate") or "")
        if date_debut and date_debut < debut.strftime("%Y-%m-%dT%H:%M:%S"):
            continue
        libelle = TYPES_API.get(code, "Catastrophe")
        pays = (proprietes.get("country") or "").strip()
        pays = ", ".join(PAYS_FR.get(nom.strip(), nom.strip()) for nom in pays.split(",")) if pays else pays
        liens = proprietes.get("url") or {}
        adresse = liens.get("report") if isinstance(liens, dict) else ""
        sortie.append({
            "id": "gdacs-" + (identifiant or str(len(sortie))),
            "cat": "catastrophe",
            "titre": libelle + ((" — " + pays) if pays else ""),
            "resume": "Épisode suivi par GDACS, niveau " + NIVEAUX.get(niveau, niveau) + ".",
            "lat": float(coordonnees[1]),
            "lon": float(coordonnees[0]),
            "temps": proprietes.get("fromdate") or proprietes.get("datemodified"),
            "gravite": {"red": 3, "orange": 2}.get(niveau, 1),
            "url": adresse or "https://www.gdacs.org/",
            "source": "GDACS",
        })
    sortie.sort(key=lambda e: e.get("temps") or "", reverse=True)
    return sortie[:25]


CATEGORIES_GARDÉES = {
    "Severe Storms", "Volcanoes", "Floods", "Wildfires",
    "Drought", "Landslides", "Temperature Extremes",
}

CATEGORIES_EONET = {
    "Wildfires": "Incendie",
    "Severe Storms": "Tempête",
    "Volcanoes": "Éruption volcanique",
    "Floods": "Inondation",
    "Drought": "Sécheresse",
    "Earthquakes": "Séisme",
    "Landslides": "Glissement de terrain",
    "Sea and Lake Ice": "Banquise",
    "Snow": "Neige",
    "Temperature Extremes": "Températures extrêmes",
    "Dust and Haze": "Poussières",
    "Manmade": "Incident industriel",
    "Water Color": "Eau colorée",
}


def eonet():
    """Filet de sécurité : événements naturels ouverts de la NASA (EONET)."""
    url = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&days=30"
    donnees = en_json(url)
    sortie = []
    for objet in donnees.get("events", [])[:60]:
        geometries = objet.get("geometry") or []
        if not geometries:
            continue
        derniere = geometries[-1]
        coordonnees = derniere.get("coordinates") or []
        if len(coordonnees) < 2:
            continue
        categories = objet.get("categories") or []
        titre_categorie = categories[0].get("title") if categories else ""
        if titre_categorie not in CATEGORIES_GARDÉES:
            continue
        if "Prescribed" in (objet.get("title") or ""):
            continue
        libelle = CATEGORIES_EONET.get(titre_categorie, "Événement naturel")
        sortie.append({
            "id": "eonet-" + str(objet.get("id")),
            "cat": "catastrophe",
            "titre": libelle + " : " + (objet.get("title") or "")[:120],
            "resume": "Événement suivi par la NASA (EONET).",
            "lat": float(coordonnees[1]),
            "lon": float(coordonnees[0]),
            "temps": derniere.get("date"),
            "gravite": 2,
            "url": objet.get("link") or "https://eonet.gsfc.nasa.gov/",
            "source": "NASA EONET",
        })
    return sortie


VILLES = [
    ("Kyiv", 50.45, 30.52),
    ("Gaza", 31.50, 34.47),
    ("Beyrouth", 33.89, 35.50),
    ("Téhéran", 35.70, 51.42),
    ("Khartoum", 15.50, 32.56),
    ("Sanaa", 15.37, 44.19),
    ("Bamako", 12.64, -8.00),
    ("Rangoun", 16.87, 96.20),
    ("Port-au-Prince", 18.54, -72.34),
    ("Taipei", 25.03, 121.57),
    ("Pyongyang", 39.04, 125.76),
    ("Damas", 33.51, 36.29),
    ("Paris", 48.86, 2.35),
    ("Washington", 38.90, -77.04),
]

SEUILS = {
    "canicule": (38.0, 42.0),
    "froid": (-12.0, -20.0),
    "vent": (80.0, 110.0),
    "pluie": (50.0, 100.0),
}


def meteo():
    latitudes = ",".join(str(v[1]) for v in VILLES)
    longitudes = ",".join(str(v[2]) for v in VILLES)
    url = (
        "https://api.open-meteo.com/v1/forecast?latitude=" + latitudes +
        "&longitude=" + longitudes +
        "&current=temperature_2m,weather_code,wind_speed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
        "&timezone=auto&forecast_days=1"
    )
    donnees = en_json(url)
    if isinstance(donnees, dict):
        donnees = [donnees]
    sortie = []
    for ville, bloc in zip(VILLES, donnees):
        nom, latitude, longitude = ville
        actuel = bloc.get("current") or {}
        jour = bloc.get("daily") or {}
        tmax = (jour.get("temperature_2m_max") or [None])[0]
        tmin = (jour.get("temperature_2m_min") or [None])[0]
        pluie = (jour.get("precipitation_sum") or [None])[0]
        vent = actuel.get("wind_speed_10m")
        code = actuel.get("weather_code")
        alertes = []
        if tmax is not None and tmax >= SEUILS["canicule"][0]:
            alertes.append(("Canicule", "maximales de " + ("%.0f" % tmax) + " °C", 3 if tmax >= SEUILS["canicule"][1] else 2))
        if tmin is not None and tmin <= SEUILS["froid"][0]:
            alertes.append(("Grand froid", "minimales de " + ("%.0f" % tmin) + " °C", 3 if tmin <= SEUILS["froid"][1] else 2))
        if vent is not None and vent >= SEUILS["vent"][0]:
            alertes.append(("Vent fort", "rafales de " + ("%.0f" % vent) + " km/h", 3 if vent >= SEUILS["vent"][1] else 2))
        if pluie is not None and pluie >= SEUILS["pluie"][0]:
            alertes.append(("Fortes pluies", ("%.0f" % pluie) + " mm attendus", 3 if pluie >= SEUILS["pluie"][1] else 2))
        if code is not None and float(code) >= 95:
            alertes.append(("Orages", "orages violents signalés", 2))
        for libelle, detail, gravite in alertes:
            identifiant = "meteo-" + nom.lower().replace(" ", "-") + "-" + libelle.lower().replace(" ", "-")
            sortie.append({
                "id": identifiant,
                "cat": "meteo",
                "titre": libelle + " à " + nom,
                "resume": detail[:1].upper() + detail[1:] + ".",
                "lat": latitude,
                "lon": longitude,
                "temps": datetime.now(timezone.utc).isoformat(),
                "gravite": gravite,
                "url": "https://open-meteo.com/",
                "source": "Open-Meteo",
            })
    return sortie


FLUX_FRANCAIS = [
    ("Le Monde", "https://www.lemonde.fr/international/rss_full.xml"),
    ("RFI", "https://www.rfi.fr/fr/rss"),
    ("France 24", "https://www.france24.com/fr/rss"),
    ("Courrier international", "https://www.courrierinternational.com/feed/all/rss.xml"),
    ("Le Figaro", "https://www.lefigaro.fr/rss/figaro_international.xml"),
]

THEMES = [
    ("Conflits", "guerre OR conflit armé"),
    ("Moyen-Orient", "Iran OR Proche-Orient OR Gaza"),
    ("Ukraine", "Ukraine OR Russie"),
    ("Asie", "Chine OR Taïwan OR Corée"),
    ("Afrique", "Sahel OR Soudan OR Nigeria"),
    ("Europe", "Union européenne OR OTAN"),
    ("Amériques", "États-Unis OR Amérique latine"),
    ("Catastrophes", "séisme OR catastrophe naturelle OR cyclone"),
]


def titre_propre(valeur):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", valeur or "")).strip()


CREDITS = [
    re.compile(r"^©[^|]{0,90}\|\s*"),
    re.compile(r"^AP Photo/[^|]{0,90}\|\s*"),
    re.compile(r"^\(?Photo[^|]{0,90}\|\s*", re.IGNORECASE),
    re.compile(r"^\[?Image[^|]{0,90}\|\s*", re.IGNORECASE),
]


def ressemble_credit(valeur):
    return bool(re.search(r"Photo|©|Getty|AFP|Reuters|/", valeur or ""))


def sans_credit(titre):
    for motif in CREDITS:
        titre = motif.sub("", titre)
    titre = re.sub(r"^[^\w«\"'À-ÿ(]+", "", titre)
    return titre.strip(" -–|")


def media_de(entree, defaut):
    titre = sans_credit(titre_propre(entree.get("title")))
    source = entree.get("source")
    if isinstance(source, dict) and source.get("title") and not ressemble_credit(source["title"]):
        return source["title"], titre
    trouve = re.search(r"\s+-\s+([^-]{2,40})$", titre)
    if trouve and not re.search(r"Photo|©|Getty|AFP|Reuters", trouve.group(1)):
        return trouve.group(1).strip(), titre[:trouve.start()].strip()
    return defaut, titre


def actualites():
    import feedparser
    vues = set()
    articles = []

    for media, url in FLUX_FRANCAIS:
        try:
            flux = feedparser.parse(url)
            for entree in flux.entries[:12]:
                nom_media, titre = media_de(entree, media)
                if not titre:
                    continue
                cle = re.sub(r"[^a-z0-9]", "", titre.lower())[:90]
                if cle in vues:
                    continue
                vues.add(cle)
                articles.append({
                    "cat": "International",
                    "titre": titre,
                    "source": nom_media,
                    "url": entree.get("link") or "",
                    "temps": iso_depuis_rfc822(entree.get("published") or entree.get("updated")),
                })
        except Exception:
            continue

    for rubrique, requete in THEMES:
        url = (
            "https://news.google.com/rss/search?q=" + urllib.parse.quote(requete) +
            "&hl=fr&gl=FR&ceid=FR:fr"
        )
        try:
            flux = feedparser.parse(url)
            for entree in flux.entries[:10]:
                nom_media, titre = media_de(entree, "Google News")
                if not titre:
                    continue
                cle = re.sub(r"[^a-z0-9]", "", titre.lower())[:90]
                if cle in vues:
                    continue
                vues.add(cle)
                articles.append({
                    "cat": rubrique,
                    "titre": titre,
                    "source": nom_media,
                    "url": entree.get("link") or "",
                    "temps": iso_depuis_rfc822(entree.get("published") or entree.get("updated")),
                })
        except Exception:
            continue

    articles.sort(key=lambda a: a.get("temps") or "", reverse=True)
    return articles[:48]


def collecter(nom, fonction):
    try:
        resultat = fonction()
        print("  " + nom + " : " + str(len(resultat)) + " entrées", flush=True)
        return resultat
    except Exception as erreur:
        print("  " + nom + " : échec (" + type(erreur).__name__ + " : " + str(erreur) + ")", flush=True)
        AVERTISSEMENTS.append(nom)
        return []



# --- Incidents politiques repérés dans la presse -------------------------
# Aucune source géolocalisée libre ne couvre les tensions politiques :
# on rattache les titres de presse à un pays et à son centre.
PAYS_POINTS = {
    "France": (46.6, 2.4), "Allemagne": (51.2, 10.4), "Royaume-Uni": (54.0, -2.0),
    "Espagne": (40.2, -3.7), "Italie": (42.8, 12.5), "Belgique": (50.6, 4.6),
    "Suisse": (46.8, 8.2), "Pologne": (52.1, 19.4), "Ukraine": (49.0, 31.4),
    "Russie": (60.0, 90.0), "Biélorussie": (53.7, 27.9), "Turquie": (39.0, 35.2),
    "Grèce": (39.0, 22.0), "Serbie": (44.0, 20.9), "Hongrie": (47.1, 19.5),
    "Roumanie": (45.9, 24.9), "Suède": (62.0, 15.0), "Norvège": (64.0, 11.0),
    "Finlande": (64.0, 26.0), "Danemark": (56.0, 10.0), "Irlande": (53.2, -8.0),
    "Portugal": (39.6, -8.0), "Pays-Bas": (52.2, 5.5), "Autriche": (47.6, 14.1),
    "États-Unis": (39.5, -98.4), "Canada": (56.1, -106.3), "Mexique": (23.6, -102.5),
    "Brésil": (-10.8, -52.9), "Argentine": (-34.0, -64.0), "Chili": (-33.0, -71.0),
    "Colombie": (4.6, -74.3), "Venezuela": (7.1, -66.2), "Pérou": (-9.2, -75.0),
    "Bolivie": (-16.3, -63.6), "Équateur": (-1.4, -78.4), "Cuba": (21.5, -79.5),
    "Haïti": (19.0, -72.3), "Maroc": (31.8, -7.1), "Algérie": (28.0, 2.6),
    "Tunisie": (34.0, 9.5), "Libye": (27.0, 17.0), "Égypte": (26.8, 30.8),
    "Soudan": (15.5, 30.2), "Éthiopie": (9.1, 40.5), "Somalie": (5.2, 46.2),
    "Nigeria": (9.1, 8.7), "Mali": (17.6, -4.0), "Niger": (17.6, 8.1),
    "Burkina Faso": (12.3, -1.6), "Sénégal": (14.5, -14.5), "Tchad": (15.5, 18.7),
    "Cameroun": (5.7, 12.7), "RD Congo": (-4.0, 21.8), "Kenya": (-0.2, 37.9),
    "Tanzanie": (-6.4, 34.9), "Mozambique": (-18.7, 35.5), "Afrique du Sud": (-30.6, 22.9),
    "Zimbabwe": (-19.0, 29.2), "Angola": (-11.2, 17.9), "Ghana": (7.9, -1.0),
    "Côte d'Ivoire": (7.5, -5.5), "Guinée": (10.4, -11.0), "Rwanda": (-1.9, 29.9),
    "Burundi": (-3.4, 29.9), "Ouganda": (1.4, 32.3), "Soudan du Sud": (7.9, 30.2),
    "Arabie saoudite": (23.9, 45.1), "Yémen": (15.6, 48.0), "Oman": (21.0, 57.0),
    "Émirats arabes unis": (24.0, 54.0), "Qatar": (25.3, 51.2), "Koweït": (29.3, 47.5),
    "Irak": (33.2, 43.7), "Iran": (32.4, 53.7), "Syrie": (34.8, 38.9),
    "Liban": (33.9, 35.8), "Israël": (31.0, 34.9), "Palestine": (31.9, 35.2),
    "Jordanie": (31.2, 36.8), "Afghanistan": (33.9, 67.7), "Pakistan": (30.4, 69.3),
    "Inde": (20.6, 79.0), "Bangladesh": (23.7, 90.4), "Sri Lanka": (7.9, 80.8),
    "Népal": (28.4, 84.1), "Chine": (35.9, 104.2), "Taïwan": (23.7, 121.0),
    "Japon": (36.2, 138.3), "Corée du Sud": (35.9, 127.8), "Corée du Nord": (40.3, 127.5),
    "Mongolie": (46.9, 103.8), "Kazakhstan": (48.0, 66.9), "Ouzbékistan": (41.4, 64.6),
    "Kirghizistan": (41.2, 74.8), "Tadjikistan": (38.9, 71.3), "Turkménistan": (38.9, 59.6),
    "Azerbaïdjan": (40.1, 47.6), "Arménie": (40.1, 45.0), "Géorgie": (42.3, 43.4),
    "Australie": (-25.3, 133.8), "Nouvelle-Zélande": (-41.0, 174.0),
    "Indonésie": (-0.8, 113.9), "Philippines": (12.9, 121.8), "Viêt Nam": (14.1, 108.3),
    "Thaïlande": (15.9, 101.0), "Malaisie": (4.2, 101.9), "Birmanie": (21.9, 95.9),
    "Cambodge": (12.6, 104.9), "Laos": (19.9, 102.5), "Singapour": (1.35, 103.8),
    "Papouasie-Nouvelle-Guinée": (-6.3, 143.9), "Gaza": (31.4, 34.4),
    "Kosovo": (42.6, 20.9), "Chypre": (35.1, 33.2), "Malte": (35.9, 14.4),
}

MOTS_POLITIQUES = [
    "manifestation", "manifestants", "émeute", "coup d'état", "coup d’etat", "putsch",
    "contestation", "grève générale", "état d'urgence", "état d’urgence", "répression",
    "insurrection", "soulèvement", "attentat", "prise d'otage", "prise d’otage",
    "offensive", "cessez-le-feu", "élection contestée", "référendum",
    "arrestation", "opposition", "guerre", "frappe", "frappes", "attaque",
    "élection", "présidentielle", "législatives", "censure", "tension",
    "crise politique", "grève",
]


def politique(articles):
    trouves = []
    vus = set()
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for article in articles:
        texte = (article.get("titre") or "").lower()
        if not any(re.search(r"\b" + re.escape(mot) + r"\b", texte) for mot in MOTS_POLITIQUES):
            continue
        for pays, (lat, lon) in PAYS_POINTS.items():
            if pays.lower() in texte:
                if pays in vus:
                    break
                vus.add(pays)
                trouves.append({
                    "id": "politique-" + str(len(trouves)),
                    "cat": "politique",
                    "titre": article.get("titre") or "",
                    "resume": "Tension politique ou sécuritaire signalée par la presse.",
                    "lat": lat,
                    "lon": lon,
                    "temps": maintenant,
                    "gravite": 1,
                    "url": article.get("url") or "",
                    "source": article.get("source") or "Presse",
                })
                break
    return trouves[:12]


def principal():
    print("Veille mondiale — collecte", flush=True)
    evenements = []
    evenements += collecter("USGS", seismes)
    catastrophes_gdacs = collecter("GDACS", catastrophes)
    if not catastrophes_gdacs:
        catastrophes_gdacs = collecter("NASA EONET", eonet)
    evenements += catastrophes_gdacs
    evenements += collecter("Open-Meteo", meteo)
    articles = collecter("Actualités", actualites)
    evenements += collecter("Presse", lambda: politique(articles))

    evenements.sort(key=lambda e: e.get("temps") or "", reverse=True)

    dossier = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, "events.json")

    contenu = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "events": evenements,
        "news": articles,
        "avertissements": AVERTISSEMENTS,
    }
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(contenu, fichier, ensure_ascii=False, indent=1)
    print("Écrit : " + chemin + " (" + str(len(evenements)) + " événements, " + str(len(articles)) + " titres)", flush=True)


if __name__ == "__main__":
    principal()
