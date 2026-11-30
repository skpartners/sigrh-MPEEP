"""Actes et rapports officiels du SIGRH, sur le papier à en-tête du ministère."""

import re

from reportlab.lib.units import mm
from reportlab.platypus import Flowable, KeepTogether, Spacer, Table, TableStyle

from .mise_en_page import assembler, encadre, fiche, metriques, paragraphe, section, tableau, tableau_reporte, texte
from .papier import FILET, MOIS, date_longue, largeur

DRH = "Direction des ressources humaines"
CARRIERES = "Sous-direction de la gestion des carrières"
SOCIALE = "Sous-direction de l'action sociale"


def rendre_acte(acte) -> bytes:
    """Extrait d'un acte validé, mis à disposition de l'agent."""
    return assembler(
        {
            "reference": acte.reference,
            "titre": f"Extrait {acte.reference}",
            "sujet": acte.titre,
            "mention": "extrait du dossier individuel",
            "suite": "Extrait",
            "service": DRH,
            "detail": CARRIERES,
            "kicker": "Direction des ressources humaines",
            "titre_affiche": "EXTRAIT D'ACTE",
            "sous_titre": acte.get_domaine_display(),
            "badge": "EXTRAIT",
            "gabarit": "extrait",
            "bandeau": "EXTRAIT",
        },
        lambda feuille: _corps_acte(feuille, acte),
        _signataire(),
    )


def rendre_acte_demande(demande, signataire=None) -> bytes:
    """Acte délivré à l'agent à sa demande : attestation, permission ou autorisation d'absence."""
    agent = demande.agent
    titre = demande.nature
    return assembler(
        {
            "reference": demande.reference,
            "titre": f"{titre} {demande.reference}",
            "sujet": titre,
            "mention": "acte délivré à la demande de l'agent",
            "suite": "Acte",
            "service": DRH,
            "detail": DRH,
            "kicker": DRH,
            "titre_affiche": titre.upper(),
            "sous_titre": f"{agent.nom_complet} · {agent.matricule}",
            "badge": "ACTE",
            "gabarit": "extrait",
            "bandeau": "ACTE",
        },
        lambda feuille: _corps_acte_demande(feuille, demande),
        signataire,
    )


# Rédaction des exemplaires de la DAAF : « Je soussigné … atteste que … », sans bloc d'identité ni encadré de validité.
MODELES_ACTE = {"attestation-travail", "attestation-presence", "autorisation-horaire-allaitement"}
UNITES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", "dix-neuf"]


def _en_lettres(valeur: int) -> str:
    """12 → « douze (12) », 15 → « quinze (15) » : la forme des exemplaires pour les durées."""
    return f"{UNITES[valeur]} ({valeur:02d})" if valeur < len(UNITES) else str(valeur)


def _structure_avec_article(structure: str) -> str:
    nom = (structure or "").strip()
    if not nom:
        return "à …………………"
    bas = nom.lower()
    if bas.startswith(("direction", "sous-direction", "cellule", "inspection", "coordination", "division")):
        return f"à la {nom}"
    if bas.startswith(("service", "cabinet", "secrétariat", "secretariat", "collège", "college", "pool", "bureau", "département", "departement")):
        return f"au {nom}"
    if nom[:1] in "aeiouéèhAEIOUÉÈH":
        return f"à l'{nom}"
    return f"à {nom}"


def _designation(agent) -> tuple[str, str]:
    """Civilité et nom tels que les écrivent les exemplaires : « Madame NOM Prénoms épouse NOM »."""
    feminin = agent.sexe == "F"
    celibataire = "libataire" in (agent.statut_matrimonial or "").lower()
    civilite = "Monsieur" if not feminin else "Mademoiselle" if celibataire else "Madame"
    jeune_fille = (agent.nom_jeune_fille or "").strip()
    if feminin and not celibataire and jeune_fille and jeune_fille.lower() != agent.nom.lower():
        return civilite, f"{jeune_fille} {agent.prenoms} épouse {agent.nom}"
    return civilite, f"{agent.nom} {agent.prenoms}"


def _date_texte(valeur):
    """Date AAAA-MM-JJ saisie en texte, sinon rien."""
    from datetime import date

    try:
        return date.fromisoformat((valeur or "").strip())
    except ValueError:
        return None


def casse_emploi(texte: str) -> str:
    """Emploi tel que l'écrivent les exemplaires : majuscule initiale à chaque mot, sauf petits mots et « option »."""
    brut = (texte or "").strip()
    if not brut:
        return brut
    petits = {"de", "des", "du", "la", "le", "les", "et", "en", "au", "aux", "à", "d", "l", "option"}
    tout_en_capitales = brut == brut.upper()
    mots = []
    for rang, mot in enumerate(brut.split()):
        bas = mot.lower()
        if rang > 0 and bas in petits:
            mots.append(bas)
            continue
        if not tout_en_capitales and mot == mot.upper() and re.search("[A-Z]", mot) and (len(mot) <= 4 or "-" in mot):
            mots.append(mot)
            continue
        apostrophe = re.match(r"^([ldj])(['’])(.+)$", bas)
        if apostrophe:
            mots.append(f"{apostrophe.group(1)}{apostrophe.group(2)}{apostrophe.group(3)[:1].upper()}{apostrophe.group(3)[1:]}")
            continue
        mots.append("-".join(partie[:1].upper() + partie[1:] for partie in bas.split("-")))
    return " ".join(mots)


