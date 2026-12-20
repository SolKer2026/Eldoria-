# AéroCarrière — mode carrière pour X-Plane 11

*(nom provisoire, facile à changer)*

Un mode carrière **hors ligne** pour X-Plane 11. Vous commencez en petit avion
de tourisme avec 5 000 € en poche, vous gagnez de l'argent en faisant des
missions, vous accumulez des heures de vol et vous passez des licences jusqu'à
piloter des avions de ligne.

> **Version 0.1 — étape 1 du projet.** C'est la base jouable : carrière solo,
> missions passagers, fret et baptêmes de l'air, argent, notation de
> l'atterrissage et licences. La compagnie, les pilotes, l'achat d'avions,
> les parachutistes, la photo aérienne et les événements spéciaux arriveront
> dans les étapes suivantes (voir la feuille de route en bas).

---

## 1. Installation

### Prérequis

1. **X-Plane 11** à jour.
2. **XPPython3 version 3** (la version de XPPython3 compatible avec X-Plane 11)
   **et Python 3** installé sur le PC. Suivez le guide d'installation officiel
   de XPPython3 pour X-Plane 11 (site *xppython3.readthedocs.io*).
   Pour vérifier que ça marche : au lancement de X-Plane, le menu
   **Plugins** doit contenir **XPPython3**.

### Installer le mod

Copiez **le contenu** du dossier `PythonPlugins` de ce projet dans :

```
X-Plane 11/Resources/plugins/PythonPlugins/
```

Vous devez obtenir :

```
X-Plane 11/Resources/plugins/PythonPlugins/PI_AeroCarriere.py
X-Plane 11/Resources/plugins/PythonPlugins/aerocarriere/   (le dossier entier)
```

Relancez X-Plane. Le menu **Plugins → AeroCarriere → Ouvrir / fermer la
fenêtre** apparaît.

Au **premier lancement**, le mod lit tous les aéroports de X-Plane (fichiers
`apt.dat`). Cela prend de quelques secondes à une minute. Les lancements
suivants utilisent un cache et sont instantanés.

Astuce : dans **Réglages → Clavier**, cherchez la commande
`aerocarriere/fenetre` pour ouvrir la fenêtre avec une touche ou un bouton du
joystick.

---

## 2. Comment jouer

1. **Démarrez un vol** dans un avion léger (le Cessna 172 par défaut est
   parfait), **au sol sur un aéroport**.
2. Ouvrez la fenêtre AéroCarrière. L'onglet **Missions** propose 6 offres au
   départ de l'aéroport où vous êtes :
   - **Passagers** : emmenez des clients d'un aéroport à un autre ;
   - **Fret** : livrez une marchandise (attention aux colis **FRAGILE** et
     aux livraisons **URGENT**) ;
   - **Baptême de l'air** : faites voler des passagers un temps minimum, puis
     revenez au même aéroport.
3. Cliquez sur **Accepter**, puis, avion arrêté au sol, sur **Embarquer**.
   Le poids des passagers ou du fret est réellement ajouté à l'avion.
4. Décollez, volez jusqu'à destination, posez-vous. L'atterrissage est noté
   (vitesse verticale en ft/min, G et rebonds).
5. Roulez au parking et **coupez le moteur**. La mission se termine toute
   seule (ou cliquez sur **Terminer**). Le bilan s'affiche dans l'onglet
   **Vol en cours**.

### Ce qui compte pour la paie

| Élément | Effet |
|---|---|
| Atterrissage | De **+10 %** (moins de 60 ft/min) à **−30 %** et des frais de réparation (plus de 650 ft/min) |
| Rebonds | −3 % par rebond |
| Retard | −5 % par tranche de 10 minutes (−50 % au maximum) |
| Passagers secoués | −15 % si plus de 1,8 G, moins de 0,3 G ou plus de 50° d'inclinaison |
| Fret fragile abîmé | −40 % si l'atterrissage est trop dur |
| Réputation | Multiplie toutes les paies de ×0,8 à ×1,2 |

**Vos dépenses :** la location de l'avion (à l'heure), le carburant consommé
et la taxe d'atterrissage.

**En cas d'accident**, la mission échoue : vous payez la franchise d'assurance
et perdez 20 points de réputation.

**En cas de triche**, la mission est annulée avec une pénalité : se téléporter
ou changer d'avion pendant une mission compte comme de la triche.

### Progression

Les heures de vol **en mission** comptent pour vos grades et vos licences.

| Licence | Heures | Prix | Débloque |
|---|---|---|---|
| Pilote privé (PPL) | — | offerte | Monomoteurs à pistons |
| Bimoteur (MEP) | 15 h | 8 000 € | Bimoteurs à pistons |
| Hélicoptère | 10 h | 12 000 € | Hélicoptères |
| CPL + turbopropulseur | 40 h | 20 000 € | Turbopropulseurs légers (TBM, PC-12, King Air…) |
| Turbopropulseur régional | 80 h | 45 000 € | ATR, Dash 8… |
| Jet d'affaires | 120 h | 70 000 € | Citation, Learjet… |
| Pilote de ligne (ATPL) | 200 h | 150 000 € | A320, 737… |
| Gros porteur | 400 h | 350 000 € | 747, 777, A330… |

