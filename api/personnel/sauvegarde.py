"""Sauvegarde chiffrée de la base et des fichiers déposés, et essai de restauration.

Une archive (`sigrh-AAAAMMJJ-HHMMSS.sauve`) contient la base, le dossier `media` et un relevé de contrôle. Elle est
chiffrée par blocs (AES-GCM, clé tirée de SIGRH_SAUVEGARDE_CLE) : sans la clé, elle est illisible ; tronquée ou
modifiée, elle est refusée. La clé doit être conservée ailleurs que sur le serveur.

Réglages (dans api/.env) : SIGRH_SAUVEGARDE_CLE (obligatoire), SIGRH_SAUVEGARDE_DOSSIER, SIGRH_SAUVEGARDE_COPIE
(second emplacement : disque externe), SIGRH_SAUVEGARDE_JOURS (30), SIGRH_PG_BIN.
"""

import io
import json
import os
import shutil
import sqlite3
import struct
import subprocess
import tarfile
import tempfile
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from django.conf import settings
from django.db import connection

MARQUE = b"SIGRHSV1"
BLOC = 4 * 1024 * 1024
CLE_MIN = 16
SUFFIXE = ".sauve"
TOUJOURS_GARDEES = 7
# Fichiers de travail, sans valeur après coup.
MEDIA_IGNORES = ("taches",)
# Tables comptées à la sauvegarde puis après restauration.
TEMOINS = ("auth_user", "personnel_agent", "personnel_acte", "personnel_demande", "personnel_absence")


class ErreurSauvegarde(Exception):
    pass


def dossier() -> Path:
    return Path(os.environ.get("SIGRH_SAUVEGARDE_DOSSIER", "").strip() or settings.BASE_DIR / "sauvegardes")


def _phrase() -> bytes:
    phrase = os.environ.get("SIGRH_SAUVEGARDE_CLE", "").strip()
    if len(phrase) < CLE_MIN:
        raise ErreurSauvegarde(
            f"SIGRH_SAUVEGARDE_CLE manque ou compte moins de {CLE_MIN} caractères. "
            "Générez-en une avec « manage.py sauvegarder --nouvelle-cle »."
        )
    return phrase.encode("utf-8")


def _cle(sel: bytes) -> AESGCM:
    return AESGCM(Scrypt(salt=sel, length=32, n=2**15, r=8, p=1).derive(_phrase()))


def chiffrer(source: Path, cible: Path) -> None:
    sel, prefixe = os.urandom(16), os.urandom(8)
    cle = _cle(sel)
    with source.open("rb") as entree, cible.open("wb") as sortie:
        sortie.write(MARQUE + sel + prefixe)
        rang = 0
        bloc = entree.read(BLOC)
        while True:
            suivant = entree.read(BLOC)
            dernier = b"\x01" if not suivant else b"\x00"
            chiffre = cle.encrypt(prefixe + struct.pack(">I", rang), bloc, dernier)
            sortie.write(struct.pack(">I", len(chiffre)) + dernier + chiffre)
            if not suivant:
                break
            bloc, rang = suivant, rang + 1


def dechiffrer(source: Path, cible: Path) -> None:
    with source.open("rb") as entree, cible.open("wb") as sortie:
        if entree.read(len(MARQUE)) != MARQUE:
            raise ErreurSauvegarde("Ce fichier n'est pas une sauvegarde SIGRH.")
        sel, prefixe = entree.read(16), entree.read(8)
        cle = _cle(sel)
        rang = 0
        while True:
            entete = entree.read(5)
            if len(entete) < 5:
                raise ErreurSauvegarde("Sauvegarde tronquée.")
            longueur, dernier = struct.unpack(">I", entete[:4])[0], entete[4:]
            try:
                sortie.write(cle.decrypt(prefixe + struct.pack(">I", rang), entree.read(longueur), dernier))
            except (InvalidTag, ValueError) as cause:
                raise ErreurSauvegarde("Clé incorrecte, ou sauvegarde abîmée.") from cause
            if dernier == b"\x01":
                return
            rang += 1


def _postgres() -> bool:
    return "postgresql" in settings.DATABASES["default"]["ENGINE"]


