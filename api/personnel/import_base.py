"""Chargement de la base du personnel telle que l'administration la tient, sans lui demander de remplir un autre modèle.

Deux temps :
- `analyser` lit le classeur, reconnaît ses colonnes (mémoire des chargements précédents, puis ressemblance des en-têtes),
  normalise chaque valeur, et dresse le constat : lignes écartées, valeurs vides, dates illisibles, noms douteux,
  structures ou emplois absents des paramètres… Rien n'est écrit en base ;
- `charger` rejoue la même analyse avec la correspondance validée, écrit les agents (et leurs comptes de connexion),
  puis mémorise la correspondance pour le chargement suivant.

Une ligne qui ne peut pas être chargée (matricule absent ou en double, nom absent, sexe illisible) est écartée et listée ;
les autres sont chargées. Un agent déjà connu (même matricule) est mis à jour : une cellule vide ne remplace jamais une valeur existante.
"""

import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher

from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from . import normalisation as n
from .dotation_agents import appliquer_rattachement
from .import_agents import ImportInvalide, _feuilles, _lire_feuille
from .import_effectif import MATRICULE, MOT_DE_PASSE_INITIAL, donnees_factices_presentes, purger_donnees_factices
from .models import Agent, CorrespondanceColonne, EmploiReferentiel, EntiteTutelle, GradeReferentiel, Notification, ParametresMinistere, Profil
from .rattachement import normaliser as cle_nom_structure
from .taches import progresser

TAILLE_MAX = 8 * 1024 * 1024
LIGNES_MAX = 5000
EXEMPLES = 12

# --- Champs attendus ---------------------------------------------------------------------------------------------
# (champ, libellé, obligatoire, ce que SIGRH en fait, en-têtes connus). Un champ « non repris » est reconnu mais n'est pas chargé.
Champ = tuple[str, str, bool, bool, tuple[str, ...]]
CHAMPS: tuple[Champ, ...] = (
    ("matricule", "Matricule", True, True, ("mle", "matricule", "numero matricule", "n matricule", "no matricule", "numero de matricule")),
    ("nom_prenoms", "Nom et prénoms (une seule colonne)", False, True, ("nom et prenoms", "nom prenoms", "nom et prenom", "agent", "identite", "nom & prenoms")),
    ("nom", "Nom", False, True, ("nom", "nom de famille", "patronyme")),
    ("prenoms", "Prénoms", False, True, ("prenoms", "prenom")),
    ("sexe", "Sexe", True, True, ("genre", "sexe")),
    ("date_naissance", "Date de naissance", False, True, ("date de naissance", "date naissance", "naissance", "ne le")),
    ("lieu_naissance", "Lieu de naissance", False, True, ("lieu de naissance", "lieu naissance", "ne a")),
    ("emploi", "Emploi", False, True, ("emploi", "emploi actuel")),
    ("grade", "Grade", False, True, ("grade",)),
    ("categorie", "Catégorie", False, True, ("categorie", "cat")),
    ("fonction", "Fonction", False, True, ("fonction", "fonction actuelle")),
    ("structure", "Structure (programme, direction de tutelle)", False, True, ("structures", "structure", "structure d affectation")),
    ("direction", "Direction", False, True, ("direction centrale", "direction", "direction generale")),
    ("sous_direction", "Sous-direction", False, True, ("sous direction", "sous-direction")),
    ("service", "Service", False, True, ("service",)),
    ("localisation", "Localisation", False, True, ("situation geographique", "localisation", "lieu de travail", "lieu d affectation")),
    ("type_agent", "Statut (fonctionnaire, contractuel)", False, True, ("statut", "type d agent", "type agent", "type de personnel")),
    ("mode_recrutement", "Mode de recrutement ou d'intégration", False, True, ("mode d integration", "mode de recrutement", "mode recrutement", "integration")),
    ("diplome", "Diplôme ou niveau", False, True, ("diplome ou niveau", "diplome", "niveau d etude", "niveau", "niveau d etudes")),
    ("specialite", "Spécialité (domaine de formation)", False, True, ("specialite", "domaine de formation", "filiere")),
    ("date_entree_ministere", "Date d'entrée au ministère", False, True, ("date d entree au ministere", "date d entree", "date de prise de service au ministere")),
    ("date_prise_emploi", "Date de prise de service dans l'emploi", False, True, ("date de ps emploi", "date de prise de service dans l emploi", "date de prise de service emploi")),
    ("date_entree_contractuel", "Date d'entrée comme contractuel (repli de la date d'entrée)", False, True, ("date d entree comme contractuel",)),
    ("famille_emploi", "Famille d'emplois", False, False, ("famille emplois", "famille emploi", "famille d emplois", "famille_emplois")),
    ("type_fonctionnaire", "Type de fonctionnaire", False, False, ("type de fonctionnaire",)),
    ("programme", "Programme budgétaire", False, False, ("programme",)),
    ("type_contrat", "Type de contrat", False, False, ("type de contrat", "contrat")),
    ("sanction", "Sanction disciplinaire", False, False, ("sanction disciplinaire", "sanction")),
)
LIBELLES = {champ: libelle for champ, libelle, *_ in CHAMPS}
NON_REPRIS = {champ for champ, _l, _o, repris, _a in CHAMPS if not repris}