def _jour_modele(quand) -> str:
    """« 08 juillet 2024 » : le jour sur deux chiffres, comme sur les exemplaires."""
    return f"{quand.day:02d} {MOIS[quand.month - 1]} {quand.year}" if quand else ""


def _fonction_en_phrase(fonction: str) -> str:
    """Les fonctions saisies en capitales sont remises en phrase, sauf les sigles."""
    fonction = fonction.strip()
    if not fonction or fonction != fonction.upper():
        return fonction
    phrase = fonction.lower().capitalize()
    for sigle in ("daaf", "drh", "dgpe", "dsi", "dsps", "dgpn"):
        phrase = re.sub(rf"{sigle}", sigle.upper(), phrase, flags=re.IGNORECASE)
    return phrase


def fonction_de_direction(direction: str, repli: str = "") -> str:
    """« Direction des Affaires Administratives et Financières » → « Directeur des Affaires Administratives et Financières »."""
    direction = (direction or "").strip()
    correspondance = re.match(r"^direction\s+g[ée]n[ée]rale\b\s*(.*)$", direction, flags=re.IGNORECASE)
    if correspondance:
        return f"Directeur Général {correspondance.group(1)}".strip()
    correspondance = re.match(r"^direction\b\s*(.*)$", direction, flags=re.IGNORECASE)
    if correspondance:
        return f"Directeur {correspondance.group(1)}".strip()
    return _fonction_en_phrase(repli) or "Directeur"


def _soussigne() -> str:
    from ..parametres import signataire_documents

    signataire = signataire_documents()
    if not signataire["trouve"]:
        return "Je soussigné, Directeur des Affaires Administratives et Financières"
    fonction = fonction_de_direction(signataire["direction"], signataire["fonction"])
    return f"Je soussigné {signataire['nom']} {signataire['prenoms']}, {fonction}"


def _corps_modele_acte(feuille, demande) -> list:
    agent = demande.agent
    civilite, nom = _designation(agent)
    emploi = casse_emploi(agent.emploi or agent.grade) or "…………………"
    # Les exemplaires disent « en service à la Direction … » : la direction de l'agent, pas son service.
    from ..normalisation import nom_complet_structure

    direction = _structure_avec_article(nom_complet_structure(agent.direction or agent.structure))
    service = f"en service {direction}"
    depuis = _jour_modele(agent.prise_service_ministere or _date_texte(agent.prise_service)) or "…………………"
    if demande.type_acte == "autorisation-horaire-allaitement":
        mois = round((demande.fin - demande.debut).days / 30.4375) if demande.debut and demande.fin and demande.fin > demande.debut else 0
        return [
            *texte(
                feuille,
                f"Conformément à l'article 23.12 de la loi n° 2015-532 du 20 juillet 2015 portant code du travail, il est accordé à "
                f"{civilite.lower()} {nom}, Matricule {agent.matricule}, {emploi}, {service}, un temps de repos pour allaitement "
                f"d'une (01) heure par jour sur une durée de {_en_lettres(mois) if mois > 0 else '…………………'} mois.",
            ),
            *texte(feuille, "Par conséquent, les horaires de service de l'intéressée s'établissent comme suit :"),
            *texte(feuille, "Début du service : 07h30 mn."),
            *texte(feuille, "Fin de service : 15h30 mn."),
            *texte(
                feuille,
                f"La présente autorisation prend effet à compter du {_jour_modele(demande.debut) or '…………………'} "
                f"et prendra fin le {_jour_modele(demande.fin) or '…………………'}.",
            ),
        ]
    if demande.type_acte == "attestation-presence":
        accord = "présente" if agent.sexe == "F" else "présent"
        situation = f"est {accord} à son poste de travail, {direction}, depuis le {depuis}."
    else:
        situation = f"{service.replace('en service', 'est en service', 1)} depuis le {depuis}."
    return [
        *texte(
            feuille,
            f"{_soussigne()} du Ministère du Portefeuille de l'Etat et des Entreprises Publiques, atteste que {civilite} {nom}, "
            f"Matricule {agent.matricule}, {emploi}, {situation}",
        ),
        *texte(feuille, "En foi de quoi, la présente attestation lui est délivrée pour servir et valoir ce que de droit."),
    ]


def _corps_acte_demande(feuille, demande) -> list:
    if demande.type_acte in MODELES_ACTE:
        return _corps_modele_acte(feuille, demande)
    agent = demande.agent
    debut, fin = _jour(demande.debut), _jour(demande.fin)
    corps = [
        *section(feuille, "Identité administrative"),
        _identite_serree(feuille, agent),
        Spacer(1, 3 * mm),
        *section(feuille, "Mentions de l'acte"),
        fiche(feuille, [
            ("Nature", demande.nature),
            ("Période", debut if demande.debut == demande.fin else f"du {debut} au {fin}"),
            ("Motif", demande.motif),
            ("Premier visa", _visa_de(demande)),
        ]),
        Spacer(1, 3 * mm),
        *texte(
            feuille,
            f"Il est accordé à {agent.nom_complet}, matricule {agent.matricule}, une {demande.nature.lower()} "
            f"pour la période indiquée ci-dessus. L'absence est inscrite au registre des absences de l'agent.",
        ),
    ]
    if demande.destinataire:
        corps += [Spacer(1, 2 * mm), *texte(feuille, f"À l'attention de : {demande.destinataire}.")]
    corps += [
        Spacer(1, 2 * mm),
        encadre(feuille, "Validité", f"Acte référencé {demande.reference}, visé par la hiérarchie puis par le Directeur des ressources humaines. Délivré pour servir et valoir ce que de droit."),
    ]
    return corps


