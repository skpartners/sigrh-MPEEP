"""Calcul du cube et liste des agents d'un graphique."""

from datetime import date

from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    Exists,
    ExpressionWrapper,
    F,
    FloatField,
    IntegerField,
    Max,
    Min,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Cast, Coalesce, ExtractYear
from django.utils import timezone

from ..models import (
    Agent,
)
from ..rattachement import DIRECTION_DETAILLEE, HORS_ORGANIGRAMME
from ..retraite import AGE_LIMITE, AGE_LIMITE_CADRES_SUPERIEURS, GRADES_65_ANS
from .definitions import Champ, CompositionInvalide, MAX_CHAMPS, MAX_GROUPES, Mesure, PAR_CODE, VIDE
from .requetes import _champ, _filtre_periode, champs_demandes, croisements_demandes, mesures_croisees, periodes_demandees, source_demandee, source_detaillee


PLAFOND_AGENTS = 8000


def _contexte_cube(source_code, codes_champs, codes_croisements=None, periodes_brutes=None, visibles: set[str] | None = None):
    """Requête annotée d'un tableau : une colonne d0… par champ, au grain de la source ou du détail."""
    source = source_demandee(source_code)
    croisements = croisements_demandes(source, codes_croisements)
    periodes = periodes_demandees(croisements, periodes_brutes)
    codes = champs_demandes(codes_champs)
    if len(codes) > MAX_CHAMPS:
        raise CompositionInvalide(f"Un tableau croise au plus {MAX_CHAMPS} champs.")
    champs = [_champ(source, code, croisements) for code in codes]
    detail = source_detaillee(champs)

    if detail:
        modele = PAR_CODE[detail].modele
        qs = modele.objects.filter(**_filtre_periode(detail, periodes))
        if visibles is not None:
            qs = qs.filter(agent__matricule__in=visibles)
        prefixe, ref = "agent__", "agent"
        numeriques = list(mesures_croisees(detail))
    else:
        qs = source.modele.objects.all()
        if visibles is not None:
            qs = qs.filter(**{("agent__matricule__in" if source.rattachee else "matricule__in"): visibles})
        prefixe, ref = "", "pk"
        numeriques = [item for item in source.mesures if item.numerique]
        numeriques += [item for code in croisements for item in mesures_croisees(code)]

    annotations = {f"d{indice}": _expression_champ(item, prefixe, ref, periodes) for indice, item in enumerate(champs)}
    return source, croisements, periodes, champs, detail, qs, annotations, numeriques, ref


