"""Lecture et ecriture des fichiers JSON (sauvegarde, cache, reglages)."""
import json
import os


def save_json(path, data, indent=None):
    """Ecriture atomique : on ecrit un fichier temporaire puis on le renomme,
    pour ne jamais laisser une sauvegarde a moitie ecrite."""
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def load_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
