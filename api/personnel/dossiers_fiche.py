"""Bordereau d'imputation d'un dossier, en PDF : la même fiche que le bordereau de transmission d'e-DIEM.

Les libellés sont d'imprimerie ; tout ce qui est rempli (expéditeur, références, objet, noms, croix dans les cases, observations)
est écrit au stylo bleu, dans une police manuscrite. Si cette police n'est pas installée sur le poste, le texte reste en bleu,
en italique.
"""

from io import BytesIO
from pathlib import Path

from django.utils import timezone
from reportlab.lib.colors import HexColor, black
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import CondPageBreak, Flowable, Paragraph, Spacer, Table, TableStyle

from .dossiers_perimetre import INSTRUCTIONS, INSTRUCTIONS_COLONNES, cases_valides, services
from .models import DossierEnCours
from .rapports.papier import armoiries, date_longue, document, fixer_colonne, relacher_colonne, xml

BLEU = HexColor("#1a4ed8")
IMPRIME, IMPRIME_GRAS = "Helvetica", "Helvetica-Bold"
STYLO = "Helvetica-Oblique"
MAX_SERVICES = 15


def _police_stylo() -> str:
    """La police manuscrite du poste (Segoe Print, sinon Ink Free), enregistrée une fois ; à défaut, l'italique du document."""
    if "Stylo" in pdfmetrics.getRegisteredFontNames():
        return "Stylo"
    for chemin in (Path("C:/Windows/Fonts/segoepr.ttf"), Path("C:/Windows/Fonts/Inkfree.ttf"), Path("/usr/share/fonts/truetype/msttcorefonts/segoepr.ttf")):
        if chemin.is_file():
            try:
                pdfmetrics.registerFont(TTFont("Stylo", str(chemin)))
            except Exception:  # noqa: BLE001 - une police illisible ne doit pas empêcher le PDF
                continue
            return "Stylo"
    return STYLO


def _jour(valeur) -> str:
    return valeur.strftime("%d/%m/%Y") if valeur else ""


def _style(nom: str, police: str, taille: float, **plus) -> ParagraphStyle:
    interligne = plus.pop("leading", taille * 1.3)
    return ParagraphStyle(nom, fontName=police, fontSize=taille, leading=interligne, textColor=plus.pop("couleur", black), **plus)


class Case(Flowable):
    """Case carrée à cocher : une croix au stylo bleu quand elle est cochée. Le libellé est d'imprimerie, ou au stylo pour un nom."""

    def __init__(self, libelle: str, cochee: bool, stylo: str, au_stylo: bool = False):
        super().__init__()
        self.cochee = cochee
        self.stylo = stylo
        self.cote = 3.6 * mm
        style = _style("case", stylo if au_stylo else IMPRIME, 8.6 if au_stylo else 8.4, couleur=BLEU if au_stylo else black)
        self.paragraphe = Paragraph(xml(libelle), style)
        self.hauteur = self.cote
        self.hauteur_texte = 0.0

    def wrap(self, largeur_dispo, hauteur_dispo):
        _, self.hauteur_texte = self.paragraphe.wrap(max(largeur_dispo - self.cote - 2 * mm, 10 * mm), hauteur_dispo)
        self.hauteur = max(self.hauteur_texte, self.cote) + 1.4 * mm
        return largeur_dispo, self.hauteur

    def draw(self):
        canvas = self.canv
        bas = self.hauteur - self.cote - 0.5 * mm
        canvas.setStrokeColor(black)
        canvas.setLineWidth(0.9)
        canvas.rect(0, bas, self.cote, self.cote)
        if self.cochee:
            canvas.setFillColor(BLEU)
            canvas.setFont(self.stylo, 12)
            canvas.drawCentredString(self.cote / 2, bas + 0.35 * mm, "X")
        self.paragraphe.drawOn(canvas, self.cote + 2 * mm, self.hauteur - 0.5 * mm - self.hauteur_texte)


