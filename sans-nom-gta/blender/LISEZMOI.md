# Carrosseries Blender

`carrosseries.py` modélise dans Blender une carrosserie par type de caisse du jeu
(dimensions dans `types-de-caisse.json`, tirées de `BODY` dans `index.html`) et les exporte
en JSON compact (positions int16 ÷ 4000, indices uint16, un groupe par matériau :
peinture, toit, vitres, sombre).

    pip install bpy
    python carrosseries.py types-de-caisse.json carrosseries.json

Le contenu de `carrosseries.json` remplace la valeur de `const BLCARS=` dans `index.html`.
