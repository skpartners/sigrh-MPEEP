"""Publications et consultations."""


from reportlab.lib.units import mm
from reportlab.platypus import Spacer

from ..mise_en_page import assembler, encadre, fiche, metriques, section, tableau, texte
from .socle import DRH, _iso, _jour, _meta_drh, _signataire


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
