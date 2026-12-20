"""Reglages et equilibrage du jeu.

Toutes les valeurs ci-dessous peuvent etre remplacees par le fichier
Output/AeroCarriere/reglages.json (seules les cles presentes sont modifiees).
"""
import copy

# Categories d'avions. Chaque categorie a ses performances moyennes (pour
# estimer le carburant et la duree), ses tarifs et la licence requise.
#   croisiere_kt   : vitesse de croisiere moyenne
#   conso_kg_h     : consommation moyenne en kg/h
#   carburant      : "avgas" ou "jet"
#   sieges_max     : nombre max de passagers
#   piste_min_m    : longueur de piste minimale a destination
#   piste_dure     : True si la piste doit etre revetue
#   distance_nm    : [min, max] des missions proposees
#   location_h     : prix de location de l'avion par heure de bloc
#   tarif_pax_nm   : prix paye par passager et par mille nautique
#   tarif_fret_kg_nm : prix paye par kg de fret et par mille nautique
#   base_mission   : montant fixe par mission
#   franchise      : franchise d'assurance en cas d'accident
#   licence        : licence necessaire pour voler cette categorie
CATEGORIES = {
    "SEP": {
        "nom": "Monomoteur à pistons",
        "croisiere_kt": 110, "conso_kg_h": 28, "carburant": "avgas",
        "sieges_max": 3, "piste_min_m": 450, "piste_dure": False,
        "distance_nm": [15, 180], "location_h": 170,
        "tarif_pax_nm": 1.8, "tarif_fret_kg_nm": 0.021, "base_mission": 120,
        "franchise": 2000, "licence": "PPL",
    },
    "HELI": {
        "nom": "Hélicoptère",
        "croisiere_kt": 110, "conso_kg_h": 60, "carburant": "jet",
        "sieges_max": 4, "piste_min_m": 0, "piste_dure": False,
        "distance_nm": [10, 120], "location_h": 450,
        "tarif_pax_nm": 3.2, "tarif_fret_kg_nm": 0.035, "base_mission": 250,
        "franchise": 6000, "licence": "HELI",
    },
    "MEP": {
        "nom": "Bimoteur à pistons",
        "croisiere_kt": 160, "conso_kg_h": 75, "carburant": "avgas",
        "sieges_max": 5, "piste_min_m": 650, "piste_dure": False,
        "distance_nm": [40, 350], "location_h": 320,
        "tarif_pax_nm": 1.5, "tarif_fret_kg_nm": 0.018, "base_mission": 200,
        "franchise": 4000, "licence": "MEP",
    },
    "TPL": {
        "nom": "Turbopropulseur léger",
        "croisiere_kt": 220, "conso_kg_h": 180, "carburant": "jet",
        "sieges_max": 9, "piste_min_m": 700, "piste_dure": False,
        "distance_nm": [60, 600], "location_h": 650,
        "tarif_pax_nm": 1.3, "tarif_fret_kg_nm": 0.015, "base_mission": 350,
        "franchise": 10000, "licence": "CPL_TP",
    },
    "TPH": {
        "nom": "Turbopropulseur régional",
        "croisiere_kt": 270, "conso_kg_h": 650, "carburant": "jet",
        "sieges_max": 70, "piste_min_m": 1100, "piste_dure": True,
        "distance_nm": [100, 800], "location_h": 2800,
        "tarif_pax_nm": 0.45, "tarif_fret_kg_nm": 0.0053, "base_mission": 900,
        "franchise": 30000, "licence": "TP_LOURD",
    },
    "BIZ": {
        "nom": "Jet d'affaires",
        "croisiere_kt": 420, "conso_kg_h": 800, "carburant": "jet",
        "sieges_max": 8, "piste_min_m": 1300, "piste_dure": True,
        "distance_nm": [250, 2000], "location_h": 3500,
        "tarif_pax_nm": 2.6, "tarif_fret_kg_nm": 0.02, "base_mission": 1500,
        "franchise": 40000, "licence": "JET",
    },
    "LINER": {
        "nom": "Avion de ligne",
        "croisiere_kt": 450, "conso_kg_h": 2600, "carburant": "jet",
        "sieges_max": 190, "piste_min_m": 1800, "piste_dure": True,
        "distance_nm": [200, 2500], "location_h": 9000,
        "tarif_pax_nm": 0.3, "tarif_fret_kg_nm": 0.0035, "base_mission": 4000,
        "franchise": 150000, "licence": "ATPL",
    },
    "HEAVY": {
        "nom": "Gros porteur",
        "croisiere_kt": 490, "conso_kg_h": 7000, "carburant": "jet",
        "sieges_max": 400, "piste_min_m": 2500, "piste_dure": True,
        "distance_nm": [1500, 6500], "location_h": 25000,
        "tarif_pax_nm": 0.25, "tarif_fret_kg_nm": 0.003, "base_mission": 10000,
        "franchise": 400000, "licence": "GROS_PORTEUR",
    },
}