# Cellules qui disent « rien » : elles ne sont pas une valeur.
REMPLISSAGES = {"null", "nc", "n/a", "na", "neant", "non defini", "non definie", "non renseigne", "non renseignee", "nd", "-", "--", ".", "?", "inconnu"}
SEXES = {"h": "H", "m": "H", "homme": "H", "masculin": "H", "garcon": "H", "f": "F", "femme": "F", "feminin": "F", "fille": "F"}
TYPES_AGENT = {"fonctionnaire": "Fonctionnaire", "contractuel": "Contractuel", "contractuelle": "Contractuel", "agent contractuel": "Contractuel"}
NIVEAUX = {"cepe": "cepe", "bepc": "bepc", "bac": "bac", "bac+2": "bac", "bac+3": "licence", "licence": "licence", "bac+4": "master", "bac+5": "master", "master": "master", "bac+8": "doctorat", "doctorat": "doctorat"}
PARTICULES = {"de", "du", "des", "le", "la", "el", "al", "ben", "ould", "van", "von"}


# --- Lecture ---------------------------------------------------------------------------------------------------


def _vide(valeur) -> bool:
    if valeur is None:
        return True
    texte = n.espaces(str(valeur).replace("\t", " "))
    return texte == "" or texte.casefold() in REMPLISSAGES


def _texte(valeur) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur == int(valeur):
        return str(int(valeur))
    return n.espaces(str(valeur).replace("\t", " "))


def _cle(texte: str) -> str:
    """Clé de comparaison : sans accents, casse, ponctuation ni espaces multiples."""
    sans = "".join(c for c in unicodedata.normalize("NFD", n.espaces(texte)) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9+]+", " ", sans.casefold()).split())


def lire_feuilles(contenu: bytes) -> list[tuple[str, list]]:
    import io
    import zipfile
    from xml.etree import ElementTree

    if len(contenu) > TAILLE_MAX:
        raise ImportInvalide("Le classeur dépasse 8 Mo.")
    try:
        with zipfile.ZipFile(io.BytesIO(contenu)) as archive:
            titres = [titre for titre, _chemin in _feuilles(archive)]
        return [(titre, _lire_feuille(contenu, titre)) for titre in titres]
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError) as exc:
        raise ImportInvalide("Ce fichier n'est pas un classeur Excel .xlsx lisible.") from exc


def _score_entete(texte: str, champ_aliases: tuple[str, ...]) -> float:
    cle = _cle(texte)
    meilleur = 0.0
    for alias in champ_aliases:
        if cle == _cle(alias):
            return 1.0
        meilleur = max(meilleur, SequenceMatcher(None, cle, _cle(alias)).ratio())
    return meilleur


def _champ_par_mots(entete: str) -> str | None:
    """Les dates se reconnaissent à leurs mots plus qu'à leur orthographe."""
    cle = _cle(entete)
    if "date" not in cle:
        return None
    if "naissance" in cle:
        return "date_naissance"
    if "contractuel" in cle:
        return "date_entree_contractuel"
    if "emploi" in cle and ("ps" in cle.split() or "prise" in cle):
        return "date_prise_emploi"
    if "entree" in cle or "recrutement" in cle:
        return "date_entree_ministere"
    return None


def trouver_entetes(lignes: list) -> tuple[int, list[str]]:
    """Ligne d'en-têtes : celle des vingt premières qui ressemble le plus aux colonnes attendues."""
    meilleur, rang = -1.0, 0
    for index, (_num, cellules) in enumerate(lignes[:20]):
        textes = [_texte(c) for c in cellules]
        if sum(1 for t in textes if t) < 2:
            continue
        valeur = sum(max(_score_entete(t, alias) for _c, _l, _o, _r, alias in CHAMPS) for t in textes if t)
        if valeur > meilleur:
            meilleur, rang = valeur, index
    cellules = lignes[rang][1] if lignes else []
    return rang, [_texte(c) for c in cellules]


def proposer_correspondance(entetes: list[str], retenue: dict[str, str | None] | None = None) -> list[dict]:
    """Pour chaque colonne : le champ de SIGRH proposé, et pourquoi (`memorise`, `devine`, `choisi`, `aucun`).

    Un champ n'est proposé qu'à une seule colonne (la plus ressemblante). `retenue` : choix de l'utilisateur, par en-tête.
    """
    memoire = {m.entete: m.champ for m in CorrespondanceColonne.objects.all()}
    retenue = retenue or {}
    propositions: dict[int, tuple[str, str, float]] = {}
    for position, entete in enumerate(entetes):
        if not entete:
            continue
        cle = _cle(entete)
        if entete in retenue:
            propositions[position] = (retenue[entete] or "", "choisi", 1.0)
        elif cle in memoire:
            propositions[position] = (memoire[cle], "memorise", 1.0)
        else:
            champ = _champ_par_mots(entete)
            if champ:
                propositions[position] = (champ, "devine", 0.95)
                continue
            meilleur = max(((_score_entete(entete, alias), c) for c, _l, _o, _r, alias in CHAMPS), default=(0.0, ""))
            if meilleur[0] >= 0.82:
                propositions[position] = (meilleur[1], "devine", meilleur[0])
    # Un champ, une colonne : en cas de conflit, la colonne la plus fiable garde le champ.
    par_champ: dict[str, list[int]] = defaultdict(list)
    for position, (champ, _origine, _s) in propositions.items():
        if champ:
            par_champ[champ].append(position)
    for positions in par_champ.values():
        if len(positions) > 1:
            gardee = max(positions, key=lambda p: (propositions[p][1] in {"choisi", "memorise"}, propositions[p][2], -p))
            for position in positions:
                if position != gardee:
                    propositions[position] = ("", "aucun", 0.0)
    resultat = []
    for position, entete in enumerate(entetes):
        champ, origine, _s = propositions.get(position, ("", "aucun", 0.0))
        resultat.append({"position": position, "entete": entete, "champ": champ or None, "origine": origine if champ or origine == "choisi" else "aucun"})
    return resultat


