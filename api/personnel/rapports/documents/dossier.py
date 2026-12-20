"""Dossier de l'agent : notations, congés, action sociale, registre et fiche d'identité."""


from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Spacer, Table, TableStyle

from ..mise_en_page import assembler, fiche, metriques, paragraphe, section, tableau, texte
from ..papier import FILET, largeur
from .socle import CARRIERES, SOCIALE, _fcfa, _iso, _jour, _meta_agent, _meta_drh, _signataire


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


def rendre_dossier(agent, url_verification: str = "", empreinte: str = "") -> bytes:
    """État administratif complet du dossier numérique de l'agent, présenté comme un CV."""
    from ..dossier_cv import rendre_dossier_cv

    return rendre_dossier_cv(agent, _signataire(), url_verification, empreinte)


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


def _identite_serree(feuille, agent) -> Table:
    """Identité sur deux colonnes, pour tenir l'extrait sur une page."""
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
    grade = f"{agent.grade}, échelon {agent.echelon}"
    if agent.indice:
        grade = f"{grade}, indice {agent.indice}"
    return [
        ("Nom et prénoms", agent.nom_complet),
        ("Matricule", agent.matricule),
        ("Type d'agent", agent.corps),
        ("Grade", grade),
        ("Emploi", agent.fonction or agent.emploi),
        ("Structure", agent.structure),
        ("Direction", agent.direction),
        ("Service", agent.service or agent.sous_direction),
        ("Situation", agent.situation),
    ]


def _identite(feuille, agent) -> list:
    return [*section(feuille, "Identité administrative"), fiche(feuille, _champs_identite(agent))]