def calculer_cube(source_code, codes_champs, codes_croisements=None, periodes_brutes=None, visibles: set[str] | None = None) -> dict:
    """Regroupe la source selon les champs et agrège chaque mesure numérique, croisements compris.

    Avec un champ détaillé d'une source croisée (la nature d'une absence), les lignes du calcul sont les
    enregistrements de cette source ; chaque groupe porte alors la liste des agents concernés, pour que
    le tableau compte les agents distincts dans les sous-totaux.
    """
    source, croisements, periodes, champs, detail, qs, annotations, numeriques, ref = _contexte_cube(
        source_code, codes_champs, codes_croisements, periodes_brutes, visibles,
    )
    for indice, item in enumerate(numeriques):
        annotations[f"m{indice}"] = _expression_mesure(item, ref, periodes, detail)
    agregats = {"n": Count("pk")}
    for indice in range(len(numeriques)):
        alias = f"m{indice}"
        agregats[f"s{indice}"] = Sum(alias)
        agregats[f"c{indice}"] = Count(alias)
        agregats[f"lo{indice}"] = Min(alias)
        agregats[f"hi{indice}"] = Max(alias)

    cles = [f"d{indice}" for indice in range(len(champs))] + (["agent"] if detail else [])
    lignes = qs.annotate(**annotations).order_by().values(*cles).annotate(**agregats)

    groupes: dict[tuple[str, ...], dict] = {}
    agents: dict[tuple[str, ...], set[int]] = {}
    for ligne in lignes.iterator():
        cle = tuple(_etiquette(item, ligne[f"d{indice}"]) for indice, item in enumerate(champs))
        groupe = groupes.get(cle)
        if groupe is None:
            if len(groupes) >= MAX_GROUPES:
                raise CompositionInvalide("Ce croisement donne trop de combinaisons. Retirez un champ ou filtrez la source.")
            groupe = {"v": list(cle), "n": 0, "m": {}}
            groupes[cle] = groupe
            agents[cle] = set()
        groupe["n"] += int(ligne["n"] or 0)
        if detail:
            agents[cle].add(ligne["agent"])
        for indice, item in enumerate(numeriques):
            _fusionner(
                groupe["m"],
                item.code,
                ligne[f"s{indice}"],
                ligne[f"c{indice}"],
                ligne[f"lo{indice}"],
                ligne[f"hi{indice}"],
            )
    if detail:
        for cle, groupe in groupes.items():
            groupe["a"] = sorted(agents[cle])
    return {
        "source": {"code": source.code, "libelle": source.libelle},
        "croisements": croisements,
        "periodes": periodes,
        "detail": detail or None,
        "mesures": ["nombre", *(item.code for item in numeriques)],
        "champs": [{"code": item.code, "libelle": item.libelle} for item in champs],
        "groupes": list(groupes.values()),
        "total": len(set().union(*agents.values())) if detail else sum(item["n"] for item in groupes.values()),
        "calcule_le": timezone.now().isoformat(),
    }


def _champs_identite(modele, *, direct: bool) -> tuple[str, str, str]:
    if direct:
        for nom in ("matricule", "nom", "prenoms"):
            try:
                modele._meta.get_field(nom)
            except Exception as exc:
                raise CompositionInvalide("Ce graphique ne porte pas sur des agents.") from exc
        return ("matricule", "nom", "prenoms")
    try:
        champ = modele._meta.get_field("agent")
    except Exception as exc:
        raise CompositionInvalide("Ce graphique ne porte pas sur des agents.") from exc
    if getattr(champ, "related_model", None) is not Agent:
        raise CompositionInvalide("Ce graphique ne porte pas sur des agents.")
    return ("agent__matricule", "agent__nom", "agent__prenoms")


def lister_agents(source_code, codes_champs, codes_croisements=None, periodes_brutes=None, visibles: set[str] | None = None) -> dict:
    """Agents qui composent le graphique, avec la valeur de chaque champ du tableau."""
    source, _croisements, _periodes, champs, detail, qs, annotations, _numeriques, _ref = _contexte_cube(
        source_code, codes_champs, codes_croisements, periodes_brutes, visibles,
    )
    modele = PAR_CODE[detail].modele if detail else source.modele
    identite = _champs_identite(modele, direct=not detail and modele is Agent)
    cles = [f"d{indice}" for indice in range(len(champs))]
    brutes = qs.annotate(**annotations).order_by(*identite).values(*identite, *cles)[: PLAFOND_AGENTS + 1]
    lignes = []
    for ligne in brutes:
        matricule = ligne[identite[0]] or ""
        if not matricule:
            continue
        lignes.append({
            "matricule": matricule,
            "nom": ligne[identite[1]] or "",
            "prenoms": ligne[identite[2]] or "",
            "valeurs": [_etiquette(champ, ligne[cle]) for champ, cle in zip(champs, cles)],
        })
    tronque = len(lignes) > PLAFOND_AGENTS
    return {
        "champs": [{"code": item.code, "libelle": item.libelle} for item in champs],
        "lignes": lignes[:PLAFOND_AGENTS],
        "tronque": tronque,
    }


def _fusionner(cible: dict, code: str, somme, nombre, minimum, maximum) -> None:
    nombre = int(nombre or 0)
    if not nombre:
        return
    somme = _nombre(somme)
    minimum = _nombre(minimum)
    maximum = _nombre(maximum)
    courant = cible.get(code)
    if courant is None:
        cible[code] = [somme, nombre, minimum, maximum]
        return
    courant[0] += somme
    courant[1] += nombre
    courant[2] = min(courant[2], minimum)
    courant[3] = max(courant[3], maximum)