# --- Valeurs ---------------------------------------------------------------------------------------------------


def lire_date(valeur) -> tuple[date | None, str]:
    """(date, problème). Problème vide si la cellule est vide ou lisible ; sinon la date n'est pas reprise."""
    if _vide(valeur):
        return None, ""
    if isinstance(valeur, (int, float)):
        if 1 <= float(valeur) < 80000:
            jour = (datetime(1899, 12, 30) + timedelta(days=float(valeur))).date()
            if 1900 <= jour.year <= 2100:
                return jour, ""
        return None, f"nombre qui n'est pas une date ({valeur})"
    texte = _texte(valeur)
    for motif in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y", "%Y/%m/%d"):
        try:
            return datetime.strptime(texte, motif).date(), ""
        except ValueError:
            continue
    if re.fullmatch(r"\d{4}", texte):
        return None, f"année seule ({texte})"
    return None, f"« {texte} » n'est pas une date"


def separer_nom_prenoms(texte: str) -> tuple[str, str, str, list[str]]:
    """« ACHIEPO NEE GUEDE GUEDEDA FLORA » → nom, prénoms, nom de naissance, remarques. Le premier mot est le nom (« de », « le » et « N' » collés)."""
    jetons = n.espaces(texte).split()
    remarques: list[str] = []
    if not jetons:
        return "", "", "", remarques
    rang_nee = next((i for i, j in enumerate(jetons) if i > 0 and re.fullmatch(r"N[ÉE]E", j, re.IGNORECASE)), None)
    jeune_fille = ""
    if rang_nee is not None and rang_nee < len(jetons) - 1:
        nom = " ".join(jetons[:rang_nee])
        apres = jetons[rang_nee + 1 :]
        jeune_fille, reste = apres[0], apres[1:]
        remarques.append(f"« née {' '.join(apres)} » : nom de naissance déduit ({jeune_fille}), à vérifier")
        return nom, " ".join(reste), jeune_fille, remarques
    if len(jetons) > 2 and len(jetons[0]) == 1 and jetons[0].upper() in {"N", "D"}:
        nom, reste = f"{jetons[0]}'{jetons[1]}", jetons[2:]
    elif len(jetons) > 2 and jetons[0].casefold() in PARTICULES:
        nom, reste = " ".join(jetons[:2]), jetons[2:]
    else:
        nom, reste = jetons[0], jetons[1:]
    if not reste:
        remarques.append("un seul mot : prénoms absents")
    return nom, " ".join(reste), "", remarques


def _canoniques(brutes: list[str], reference: dict[str, str] | None = None) -> dict[str, str]:
    """Une seule graphie par libellé : celle du référentiel si elle existe, sinon la variante la plus soignée
    (accents), mise en forme de phrase."""
    groupes: dict[str, Counter] = defaultdict(Counter)
    for brut in brutes:
        if brut:
            groupes[_cle(brut)][brut] += 1
    sortie: dict[str, str] = {}
    for cle, variantes in groupes.items():
        if reference and cle in reference:
            choisie = reference[cle]
        else:
            retenue = max(variantes, key=lambda s: (sum(1 for c in s if ord(c) > 127), variantes[s]))
            texte = n._mots_phrase(retenue)
            choisie = texte[:1].upper() + texte[1:]
        for brut in variantes:
            sortie[brut] = choisie
    return sortie


def _profondeur(entite: EntiteTutelle) -> int:
    niveau, courant, vus = 0, entite, set()
    while courant is not None and courant.id not in vus:
        vus.add(courant.id)
        courant = courant.parent
        niveau += 1
    return niveau


class _Constats:
    def __init__(self) -> None:
        self.rubriques: dict[str, dict] = {}

    def noter(self, niveau: str, code: str, titre: str, ligne: int, detail: str = "") -> None:
        rubrique = self.rubriques.setdefault(code, {"niveau": niveau, "code": code, "titre": titre, "lignes": [], "exemples": []})
        rubrique["lignes"].append(ligne)
        if detail and len(rubrique["exemples"]) < EXEMPLES:
            rubrique["exemples"].append(f"ligne {ligne} : {detail}")

    def liste(self) -> list[dict]:
        ordre = {"bloquant": 0, "alerte": 1, "info": 2}
        sortie = []
        for r in sorted(self.rubriques.values(), key=lambda r: (ordre[r["niveau"]], -len(r["lignes"]))):
            sortie.append({"niveau": r["niveau"], "code": r["code"], "titre": r["titre"], "nombre": len(r["lignes"]), "lignes": r["lignes"][:40], "exemples": r["exemples"]})
        return sortie


