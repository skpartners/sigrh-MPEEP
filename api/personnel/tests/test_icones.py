"""Chaque icône nommée côté serveur doit exister dans la table du front (sinon un cercle anonyme s'affiche)."""
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
TABLE = RACINE / "client" / "src" / "ui" / "Icone.tsx"
MOTIF = re.compile(r"""\bicone["']?\s*[:=]\s*["']([a-z][a-z0-9_]+)["']""")


def test_icones_du_serveur_connues_du_front():
    table = TABLE.read_text(encoding="utf-8")
    connus = {a or b for a, b in re.findall(r"^\s*(?:\"([a-z0-9_]+)\"|([a-z0-9_]+)):", table, re.M)}
    inconnus = set()
    for fichier in (RACINE / "api").rglob("*.py"):
        if {".venv", "migrations", "tests"} & set(fichier.parts):
            continue
        for nom in MOTIF.findall(fichier.read_text(encoding="utf-8", errors="ignore")):
            if nom not in connus:
                inconnus.add(f"{nom} ({fichier.name})")
    assert not inconnus, sorted(inconnus)