def _nombre(valeur) -> float | int:
    if valeur is None:
        return 0
    if isinstance(valeur, int):
        return valeur
    flottant = float(valeur)
    return int(flottant) if flottant.is_integer() else round(flottant, 4)


def _expression_champ(champ: Champ, prefixe: str = "", ref: str = "pk", periodes: dict | None = None):
    periodes = periodes or {}
    if champ.calcul == "presence":
        modele = PAR_CODE[champ.chemin].modele
        lignes = modele.objects.filter(agent=OuterRef(ref), **_filtre_periode(champ.chemin, periodes))
        return Case(When(Exists(lignes), then=Value("Oui")), default=Value("Non"), output_field=CharField())
    # Un champ détaillé se lit sur l'enregistrement lui-même ; les autres passent par l'agent.
    chemin = champ.chemin if champ.detail else f"{prefixe}{champ.chemin}"
    if champ.calcul == "annee":
        return ExtractYear(chemin)
    if champ.calcul == "annee_depart_retraite":
        # Le grade se lit au même niveau que la date de naissance (sur l'agent, ou sur l'enregistrement d'une source rattachée à l'agent).
        return _annee_depart_retraite(chemin, f"{chemin.removesuffix('date_naissance')}grade")
    if champ.calcul == "tranche_age":
        return _tranche(chemin)
    if champ.calcul == "tranche_detail":
        return _tranche_detail(chemin)
    if champ.calcul == "categorie_statutaire":
        return _categorie_statutaire(chemin)
    if champ.calcul == "categorie_fonction":
        return _type_d_agent(chemin)
    if champ.calcul == "programme":
        return _programme(chemin)
    if champ.calcul in ("direction_generale", "direction_centrale"):
        return _structure_retenue(chemin, 0 if champ.calcul == "direction_generale" else 1)
    if champ.calcul in ("direction_cabinet", "structure_presentee"):
        return _structure_retenue(chemin, 1, detaillee=DIRECTION_DETAILLEE)
    if champ.calcul == "famille_emploi":
        return _famille_emploi(chemin)
    return F(chemin)


def _expression_mesure(mesure: Mesure, ref: str = "pk", periodes: dict | None = None, detail: str = ""):
    periodes = periodes or {}
    if mesure.calcul in ("compte", "somme", "moyenne"):
        code, champ = mesure.chemin.split(":", 1)
        if detail:
            # Au grain de la source détaillée, chaque enregistrement compte pour un et porte sa propre valeur.
            return Value(1, output_field=IntegerField()) if mesure.calcul == "compte" else F(champ)
        lignes = PAR_CODE[code].modele.objects.filter(agent=OuterRef(ref), **_filtre_periode(code, periodes)).order_by().values("agent")
        if mesure.calcul == "moyenne":
            return Subquery(lignes.annotate(v=Avg(champ)).values("v")[:1], output_field=FloatField())
        agregat = Count("pk") if mesure.calcul == "compte" else Sum(champ)
        valeur = Subquery(lignes.annotate(v=agregat).values("v")[:1], output_field=IntegerField())
        return Coalesce(valeur, Value(0), output_field=IntegerField())
    if mesure.calcul == "duree":
        annee = timezone.localdate().year
        return ExpressionWrapper(Value(annee) - ExtractYear(mesure.chemin), output_field=IntegerField())
    return F(mesure.chemin)


def _annee_depart_retraite(naissance: str, grade: str):
    """Année du départ statutaire, comme `retraite.annee_depart` : naissance + 60 ans, ou + 65 ans de A4 à A7.

    Les agents d'une même année partent ensemble, le 31 décembre ; l'année suffit donc à les compter et à les lister.
    """
    annee = ExtractYear(naissance)
    cadres_superieurs = Q()
    for code in sorted(GRADES_65_ANS):
        cadres_superieurs |= Q(**{f"{grade}__iexact": code})
    return Case(
        When(**{f"{naissance}__isnull": True}, then=Value("Date de naissance non renseignée")),
        When(cadres_superieurs, then=Cast(annee + AGE_LIMITE_CADRES_SUPERIEURS, CharField())),
        default=Cast(annee + AGE_LIMITE, CharField()),
        output_field=CharField(),
    )