# --- Analyse ---------------------------------------------------------------------------------------------------


def choisir_feuille(feuilles: list[tuple[str, list]]) -> str:
    """La feuille qui ressemble le plus à une liste d'agents : le plus de colonnes reconnues, puis le plus de lignes."""
    meilleure, valeur = feuilles[0][0], -1.0
    for titre, lignes in feuilles:
        if len(lignes) < 2:
            continue
        _rang, entetes = trouver_entetes(lignes)
        reconnues = sum(1 for e in entetes if e and max(_score_entete(e, a) for _c, _l, _o, _r, a in CHAMPS) >= 0.82)
        score = reconnues * 1000 + len(lignes)
        if score > valeur:
            meilleure, valeur = titre, score
    return meilleure


def analyser(contenu: bytes, feuille: str | None = None, choix: dict[str, str | None] | None = None) -> dict:
    """Lit, normalise et diagnostique le classeur. N'écrit rien."""
    feuilles = lire_feuilles(contenu)
    if not feuilles:
        raise ImportInvalide("Le classeur ne contient aucune feuille.")
    titre = feuille if feuille in {t for t, _ in feuilles} else choisir_feuille(feuilles)
    lignes = dict(feuilles)[titre]
    if len(lignes) < 2:
        raise ImportInvalide(f"La feuille « {titre} » est vide.")
    rang_entete, entetes = trouver_entetes(lignes)
    correspondance = proposer_correspondance(entetes, choix)
    donnees = [(num, cel + [None] * (len(entetes) - len(cel))) for num, cel in lignes[rang_entete + 1 :] if any(not _vide(c) for c in cel)]
    if len(donnees) > LIGNES_MAX:
        raise ImportInvalide(f"Le classeur dépasse {LIGNES_MAX} lignes.")

    index = {c["champ"]: c["position"] for c in correspondance if c["champ"] and c["champ"] not in NON_REPRIS}
    manquants = []
    if "matricule" not in index:
        manquants.append("Matricule")
    if "nom_prenoms" not in index and "nom" not in index:
        manquants.append("Nom et prénoms (ou Nom)")
    if "sexe" not in index:
        manquants.append("Sexe")

    resume_colonnes = []
    for c in correspondance:
        valeurs = [ligne[c["position"]] for _num, ligne in donnees]
        vides = sum(1 for v in valeurs if _vide(v))
        resume_colonnes.append({
            **c, "vides": vides, "distincts": len({_texte(v) for v in valeurs if not _vide(v)}),
            "exemples": [_texte(v)[:60] for v in valeurs if not _vide(v)][:4],
            "non_repris": c["champ"] in NON_REPRIS,
        })
    feuilles_info = [{"titre": t, "lignes": len(ls)} for t, ls in feuilles]
    base = {
        "feuille": titre, "feuilles": feuilles_info, "ligne_entetes": lignes[rang_entete][0], "lignes_lues": len(donnees),
        "colonnes": resume_colonnes, "champs": [{"champ": c, "libelle": lib, "obligatoire": ob, "repris": rep} for c, lib, ob, rep, _a in CHAMPS],
        "champs_manquants": manquants,
    }
    if manquants:
        return {**base, "plans": [], "constats": [], "apercu": [], "corrections": [], "structures_inconnues": [], "emplois_inconnus": [], "grades_inconnus": [], "chargeable": False, "agents_valides": 0, "lignes_ecartees": 0, "crees": 0, "mis_a_jour": 0, "vides": []}
    return {**base, **_traiter(donnees, index)}


