"""États des congés, de la dotation, des besoins, de l'assiduité, des avancements et synthèses."""


from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Spacer

from ..mise_en_page import assembler, metriques, section, tableau, tableau_reporte, texte
from ..papier import MOIS
from .socle import CARRIERES, _date_locale, _jour, _meta_drh, _nombre, _personne, _pourcent, _signataire


def rendre_etat_conges(annee: int, totaux: dict, plans, demandes) -> bytes:
    """État des congés : soldes, calendriers de l'exercice et demandes encore ouvertes."""
    return assembler(
        _meta_drh(
            f"CONGES-{annee}",
            f"État des congés {annee}",
            "Soldes, calendriers de congés et demandes en cours",
            "état des congés",
            "État des congés",
            CARRIERES,
            gabarit="etat",
            bandeau=f"ETAT DES CONGES {annee}",
        ),
        lambda feuille: _corps_etat_conges(feuille, annee, totaux, plans, demandes),
        _signataire(),
    )


def rendre_dotation(corps: dict) -> bytes:
    """Gestion complète de la dotation : plafonds, mouvements, alertes et passerelles."""
    annee = corps["annee"]
    return assembler(
        _meta_drh(
            f"DOT-{annee}",
            f"Gestion de la dotation {annee}",
            corps.get("intitule") or "Dotation en personnel et plafonds d'emplois",
            "gestion de la dotation",
            "Dotation",
            CARRIERES,
            gabarit="registre",
            bandeau=f"DOTATION {annee}",
        ),
        lambda feuille: _corps_dotation(feuille, corps),
        _signataire(),
    )


def rendre_plan_besoins(fiches) -> bytes:
    """Plan prévisionnel des besoins en effectifs."""
    from django.utils import timezone

    annee = timezone.localdate().year
    return assembler(
        _meta_drh(
            f"BESOINS-{annee}",
            "Plan prévisionnel des besoins",
            f"Fiches de besoin déposées pour l'exercice {annee}",
            "plan prévisionnel des besoins",
            "Plan des besoins",
            gabarit="plan",
            bandeau=f"PLAN DES BESOINS {annee}",
        ),
        lambda feuille: _corps_besoins(feuille, annee, fiches),
        _signataire(),
    )


def rendre_assiduite(quand, presenteisme: dict, lignes) -> bytes:
    """Rapport mensuel d'assiduité : présentéisme et autorisations du mois."""

    libelle = f"{MOIS[quand.month - 1]} {quand.year}"
    return assembler(
        {
            "reference": f"ASSIDUITE-{quand.year}-{quand.month:02d}",
            "titre": f"Rapport d'assiduité {libelle}",
            "sujet": "Rapport d'assiduité mensuel",
            "mention": "temps de service",
            "suite": "Assiduité",
            "detail": CARRIERES,
            "titre_affiche": f"Rapport d'assiduité — {libelle}",
            "sous_titre": "Autorisations d'absence instruites dans le mois",
            "gabarit": "assiduite",
            "bandeau": "RAPPORT D'ASSIDUITE",
        },
        lambda feuille: _corps_assiduite(feuille, libelle, presenteisme, lignes),
        _signataire(),
    )


def rendre_tableau_avancement(annee: int, lignes) -> bytes:
    """Tableau collectif d'avancement de l'exercice, après certification des calculs."""
    return assembler(
        _meta_drh(
            f"AVANC-{annee}",
            f"Tableau d'avancement {annee}",
            "Campagne annuelle, ancienneté d'échelon et notation de service",
            "tableau d'avancement",
            "Tableau d'avancement",
            CARRIERES,
            gabarit="registre",
            bandeau=f"TABLEAU D'AVANCEMENT {annee}",
        ),
        lambda feuille: _corps_avancement(feuille, annee, lignes),
        _signataire(),
    )


def rendre_synthese(corps: dict) -> bytes:
    """Synthèse statistique de l'observatoire, pour l'exercice demandé."""
    exercice = corps["exercice"]
    return assembler(
        _meta_drh(
            f"STAT-{exercice}",
            f"Synthèse statistique {exercice}",
            "Observatoire des effectifs du portefeuille de l'État",
            "synthèse statistique",
            "Synthèse",
            gabarit="observatoire",
            bandeau=f"OBSERVATOIRE {exercice}",
        ),
        lambda feuille: _corps_synthese(feuille, corps),
        _signataire(),
    )