def _tranche(chemin: str):
    jour = timezone.localdate()
    return Case(
        When(**{f"{chemin}__isnull": True}, then=Value("Date de naissance non renseignée")),
        When(**{f"{chemin}__gt": _il_y_a(35, jour)}, then=Value("Moins de 35 ans")),
        When(**{f"{chemin}__gt": _il_y_a(46, jour)}, then=Value("35 à 45 ans")),
        When(**{f"{chemin}__gt": _il_y_a(56, jour)}, then=Value("46 à 55 ans")),
        default=Value("Plus de 55 ans"),
        output_field=CharField(),
    )


TRANCHES_DETAIL = ("Moins de 25 ans", "25 à 34 ans", "35 à 44 ans", "45 à 54 ans", "55 à 59 ans", "60 ans et plus", "Non renseigné")


def _tranche_detail(chemin: str):
    """Tranches d'âge de dix ans, avec les 55-59 ans et les 60 ans et plus à part : celles de l'état du personnel."""
    jour = timezone.localdate()
    return Case(
        When(**{f"{chemin}__isnull": True}, then=Value("Non renseigné")),
        When(**{f"{chemin}__gt": _il_y_a(25, jour)}, then=Value(TRANCHES_DETAIL[0])),
        When(**{f"{chemin}__gt": _il_y_a(35, jour)}, then=Value(TRANCHES_DETAIL[1])),
        When(**{f"{chemin}__gt": _il_y_a(45, jour)}, then=Value(TRANCHES_DETAIL[2])),
        When(**{f"{chemin}__gt": _il_y_a(55, jour)}, then=Value(TRANCHES_DETAIL[3])),
        When(**{f"{chemin}__gt": _il_y_a(60, jour)}, then=Value(TRANCHES_DETAIL[4])),
        default=Value(TRANCHES_DETAIL[5]),
        output_field=CharField(),
    )


def _categorie_statutaire(chemin: str):
    """Catégorie A, B, C ou D d'après la première lettre du grade (A3, B1…)."""
    cas = [When(**{f"{chemin}__istartswith": lettre}, then=Value(f"Catégorie {lettre}")) for lettre in "ABCD"]
    return Case(
        When(**{f"{chemin}__isnull": True}, then=Value("Non renseigné")),
        When(**{chemin: ""}, then=Value("Non renseigné")),
        *cas,
        default=Value("Non classé"),
        output_field=CharField(),
    )


TYPES_D_AGENT = {"A": "Conception", "B": "Application", "C": "Exécution", "D": "Exécution"}


def _type_d_agent(chemin: str):
    """Type d'agent d'après la catégorie du grade : A conception, B application, C et D exécution."""
    cas = [When(**{f"{chemin}__istartswith": lettre}, then=Value(libelle)) for lettre, libelle in TYPES_D_AGENT.items()]
    return Case(
        When(**{f"{chemin}__isnull": True}, then=Value("Non renseigné")),
        When(**{chemin: ""}, then=Value("Non renseigné")),
        *cas,
        default=Value("Non classé"),
        output_field=CharField(),
    )


def _valeurs_distinctes(modele, champ: str) -> list[str]:
    return [valeur for valeur in modele.objects.order_by().values_list(champ, flat=True).distinct() if valeur]


def _cas_depuis(table: dict[str, str], chemin: str, defaut: str):
    """Case(When(champ = valeur → libellé)) à partir d'une table valeur → libellé."""
    if not table:
        return Value(defaut, output_field=CharField())
    return Case(*[When(**{chemin: valeur}, then=Value(libelle)) for valeur, libelle in table.items()], default=Value(defaut), output_field=CharField())