def _traiter(donnees: list, index: dict[str, int]) -> dict:
    def cellule(ligne, champ):
        return ligne[index[champ]] if champ in index else None

    constats = _Constats()
    emplois_ref = {_cle(e.libelle): e.libelle for e in EmploiReferentiel.objects.all()}
    grades_ref = {g.code.casefold(): g for g in GradeReferentiel.objects.all()}
    structures = {}
    for entite in EntiteTutelle.objects.exclude(niveau=EntiteTutelle.Niveau.MINISTERE).select_related("parent"):
        structures.setdefault(cle_nom_structure(entite.nom), entite)
    existants = {a.matricule.casefold() for a in Agent.objects.only("matricule")}

    # 1. Valeurs brutes, une seule graphie par libellé.
    def brutes(champ):
        return [_texte(cellule(ligne, champ)) for _n, ligne in donnees if champ in index and not _vide(cellule(ligne, champ))]

    canon_emploi = _canoniques(brutes("emploi"), emplois_ref)
    canon_fonction = _canoniques(brutes("fonction"))
    canon_mode = _canoniques(brutes("mode_recrutement"))
    canon_diplome = _canoniques(brutes("diplome"))
    canon_specialite = _canoniques(brutes("specialite"))
    canon_localisation = {valeur: n.lieu(valeur) for valeur in brutes("localisation")}

    corrections: dict[str, Counter] = defaultdict(Counter)
    remplissages: Counter = Counter()
    for _numero, ligne in donnees:
        for champ, position in index.items():
            brut = ligne[position]
            if brut is not None and isinstance(brut, str) and _vide(brut) and n.espaces(brut):
                remplissages[(champ, n.espaces(brut).upper())] += 1

    def propre(champ, ligne, numero, table=None):
        brut = cellule(ligne, champ)
        if _vide(brut):
            return ""
        texte = _texte(brut)
        sortie = table[texte] if table is not None and texte in table else texte
        if sortie != texte:
            corrections[champ][(texte, sortie)] += 1
        return sortie

    plans: list[dict] = []
    vus: dict[str, tuple[int, str]] = {}
    noms_vus: dict[str, list[tuple[int, str]]] = defaultdict(list)
    ecartees: list[int] = []
    structures_inconnues: Counter = Counter()
    emplois_inconnus: Counter = Counter()
    grades_inconnus: Counter = Counter()
    vides_par_champ: Counter = Counter()
    aujourd_hui = timezone.localdate()

    for numero, ligne in donnees:
        # Matricule.
        matricule = n.matricule(_texte(cellule(ligne, "matricule")))
        if not matricule or matricule.casefold() in REMPLISSAGES:
            constats.noter("bloquant", "matricule_manquant", "Matricule absent : ligne non chargée", numero, _texte(cellule(ligne, "nom_prenoms") or cellule(ligne, "nom")))
            ecartees.append(numero)
            continue
        if not MATRICULE.match(matricule):
            constats.noter("bloquant", "matricule_invalide", "Matricule invalide : ligne non chargée", numero, matricule)
            ecartees.append(numero)
            continue
        if matricule.casefold() in vus:
            premiere, premier_nom = vus[matricule.casefold()]
            constats.noter("bloquant", "matricule_double", "Matricule déjà utilisé plus haut : ligne non chargée", numero, f"{matricule} (déjà ligne {premiere}, {premier_nom})")
            ecartees.append(numero)
            continue

        # Identité.
        if "nom_prenoms" in index and not _vide(cellule(ligne, "nom_prenoms")):
            nom_brut, prenoms_brut, jeune_fille, remarques = separer_nom_prenoms(_texte(cellule(ligne, "nom_prenoms")))
        else:
            nom_brut, prenoms_brut, jeune_fille, remarques = _texte(cellule(ligne, "nom")), _texte(cellule(ligne, "prenoms")), "", []
        if not nom_brut:
            constats.noter("bloquant", "nom_manquant", "Nom absent : ligne non chargée", numero, matricule)
            ecartees.append(numero)
            continue
        identite = n.normaliser_identite(nom_brut, prenoms_brut, jeune_fille, deduire_epoux=False)
        if not identite.prenoms:
            constats.noter("alerte", "prenoms_manquants", "Prénoms absents", numero, matricule)
        # Un nom d'un seul mot suivi de plusieurs prénoms est la règle, pas un doute : seuls les « née » et « épouse » sont signalés.
        for remarque in remarques + [d for d in identite.douteux if not d.startswith("nom d'un seul mot")]:
            constats.noter("alerte", "nom_douteux", "Nom ou prénoms à vérifier", numero, f"{_texte(cellule(ligne, 'nom_prenoms') or nom_brut)} — {remarque}")
        sexe_brut = _texte(cellule(ligne, "sexe"))
        sexe = SEXES.get(_cle(sexe_brut))
        if sexe is None:
            constats.noter("bloquant", "sexe_invalide", "Sexe absent ou illisible : ligne non chargée", numero, f"{matricule} : « {sexe_brut} »")
            ecartees.append(numero)
            continue
        vus[matricule.casefold()] = (numero, f"{identite.nom} {identite.prenoms}".strip())

        # Dates.
        dates = {}
        for champ in ("date_naissance", "date_entree_ministere", "date_prise_emploi", "date_entree_contractuel"):
            if champ not in index:
                continue
            valeur, probleme = lire_date(cellule(ligne, champ))
            if probleme:
                constats.noter("alerte", f"date_illisible_{champ}", f"{LIBELLES[champ]} illisible : non reprise", numero, f"{matricule} : {probleme}")
            elif valeur is not None and valeur > aujourd_hui and champ == "date_naissance":
                constats.noter("alerte", "date_future", "Date de naissance dans le futur : non reprise", numero, f"{matricule} : {valeur:%d/%m/%Y}")
                valeur = None
            elif valeur is not None and champ != "date_naissance" and valeur > aujourd_hui + timedelta(days=366):
                constats.noter("alerte", "date_future", f"{LIBELLES[champ]} postérieure à un an : à vérifier", numero, f"{matricule} : {valeur:%d/%m/%Y}")
            dates[champ] = valeur
        naissance = dates.get("date_naissance")
        if "date_naissance" in index and naissance is None and _vide(cellule(ligne, "date_naissance")):
            constats.noter("alerte", "naissance_manquante", "Date de naissance absente", numero, matricule)
        if naissance is not None and not 1930 <= naissance.year <= aujourd_hui.year - 15:
            constats.noter("alerte", "naissance_invraisemblable", "Date de naissance invraisemblable : non reprise", numero, f"{matricule} : {naissance:%d/%m/%Y}")
            naissance = None
        entree = dates.get("date_entree_ministere") or dates.get("date_entree_contractuel")
        if naissance and entree and entree < naissance.replace(year=naissance.year + 16):
            constats.noter("alerte", "entree_avant_16_ans", "Entrée au ministère avant 16 ans", numero, f"{matricule} : né le {naissance:%d/%m/%Y}, entré le {entree:%d/%m/%Y}")

        # Lieu.
        lieu_brut = cellule(ligne, "lieu_naissance")
        lieu = ""
        if not _vide(lieu_brut):
            if isinstance(lieu_brut, (int, float)) or re.fullmatch(r"[\d.\s]+", _texte(lieu_brut)):
                constats.noter("alerte", "lieu_numerique", "Lieu de naissance numérique : non repris", numero, f"{matricule} : {_texte(lieu_brut)}")
            else:
                lieu = n.lieu(_texte(lieu_brut))
                if lieu != _texte(lieu_brut):
                    corrections["lieu_naissance"][(_texte(lieu_brut), lieu)] += 1

        # Statut, grade, catégorie.
        statut_brut = _texte(cellule(ligne, "type_agent"))
        type_agent = TYPES_AGENT.get(_cle(statut_brut), "") if statut_brut else ""
        if statut_brut and not type_agent:
            constats.noter("alerte", "statut_inconnu", "Statut non reconnu (fonctionnaire ou contractuel)", numero, f"{matricule} : « {statut_brut} »")
        grade_brut = "" if _vide(cellule(ligne, "grade")) else n.code(_texte(cellule(ligne, "grade")))
        grade = grades_ref.get(grade_brut.casefold())
        if grade_brut and grade is None:
            grades_inconnus[grade_brut] += 1
            constats.noter("alerte", "grade_inconnu", "Grade absent du référentiel (conservé tel quel)", numero, f"{matricule} : {grade_brut}")
        categorie = "" if _vide(cellule(ligne, "categorie")) else n.code(_texte(cellule(ligne, "categorie")))
        if categorie not in {"", "A", "B", "C", "D"}:
            constats.noter("alerte", "categorie_inconnue", "Catégorie hors A, B, C, D : non reprise", numero, f"{matricule} : « {categorie} »")
            categorie = ""
        if grade_brut and categorie and grade_brut[:1] != categorie:
            constats.noter("alerte", "categorie_incoherente", "Catégorie différente de la lettre du grade", numero, f"{matricule} : grade {grade_brut}, catégorie {categorie}")
        if not categorie and grade_brut:
            categorie = grade.categorie if grade else grade_brut[:1] if grade_brut[:1] in "ABCD" else ""
        if not grade_brut and type_agent != "Contractuel":
            constats.noter("alerte", "grade_manquant", "Fonctionnaire sans grade", numero, matricule)

        # Emploi, fonction, mode, diplôme.
        emploi = propre("emploi", ligne, numero, canon_emploi)
        if emploi and _cle(emploi) not in emplois_ref and emploi != "":
            emplois_inconnus[emploi] += 1
        fonction = propre("fonction", ligne, numero, canon_fonction)
        mode = propre("mode_recrutement", ligne, numero, canon_mode)
        diplome = propre("diplome", ligne, numero, canon_diplome)
        specialite = propre("specialite", ligne, numero, canon_specialite)
        localisation = propre("localisation", ligne, numero, canon_localisation)
        niveau_etude = NIVEAUX.get(_cle(diplome).replace(" ", ""), "") if diplome else ""

        # Rattachement : nom de chaque niveau, le doublon d'un niveau supérieur (« CABINET » partout) est écarté.
        niveaux = {}
        for champ in ("structure", "direction", "sous_direction", "service"):
            texte = "" if _vide(cellule(ligne, champ)) else n.nom_structure(_texte(cellule(ligne, champ)))
            if texte and re.match(r"(?i)^chef\b", texte):
                constats.noter("alerte", "fonction_dans_structure", "Une fonction est écrite à la place d'une structure : ignorée", numero, f"{matricule} : {texte[:70]}")
                texte = ""
            niveaux[champ] = texte
        precedents: list[str] = []
        for champ in ("structure", "direction", "sous_direction", "service"):
            if niveaux[champ] and _cle(niveaux[champ]) in {_cle(p) for p in precedents}:
                niveaux[champ] = ""
            elif niveaux[champ]:
                precedents.append(niveaux[champ])
        entite = None
        for champ in ("service", "sous_direction", "direction", "structure"):
            candidate = structures.get(cle_nom_structure(niveaux[champ])) if niveaux[champ] else None
            if candidate is not None and (entite is None or _profondeur(candidate) > _profondeur(entite)):
                entite = candidate
        if entite is None:
            plus_precis = next((niveaux[c] for c in ("service", "sous_direction", "direction", "structure") if niveaux[c]), "")
            if plus_precis:
                structures_inconnues[plus_precis] += 1
            else:
                constats.noter("alerte", "structure_manquante", "Aucune structure renseignée", numero, matricule)

        plan = {
            "ligne": numero, "matricule": matricule, "nom": identite.nom, "prenoms": identite.prenoms, "nom_jeune_fille": identite.nom_jeune_fille,
            "sexe": sexe, "date_naissance": naissance, "lieu_naissance": lieu, "emploi": emploi, "grade": grade.code if grade else grade_brut,
            "categorie": categorie, "fonction": fonction, "type_agent": type_agent, "mode_recrutement": mode, "localisation": localisation,
            "libelle_diplome": diplome, "niveau_etude": niveau_etude, "domaine_formation": specialite,
            "prise_service_ministere": entree, "prise_service_emploi": dates.get("date_prise_emploi"),
            "entite": entite, "structure_texte": niveaux,
        }
        plans.append(plan)
        noms_vus[_cle(f"{identite.nom} {identite.prenoms}")].append((numero, matricule))
        for champ, valeur in (("emploi", emploi), ("fonction", fonction), ("grade", plan["grade"]), ("date_naissance", naissance), ("lieu_naissance", lieu), ("type_agent", type_agent),
                              ("structure", bool(entite) or any(niveaux.values())), ("date_entree_ministere", entree)):
            if not valeur:
                vides_par_champ[champ] += 1

    for liste in noms_vus.values():
        if len(liste) > 1:
            for numero, matricule in liste:
                constats.noter("alerte", "homonyme", "Même nom et mêmes prénoms sous plusieurs matricules : doublon possible", numero, f"{matricule} (lignes {', '.join(str(num) for num, _m in liste)})")

    if remplissages:
        total = sum(remplissages.values())
        constats.rubriques["remplissages"] = {
            "niveau": "info", "code": "remplissages", "titre": "Valeurs de remplissage traitées comme vides (NULL, NC, NON DEFINI…)", "lignes": [],
            "exemples": [f"{LIBELLES.get(champ, champ)} : « {valeur} » × {nombre}" for (champ, valeur), nombre in remplissages.most_common(EXEMPLES)],
        }
        constats.rubriques["remplissages"]["lignes"] = list(range(total))

    liste_corrections = []
    for champ, compteur in corrections.items():
        for (avant, apres), nombre in compteur.most_common(6):
            liste_corrections.append({"champ": LIBELLES.get(champ, champ), "avant": avant, "apres": apres, "nombre": nombre})
    total_corrections = sum(sum(c.values()) for c in corrections.values())

    crees = sum(1 for p in plans if p["matricule"].casefold() not in existants)
    apercu = [
        {
            "ligne": p["ligne"], "matricule": p["matricule"], "nom": p["nom"], "prenoms": p["prenoms"], "nom_jeune_fille": p["nom_jeune_fille"], "sexe": p["sexe"],
            "date_naissance": p["date_naissance"].isoformat() if p["date_naissance"] else "", "lieu_naissance": p["lieu_naissance"], "emploi": p["emploi"],
            "grade": p["grade"], "categorie": p["categorie"], "fonction": p["fonction"], "type_agent": p["type_agent"],
            "structure": (p["entite"].nom if p["entite"] else next((p["structure_texte"][c] for c in ("service", "sous_direction", "direction", "structure") if p["structure_texte"][c]), "")),
            "prise_service_ministere": p["prise_service_ministere"].isoformat() if p["prise_service_ministere"] else "",
            "nouveau": p["matricule"].casefold() not in existants,
        }
        for p in plans[:10]
    ]
    return {
        "plans": plans, "constats": constats.liste(), "apercu": apercu, "corrections": liste_corrections, "total_corrections": total_corrections,
        "structures_inconnues": [{"nom": nom, "nombre": nombre} for nom, nombre in structures_inconnues.most_common(40)],
        "emplois_inconnus": [{"nom": nom, "nombre": nombre} for nom, nombre in emplois_inconnus.most_common(40)],
        "grades_inconnus": [{"nom": nom, "nombre": nombre} for nom, nombre in grades_inconnus.most_common(20)],
        "vides": [{"champ": LIBELLES.get(c, c), "nombre": nb} for c, nb in vides_par_champ.most_common()],
        "agents_valides": len(plans), "lignes_ecartees": len(ecartees), "crees": crees, "mis_a_jour": len(plans) - crees,
        "chargeable": bool(plans),
    }