# Licences : dans l'ordre d'affichage. "requiert" = licences a avoir avant.
LICENCES = [
    {"id": "PPL", "nom": "Licence de pilote privé (PPL)", "heures": 0,
     "prix": 0, "requiert": [], "categories": ["SEP"]},
    {"id": "MEP", "nom": "Qualification bimoteur (MEP)", "heures": 15,
     "prix": 8000, "requiert": ["PPL"], "categories": ["MEP"]},
    {"id": "HELI", "nom": "Licence hélicoptère", "heures": 10,
     "prix": 12000, "requiert": ["PPL"], "categories": ["HELI"]},
    {"id": "CPL_TP", "nom": "Licence pro CPL + turbopropulseur", "heures": 40,
     "prix": 20000, "requiert": ["MEP"], "categories": ["TPL"]},
    {"id": "TP_LOURD", "nom": "Qualification turbopropulseur régional",
     "heures": 80, "prix": 45000, "requiert": ["CPL_TP"],
     "categories": ["TPH"]},
    {"id": "JET", "nom": "Qualification jet d'affaires", "heures": 120,
     "prix": 70000, "requiert": ["CPL_TP"], "categories": ["BIZ"]},
    {"id": "ATPL", "nom": "Licence de pilote de ligne (ATPL)", "heures": 200,
     "prix": 150000, "requiert": ["TP_LOURD"], "categories": ["LINER"]},
    {"id": "GROS_PORTEUR", "nom": "Qualification gros porteur", "heures": 400,
     "prix": 350000, "requiert": ["ATPL"], "categories": ["HEAVY"]},
]

# Grades du pilote, selon les heures de vol.
GRADES = [
    [0, "Pilote débutant"],
    [20, "Pilote confirmé"],
    [75, "Pilote professionnel"],
    [200, "Commandant de bord"],
    [500, "Commandant senior"],
    [1000, "Légende de l'aviation"],
]

# Notation de l'atterrissage, selon la vitesse verticale au toucher.
#   [fpm max, libelle, bonus/malus sur la paie, reputation, frais (part de la franchise)]
ATTERRISSAGES = [
    [60, "Kiss landing !", 0.10, 2, 0.0],
    [180, "Excellent", 0.05, 1, 0.0],
    [300, "Bon", 0.0, 0, 0.0],
    [450, "Ferme", -0.05, -1, 0.0],
    [650, "Dur", -0.15, -3, 0.10],
    [99999, "Très dur", -0.30, -6, 0.35],
]

DEFAULTS = {
    "nom_pilote": "Pilote",
    "argent_depart": 5000,
    "reputation_depart": 50,
    # Interface
    "accents": False,          # True si les accents s'affichent bien dans X-Plane
    "voix": True,              # annonces vocales (XPLMSpeakString)
    "appliquer_poids": True,   # ajoute le poids des passagers/fret a l'avion
    "terminer_auto": True,     # termine la mission moteurs coupes a destination
    # Regles
    "rayon_aeroport_nm": 3.0,  # distance max pour etre "a l'aeroport"
    "nb_offres": 6,
    "poids_passager_kg": 85,
    "poids_pilote_kg": 85,
    "reserve_carburant_h": 0.75,
    "prix_carburant_kg": {"avgas": 2.5, "jet": 1.1},
    "taxe_atterrissage_t": 6.0,      # euros par tonne de masse max
    "penalite_retard_10min": 0.05,
    "penalite_retard_max": 0.5,
    "penalite_annulation": 0.10,
    "penalite_rebond": 0.03,
    "confort_g_max": 1.8,
    "confort_g_min": 0.3,
    "confort_inclinaison_max": 50.0,
    "penalite_inconfort": 0.15,
    "fragile_fpm_max": 450,
    "fragile_g_max": 2.2,
    "penalite_fragile": 0.40,
    "bonus_urgent": 0.35,
    "bonus_fragile": 0.15,
    "categories": CATEGORIES,
    "licences": LICENCES,
    "grades": GRADES,
    "atterrissages": ATTERRISSAGES,
}

# Cles ecrites dans reglages.json au premier lancement (les plus utiles).
CLES_REGLAGES_UTILISATEUR = [
    "nom_pilote", "accents", "voix", "appliquer_poids", "terminer_auto",
]


def _merge(base, extra):
    for key, value in extra.items():
        if key.startswith("_"):
            continue
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def make_config(overrides=None):
    cfg = copy.deepcopy(DEFAULTS)
    if overrides:
        _merge(cfg, overrides)
    return cfg


def licence_by_id(cfg, lic_id):
    for lic in cfg["licences"]:
        if lic["id"] == lic_id:
            return lic
    return None