def _outil(nom: str) -> str:
    indique = os.environ.get("SIGRH_PG_BIN", "").strip()
    if indique:
        return str(Path(indique) / nom)
    trouve = shutil.which(nom)
    if trouve:
        return trouve
    installes = sorted(Path("C:/Program Files/PostgreSQL").glob(f"*/bin/{nom}.exe"), key=lambda p: int(p.parts[-3]) if p.parts[-3].isdigit() else 0)
    if not installes:
        raise ErreurSauvegarde(f"{nom} introuvable : indiquez le dossier des outils PostgreSQL dans SIGRH_PG_BIN.")
    return str(installes[-1])


def _pg(nom: str, *arguments: str) -> str:
    base = settings.DATABASES["default"]
    commande = [_outil(nom), *arguments]
    if nom != "pg_restore" or "--list" not in arguments:
        commande[1:1] = ["-h", str(base["HOST"]), "-p", str(base["PORT"]), "-U", str(base["USER"]), "-w"]
    resultat = subprocess.run(
        commande, capture_output=True, text=True, errors="replace", env={**os.environ, "PGPASSWORD": str(base["PASSWORD"])}
    )
    if resultat.returncode:
        raise ErreurSauvegarde(f"{nom} a échoué : {resultat.stderr.strip()[:600]}")
    return resultat.stdout


def _sql_compte(table: str) -> str:
    """Les tables viennent de la liste interne TEMOINS (jamais d'une saisie) ; un identifiant ne se passe pas en paramètre."""
    return "SELECT COUNT(*) FROM \"" + table.replace('"', '""') + '"'  # noqa: S608 : identifiant quoté, issu de TEMOINS


def _compter() -> dict:
    with connection.cursor() as curseur:
        comptes = {}
        for table in TEMOINS:
            curseur.execute(_sql_compte(table))
            comptes[table] = curseur.fetchone()[0]
    return comptes


def _copier_base(travail: Path) -> Path:
    if _postgres():
        cible = travail / "base.dump"
        _pg("pg_dump", "-Fc", "-f", str(cible), "-d", str(settings.DATABASES["default"]["NAME"]))
        _pg("pg_restore", "--list", str(cible))
        return cible
    cible = travail / "base.sqlite3"
    # L'API de sauvegarde de SQLite copie une base cohérente, même en cours d'écriture.
    connection.ensure_connection()
    with closing(sqlite3.connect(cible)) as copie:
        connection.connection.backup(copie)
    return cible


def sauvegarder() -> Path:
    _phrase()
    destination = dossier()
    destination.mkdir(parents=True, exist_ok=True)
    horodatage = datetime.now().strftime("%Y%m%d-%H%M%S")
    final = destination / f"sigrh-{horodatage}{SUFFIXE}"
    partiel = final.with_suffix(".partiel")
    with tempfile.TemporaryDirectory(prefix="sigrh-sauvegarde-") as temporaire:
        travail = Path(temporaire)
        base = _copier_base(travail)
        media = Path(settings.MEDIA_ROOT)
        fichiers = [
            f for f in media.rglob("*") if f.is_file() and f.relative_to(media).parts[0] not in MEDIA_IGNORES
        ] if media.is_dir() else []
        temoins = _compter()
        archive = travail / "archive.tar.gz"
        illisibles = []
        with tarfile.open(archive, "w:gz", compresslevel=6) as tar:
            tar.add(base, base.name)
            for fichier in fichiers:
                nom = fichier.relative_to(media).as_posix()
                # Lu en entier avant d'entrer dans l'archive : un fichier bloqué (antivirus, verrou) ne doit ni
                # faire perdre la sauvegarde, ni laisser une entrée à moitié écrite.
                try:
                    contenu = fichier.read_bytes()
                except OSError:
                    illisibles.append(nom)
                    continue
                entree = tarfile.TarInfo(f"media/{nom}")
                entree.size = len(contenu)
                entree.mtime = int(datetime.now().timestamp())
                tar.addfile(entree, io.BytesIO(contenu))
            releve = {
                "date": datetime.now().isoformat(timespec="seconds"), "base": base.name, "temoins": temoins,
                "fichiers": len(fichiers) - len(illisibles), "illisibles": illisibles,
            }
            (travail / "releve.json").write_text(json.dumps(releve, ensure_ascii=False), encoding="utf-8")
            tar.add(travail / "releve.json", "releve.json")
        chiffrer(archive, partiel)
        # Relue avant d'être déclarée bonne.
        dechiffrer(partiel, travail / "controle")
    partiel.replace(final)
    _copier_ailleurs(final)
    _purger(destination)
    if illisibles:
        raise ErreurSauvegarde(
            f"Sauvegarde faite ({final.name}), mais {len(illisibles)} fichier(s) n'ont pas pu être lus et n'y sont pas : "
            f"{', '.join(illisibles[:5])}. Vérifiez l'historique de protection de l'antivirus."
        )
    return final