def resume_public(analyse: dict) -> dict:
    """L'analyse sans les objets internes (plans, entités) : ce qui part vers l'écran."""
    return {cle: valeur for cle, valeur in analyse.items() if cle != "plans"}


# --- Chargement ------------------------------------------------------------------------------------------------


def memoriser(correspondance: list[dict]) -> None:
    for c in correspondance:
        if not c["entete"]:
            continue
        CorrespondanceColonne.objects.update_or_create(entete=_cle(c["entete"]), defaults={"champ": c["champ"] or ""})


def charger(contenu: bytes, feuille: str | None, choix: dict[str, str | None] | None, user: User, remplacer: bool = False) -> dict:
    analyse = analyser(contenu, feuille, choix)
    if analyse["champs_manquants"]:
        raise ImportInvalide("Colonnes obligatoires non reconnues : " + ", ".join(analyse["champs_manquants"]) + ". Choisissez-les dans la liste sous les en-têtes.")
    plans = analyse["plans"]
    if not plans:
        raise ImportInvalide("Aucune ligne ne peut être chargée. Voyez le constat.")

    crees = mis_a_jour = comptes = 0
    supprimes: dict[str, int] = {}
    with transaction.atomic():
        if remplacer:
            garder = {user.pk} | set(User.objects.filter(is_superuser=True).values_list("pk", flat=True))
            garder |= set(Profil.objects.filter(administrateur=True).values_list("user_id", flat=True))
            supprimes = purger_donnees_factices(garder)
        for rang, plan in enumerate(plans, start=1):
            progresser(rang * 100 // len(plans), f"Agent {rang} sur {len(plans)}")
            valeurs = {
                "nom": plan["nom"], "prenoms": plan["prenoms"], "nom_jeune_fille": plan["nom_jeune_fille"], "sexe": plan["sexe"],
                "date_naissance": plan["date_naissance"], "lieu_naissance": plan["lieu_naissance"], "emploi": plan["emploi"], "grade": plan["grade"],
                "categorie": plan["categorie"], "fonction": plan["fonction"], "type_agent": plan["type_agent"], "mode_recrutement": plan["mode_recrutement"],
                "localisation": plan["localisation"], "libelle_diplome": plan["libelle_diplome"], "niveau_etude": plan["niveau_etude"],
                "domaine_formation": plan["domaine_formation"], "prise_service_ministere": plan["prise_service_ministere"],
                "prise_service_emploi": plan["prise_service_emploi"],
            }
            agent = Agent.objects.filter(matricule__iexact=plan["matricule"]).first()
            if agent is None:
                agent = Agent(matricule=plan["matricule"], initiales=((plan["nom"][:1] + plan["prenoms"][:1]).upper() or "AG")[:4], echelon="", structure="", corps="")
                for cle, valeur in valeurs.items():
                    if valeur not in ("", None):
                        setattr(agent, cle, valeur)
                agent.save()
                crees += 1
            else:
                # Une cellule vide ne remplace jamais une valeur déjà enregistrée.
                for cle, valeur in valeurs.items():
                    if valeur not in ("", None):
                        setattr(agent, cle, valeur)
                agent.save()
                mis_a_jour += 1
            _rattacher(agent, plan)

            compte = User.objects.filter(username__iexact=plan["matricule"]).first()
            if compte is None:
                compte = User.objects.create_user(
                    username=plan["matricule"], password=MOT_DE_PASSE_INITIAL.format(matricule=plan["matricule"]),
                    first_name=plan["prenoms"][:150], last_name=plan["nom"][:150],
                )
                Profil.objects.get_or_create(user=compte, defaults={"fonction": (plan["fonction"] or "Agent")[:160], "role": "Agent"})
                Notification.objects.create(
                    destinataire=compte, categorie=Notification.Categorie.SYSTEME, urgente=True, titre="Bienvenue : changez votre mot de passe",
                    message="Votre accès à SIGRH est créé. Votre identifiant est votre matricule ; votre mot de passe initial est votre matricule suivi de @2026. "
                            "Modifiez-le dès votre première connexion.",
                    lien=f"/app/agents/{compte.username}", creee_le=timezone.now(),
                )
                comptes += 1
        memoriser(analyse["colonnes"])
        if remplacer:
            ParametresMinistere.objects.get_or_create(pk=1)
            ParametresMinistere.objects.filter(pk=1).update(donnees_reelles=True)
    morceaux = [f"{crees} agent{'s' if crees > 1 else ''} créé{'s' if crees > 1 else ''}", f"{mis_a_jour} mis à jour", f"{comptes} compte{'s' if comptes > 1 else ''} de connexion créé{'s' if comptes > 1 else ''}"]
    if analyse["lignes_ecartees"]:
        morceaux.append(f"{analyse['lignes_ecartees']} ligne{'s' if analyse['lignes_ecartees'] > 1 else ''} écartée{'s' if analyse['lignes_ecartees'] > 1 else ''}")
    if remplacer:
        morceaux.append("données de démonstration supprimées")
    return {"detail": ", ".join(morceaux) + ".", "crees": crees, "mis_a_jour": mis_a_jour, "comptes_crees": comptes, "ecartees": analyse["lignes_ecartees"], "supprimes": supprimes, "donnees_reelles": True if remplacer else not donnees_factices_presentes()}


def _rattacher(agent: Agent, plan: dict) -> None:
    if plan["entite"] is not None:
        appliquer_rattachement(agent, plan["entite"])
        return
    textes = plan["structure_texte"]
    if not any(textes.values()):
        return
    # Sans direction propre, le niveau le plus haut (DAAF, DGPE, Cabinet) tient lieu de direction.
    agent.direction, agent.sous_direction, agent.service = textes["direction"] or textes["structure"], textes["sous_direction"], textes["service"]
    agent.structure = next((textes[c] for c in ("service", "sous_direction", "direction", "structure") if textes[c]), agent.structure)
    agent.save(update_fields=["structure", "direction", "sous_direction", "service"])
