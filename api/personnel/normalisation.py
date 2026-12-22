"""Normalisation des données saisies : fonctions pures, sans accès à la base.

Convention des identités :
- `nom` : nom d'usage, en MAJUSCULES (pour une femme mariée, le nom de l'époux) ;
- `nom_jeune_fille` : nom de naissance, en MAJUSCULES ;
- `prenoms` : casse de titre, trait d'union et apostrophe conservés (`Jean-Marie`, `N'Guessan`).

Chaque fonction est idempotente : normaliser une valeur déjà normalisée ne la change pas.
"""

import re
import unicodedata
from dataclasses import dataclass, field

_NEE = re.compile(r"\bN[ÉE]E\b", re.IGNORECASE)
_EPOUSE = re.compile(r"\b[ÉE]p(?:se|ouse)\b\.?", re.IGNORECASE)


def espaces(valeur: str) -> str:
    """Unicode NFC, espaces (y compris insécables) réduits à un seul, sans espace en bordure."""
    return " ".join(unicodedata.normalize("NFC", valeur or "").replace(" ", " ").split())


def nom_majuscules(valeur: str) -> str:
    return espaces(valeur).upper()


def prenoms_titre(valeur: str) -> str:
    """Casse de titre mot par mot, y compris après un trait d'union ou une apostrophe."""
    def mot(texte: str) -> str:
        return re.sub(r"[^-'’/]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), texte)

    return " ".join(mot(m) for m in espaces(valeur).split())


@dataclass
class Identite:
    nom: str
    prenoms: str
    nom_jeune_fille: str = ""
    # Cas qu'aucune règle ne tranche à coup sûr : à faire valider par la DRH.
    douteux: list[str] = field(default_factory=list)


def normaliser_identite(nom: str, prenoms: str, nom_jeune_fille: str = "", deduire_epoux: bool = True) -> Identite:
    """`deduire_epoux=False` : à la saisie, on met en forme sans réattribuer le nom de l'époux."""
    nom, prenoms, jeune_fille = espaces(nom), espaces(prenoms), espaces(nom_jeune_fille)
    douteux: list[str] = []

    # « ACHIEPO NEE GUEDE » : nom d'usage avant « NEE », nom de naissance après.
    morceaux = _NEE.split(nom, maxsplit=1)
    if len(morceaux) == 2 and morceaux[0].strip():
        nom, naissance = morceaux[0].strip(), morceaux[1].strip()
        if naissance:
            if jeune_fille and nom_majuscules(jeune_fille) != nom_majuscules(naissance):
                douteux.append(f"nom de naissance déjà renseigné ({jeune_fille}) ≠ « née {naissance} »")
            jeune_fille = jeune_fille or naissance

    # « Miyala Annick Epse Bassole » : le nom de l'époux est tombé dans les prénoms.
    morceaux = _EPOUSE.split(prenoms, maxsplit=1) if deduire_epoux else [prenoms]
    if len(morceaux) == 2 and morceaux[0].strip():
        prenoms, epoux = morceaux[0].strip(), morceaux[1].strip()
        if epoux and not jeune_fille:
            # Le nom saisi était le nom de naissance ; celui de l'époux devient le nom d'usage.
            jeune_fille, nom = nom, epoux
            douteux.append(f"nom d'usage déduit de « Epse {epoux} » : vérifier lequel est le nom de naissance")
        elif epoux:
            douteux.append(f"« Epse {epoux} » dans les prénoms alors qu'un nom de naissance existe")

    if len(nom.split()) == 1 and len(prenoms.split()) >= 3 and not jeune_fille:
        douteux.append("nom d'un seul mot, trois prénoms ou plus : nom de famille composé tronqué ?")

    return Identite(nom_majuscules(nom), prenoms_titre(prenoms), nom_majuscules(jeune_fille), douteux)


# --- Structures --------------------------------------------------------------------------------------
# Sigles conservés en majuscules.
SIGLES = {"DGPE", "DGPN", "DGEPN", "BTP", "DAAF", "DAJ", "DRHC", "DSPS", "PSPS", "DRH", "DGE"}
# Mots-outils en minuscules (sauf en tête de libellé).
PETITS_MOTS = {"de", "du", "des", "la", "le", "les", "et", "en", "au", "aux", "à", "pour", "sur", "par", "dans", "avec", "autres", "ou", "l", "d", "n", "s", "qu"}
# Fautes de frappe relevées dans le fichier du personnel (clé : mot sans accent, en minuscules).
FAUTES = {
    "hydrocabure": "hydrocarbure", "hydrocabures": "hydrocarbures", "hydrocarure": "hydrocarbure",
    "ssteme": "système", "sisteme": "système", "secodaire": "secondaire", "genrale": "générale",
    "commnication": "communication", "secreetariat": "secrétariat", "secretaraît": "secrétariat", "secretarait": "secrétariat",
    "transerse": "transverse", "portefeuillle": "portefeuille",
}
# Accents rétablis (clé : mot sans accent, en minuscules). Liste volontairement limitée aux mots rencontrés.
ACCENTS = {
    "general": "général", "generale": "générale", "generaux": "généraux", "comptabilite": "comptabilité",
    "telecommunication": "télécommunication", "telecommunications": "télécommunications", "telecom": "télécom",
    "secretariat": "secrétariat", "media": "média", "medias": "médias", "strategie": "stratégie", "electricite": "électricité",
    "etude": "étude", "etudes": "études", "evaluation": "évaluation", "controle": "contrôle", "depenses": "dépenses",
    "developpement": "développement", "systeme": "système", "systemes": "systèmes", "rattache": "rattaché",
    "carriere": "carrière", "carrieres": "carrières", "college": "collège", "marche": "marché", "marches": "marchés",
    "materiel": "matériel", "materiels": "matériels", "procedures": "procédures", "aerien": "aérien",
    "electronique": "électronique", "ministere": "ministère", "etat": "État", "batiment": "bâtiment", "financieres": "financières",
    "numerique": "numérique", "memoire": "mémoire", "reglementation": "réglementation",
}


def _sans_accent(mot: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", mot) if not unicodedata.combining(c)).lower()


def _mot_structure(mot: str, debut: bool, parentheses: bool, colle: bool) -> str:
    """`colle` : mot qui suit un trait d'union (« Sous-direction »)."""
    if mot.upper() in SIGLES:
        return mot.upper()
    cle = _sans_accent(mot)
    corrige = ACCENTS.get(_sans_accent(FAUTES[cle]), FAUTES[cle]) if cle in FAUTES else ACCENTS.get(cle, mot.lower())
    if parentheses or colle or (corrige in PETITS_MOTS and not debut):
        return corrige
    return corrige[:1].upper() + corrige[1:]


def nom_structure(libelle: str) -> str:
    """Libellé d'une structure : casse de titre, accents et ponctuation corrigés, fautes de frappe relevées."""
    texte = espaces(libelle)
    texte = re.sub(r"^(SERVICE)(?=[A-ZÉÈ]{3})", r"\1 ", texte)               # « SERVICETECHNOLOGIE »
    texte = re.sub(r"\bRATTACH[ÉE] A\b", "RATTACHÉ À", texte, flags=re.IGNORECASE)
    texte = re.sub(r"\bSOUS[ -]DIRECTION\b", "Sous-direction", texte, flags=re.IGNORECASE)
    texte = re.sub(r"^SD\b", "Sous-direction", texte)
    texte = re.sub(r"\s*,(?:\s*,)*\s*", ", ", texte)                          # « A ,B , C » → « A, B, C »
    texte = re.sub(r",\s+(?=et\b)", " ", texte, flags=re.IGNORECASE)           # « POSTE, ET FINANCES »
    texte = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", re.sub(r"(?<=\S)\(", " (", texte))).strip(" ,")

    sortie, profondeur, debut, colle = [], 0, True, False
    for jeton in re.findall(r"[^\W\d_]+|\d+|\W", texte):
        if jeton[:1].isalpha():
            sortie.append(_mot_structure(jeton, debut, profondeur > 0, colle))
            debut = colle = False
        else:
            profondeur += jeton == "("
            profondeur -= jeton == ")"
            colle = jeton == "-"
            sortie.append(jeton)
    texte = "".join(sortie)
    texte = re.sub(r"\b(Service|Sous-direction|Direction)\s+\1\b", r"\1", texte)
    texte = re.sub(r"^Services\b", "Service", texte)
    return texte


def cle_structure(libelle: str) -> str:
    """Clé qui reconnaît une même structure sous ses graphies : celle du nom tel qu'il sera enregistré, sans casse, accents ni traits d'union.

    `EntiteTutelle.save()` corrige le nom ; comparer la saisie brute à un nom déjà corrigé laisse passer
    « Direction des Affaires Financieres » ou « Hydrocabure » comme une structure nouvelle.
    """
    texte = _sans_accent(nom_structure(libelle).replace("’", "'").replace("-", " "))
    return " ".join(texte.split())


# Sigles que les données portent comme nom de structure, et le nom complet que les documents officiels doivent écrire.
SIGLES_STRUCTURES = {
    "DAAF": "Direction des Affaires Administratives et Financières",
    "DAJ": "Direction des Affaires Juridiques",
}


def nom_complet_structure(libelle: str) -> str:
    """Nom en toutes lettres d'une structure saisie sous forme de sigle ; le libellé est rendu tel quel quand il n'en est pas un."""
    texte = (libelle or "").strip()
    if not texte:
        return ""
    if texte.upper() in SIGLES_STRUCTURES:
        return SIGLES_STRUCTURES[texte.upper()]
    if " " not in texte and len(texte) <= 8:
        from .models import EntiteTutelle

        entite = EntiteTutelle.objects.filter(code=texte.lower()).first()
        if entite is not None and entite.nom.strip().upper() != texte.upper():
            return entite.nom.strip()
    return texte


# --- Champs courants : emplois, lieux, sexe, contacts ------------------------------------------------------------
# Règle commune : une valeur entièrement en MAJUSCULES ou entièrement en minuscules est remise en forme ;
# une valeur déjà écrite avec une casse mixte est celle d'une personne, on n'y touche pas (hors espaces).

# Sigles métier conservés en majuscules (en plus de ceux des structures).
SIGLES_METIER = SIGLES | {"RH", "DSI", "TIC", "SIG", "IT", "DGBF", "DGTCP", "CGRAE", "CNPS", "CMU", "SIGRH", "II", "III", "IV", "BAC", "BEPC", "CEPE", "BTS", "DUT", "DEA", "DESS", "CAP", "BT", "MBA", "DGEPN"}
# Accents rétablis dans les emplois, fonctions et libellés (clé : mot sans accent, en minuscules).
ACCENTS_METIER = {
    "ingenieur": "ingénieur", "ingenieurs": "ingénieurs", "secretaire": "secrétaire", "secretaires": "secrétaires",
    "economiste": "économiste", "economistes": "économistes", "economie": "économie", "redacteur": "rédacteur", "redacteurs": "rédacteurs",
    "controleur": "contrôleur", "controleurs": "contrôleurs", "tresorier": "trésorier", "tresorerie": "trésorerie", "genie": "génie",
    "reseau": "réseau", "reseaux": "réseaux", "prevision": "prévision", "previsions": "prévisions", "securite": "sécurité",
    "regie": "régie", "specialiste": "spécialiste", "specialistes": "spécialistes", "elaboration": "élaboration",
    "oeuvre": "œuvre", "adjointe": "adjointe", "chargee": "chargée", "charges": "chargés", "statisticien": "statisticien",
    "recrutement": "recrutement", "mission": "mission", "gestionnaire": "gestionnaire", "evaluateur": "évaluateur",
    "ministeriel": "ministériel", "ministerielle": "ministérielle", "ministere": "ministère", "etat": "État", "etats": "États",
    "formateur": "formateur", "pedagogique": "pédagogique", "audiovisuel": "audiovisuel", "documentaliste": "documentaliste",
    "juridique": "juridique", "systeme": "système", "systemes": "systèmes", "numerique": "numérique", "assistante": "assistante",
    "activite": "activité", "disponibilite": "disponibilité", "detachement": "détachement", "mise": "mise", "disposition": "disposition",
    "demissionnaire": "démissionnaire", "retraite": "retraité", "suspendu": "suspendu", "conge": "congé", "conges": "congés",
    "categorie": "catégorie", "licence": "licence", "doctorat": "doctorat", "ecole": "école", "ecoles": "écoles",
    "diplome": "diplôme", "diplomes": "diplômés", "superieur": "supérieur", "superieure": "supérieure", "etudes": "études", "etude": "étude",
    "evaluation": "évaluation", "developpement": "développement", "gestion": "gestion", "financiere": "financière", "financieres": "financières",
    "comptabilite": "comptabilité", "administration": "administration", "programme": "programme", "strategie": "stratégie",
    "general": "général", "generale": "générale", "generaux": "généraux", "technique": "technique", "controle": "contrôle",
    "medecin": "médecin", "infirmier": "infirmier", "infirmiere": "infirmière", "pharmacien": "pharmacien", "professeur": "professeur",
    "recrutment": "recrutement", "redeploiement": "redéploiement", "integration": "intégration", "premiere": "première", "premier": "premier", "deuxieme": "deuxième", "troisieme": "troisième", "cadre": "cadre",
}
# Mots-outils qui restent en minuscules au milieu d'un libellé.
PETITS_MOTS_LIBELLE = PETITS_MOTS | {"sous", "sans", "entre", "vers", "chez", "à", "un", "une"}
_ARTICLES_DE_CHARGE = {"d", "de", "du", "des"}


def _lettres_uniformes(texte: str) -> bool:
    lettres = [c for c in texte if c.isalpha()]
    return bool(lettres) and (all(c.isupper() for c in lettres) or all(c.islower() for c in lettres))


def _sigle_libelle(mot: str) -> bool:
    return mot.upper() in SIGLES_METIER


def _mots_phrase(texte: str) -> str:
    jetons = re.findall(r"[^\W\d_]+|\d+|\W", texte)
    mots = [i for i, j in enumerate(jetons) if j[:1].isalpha()]
    sortie = list(jetons)
    for rang, i in enumerate(mots):
        mot = jetons[i]
        suivant = jetons[mots[rang + 1]].lower() if rang + 1 < len(mots) else ""
        precedent = jetons[mots[rang - 1]].lower() if rang > 0 else ""
        cle = _sans_accent(mot)
        if _sigle_libelle(mot):
            sortie[i] = mot.upper()
        elif cle == "charge" and suivant in _ARTICLES_DE_CHARGE and precedent not in {"en", "la"}:
            sortie[i] = "chargé"
        else:
            sortie[i] = ACCENTS_METIER.get(cle, ACCENTS.get(cle, mot.lower()))
    return "".join(sortie)


def phrase(valeur: str) -> str:
    """Libellé courant (emploi, fonction, diplôme, situation…) : première lettre en majuscule, le reste en minuscules,
    sigles conservés. Une casse mixte déjà soignée est respectée."""
    texte = espaces(valeur)
    if not texte:
        return ""
    if _lettres_uniformes(texte):
        texte = _mots_phrase(texte)
    return texte[:1].upper() + texte[1:]


def lieu(valeur: str) -> str:
    """Lieu (naissance, ville, adresse) : majuscule à chaque mot, mots-outils en minuscules (« Grand-Bassam », « Sassandra »)."""
    texte = espaces(valeur)
    if not texte or not _lettres_uniformes(texte):
        return texte[:1].upper() + texte[1:]
    titre = prenoms_titre(texte)
    return re.sub(r"(?<=[\s-])(De|Du|Des|La|Le|Les|Sur|Sous|En|Et)(?=[\s-]|$)", lambda m: m.group(1).lower(), titre)


def nom_personne(valeur: str) -> str:
    """Nom libre d'une personne (contact, ayant droit…) : majuscule à chaque mot, comme les prénoms."""
    return prenoms_titre(valeur)


def nom_compte(valeur: str) -> str:
    """Nom du compte de connexion : affiché tel quel dans les visas et les actes, en majuscules (import) ou en casse de titre
    (saisie). Seule une saisie entièrement en minuscules est mise en forme."""
    texte = espaces(valeur)
    return prenoms_titre(texte) if texte and texte == texte.lower() else texte


def code(valeur: str) -> str:
    """Code court (grade, catégorie, pièce d'identité, initiales) : majuscules, sans espace."""
    return "".join(espaces(valeur).split()).upper()


def matricule(valeur: str) -> str:
    """Matricule : sans espace. La casse est conservée (elle sert d'identifiant de connexion)."""
    return "".join(espaces(valeur).split())


_SEXES = {"h": "H", "m": "H", "homme": "H", "masculin": "H", "garcon": "H", "f": "F", "femme": "F", "feminin": "F", "fille": "F"}


def sexe(valeur: str) -> str:
    """H ou F, quelle que soit la graphie (« Masculin », « f », « Femme »). Une valeur inconnue est rendue telle quelle."""
    texte = espaces(valeur)
    return _SEXES.get(_sans_accent(texte), texte)


def courriel(valeur: str) -> str:
    return "".join(espaces(valeur).split()).lower()


def telephone(valeur: str) -> str:
    """Numéro par paires de chiffres (« 07 01 02 03 04 », « +225 07 01 02 03 04 »). Un numéro atypique n'est que nettoyé."""
    texte = espaces(valeur)
    if not texte:
        return ""
    chiffres = re.sub(r"\D", "", texte)
    international = texte.lstrip().startswith(("+", "00"))
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    paires = lambda s: " ".join(s[i : i + 2] for i in range(0, len(s), 2))  # noqa: E731
    if len(chiffres) == 10 and not international:
        return paires(chiffres)
    if chiffres.startswith("225") and len(chiffres) == 13:
        return "+225 " + paires(chiffres[3:])
    return texte