def _copier_ailleurs(final: Path) -> None:
    second = os.environ.get("SIGRH_SAUVEGARDE_COPIE", "").strip()
    if not second:
        return
    try:
        Path(second).mkdir(parents=True, exist_ok=True)
        shutil.copy2(final, Path(second) / final.name)
        _purger(Path(second))
    except OSError as cause:
        raise ErreurSauvegarde(f"Sauvegarde faite ({final}), mais la copie vers {second} a échoué : {cause}") from cause


def _purger(emplacement: Path) -> None:
    """Retire les archives de plus de SIGRH_SAUVEGARDE_JOURS jours, sans jamais descendre sous les sept dernières."""
    jours = int(os.environ.get("SIGRH_SAUVEGARDE_JOURS", "30") or 30)
    limite = (datetime.now() - timedelta(days=jours)).strftime("sigrh-%Y%m%d-%H%M%S")
    archives = sorted(emplacement.glob(f"sigrh-*{SUFFIXE}"))
    for archive in archives[:-TOUJOURS_GARDEES]:
        if archive.stem < limite:
            archive.unlink()


def derniere() -> Path:
    archives = sorted(dossier().glob(f"sigrh-*{SUFFIXE}"))
    if not archives:
        raise ErreurSauvegarde(f"Aucune sauvegarde dans {dossier()}.")
    return archives[-1]


def extraire(archive: Path, cible: Path) -> dict:
    """Déchiffre et déballe dans un dossier ; rend le relevé de contrôle. Ne touche pas à la base en service."""
    cible.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sigrh-restauration-") as temporaire:
        clair = Path(temporaire) / "archive.tar.gz"
        dechiffrer(archive, clair)
        with tarfile.open(clair, "r:gz") as tar:
            tar.extractall(cible, filter="data")
    return json.loads((cible / "releve.json").read_text(encoding="utf-8"))


def essayer(archive: Path) -> list[str]:
    """Restaure dans une base jetable, compare les comptes, puis la supprime."""
    with tempfile.TemporaryDirectory(prefix="sigrh-essai-") as temporaire:
        travail = Path(temporaire)
        releve = extraire(archive, travail)
        trouves = _essai_postgres(travail / releve["base"]) if releve["base"].endswith(".dump") else _essai_sqlite(travail / releve["base"])
        fichiers = sum(1 for f in (travail / "media").rglob("*") if f.is_file()) if (travail / "media").is_dir() else 0
    if fichiers != releve["fichiers"]:
        raise ErreurSauvegarde(f"{releve['fichiers']} fichiers attendus, {fichiers} retrouvés.")
    vides = [table for table, attendu in releve["temoins"].items() if attendu and not trouves.get(table)]
    if vides:
        raise ErreurSauvegarde(f"Tables vides après restauration : {', '.join(vides)}.")
    return [f"{table} : {trouves[table]} (à la sauvegarde : {attendu})" for table, attendu in releve["temoins"].items()] + [f"fichiers : {fichiers}"]


def _essai_sqlite(base: Path) -> dict:
    with closing(sqlite3.connect(base)) as copie:
        if copie.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ErreurSauvegarde("La base restaurée est abîmée.")
        return {table: copie.execute(_sql_compte(table)).fetchone()[0] for table in TEMOINS}


def _essai_postgres(dump: Path) -> dict:
    if not _postgres():
        raise ErreurSauvegarde("Cette sauvegarde vient de PostgreSQL : lancez l'essai avec les réglages de production.")
    nom = f"sigrh_essai_restauration_{os.getpid()}"
    try:
        _pg("createdb", nom)
    except ErreurSauvegarde as cause:
        raise ErreurSauvegarde(
            f"{cause}\nLe compte PostgreSQL doit pouvoir créer une base : ALTER ROLE <compte> CREATEDB;"
        ) from cause
    try:
        _pg("pg_restore", "--no-owner", "--exit-on-error", "-d", nom, str(dump))
        return {table: int(_pg("psql", "-d", nom, "-tAc", _sql_compte(table)).strip()) for table in TEMOINS}
    finally:
        _pg("dropdb", "--if-exists", nom)