def _date_visa_final(demande):
    from ..demande_acte import visa_final

    visa = visa_final(demande)
    return visa.date if visa else None


def _visa_de(demande) -> str:
    from ..demande_acte import visa_initial

    visa = visa_initial(demande)
    if visa is None or not visa.titulaire:
        return "—"
    return f"{visa.titulaire}, {_jour(visa.date)}" if visa.date else visa.titulaire


def rendre_notations(agent) -> bytes:
    """Bulletin des notations versées au dossier de l'agent."""
    return assembler(
        _meta_agent(
            agent,
            "notations",
            "Bulletin des notations",
            "Notations et appréciations versées au dossier",
            "dossier individuel confidentiel",
            "Bulletin",
            CARRIERES,
            "CONFIDENTIEL",
            "bulletin",
            "BULLETIN DES NOTATIONS",
        ),
        lambda feuille: _corps_notations(feuille, agent),
        _signataire(),
    )


def rendre_conges(agent) -> bytes:
    """Relevé des congés et absences versés au dossier de l'agent."""
    return assembler(
        _meta_agent(
            agent,
            "conges",
            "Relevé des congés",
            "Congés et absences versés au dossier",
            "extrait du dossier individuel",
            "Relevé",
            CARRIERES,
            "EXTRAIT",
            "releve",
            "RELEVE DES CONGES",
        ),
        lambda feuille: _corps_conges(feuille, agent),
        _signataire(),
    )


def rendre_social(agent) -> bytes:
    """Rapport des prestations sociales versées au dossier de l'agent."""
    return assembler(
        _meta_agent(
            agent,
            "social",
            "Rapport des prestations",
            "Prestations sociales versées au dossier",
            "dossier social confidentiel",
            "Rapport",
            SOCIALE,
            "CONFIDENTIEL",
            "social",
            "ACTION SOCIALE",
        ),
        lambda feuille: _corps_social(feuille, agent),
        _signataire(),
    )


def rendre_dossier(agent) -> bytes:
    """État administratif complet du dossier numérique de l'agent."""
    return assembler(
        _meta_agent(
            agent,
            "dossier",
            "Dossier numérique",
            "État administratif du dossier individuel",
            "dossier individuel confidentiel",
            "Dossier",
            CARRIERES,
            "CONFIDENTIEL",
            "bulletin",
            "DOSSIER",
        ),
        lambda feuille: _corps_dossier(feuille, agent),
        _signataire(),
    )


def rendre_registre(publications) -> bytes:
    """Registre des publications officielles déjà sorties du brouillon."""
    return assembler(
        _meta_drh(
            "REGISTRE",
            "Registre des publications",
            "Notes, circulaires, décisions et communiqués",
            "registre des publications",
            "Registre",
            gabarit="registre",
            bandeau="REGISTRE DES PUBLICATIONS",
        ),
        lambda feuille: _corps_registre(feuille, publications),
        _signataire(),
    )


def rendre_publication(publication) -> bytes:
    """Publication officielle, dans sa rédaction intégrale."""
    return assembler(
        {
            "reference": publication.reference,
            "titre": publication.intitule,
            "sujet": publication.get_nature_display(),
            "mention": "publication officielle",
            "suite": publication.get_nature_display(),
            "service": DRH,
            "detail": "",
            "kicker": publication.get_nature_display(),
            "titre_affiche": publication.intitule,
            "sous_titre": publication.get_perimetre_display(),
            "badge": "URGENT" if publication.urgence == "urgent" else "OFFICIEL",
            "gabarit": "note",
            "bandeau": publication.get_nature_display().upper(),
        },
        lambda feuille: _corps_publication(feuille, publication),
        _signataire(),
    )


def rendre_consultation(bilan: dict | None) -> bytes:
    """Bilan d'une consultation flash du personnel."""
    return assembler(
        _meta_drh(
            "CONSULTATION",
            "Consultation du personnel",
            "Sondage auprès de l'ensemble des agents",
            "consultation du personnel",
            "Consultation",
            gabarit="consultation",
            bandeau="COMPTE RENDU",
        ),
        lambda feuille: _corps_consultation(feuille, bilan),
        _signataire(),
    )


