import pytest
from django.core.management import CommandError, call_command

from personnel import sauvegarde
from personnel.sauvegarde import ErreurSauvegarde

# La copie à chaud de SQLite lit la base elle-même : pas de transaction de test autour.
pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def lieux(tmp_path, settings, monkeypatch):
    settings.MEDIA_ROOT = tmp_path / "media"
    (settings.MEDIA_ROOT / "identite").mkdir(parents=True)
    (settings.MEDIA_ROOT / "identite" / "piece.pdf").write_bytes(b"piece confidentielle")
    monkeypatch.setenv("SIGRH_SAUVEGARDE_CLE", "une-cle-de-test-assez-longue")
    monkeypatch.setenv("SIGRH_SAUVEGARDE_DOSSIER", str(tmp_path / "ici"))
    monkeypatch.setenv("SIGRH_SAUVEGARDE_COPIE", str(tmp_path / "ailleurs"))
    call_command("seed_demo")
    return tmp_path


def test_sauvegarde_chiffree_copiee_et_restaurable(lieux, monkeypatch):
    call_command("sauvegarder")
    archive = sauvegarde.derniere()
    assert (lieux / "ailleurs" / archive.name).read_bytes() == archive.read_bytes()
    assert b"confidentielle" not in archive.read_bytes() and b"SQLite" not in archive.read_bytes()
    bilan = sauvegarde.essayer(archive)
    assert "fichiers : 1" in bilan
    sauvegarde.extraire(archive, lieux / "sortie")
    assert (lieux / "sortie" / "media" / "identite" / "piece.pdf").read_bytes() == b"piece confidentielle"

    monkeypatch.setenv("SIGRH_SAUVEGARDE_CLE", "une-autre-cle-de-test-longue")
    with pytest.raises(ErreurSauvegarde):
        sauvegarde.essayer(archive)


def test_archive_tronquee_refusee_et_cle_obligatoire(lieux, monkeypatch):
    # Petits blocs : la coupure tombe entre deux blocs entiers, cas que seul le repère de fin détecte.
    monkeypatch.setattr(sauvegarde, "BLOC", 1024)
    (lieux / "clair").write_bytes(b"a" * 4096)
    sauvegarde.chiffrer(lieux / "clair", lieux / "chiffre")
    entier = (lieux / "chiffre").read_bytes()
    (lieux / "court").write_bytes(entier[: -(1024 + 16 + 5)])
    with pytest.raises(ErreurSauvegarde):
        sauvegarde.dechiffrer(lieux / "court", lieux / "sortie")
    monkeypatch.setenv("SIGRH_SAUVEGARDE_CLE", "courte")
    with pytest.raises(CommandError):
        call_command("sauvegarder")


def test_un_fichier_bloque_ne_fait_pas_perdre_la_sauvegarde(lieux, monkeypatch):
    from pathlib import Path

    (lieux / "media" / "identite" / "bloque.pdf").write_bytes(b"x")
    lire = Path.read_bytes

    def lire_ou_refuser(chemin):
        if chemin.name == "bloque.pdf":
            raise OSError(22, "Invalid argument")
        return lire(chemin)

    monkeypatch.setattr(Path, "read_bytes", lire_ou_refuser)
    with pytest.raises(CommandError, match="bloque.pdf"):
        call_command("sauvegarder")
    monkeypatch.setattr(Path, "read_bytes", lire)
    assert "fichiers : 1" in sauvegarde.essayer(sauvegarde.derniere())