Le mod reconnaît tout seul la catégorie de l'avion chargé d'après ses moteurs
et sa masse. Sans la bonne licence, les missions restent verrouillées.

---

## 3. Réglages

Le fichier `X-Plane 11/Output/AeroCarriere/reglages.json` est créé au premier
lancement. Pour le modifier, ouvrez-le avec le Bloc-notes, puis relancez
X-Plane :

| Réglage | Par défaut | Rôle |
|---|---|---|
| `nom_pilote` | `"Pilote"` | Votre nom |
| `accents` | `false` | Mettez `true` si les accents s'affichent correctement dans X-Plane |
| `voix` | `true` | Annonces vocales |
| `appliquer_poids` | `true` | Ajoute le poids des passagers et du fret à l'avion. Mettez `false` si un avion complexe gère sa charge lui-même |
| `terminer_auto` | `true` | Termine la mission dès que les moteurs sont coupés à destination |

Tous les autres chiffres du jeu (prix, tarifs, heures, pénalités…) se
trouvent dans `aerocarriere/config.py`. On peut aussi les remplacer depuis
`reglages.json` en ajoutant la clé correspondante.

### Fichiers du mod

Ils sont tous dans `X-Plane 11/Output/AeroCarriere/` :

- `carriere.json` : votre sauvegarde (une copie `carriere.json.bak` est faite à chaque lancement) ;
- `reglages.json` : vos réglages ;
- `aeroports_cache.json` : le cache des aéroports (vous pouvez le supprimer, il sera recréé) ;
- `journal.txt` : le journal du mod, utile en cas de problème.

---

## 4. Premiers tests : quoi vérifier

Le mod a été testé hors de X-Plane avec un simulateur de test, mais **pas
encore dans le vrai X-Plane**. Merci de vérifier ces points et de noter ce qui
ne marche pas :

1. Le menu **Plugins → AeroCarriere** apparaît-il ? La fenêtre s'ouvre-t-elle ?
2. Le texte est-il lisible ? Est-il bien placé ? Est-il coupé ?
3. Au sol sur un aéroport, l'aéroport et l'avion sont-ils bien reconnus ? Les missions s'affichent-elles ?
4. **Embarquer** : le poids de l'avion augmente-t-il (menu Carburant et charge) ?
5. Le décollage est-il détecté ? L'atterrissage est-il noté avec une valeur réaliste ?
6. Moteur coupé à destination, la mission se termine-t-elle ? L'argent change-t-il ?
7. Après avoir quitté et relancé X-Plane, la progression est-elle conservée ?
8. Essayez avec un autre avion, par exemple le Baron 58 : la licence est-elle bien demandée ?

**En cas de problème**, envoyez-moi ces deux fichiers :

- `X-Plane 11/Output/AeroCarriere/journal.txt`
- `X-Plane 11/XPPython3Log.txt` (ou le fichier `XPPython3Log.txt` du dossier de X-Plane)

---

## 5. Feuille de route

- [x] **Étape 1** : carrière solo, missions passagers, fret et baptêmes, argent, notation de l'atterrissage, licences
- [ ] **Étape 2** : métiers spéciaux (largage de parachutistes, photo aérienne, évacuation sanitaire)
- [ ] **Étape 3** : achat et location d'avions, entretien, usure
- [ ] **Étape 4** : votre compagnie (pilotes engagés, salaires, lignes régulières), avec une interface de gestion dans le navigateur
- [ ] **Étape 5** : événements spéciaux selon la date en jeu (feux de forêt, catastrophes, évacuations humanitaires)

---

## Pour les développeurs

Le cœur du jeu est en Python pur. Il se teste sans X-Plane :

```
cd aerocarriere
python3 -m pytest tests
```

| Fichier | Rôle |
|---|---|
| `PI_AeroCarriere.py` | Point d'entrée XPPython3 (menu, commande, boucle de vol) |
| `aerocarriere/game.py` | Règles du jeu, états des missions, contenu de l'affichage |
| `aerocarriere/missions.py` | Génération des offres et calcul de la paie |
| `aerocarriere/tracker.py` | Détection du décollage, de l'atterrissage, des rebonds et des accidents |
| `aerocarriere/career.py` | Profil du pilote, licences, sauvegarde |
| `aerocarriere/airports.py` | Lecture des fichiers `apt.dat` et recherche des aéroports |
| `aerocarriere/xp_bridge.py` | Lecture des datarefs X-Plane (le seul fichier qui lit l'avion) |
| `aerocarriere/ui.py` | La fenêtre (widgets X-Plane) |
| `tests/fake_xp.py` | Faux X-Plane pour tester le plugin de bout en bout |

Le code reste compatible avec Python 3.6 et plus récent.