def _programme(chemin: str):
    """Programme de l'agent : celui de sa direction (à défaut de sa structure), d'après l'organigramme des paramètres."""
    from ..rattachement import normaliser, structures_par_nom

    par_nom = structures_par_nom()
    autre = chemin[: -len("direction")] + "structure" if chemin.endswith("direction") else chemin
    directions = {valeur: par_nom[normaliser(valeur)].pole.nom for valeur in _valeurs_distinctes(Agent, "direction") if normaliser(valeur) in par_nom}
    structures = {valeur: par_nom[normaliser(valeur)].pole.nom for valeur in _valeurs_distinctes(Agent, "structure") if normaliser(valeur) in par_nom}
    return Case(
        *[When(**{chemin: valeur}, then=Value(libelle)) for valeur, libelle in directions.items()],
        *[When(**{autre: valeur}, then=Value(libelle)) for valeur, libelle in structures.items()],
        default=Value("Hors programme"),
        output_field=CharField(),
    )


def _structure_retenue(chemin: str, rang: int, detaillee: str | None = None):
    """Structure de l'agent selon la hiérarchie des paramètres : sa direction générale (rang 0) ou sa direction centrale (rang 1).

    Les sous-directions et les services ne comptent pas : leurs agents sont comptés dans leur direction centrale. Une direction
    centrale sans direction générale tient les deux rangs. Un rattachement absent des paramètres va dans « Hors organigramme »
    (au second rang, sous la direction telle qu'elle est saisie).

    `detaillee` (code d'une direction générale) : le second rang ne descend à la direction centrale que sous cette direction
    générale ; sous les autres il reprend la direction générale, qui tient alors une ligne. Un rattachement absent des
    paramètres va toujours dans « Hors organigramme » : ce découpage ne montre que l'organigramme.
    """
    from ..rattachement import index_structures, libelle_presente, structures_retenues

    contexte = index_structures()
    prefixe = chemin[: -len("direction")] if chemin.endswith("direction") else ""
    colonnes = ("service", "sous_direction", "direction", "structure")
    hors = HORS_ORGANIGRAMME if rang == 0 or detaillee else VIDE
    cas = []
    for combinaison in Agent.objects.order_by().values_list(*colonnes).distinct():
        chaine = structures_retenues(combinaison, contexte)
        if chaine and detaillee:
            libelle = libelle_presente(chaine, detaillee)
        elif chaine:
            libelle = chaine[min(rang, len(chaine) - 1)].nom
        else:
            libelle = HORS_ORGANIGRAMME if rang == 0 or detaillee else (combinaison[2] or combinaison[3] or VIDE)
        cas.append(When(**{f"{prefixe}{colonne}": valeur for colonne, valeur in zip(colonnes, combinaison)}, then=Value(libelle)))
    return Case(*cas, default=Value(hors), output_field=CharField())


def _famille_emploi(chemin: str):
    """Famille de l'emploi de l'agent, d'après la nomenclature des emplois ; « Famille non classée » à défaut."""
    from ..models import EmploiReferentiel
    from ..nomenclature import FAMILLES
    from ..rattachement import normaliser

    familles = dict(FAMILLES)
    connus = {normaliser(emploi.libelle): familles.get(emploi.famille, "Famille non classée") for emploi in EmploiReferentiel.objects.only("libelle", "famille")}
    table = {valeur: connus[normaliser(valeur)] for valeur in _valeurs_distinctes(Agent, "emploi") if normaliser(valeur) in connus}
    return _cas_depuis(table, chemin, "Famille non classée")


def _il_y_a(annees: int, jour: date) -> date:
    try:
        return jour.replace(year=jour.year - annees)
    except ValueError:
        return jour.replace(year=jour.year - annees, day=28)


def _etiquette(champ: Champ, valeur) -> str:
    if valeur is None or valeur == "":
        return VIDE
    if champ.choix:
        return champ.choix.get(str(valeur), str(valeur))
    return str(valeur)