def rendre_etat_conges(annee: int, totaux: dict, campagne, plans, demandes) -> bytes:
    """État des congés : soldes, campagne et demandes encore ouvertes."""
    return assembler(
        _meta_drh(
            f"CONGES-{annee}",
            f"État des congés {annee}",
            "Soldes, campagne de planification et demandes en cours",
            "état des congés",
            "État des congés",
            CARRIERES,
            gabarit="etat",
            bandeau=f"ETAT DES CONGES {annee}",
        ),
        lambda feuille: _corps_etat_conges(feuille, annee, totaux, campagne, plans, demandes),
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
    from .papier import MOIS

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


def _meta_agent(agent, code, titre, sous_titre, mention, suite, detail, badge, gabarit, bandeau) -> dict:
    return {
        "reference": f"{code.upper()}-{agent.matricule}",
        "titre": f"{titre} — {agent.matricule}",
        "sujet": titre,
        "mention": mention,
        "suite": suite,
        "service": DRH,
        "detail": detail,
        "kicker": detail,
        "titre_affiche": titre.upper(),
        "sous_titre": f"{agent.nom_complet} · {agent.matricule}",
        "badge": badge,
        "gabarit": gabarit,
        "bandeau": bandeau,
    }


def _meta_drh(reference, titre, sous_titre, mention, suite, detail="", gabarit="etat", bandeau="") -> dict:
    return {
        "reference": reference,
        "titre": titre,
        "sujet": titre,
        "mention": mention,
        "suite": suite,
        "service": DRH,
        "detail": detail,
        "kicker": DRH,
        "titre_affiche": titre.upper(),
        "sous_titre": sous_titre,
        "badge": "OFFICIEL",
        "gabarit": gabarit,
        "bandeau": bandeau or titre.upper(),
    }


def _corps_acte(feuille, acte) -> list:
    effet = _jour(acte.date_effet) or "non renseignée"
    return [
        *section(feuille, "Identité administrative"),
        _identite_serree(feuille, acte.agent),
        Spacer(1, 3 * mm),
        *section(feuille, "Mentions de l'acte"),
        fiche(feuille, [
            ("Nature", acte.nature),
            ("Intitulé", acte.titre),
            ("Domaine", acte.get_domaine_display()),
            ("Statut", acte.get_statut_display()),
            ("Date d'effet", effet),
            ("Enregistré le", _jour(acte.date_enregistrement)),
            ("Signataire de l'acte", acte.signataire),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Dispositif"),
        *texte(feuille, acte.resume or "Aucun résumé n'est versé à cet acte."),
        Spacer(1, 2 * mm),
        encadre(
            feuille,
            "Mise à disposition",
            "Le présent extrait est établi par le système d'information des ressources humaines "
            "et tient lieu de copie de l'acte validé, à défaut du scan versé au dossier.",
        ),
    ]


def _corps_notations(feuille, agent) -> list:
    evaluations = list(agent.evaluations.all())
    histoire = [*_identite(feuille, agent), Spacer(1, 4 * mm)]
    if not evaluations:
        histoire += texte(feuille, "Aucune notation n'est versée à ce dossier.")
        return histoire
    derniere = evaluations[0]
    histoire += [
        metriques(feuille, [
            ("Notations", str(len(evaluations))),
            ("Dernier exercice", str(derniere.annee)),
            ("Dernière note", f"{derniere.note} / 20"),
        ]),
        Spacer(1, 4 * mm),
    ]
    for item in evaluations:
        histoire += [
            *section(feuille, f"Exercice {item.annee}"),
            metriques(feuille, [
                ("Note", f"{item.note} / 20"),
                ("Mention", item.mention),
                ("Statut", item.statut),
            ]),
            Spacer(1, 2 * mm),
            fiche(feuille, [
                ("Évaluateur", f"{item.evaluateur} — {item.fonction_evaluateur}".strip(" —")),
                ("Visé le", _jour(item.vise_le.date()) if item.vise_le else ""),
                ("Notifiée le", _jour(item.notifiee_le.date()) if item.notifiee_le else ""),
            ]),
            Spacer(1, 2 * mm),
            *texte(feuille, item.appreciation or "Aucune appréciation."),
        ]
        if item.avis_drh:
            histoire += [*texte(feuille, f"Avis du directeur des ressources humaines. {item.avis_drh}")]
        if item.observation_agent:
            histoire += [*texte(feuille, f"Observation de l'agent. {item.observation_agent}")]
    return histoire


def _corps_conges(feuille, agent) -> list:
    absences = list(agent.absences.all())
    histoire = [
        *_identite(feuille, agent),
        Spacer(1, 4 * mm),
        metriques(feuille, [
            ("Droits acquis", f"{agent.conges_acquis} j"),
            ("Consommés", f"{agent.conges_consommes} j"),
            ("Reliquat", f"{agent.reliquat_conges} j"),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Absences versées au dossier"),
    ]
    lignes = [
        [_jour(item.debut), _jour(item.fin), f"{item.jours} j", item.nature, item.statut]
        for item in absences
    ]
    histoire.append(tableau(
        feuille,
        ["Début", "Fin", "Durée", "Nature", "Statut"],
        lignes or [],
        [1.3, 1.3, 0.7, 2.2, 1.5],
    ))
    if not lignes:
        histoire += [Spacer(1, 2 * mm), *texte(feuille, "Aucune absence n'est versée à ce dossier.")]
    return histoire


def _corps_social(feuille, agent) -> list:
    prestations = list(agent.prestations.all())
    total = sum(item.montant for item in prestations)
    histoire = [
        *_identite(feuille, agent),
        Spacer(1, 4 * mm),
        metriques(feuille, [
            ("Prestations", str(len(prestations))),
            ("Montant cumulé", _fcfa(total)),
            ("Dernière demande", _jour(prestations[0].date_demande) if prestations else "—"),
        ]),
        Spacer(1, 4 * mm),
    ]
    if not prestations:
        histoire += texte(feuille, "Aucune prestation n'est versée à ce dossier.")
        return histoire
    for item in prestations:
        histoire += [
            *section(feuille, item.reference),
            fiche(feuille, [
                ("Nature", item.nature),
                ("Objet", item.objet),
                ("Montant", _fcfa(item.montant)),
                ("Demandée le", _jour(item.date_demande)),
                ("Statut", item.statut),
                ("Instruction", item.get_etat_display() if item.etat else ""),
                ("Ayant droit", item.ayant_droit),
                ("Échéancier", item.echeancier),
            ]),
            Spacer(1, 3 * mm),
        ]
    return histoire


def _corps_dossier(feuille, agent) -> list:
    from ..present import projection, situation_administrative

    actes = list(agent.actes.all())
    evaluations = list(agent.evaluations.all())
    absences = list(agent.absences.all())
    formations = list(agent.formations.all())
    prestations = list(agent.prestations.all())
    pieces = list(agent.pieces.all())
    demandes = list(agent.demandes.all())
    visas = list(agent.visas_dossier.all())
    proj = projection(agent)
    histoire = [
        *_identite_dossier(feuille, agent),
        Spacer(1, 3 * mm),
        metriques(feuille, [
            ("Actes", str(len(actes))),
            ("Pièces", str(len(pieces))),
            ("Reliquat de congés", f"{agent.reliquat_conges} j"),
            ("Radiation", _iso(proj["date_radiation"]) if proj else "—"),
        ]),
        Spacer(1, 4 * mm),
        *_sections_profil(feuille, agent),
        *section(feuille, "Situation administrative"),
        fiche(feuille, [
            (ligne["libelle"], _valeur_situation(ligne["valeur"]))
            for ligne in situation_administrative(agent)
        ]),
        Spacer(1, 3 * mm),
        fiche(feuille, [
            ("Téléphone", agent.telephone),
            ("Courriel", agent.courriel),
            ("Lieu de travail", agent.localisation),
            ("Habilitation", agent.habilitation),
            ("Visite médicale", agent.visite_medicale),
            ("Affiliation CGRAE", agent.affiliation_cgrae),
        ]),
    ]
    if proj:
        histoire += [
            Spacer(1, 2 * mm),
            *texte(
                feuille,
                f"Projection indicative : prochain échelon {proj['prochain_echelon'] or '—'} "
                f"le {_iso(proj['date_prochain_echelon'])}, radiation des cadres le {_iso(proj['date_radiation'])} "
                f"(limite d'âge {proj['age_limite']} ans, {proj['service_restant']}).",
            ),
        ]
    histoire += [
        Spacer(1, 3 * mm),
        *section(feuille, "Parcours fonction Publique"),
        tableau(
            feuille,
            ["Date d'effet", "Nature", "Intitulé", "Acte"],
            [
                [_jour(item.date_effet), item.get_type_display(), item.intitule + (f" : {item.detail}" if item.detail else ""), item.reference_acte]
                for item in agent.parcours.all()
            ],
            [1.2, 1.2, 3.2, 1.4],
            compact=True,
        ),
        Spacer(1, 3 * mm),
        *section(feuille, "Actes et décisions"),
        tableau(
            feuille,
            ["Référence", "Nature", "Effet", "Statut"],
            [
                [item.reference, item.nature, _jour(item.date_effet), item.get_statut_display()]
                for item in actes
            ],
            [1.6, 2.2, 1.6, 1.6],
            compact=True,
        ),
        Spacer(1, 3 * mm),
        *section(feuille, "Notations"),
        tableau(
            feuille,
            ["Exercice", "Note", "Mention", "Statut"],
            [
                [str(item.annee), f"{item.note} / 20", item.mention, item.statut]
                for item in evaluations
            ],
            [1, 1, 2, 2],
            compact=True,
        ),
    ]
    if evaluations and evaluations[0].appreciation:
        histoire += [Spacer(1, 2 * mm), *texte(feuille, f"Dernière appréciation ({evaluations[0].annee}). {evaluations[0].appreciation}")]
    histoire += [
        Spacer(1, 3 * mm),
        *section(feuille, "Congés et absences"),
        _tableau_jours(feuille, absences),
        Spacer(1, 3 * mm),
        *section(feuille, "Formations"),
        _tableau_formations(feuille, formations),
        Spacer(1, 3 * mm),
        *section(feuille, "Action sociale"),
        *_fiche_sociale(feuille, agent),
        KeepTogether([
            *section(feuille, "Prestations"),
            _tableau_prestations(feuille, prestations),
        ]),
        Spacer(1, 3 * mm),
        *section(feuille, "Pièces versées au dossier"),
        tableau(
            feuille,
            ["Intitulé", "Catégorie", "Dépôt", "Contrôle"],
            [
                [item.intitule, item.categorie, _jour(item.date_depot), "Vérifiée" if item.verifiee else "À vérifier"]
                for item in pieces
            ],
            [2.4, 1.4, 1.6, 1.2],
            compact=True,
        ),
        Spacer(1, 2 * mm),
        *texte(
            feuille,
            "Les scans restent consultables dans le dossier numérique. "
            "Le présent état en dresse la situation administrative à la date d'édition.",
        ),
        Spacer(1, 3 * mm),
        *section(feuille, "Demandes"),
        tableau(
            feuille,
            ["Référence", "Nature", "Étape", "Échéance"],
            [[item.reference, item.nature, item.etape, item.echeance] for item in demandes],
            [1.4, 1.8, 2, 1.4],
            compact=True,
        ),
        Spacer(1, 3 * mm),
        *section(feuille, "Visas du dossier"),
        tableau(
            feuille,
            ["Instance", "Avis", "Date", "Référence"],
            [
                [item.instance, item.avis, _jour(item.date), item.reference]
                for item in visas
            ],
            [2, 1.4, 1.6, 1.6],
            compact=True,
        ),
    ]
    if agent.ayants_droit.exists():
        histoire += [
            Spacer(1, 3 * mm),
            *section(feuille, "Ayants droit"),
            tableau(
                feuille,
                ["Nom", "Lien", "Statut"],
                [[item.nom, item.lien, item.statut] for item in agent.ayants_droit.all()],
                [2.2, 1.6, 1.4],
                compact=True,
            ),
        ]
    return histoire


def _sections_profil(feuille, agent) -> list:
    """Ce que l'agent renseigne dans son profil : état civil, coordonnées, famille et parcours académique."""
    naissance = " à ".join(part for part in (_iso(agent.date_naissance.isoformat()) if agent.date_naissance else "", agent.lieu_naissance) if part)
    matrimonial = agent.get_statut_matrimonial_display() if agent.statut_matrimonial else ""
    if matrimonial and agent.date_mariage:
        matrimonial = f"{matrimonial} (mariage le {_iso(agent.date_mariage.isoformat())})"
    piece = " ".join(part for part in (agent.get_type_piece_identite_display() if agent.type_piece_identite else "", agent.numero_piece_identite) if part)
    urgence = " · ".join(part for part in (agent.contact_urgence_nom, agent.contact_urgence_telephone) if part)
    conjoint = " ".join(part for part in (agent.conjoint_nom, agent.conjoint_prenoms) if part)
    enfants = list(agent.enfants.all())
    diplomes = list(agent.diplomes.select_related("piece"))
    return [
        *section(feuille, "État civil"),
        fiche(feuille, [
            ("Nom", agent.nom),
            ("Prénoms", agent.prenoms),
            ("Nom de jeune fille", agent.nom_jeune_fille),
            ("Sexe", agent.get_sexe_display() if agent.sexe else ""),
            ("Naissance", naissance),
            ("Situation matrimoniale", matrimonial),
            ("Pièce d'identité", piece),
        ]),
        Spacer(1, 3 * mm),
        *section(feuille, "Coordonnées"),
        fiche(feuille, [
            ("Adresse de résidence", ", ".join(part for part in (agent.adresse_residence, agent.ville) if part)),
            ("Téléphone principal", agent.telephone),
            ("Téléphone secondaire", agent.telephone_secondaire),
            ("Courriel", agent.courriel),
            ("Personne à contacter en urgence", urgence),
        ]),
        Spacer(1, 3 * mm),
        *section(feuille, "Famille"),
        fiche(feuille, [
            ("Conjoint", conjoint),
            ("Téléphone du conjoint", agent.conjoint_telephone),
            ("Courriel du conjoint", agent.conjoint_courriel),
        ]),
        Spacer(1, 2 * mm),
        tableau(
            feuille,
            ["Enfant", "Sexe", "Naissance", "Lieu"],
            [
                [f"{item.nom} {item.prenoms}", item.get_sexe_display(), _jour(item.date_naissance), item.lieu_naissance]
                for item in enfants
            ],
            [2.6, 1, 1.4, 1.8],
            compact=True,
        ),
        Spacer(1, 3 * mm),
        *section(feuille, "Parcours académique"),
        tableau(
            feuille,
            ["Niveau", "Diplôme", "Domaine", "Justificatif"],
            [
                [item.get_niveau_etude_display(), item.libelle, item.domaine_formation, "Versé" if item.piece_id else "Non versé"]
                for item in diplomes
            ],
            [1, 2.8, 1.8, 1.2],
            compact=True,
        ),
        Spacer(1, 3 * mm),
    ]


def _valeur_situation(valeur) -> str:
    texte_valeur = str(valeur or "")
    if len(texte_valeur) >= 10 and texte_valeur[4:5] == "-" and texte_valeur[7:8] == "-":
        return _iso(texte_valeur)
    return texte_valeur


def _tableau_jours(feuille, absences) -> Table:
    return tableau_reporte(
        feuille,
        ["Début", "Fin", "Jours", "Nature", "Statut"],
        [[_jour(item.debut), _jour(item.fin), f"{item.jours} j", item.nature, item.statut] for item in absences],
        [1.4, 1.4, 0.8, 2, 1.4],
        [[None, None, float(item.jours), None, None] for item in absences],
        compact=True,
    )


def _tableau_formations(feuille, formations) -> Table:
    return tableau_reporte(
        feuille,
        ["Intitulé", "Organisme", "Début", "Heures", "Statut"],
        [
            [item.intitule, item.organisme, _jour(item.debut), str(item.heures), item.statut]
            for item in formations
        ],
        [2, 1.6, 1.4, 0.8, 1.2],
        [[None, None, None, float(item.heures), None] for item in formations],
        compact=True,
    )


def _tableau_prestations(feuille, prestations) -> Table:
    return tableau_reporte(
        feuille,
        ["Référence", "Nature", "Demandée le", "Montant (FCFA)", "Statut"],
        [
            [item.reference, item.nature, _jour(item.date_demande), _entier(item.montant), item.statut]
            for item in prestations
        ],
        [1.4, 1.6, 1.4, 1.3, 1.3],
        [[None, None, None, float(item.montant), None] for item in prestations],
        compact=True,
    )


def _fiche_sociale(feuille, agent) -> list:
    try:
        situation = agent.situation_sociale
    except agent.__class__.situation_sociale.RelatedObjectDoesNotExist:
        return []
    return [
        fiche(feuille, [
            ("N° CMU", situation.numero_cmu),
        ]),
        Spacer(1, 2 * mm),
    ]


def _corps_registre(feuille, publications) -> list:
    lignes = [
        [
            item.reference,
            item.get_nature_display(),
            item.intitule,
            item.get_statut_display(),
            _jour(item.publiee_le.date()) if item.publiee_le else "",
        ]
        for item in publications
    ]
    return [
        metriques(feuille, [
            ("Publications", str(len(lignes))),
            ("Diffusées", str(sum(1 for item in publications if item.statut == "diffuse"))),
            ("En attente de visa", str(sum(1 for item in publications if item.statut == "visa"))),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Pièces du registre"),
        tableau(
            feuille,
            ["Référence", "Nature", "Intitulé", "Statut", "Publication"],
            lignes,
            [1.3, 1.4, 2.6, 1.2, 1.2],
            compact=True,
        ),
    ]


def _corps_publication(feuille, publication) -> list:
    histoire = [
        fiche(feuille, [
            ("Référence", publication.reference),
            ("Nature", publication.get_nature_display()),
            ("Urgence", publication.get_urgence_display()),
            ("Périmètre", publication.perimetre_detail or publication.get_perimetre_display()),
            ("Statut", publication.get_statut_display()),
            ("Signataire désigné", publication.signataire),
            ("Visa", publication.visa),
            ("Publiée le", _jour(publication.publiee_le.date()) if publication.publiee_le else ""),
            ("Échéance", _jour(publication.echeance)),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Texte"),
    ]
    blocs = [ligne.strip() for ligne in (publication.corps or "").splitlines() if ligne.strip()]
    if not blocs:
        histoire += texte(feuille, "Le corps de cette publication n'est pas renseigné.")
    for bloc in blocs:
        histoire += texte(feuille, bloc)
    return histoire


def _corps_consultation(feuille, bilan) -> list:
    if not bilan:
        return texte(feuille, "Aucune consultation n'est ouverte.")
    return [
        encadre(feuille, "Question posée au personnel", bilan.get("question") or ""),
        Spacer(1, 4 * mm),
        metriques(feuille, [
            ("Réponses reçues", str(bilan.get("participants") or 0)),
            ("Périmètre", bilan.get("perimetre") or "Ensemble des agents"),
            ("Clôture", _iso(bilan.get("cloture"))),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Répartition des réponses"),
        tableau(
            feuille,
            ["Réponse", "Voix", "Part"],
            [
                [option.get("libelle", ""), str(option.get("voix", 0)), f"{option.get('part', 0)} %"]
                for option in bilan.get("options") or []
            ],
            [3, 1, 1],
        ),
    ]


def _corps_etat_conges(feuille, annee, totaux, campagne, plans, demandes) -> list:
    histoire = [
        metriques(feuille, [
            ("Exercice", str(annee)),
            ("Jours acquis", str(totaux.get("acquis") or 0)),
            ("Jours consommés", str(totaux.get("consommes") or 0)),
            ("Reliquats", str(totaux.get("reports") or 0)),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Campagne de planification"),
    ]
    if campagne is None:
        histoire += texte(feuille, "Aucune campagne de planification n'est ouverte.")
    else:
        histoire += [
            fiche(feuille, [
                ("Exercice", str(campagne.exercice)),
                ("Statut", campagne.get_statut_display()),
                ("Délai de la campagne", _jour(campagne.delai)),
                ("Échéance des agents", _jour(campagne.limite_agents)),
                ("Échéance des responsables", _jour(campagne.limite_hierarchie)),
                ("Échéance de l'équipe RH", _jour(campagne.limite_rh)),
                ("Échéance du DRH", _jour(campagne.limite_drh)),
            ]),
            Spacer(1, 4 * mm),
            *section(feuille, "Plans déposés"),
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
            histoire += [Spacer(1, 2 * mm), *texte(feuille, "Aucun plan n'est déposé.")]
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


def _pourcent(valeur) -> str:
    return f"{valeur:.1f}".replace(".", ",") + " %"


def _date_locale(quand):
    from django.utils import timezone

    return timezone.localtime(quand).date()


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
    volume = sum(item.volume for item in fiches)
    return [
        metriques(feuille, [
            ("Exercice", str(annee)),
            ("Fiches", str(len(fiches))),
            ("Fonctionnaires", str(sum(item.fonctionnaires for item in fiches))),
            ("Contractuels", str(sum(item.contractuels for item in fiches))),
            ("Agents demandés", str(volume)),
        ]),
        Spacer(1, 4 * mm),
        *section(feuille, "Fiches de besoin"),
        tableau(
            feuille,
            ["Référence", "Structure", "Profil", "Fonct.", "Contr."],
            [
                [
                    item.reference,
                    item.entite.nom,
                    f"{item.profil}\n{item.motif}" if item.motif else item.profil,
                    str(item.fonctionnaires),
                    str(item.contractuels),
                ]
                for item in fiches
            ],
            [1.2, 1.9, 2.6, 0.8, 0.8],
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


def _identite_serree(feuille, agent) -> Table:
    """Identité sur deux colonnes, pour tenir l'extrait sur une page."""
    organisme = agent.organisme.nom if getattr(agent, "organisme_id", None) else ""
    grade = f"{agent.grade}, échelon {agent.echelon}"
    if agent.indice:
        grade = f"{grade}, indice {agent.indice}"
    champs = [
        (libelle, valeur)
        for libelle, valeur in (
            ("Nom et prénoms", agent.nom_complet),
            ("Matricule", agent.matricule),
            ("Type d'agent", agent.corps),
            ("Grade", grade),
            ("Emploi", agent.fonction or agent.emploi),
            ("Organisme", organisme),
            ("Structure", agent.structure),
            ("Direction", agent.direction),
            ("Service", agent.service or agent.sous_direction),
            ("Situation", agent.situation),
        )
        if valeur
    ]
    if len(champs) % 2:
        champs.append(("", ""))
    lignes = []
    for index in range(0, len(champs), 2):
        gauche, droite = champs[index], champs[index + 1]
        lignes.append([
            paragraphe(gauche[0], feuille["label"]),
            paragraphe(gauche[1], feuille["valeur"]),
            paragraphe(droite[0], feuille["label"]),
            paragraphe(droite[1], feuille["valeur"]),
        ])
    utile = largeur()
    tableau = Table(lignes, colWidths=[24 * mm, utile / 2 - 24 * mm, 24 * mm, utile / 2 - 24 * mm])
    tableau.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (0, -1), 1.5 * mm),
        ("RIGHTPADDING", (2, 0), (2, -1), 1.5 * mm),
        ("LEFTPADDING", (2, 0), (2, -1), 2 * mm),
        ("LINEBEFORE", (2, 0), (2, -1), 0.3, FILET),
        ("TOPPADDING", (0, 0), (-1, -1), 1 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1 * mm),
        ("LINEBELOW", (0, 0), (-1, -2), 0.2, FILET),
    ]))
    return tableau


def _identite_dossier(feuille, agent) -> list:
    """Identité du dossier numérique, avec le portrait lorsqu'il est lisible."""
    identite = _champs_identite(agent)
    portrait = _portrait(agent)
    if portrait is None:
        return [*section(feuille, "Identité administrative"), fiche(feuille, identite)]
    cote = 32 * mm
    reste = largeur() - cote - 4 * mm
    ligne = Table([[portrait, fiche(feuille, identite, reste)]], colWidths=[cote + 4 * mm, reste])
    ligne.setStyle(TableStyle([
        ("VALIGN", (0, 0), (0, 0), "MIDDLE"),
        ("VALIGN", (1, 0), (1, 0), "TOP"),
        ("ALIGN", (0, 0), (0, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 4 * mm),
        ("RIGHTPADDING", (1, 0), (1, 0), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return [*section(feuille, "Identité administrative"), ligne]


class _PortraitRond(Flowable):
    """Portrait recadré au carré puis dessiné dans un cercle."""

    def __init__(self, tampon, cote: float):
        super().__init__()
        self.tampon = tampon
        self.cote = cote
        self.width = cote
        self.height = cote

    def draw(self):
        from reportlab.lib.utils import ImageReader

        self.tampon.seek(0)
        rayon = self.cote / 2
        trace = self.canv.beginPath()
        trace.circle(rayon, rayon, rayon)
        self.canv.saveState()
        self.canv.clipPath(trace, stroke=0, fill=0)
        self.canv.drawImage(
            ImageReader(self.tampon), 0, 0, self.cote, self.cote,
            preserveAspectRatio=True, anchor="c", mask="auto",
        )
        self.canv.restoreState()


def _portrait(agent) -> _PortraitRond | None:
    if not getattr(agent, "photo", None):
        return None
    from io import BytesIO

    from PIL import Image as ImagePIL

    try:
        with agent.photo.open("rb") as source:
            contenu = source.read()
        image = ImagePIL.open(BytesIO(contenu))
        image = _carre(image)
        image.thumbnail((480, 480), ImagePIL.Resampling.LANCZOS)
        if image.mode == "RGBA":
            fond = ImagePIL.new("RGB", image.size, (255, 255, 255))
            fond.paste(image, mask=image.getchannel("A"))
            image = fond
        elif image.mode != "RGB":
            image = image.convert("RGB")
    except (OSError, ValueError):
        return None
    tampon = BytesIO()
    image.save(tampon, format="PNG")
    tampon.seek(0)
    return _PortraitRond(tampon, 32 * mm)


def _carre(image):
    cote = min(image.size)
    gauche = (image.width - cote) // 2
    haut = (image.height - cote) // 2
    return image.crop((gauche, haut, gauche + cote, haut + cote))


def _champs_identite(agent) -> list[tuple[str, str]]:
    organisme = agent.organisme.nom if getattr(agent, "organisme_id", None) else ""
    grade = f"{agent.grade}, échelon {agent.echelon}"
    if agent.indice:
        grade = f"{grade}, indice {agent.indice}"
    return [
        ("Nom et prénoms", agent.nom_complet),
        ("Matricule", agent.matricule),
        ("Type d'agent", agent.corps),
        ("Grade", grade),
        ("Emploi", agent.fonction or agent.emploi),
        ("Organisme", organisme),
        ("Structure", agent.structure),
        ("Direction", agent.direction),
        ("Service", agent.service or agent.sous_direction),
        ("Situation", agent.situation),
    ]


def _identite(feuille, agent) -> list:
    return [*section(feuille, "Identité administrative"), fiche(feuille, _champs_identite(agent))]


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


def _signataire():
    from ..discipline import resoudre_signataire

    return resoudre_signataire()


def _jour(quand) -> str:
    if not quand:
        return ""
    return date_longue(quand)


def _iso(valeur) -> str:
    if not valeur:
        return ""
    from datetime import date

    try:
        return date_longue(date.fromisoformat(str(valeur)[:10]))
    except ValueError:
        return str(valeur)


def _fcfa(montant) -> str:
    return f"{int(montant):,}".replace(",", "\u00a0") + "\u00a0FCFA"


def _entier(valeur) -> str:
    return f"{int(valeur):,}".replace(",", "\u00a0")


def _nombre(valeur) -> str:
    if valeur is None or valeur == "":
        return "—"
    return str(valeur)


def _personne(user) -> str:
    if user is None:
        return ""
    return user.get_full_name() or user.username