def _grille(cases: list[Case], colonnes: int, colonne: float) -> Table:
    """Les cases rangées en `colonnes` colonnes, de haut en bas puis de gauche à droite comme sur le papier."""
    par_colonne = -(-len(cases) // colonnes)
    lignes = []
    for rang in range(par_colonne):
        ligne = []
        for indice in range(colonnes):
            position = indice * par_colonne + rang
            ligne.append(cases[position] if position < len(cases) else "")
        lignes.append(ligne)
    tableau = Table(lignes, colWidths=[colonne / colonnes] * colonnes)
    tableau.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 0.6 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return tableau


def _entete(colonne: float, imprime: ParagraphStyle) -> Table:
    gauche = [
        Paragraph("MINISTÈRE DU PORTEFEUILLE DE L'ÉTAT", imprime),
        Paragraph("ET DES ENTREPRISES PUBLIQUES", imprime),
        Paragraph("-------------", imprime),
        Paragraph("DIRECTION DES RESSOURCES HUMAINES", imprime),
        Paragraph("-------------", imprime),
    ]
    droite = [
        armoiries(12 * mm, "CENTER"),
        Spacer(1, 1 * mm),
        Paragraph("RÉPUBLIQUE DE CÔTE D'IVOIRE", ParagraphStyle("r", parent=imprime, alignment=TA_CENTER)),
        Paragraph("Union – Discipline – Travail", ParagraphStyle("d", parent=imprime, alignment=TA_CENTER, fontName="Helvetica-Oblique")),
        Paragraph("----------", ParagraphStyle("t", parent=imprime, alignment=TA_CENTER)),
    ]
    tableau = Table([[gauche, droite]], colWidths=[colonne * 0.58, colonne * 0.42])
    tableau.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return tableau


def _lot_initial(dossier: DossierEnCours) -> tuple[list, list, object]:
    """Les imputations du dossier, celles de la première décision (même décideur, case du bordereau) et le décideur."""
    imputations = list(dossier.imputations.select_related("de_user", "a_user", "saisie_par", "a_structure"))
    premiere = imputations[0] if imputations else None
    decideur = premiere.de_user if premiere is not None and premiere.de_user_id else (dossier.responsable_suivi or dossier.enregistre_par)
    lot = [item for item in imputations if premiere is not None and item.de_user_id == premiere.de_user_id]
    return imputations, lot, decideur


def contenu(dossier: DossierEnCours, fiches, base=None) -> dict:
    """Ce que dit le bordereau, pour le PDF comme pour l'écran : le décideur, les services (cochés quand le dossier leur est imputé),
    les collaborateurs désignés, les douze cases d'instructions et les observations écrites par celui qui impute."""
    _imputations, lot, decideur = base or _lot_initial(dossier)
    tache = dossier.nature == DossierEnCours.Nature.TACHE
    cochees = {cle for item in lot for cle in cases_valides(item.instructions_cochees)}
    ecrites: list[str] = []
    for item in lot:
        if item.instruction and item.instruction not in ecrites:
            ecrites.append(item.instruction)
    return {
        "nature": dossier.nature,
        # Pour une tâche, ce qu'il y a à faire a sa ligne sur la feuille ; pour un courrier, le traitement prévu tient lieu d'observations.
        "a_faire": dossier.traitement if tache else "",
        "decideur": fiches(decideur)["nom_complet"] if decideur is not None else "",
        "services": [
            {"nom": structure.nom, "coche": any(item.a_structure_id == structure.id for item in lot)}
            for structure, _responsables in (services(decideur)[:MAX_SERVICES] if decideur is not None else [])
        ],
        "collaborateurs": [
            {"nom": fiches(item.a_user)["nom_complet"], "fonction": fiches(item.a_user)["fonction"]}
            for item in lot if item.a_structure_id is None
        ],
        "instructions": [[{"cle": cle, "libelle": libelle, "coche": cle in cochees} for cle, libelle in colonne] for colonne in INSTRUCTIONS_COLONNES],
        "observations": "\n".join(ecrites) or ("" if tache else dossier.traitement),
    }


def construire(dossier: DossierEnCours, fiches) -> bytes:
    """Le bordereau d'imputation du dossier. `fiches` donne l'identité d'un compte (voir `dossiers_en_cours._Fiches`)."""
    stylo = _police_stylo()
    edition = date_longue(timezone.localdate())
    tampon = BytesIO()
    doc = document(
        tampon, dossier.reference, edition, titre=f"Bordereau d'imputation {dossier.reference}", sujet=dossier.objet,
        mention="bordereau d'imputation", suite="Bordereau d'imputation", gabarit="bordereau",
    )
    colonne = doc.colonne
    imprime = _style("imprime", IMPRIME_GRAS, 7.6, textTransform="uppercase", alignment=TA_LEFT)
    gras = _style("gras", IMPRIME_GRAS, 9)
    manuscrit = _style("manuscrit", stylo, 10.4, couleur=BLEU)
    petit_manuscrit = _style("petit", stylo, 8.4, couleur=BLEU)
    petit_gras = _style("petit_gras", IMPRIME_GRAS, 8, alignment=TA_CENTER)
    section = _style("section", IMPRIME_GRAS, 10.5, alignment=TA_CENTER)

    def valeur(texte: str) -> str:
        return f'<font name="{stylo}" color="#1a4ed8" size="10.4">{xml(texte)}</font>' if texte else ""

    base = _lot_initial(dossier)
    imputations = base[0]
    fiche = contenu(dossier, fiches, base)
    nom = lambda compte: fiches(compte)["nom_complet"] if compte is not None else ""  # noqa: E731
    tache = dossier.nature == DossierEnCours.Nature.TACHE
    # Le papier porte déjà « N° » : une référence saisie avec ou sans ce préfixe s'imprime pareil.
    numero = dossier.reference_courrier.strip().removeprefix("N°").strip()

    jeton = fixer_colonne(colonne)
    try:
        histoire = [_entete(colonne, imprime), Spacer(1, 4 * mm)]

        intitule = "BORDEREAU D'IMPUTATION D'UNE TÂCHE" if tache else "BORDEREAU D'IMPUTATION DU COURRIER"
        titre = Table([[Paragraph(intitule, _style("titre", IMPRIME_GRAS, 13, alignment=TA_CENTER))]], colWidths=[colonne])
        titre.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.3, black), ("TOPPADDING", (0, 0), (-1, -1), 2.6 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6 * mm)]))
        histoire += [titre, Spacer(1, 3 * mm)]
        if dossier.confidentiel:
            mention = Table([[Paragraph("CONFIDENTIEL", _style("confidentiel", IMPRIME_GRAS, 12, alignment=TA_CENTER))]], colWidths=[colonne])
            mention.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.3, black), ("TOPPADDING", (0, 0), (-1, -1), 1.5 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5 * mm)]))
            histoire += [mention, Spacer(1, 3 * mm)]

        if dossier.piece:
            joint = "Document joint" if tache else "Courrier joint"
            histoire += [Paragraph(f"<b>{joint} :</b> {valeur(Path(dossier.piece.name).name)}", _style("joint", IMPRIME, 9)), Spacer(1, 2 * mm)]

        def cellule(libelle: str, texte: str) -> Paragraph:
            return Paragraph(f"<b>{xml(libelle)}</b> {valeur(texte)}", _style("cellule", IMPRIME, 9, leading=14))

        def bloc(libelle: str, texte: str) -> list:
            return [Paragraph(f"<b>{xml(libelle)}</b>", _style("objet", IMPRIME, 9)), Paragraph(valeur(texte), _style("objet_valeur", IMPRIME, 9, leading=15))]

        moitie = colonne / 2
        if tache:
            # Pas d'expéditeur ni de courrier : celui qui demande, le jour où la tâche est confiée, ce qu'il y a à faire.
            lignes_identite = [
                [cellule("Demandé par :", fiche["decideur"]), cellule("Enregistrement :", f"N° {dossier.reference}")],
                [cellule("Confiée le :", _jour(dossier.recu_le)), cellule("Délai de traitement :", _jour(dossier.delai))],
                [bloc("Objet :", dossier.objet), ""],
                *([[bloc("Ce qu'il y a à faire :", fiche["a_faire"]), ""]] if fiche["a_faire"] else []),
                [cellule("Responsable du suivi :", nom(dossier.responsable_suivi)), cellule("Responsable de l'exécution :", nom(dossier.responsable_execution))],
            ]
            lignes_pleines = (2, 3) if fiche["a_faire"] else (2,)
        else:
            lignes_identite = [
                [cellule("Expéditeur :", dossier.provenance), ""],
                [cellule("Référence :", f"N° {numero}" if numero else ""), cellule("Date d'arrivée :", _jour(dossier.recu_le))],
                [cellule("Date du courrier :", _jour(dossier.date_courrier)), cellule("Enregistrement :", f"N° {dossier.reference}")],
                [bloc("Objet :", dossier.objet), ""],
                [cellule("Délai de traitement :", _jour(dossier.delai)), cellule("Imputation décidée par :", fiche["decideur"])],
                [cellule("Responsable du suivi :", nom(dossier.responsable_suivi)), cellule("Responsable de l'exécution :", nom(dossier.responsable_execution))],
            ]
            lignes_pleines = (0, 3)
        identite = Table(lignes_identite, colWidths=[moitie, moitie])
        identite.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.7, HexColor("#555555")),
            *[("SPAN", (0, rang), (1, rang)) for rang in lignes_pleines],
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 1.6 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8 * mm),
            ("LEFTPADDING", (0, 0), (-1, -1), 2.4 * mm),
        ]))
        histoire += [identite, Spacer(1, 3 * mm)]

        # I. Imputation : les services du décideur (cochés quand le dossier leur est imputé), puis les collaborateurs désignés.
        histoire.append(Paragraph("I. TÂCHE CONFIÉE À" if tache else "I. IMPUTATION DU COURRIER / DRH", section))
        histoire.append(Spacer(1, 1.6 * mm))
        cases_services = [Case(service["nom"], service["coche"], stylo) for service in fiche["services"]]
        cases_personnes = [
            Case(personne["nom"], True, stylo, au_stylo=True)
            for personne in fiche["collaborateurs"]
        ]
        if cases_services:
            histoire.append(_grille(cases_services, 3, colonne))
        if cases_personnes:
            histoire += [Spacer(1, 1.2 * mm), Paragraph("<b>Collaborateurs :</b>", _style("collab", IMPRIME, 8.6)), _grille(cases_personnes, 2, colonne)]
        if not cases_services and not cases_personnes:
            histoire.append(Paragraph("Tâche non encore confiée." if tache else "Dossier non encore imputé.", _style("vide", "Helvetica-Oblique", 9)))
        histoire.append(Spacer(1, 3 * mm))

        # II. Instructions : douze cases, cochées d'après l'imputation.
        histoire.append(Paragraph("II. INSTRUCTIONS", section))
        histoire.append(Spacer(1, 1.6 * mm))
        cases_instructions = [Case(case["libelle"], case["coche"], stylo) for colonne_cases in fiche["instructions"] for case in colonne_cases]
        histoire.append(_grille(cases_instructions, 4, colonne))
        histoire.append(Spacer(1, 3 * mm))

        # Observations : les instructions écrites par celui qui impute.
        texte_observations = fiche["observations"]
        cadre = [Paragraph("<b>Observations :</b>", _style("obs", IMPRIME, 9)), Spacer(1, 1 * mm)]
        cadre.append(Paragraph(xml(texte_observations), manuscrit) if texte_observations else Spacer(1, 1))
        cadre.append(Spacer(1, 12 * mm))
        observations = Table([[cadre]], colWidths=[colonne])
        observations.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, HexColor("#555555")), ("LEFTPADDING", (0, 0), (-1, -1), 2.6 * mm), ("TOPPADDING", (0, 0), (-1, -1), 2 * mm)]))
        histoire += [observations, Spacer(1, 4 * mm)]

        # Suite donnée : la chaîne des imputations, de l'une à l'autre.
        if imputations:
            verbe = "Confié" if tache else "Imputé"
            entetes = [Paragraph(libelle, petit_gras) for libelle in (f"{verbe} par", f"{verbe} à", "Instruction", "Délai", f"{verbe} le", "Situation")]
            lignes = [entetes]
            for item in imputations:
                destinataire = fiches(item.a_user)["nom_complet"] + (f" (service {item.a_structure.nom})" if item.a_structure_id else "")
                cases_texte = ", ".join(INSTRUCTIONS[cle] for cle in cases_valides(item.instructions_cochees))
                instruction = "\n".join(partie for partie in (cases_texte, item.instruction) if partie)
                if item.terminee_le:
                    situation = f"Terminé le {_jour(timezone.localtime(item.terminee_le).date())}"
                elif item.vue_le:
                    situation = f"Vu le {_jour(timezone.localtime(item.vue_le).date())}"
                else:
                    situation = "Non vu"
                lignes.append([
                    Paragraph(xml(nom(item.de_user)), petit_manuscrit), Paragraph(xml(destinataire), petit_manuscrit), Paragraph(xml(instruction), petit_manuscrit),
                    Paragraph(xml(_jour(item.delai)), petit_manuscrit), Paragraph(xml(_jour(timezone.localtime(item.imputee_le).date())), petit_manuscrit),
                    Paragraph(xml(situation), petit_manuscrit),
                ])
            largeurs = [colonne * part for part in (0.16, 0.18, 0.21, 0.145, 0.145, 0.16)]
            chaine = Table(lignes, colWidths=largeurs, repeatRows=1)
            chaine.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#777777")),
                ("LEFTPADDING", (0, 0), (-1, -1), 1.6 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 1.6 * mm),
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#f1f1f1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 1.2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2 * mm),
            ]))
            histoire += [CondPageBreak(45 * mm), Paragraph("III. SUITE DONNÉE À LA TÂCHE" if tache else "III. SUITE DONNÉE AU DOSSIER", section), Spacer(1, 1.6 * mm), chaine]
        statut = dict(DossierEnCours.Statut.choices).get(dossier.statut, dossier.statut)
        histoire += [Spacer(1, 3 * mm), Paragraph(f"Situation {'de la tâche' if tache else 'du dossier'} : <b>{xml(statut)}</b>", _style("situation", IMPRIME, 8.6))]
        doc.build(histoire)
    finally:
        relacher_colonne(jeton)
    return tampon.getvalue()