def _corps_etat_conges(feuille, annee, totaux, plans, demandes) -> list:
    histoire = [
        metriques(feuille, [
            ("Exercice", str(annee)),
            ("Jours acquis", str(totaux.get("acquis") or 0)),
            ("Jours consommés", str(totaux.get("consommes") or 0)),
            ("Reliquats", str(totaux.get("reports") or 0)),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Calendriers de congés de l'exercice"),
        tableau(
            feuille,
            ["Agent", "Matricule", "Du", "Au", "Palier"],
            [
                [
                    _personne(plan.agent), plan.agent.username,
                    _jour(plan.debut) + (f" ; {_jour(plan.debut2)}" if plan.debut2 else ""),
                    _jour(plan.fin) + (f" ; {_jour(plan.fin2)}" if plan.fin2 else ""),
                    plan.get_palier_display(),
                ]
                for plan in plans
            ],
            [2.2, 1.2, 1.3, 1.3, 1.6],
            compact=True,
        ),
    ]
    if not plans:
        histoire += [Spacer(1, 2 * mm), *texte(feuille, "Aucun calendrier n'est déposé.")]
    histoire += [
        Spacer(1, 4 * mm),
        *section(feuille, "Demandes encore ouvertes"),
        tableau(
            feuille,
            ["Agent", "Matricule", "Nature", "Du", "Au", "Instruction"],
            [
                [
                    f"{item.agent.nom} {item.agent.prenoms}",
                    item.agent.matricule,
                    item.nature,
                    _jour(item.debut),
                    _jour(item.fin),
                    item.get_instruction_display(),
                ]
                for item in demandes
            ],
            [1.8, 1.1, 1.6, 1.2, 1.2, 1.6],
            compact=True,
        ),
    ]
    if not demandes:
        histoire += [Spacer(1, 2 * mm), *texte(feuille, "Aucune demande n'est en cours.")]
    return histoire


def _corps_dotation(feuille, corps) -> list:
    annee = corps["annee"]
    effectif = corps["effectif"]
    plafond = corps["plafond"]
    vacants = max(0, plafond - effectif)
    taux = round(1000 * effectif / plafond) / 10 if plafond else 0
    histoire = [
        metriques(feuille, [
            ("Exercice", str(annee)),
            ("Effectif en poste", str(effectif)),
            ("Plafond d'emplois", str(plafond)),
            ("Postes vacants", str(vacants)),
            ("Taux d'occupation", _pourcent(taux)),
            ("Campagnes ouvertes", str(corps["campagnes"])),
        ]),
    ]
    if corps.get("fondement"):
        histoire += [Spacer(1, 3 * mm), *texte(feuille, corps["fondement"])]
    histoire += [
        Spacer(1, 4 * mm),
        *section(feuille, "Plafonds par branche"),
        _tableau_branches(feuille, corps["branches"]),
        Spacer(1, 4 * mm),
        *section(feuille, "Mouvements de dotation"),
        _tableau_demandes(feuille, corps["demandes"]),
    ]
    if corps.get("repartition"):
        histoire += [
            Spacer(1, 4 * mm),
            *section(feuille, "Campagnes encore ouvertes"),
            _tableau_compte(feuille, corps["repartition"]),
        ]
    histoire += [
        Spacer(1, 4 * mm),
        KeepTogether([
            *section(feuille, "Postes critiques non pourvus"),
            _tableau_alertes(feuille, corps["alertes"]),
        ]),
        Spacer(1, 4 * mm),
        KeepTogether([
            *section(feuille, "Passerelles entre entités"),
            _tableau_passerelles(feuille, corps["passerelles"]),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Journal des opérations"),
        tableau(
            feuille,
            ["Référence", "Opération", "Auteur", "Date"],
            [
                [item.reference, item.titre, item.auteur, _jour(_date_locale(item.cree_le))]
                for item in corps["journal"]
            ],
            [1.1, 2.6, 1.5, 1.3],
            compact=True,
        ),
    ]
    return histoire


def _tableau_branches(feuille, branches):
    lignes = [
        [
            item.libelle,
            item.entites,
            str(item.effectif),
            str(item.plafond),
            str(max(0, item.plafond - item.effectif)),
            _pourcent(round(1000 * item.effectif / item.plafond) / 10 if item.plafond else 0),
            item.note,
        ]
        for item in branches
    ]
    nombres = [
        [None, None, float(item.effectif), float(item.plafond), float(max(0, item.plafond - item.effectif)), None, None]
        for item in branches
    ]
    return tableau_reporte(
        feuille,
        ["Branche", "Périmètre", "Effectif", "Plafond", "Vacants", "Taux", "Note"],
        lignes,
        [1.6, 1.8, 0.8, 0.8, 0.8, 0.7, 1.6],
        nombres,
        compact=True,
    )


def _tableau_demandes(feuille, demandes):
    lignes = [
        [
            item.reference,
            _jour(item.recu_le),
            item.entite.nom,
            f"{item.poste}\n{item.detail}" if item.detail else item.poste,
            item.get_nature_display(),
            str(item.impact),
            item.get_statut_display() + (f"\n{item.visa}" if item.visa else ""),
        ]
        for item in demandes
    ]
    nombres = [[None, None, None, None, None, float(item.impact), None] for item in demandes]
    return tableau_reporte(
        feuille,
        ["Référence", "Reçu le", "Entité", "Poste", "Nature", "Impact", "Statut"],
        lignes,
        [1.1, 1.15, 1.5, 2.1, 1.5, 0.7, 1.2],
        nombres,
        compact=True,
    )


def _tableau_alertes(feuille, alertes):
    lignes = [
        [
            item.entite.nom,
            f"{item.intitule}\n{item.detail}" if item.detail else item.intitule,
            str(item.postes),
            str(item.jours),
            item.piste,
            "Traitée" if item.traitee else "Ouverte",
        ]
        for item in alertes
    ]
    nombres = [[None, None, float(item.postes), float(item.jours), None, None] for item in alertes]
    return tableau_reporte(
        feuille,
        ["Entité", "Intitulé", "Postes", "Jours", "Piste", "Suite"],
        lignes,
        [1.5, 2.2, 0.7, 0.7, 1.8, 0.8],
        nombres,
        compact=True,
    )


def _tableau_passerelles(feuille, passerelles):
    lignes = [
        [
            item.cedant,
            item.recepteur,
            item.profil,
            str(item.effectif),
            item.get_statut_display(),
            item.note,
        ]
        for item in passerelles
    ]
    nombres = [[None, None, None, float(item.effectif), None, None] for item in passerelles]
    return tableau_reporte(
        feuille,
        ["Cédant", "Récepteur", "Profil", "Effectif", "Statut", "Note"],
        lignes,
        [1.5, 1.5, 1.8, 0.8, 0.9, 1.6],
        nombres,
        compact=True,
    )


def _corps_besoins(feuille, annee, fiches) -> list:
    return [
        metriques(feuille, [
            ("Exercice", str(annee)),
            ("Fiches", str(len(fiches))),
            ("Fonctionnaires demandés", str(sum(item.fonctionnaires for item in fiches))),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Fiches de besoin"),
        tableau(
            feuille,
            ["Référence", "Structure", "Profil", "Fonctionnaires"],
            [
                [
                    item.reference,
                    item.entite.nom,
                    f"{item.profil}\n{item.motif}" if item.motif else item.profil,
                    str(item.fonctionnaires),
                ]
                for item in fiches
            ],
            [1.2, 1.9, 2.8, 1.2],
            compact=True,
        ),
    ]


def _corps_synthese(feuille, corps) -> list:
    kpi = corps["kpi"]
    exercice = corps["exercice"]
    cases = [
        ("Dossiers", str(kpi["dossiers"])),
        ("Actes de carrière", str(kpi["actes_carriere"])),
        ("Actes validés", str(kpi["actes_valides"])),
        ("Parité femmes", f"{kpi['parite']} %"),
        ("Femmes", str(kpi["femmes"])),
        ("Hommes", str(kpi["hommes"])),
        ("Disponibilité", f"{kpi['disponibilite']} %"),
        ("Absents ce jour", str(kpi["absents"])),
        (f"Départs {exercice + 1}", str(kpi["departs"])),
        ("Postes signalés", str(kpi["postes_signales"])),
        ("Reliquat moyen", f"{corps['conges']['reliquat_moyen']} j"),
    ]
    if kpi.get("effectif_officiel") is not None:
        cases.insert(0, ("Au plafond", f"{kpi['effectif_officiel']} / {kpi['plafond']}"))
    histoire = [
        metriques(feuille, cases),
        Spacer(1, 4 * mm),
        *section(feuille, f"Comparaison {exercice} et {exercice - 1}"),
        KeepTogether([tableau(
            feuille,
            ["Indicateur", f"{exercice - 1}", str(exercice), "Écart"],
            [
                [
                    serie["libelle"],
                    _nombre(serie["ecart"].get("precedent")),
                    _nombre(serie["ecart"].get("total")),
                    _nombre(serie["ecart"].get("ecart")),
                ]
                for serie in corps.get("comparaison") or []
            ],
            [2.4, 1, 1, 1],
        )]),
        Spacer(1, 4 * mm),
        *section(feuille, "Effectifs par structure"),
        _tableau_effectifs(feuille, corps.get("lignes") or []),
    ]
    for cle, titre in (
        ("repartition", "Répartition par catégorie"),
        ("ages", "Répartition par âge"),
        ("absences", "Absences"),
        ("corps", "Répartition par type d'agent"),
    ):
        items = corps.get(cle) or []
        if not items:
            continue
        histoire += [
            Spacer(1, 4 * mm),
            *section(feuille, titre),
            _tableau_compte(feuille, items),
        ]
    return histoire


def _tableau_effectifs(feuille, lignes_src: list):
    entetes = ["Structure", "Pôle", "Eff.", "Cadres", "Départs", "Parité", "Risque"]
    largeurs = [2.2, 1.5, 0.7, 1.2, 0.8, 0.8, 1.2]
    if not lignes_src:
        return tableau(feuille, entetes, [], largeurs, compact=True)
    lignes = [
        [
            ligne["nom"],
            ligne["pole_libelle"],
            str(ligne["effectif"]),
            f"{ligne['cadres']} ({ligne['part_cadres']} %)",
            str(ligne["departs"]),
            f"{ligne['parite']} %",
            ligne["risque"],
        ]
        for ligne in lignes_src
    ]
    nombres = [
        [None, None, float(ligne["effectif"]), float(ligne["cadres"]), float(ligne["departs"]), None, None]
        for ligne in lignes_src
    ]
    return tableau_reporte(feuille, entetes, lignes, largeurs, nombres, compact=True)


def _tableau_compte(feuille, items: list):
    lignes = []
    nombres = []
    for item in items:
        total = item.get("total", "")
        try:
            valeur = float(total)
        except (TypeError, ValueError):
            valeur = None
        lignes.append([str(item.get("libelle", "")), str(total)])
        nombres.append([None, valeur])
    return tableau_reporte(feuille, ["Libellé", "Total"], lignes, [3, 1], nombres)


def _corps_assiduite(feuille, libelle: str, presenteisme: dict, lignes) -> list:
    total = len(lignes)
    attente = sum(1 for item in lignes if item.decision == "en_attente")
    valides = sum(1 for item in lignes if item.decision == "validee")
    invalides = sum(1 for item in lignes if item.decision == "invalidee")
    taux = presenteisme.get("taux")
    objectif = presenteisme.get("objectif")
    histoire = [
        metriques(feuille, [
            ("Présentéisme", f"{taux} %" if taux is not None else "—"),
            ("Objectif", f"{objectif} %" if objectif is not None else "—"),
            ("Autorisations", str(total)),
            ("Validées", str(valides)),
            ("En attente", str(attente)),
            ("Invalidées", str(invalides)),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, f"Autorisations de {libelle}"),
        tableau(
            feuille,
            ["Agent", "Matricule", "Nature", "Du", "Au", "Jours", "Décision"],
            [
                [
                    item.agent.nom_complet,
                    item.agent.matricule,
                    item.get_type_autorisation_display(),
                    _jour(item.debut),
                    _jour(item.fin),
                    str(item.jours),
                    item.get_decision_display(),
                ]
                for item in lignes
            ],
            [1.8, 1.1, 1.8, 1.3, 1.3, 0.7, 1.3],
            compact=True,
        ),
    ]
    if not lignes:
        histoire += [Spacer(1, 2 * mm), *texte(feuille, f"Aucune autorisation d'absence n'est enregistrée pour {libelle}.")]
    return histoire


def _corps_avancement(feuille, annee: int, lignes) -> list:
    favorables = sum(1 for item in lignes if item.avis == "Favorable")
    certifies = sum(1 for item in lignes if item.statut == "Calcul certifié")
    return [
        metriques(feuille, [
            ("Exercice", str(annee)),
            ("Dossiers", str(len(lignes))),
            ("Avis favorables", str(favorables)),
            ("Calculs certifiés", str(certifies)),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Inscriptions"),
        tableau(
            feuille,
            ["Agent", "Grade", "Ancienneté", "Proposition", "Régime", "Note", "Avis", "Situation"],
            [
                [
                    f"{item.agent.nom_complet}\n{item.agent.matricule} · {item.structure}",
                    item.grade_echelon,
                    item.anciennete,
                    item.proposition,
                    item.mode,
                    f"{item.note} / 20",
                    item.avis,
                    item.statut,
                ]
                for item in lignes
            ],
            [2.4, 1.1, 1.3, 1.2, 1.1, 0.8, 1.1, 1.5],
            compact=True,
        ),
    ]
