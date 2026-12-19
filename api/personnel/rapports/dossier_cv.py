"""État du dossier de l'agent, présenté comme un long CV : en-tête officiel des actes, une seule colonne pleine largeur."""

from io import BytesIO

from django.utils import timezone
from reportlab.lib.colors import Color, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .auteur import auteur_courant
from .mise_en_page import fiche, fixer_teinte, relacher_teinte, section, signature, tableau, texte
from .papier import (
    ENCRE,
    ENCRE_DOUCE,
    FILET,
    FOND_ORANGE,
    ORANGE,
    ORANGE_ENCRE,
    armoiries,
    date_longue,
    fixer_colonne,
    relacher_colonne,
    styles,
    xml,
)

LARGEUR, HAUTEUR = A4
MARGE = 16 * mm
UTILE = LARGEUR - 2 * MARGE
BAS = 18 * mm
HAUT_PREMIERE = 12 * mm
HAUT_SUITE = 20 * mm
PECHE = Color(243 / 255, 201 / 255, 160 / 255)
REPORT = Color(253 / 255, 240 / 255, 227 / 255)


class _Frise(Flowable):
    """Parcours en frise verticale : un point par étape, une ligne qui les relie."""

    def __init__(self, entrees: list[tuple[str, str, str]], largeur: float):
        super().__init__()
        self.entrees = entrees
        self.largeur = largeur
        self.decalage = 8 * mm
        self.titre = ParagraphStyle("f_titre", fontName="Times-Bold", fontSize=10.5, leading=12.5, textColor=ENCRE)
        self.detail = ParagraphStyle("f_detail", fontName="Times-Roman", fontSize=9, leading=11, textColor=ENCRE_DOUCE)
        self.blocs: list[tuple[Paragraph, Paragraph | None, float]] = []

    def wrap(self, largeur_dispo, _hauteur_dispo):
        utile = min(self.largeur, largeur_dispo) - self.decalage
        self.blocs = []
        total = 0.0
        for date, intitule, detail in self.entrees:
            titre = Paragraph(f"{xml(intitule)} <font name='Times-Italic' size='9' color='#6b5d50'>· {xml(date)}</font>", self.titre)
            _l, h1 = titre.wrap(utile, 100 * mm)
            sous = Paragraph(xml(detail), self.detail) if detail else None
            h2 = sous.wrap(utile, 100 * mm)[1] if sous else 0
            hauteur = h1 + h2 + 3.6 * mm
            self.blocs.append((titre, sous, hauteur))
            total += hauteur
        self.width, self.height = self.largeur, total
        return self.width, self.height

    def split(self, largeur_dispo, hauteur_dispo):
        """Coupe la frise entre deux étapes quand elle ne tient pas dans la page."""
        self.wrap(largeur_dispo, hauteur_dispo)
        cumul, rang = 0.0, 0
        for rang, (_t, _s, hauteur) in enumerate(self.blocs):  # noqa: B007 : rang sert après la boucle
            if cumul + hauteur > hauteur_dispo:
                break
            cumul += hauteur
        else:
            return [self]
        if rang == 0:
            return []
        return [_Frise(self.entrees[:rang], self.largeur), _Frise(self.entrees[rang:], self.largeur)]

    def draw(self):
        canvas = self.canv
        y = self.height
        derniere = len(self.blocs) - 1
        for rang, (titre, sous, hauteur) in enumerate(self.blocs):
            haut = y
            if rang < derniere:
                canvas.setStrokeColor(PECHE)
                canvas.setLineWidth(1.3)
                canvas.line(2 * mm, haut - 3.4 * mm, 2 * mm, haut - hauteur - 0.6 * mm)
            canvas.setFillColor(ORANGE)
            canvas.setStrokeColor(white)
            canvas.setLineWidth(1)
            canvas.circle(2 * mm, haut - 3.4 * mm, 1.9 * mm, stroke=1, fill=1)
            _l, h1 = titre.wrap(self.largeur - self.decalage, 100 * mm)
            titre.drawOn(canvas, self.decalage, haut - h1)
            if sous is not None:
                h2 = sous.wrap(self.largeur - self.decalage, 100 * mm)[1]
                sous.drawOn(canvas, self.decalage, haut - h1 - h2)
            y -= hauteur


class _Initiales(Flowable):
    """Pastille orange avec les initiales, quand l'agent n'a pas de photo."""

    def __init__(self, texte_: str, cote: float):
        super().__init__()
        self.texte, self.cote = texte_, cote
        self.width = self.height = cote

    def draw(self):
        rayon = self.cote / 2
        self.canv.setFillColor(ORANGE)
        self.canv.circle(rayon, rayon, rayon, stroke=0, fill=1)
        self.canv.setFillColor(white)
        self.canv.setFont("Times-Bold", self.cote * 0.36)
        self.canv.drawCentredString(rayon, rayon - self.cote * 0.12, self.texte)


class _Jauge(Flowable):
    """Barre de progression : jours restants sur droits acquis."""

    def __init__(self, part: float, largeur: float):
        super().__init__()
        self.part, self.width, self.height = max(0.0, min(1.0, part)), largeur, 2.4 * mm

    def draw(self):
        self.canv.setFillColor(REPORT)
        self.canv.roundRect(0, 0, self.width, self.height, 1.2 * mm, stroke=0, fill=1)
        if self.part:
            self.canv.setFillColor(ORANGE)
            self.canv.roundRect(0, 0, max(self.width * self.part, 2.4 * mm), self.height, 1.2 * mm, stroke=0, fill=1)


def _initiales(agent) -> str:
    return ((agent.nom[:1] + (agent.prenoms[:1] if agent.prenoms else "")) or "?").upper()


def _pied(canvas, doc, reference: str, edition: str) -> None:
    canvas.setStrokeColor(FILET)
    canvas.setLineWidth(0.5)
    canvas.line(MARGE, 13 * mm, LARGEUR - MARGE, 13 * mm)
    canvas.setFillColor(ENCRE_DOUCE)
    canvas.setFont("Times-Roman", 7.5)
    gauche = "SIGRH · MPEEP · document confidentiel, usage administratif"
    auteur = auteur_courant()
    if auteur:
        gauche += f" · Compte {auteur}"
    canvas.drawString(MARGE, 9 * mm, gauche)
    canvas.drawRightString(LARGEUR - MARGE, 9 * mm, f"{reference} · {edition} · page {doc.page}")


def _en_tete_officiel(feuille) -> Table:
    """En-tête des modèles d'actes : ministère et direction à gauche, armoiries au centre, République à droite."""
    gris = Color(0.42, 0.42, 0.42)
    fort = ParagraphStyle("h_fort", fontName="Helvetica-Bold", fontSize=9.6, leading=12.2, textColor=gris, alignment=TA_CENTER)
    devise = ParagraphStyle("h_devise", fontName="Helvetica-Oblique", fontSize=9.6, leading=12.2, textColor=gris, alignment=TA_CENTER)
    tirets = ParagraphStyle("h_tirets", fontName="Helvetica", fontSize=7, leading=9, textColor=gris, alignment=TA_CENTER)
    cote = (UTILE - 30 * mm) / 2
    gauche = Table([
        [Paragraph("MINISTÈRE DU PORTEFEUILLE DE L'ÉTAT<br/>ET DES ENTREPRISES PUBLIQUES", fort)],
        [Spacer(1, 2.5 * mm)],
        [Paragraph("DIRECTION DES RESSOURCES HUMAINES", fort)],
        [Paragraph("-----------------------------", tirets)],
    ], colWidths=[cote])
    droite = Table([
        [Paragraph("RÉPUBLIQUE DE CÔTE D'IVOIRE", fort)],
        [Paragraph("Union – Discipline – Travail", devise)],
        [Paragraph("--------------", tirets)],
    ], colWidths=[cote])
    gauche.setStyle(TableStyle([("LINEBELOW", (0, 1), (0, 1), 2.4, PECHE), ("BOTTOMPADDING", (0, 1), (0, 1), 0), ("TOPPADDING", (0, 2), (0, 2), 2.5 * mm)]))
    for t in (gauche, droite):
        t.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
    tete = Table([[gauche, armoiries(17 * mm, "CENTER"), droite]], colWidths=[cote, 30 * mm, cote])
    tete.setStyle(TableStyle([
        ("VALIGN", (0, 0), (0, 0), "TOP"), ("VALIGN", (1, 0), (1, 0), "TOP"), ("VALIGN", (2, 0), (2, 0), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (2, 0), (2, 0), 2 * mm),
    ]))
    return tete


def _parcours(agent) -> list[tuple[str, str, str]]:
    from .documents import _jour

    return [
        (_jour(item.date_effet), item.intitule, " · ".join(part for part in (item.get_type_display(), item.detail, item.reference_acte) if part))
        for item in agent.parcours.all()
    ]


def _presentation(agent) -> Table:
    """Photo (ou initiales) à gauche ; nom, emploi, direction et repères administratifs à droite, sur fond pêche."""
    from .documents import _portrait

    portrait = _portrait(agent)
    cote = 32 * mm
    visuel = portrait if portrait is not None else _Initiales(_initiales(agent), cote)
    kicker = ParagraphStyle("p_kicker", fontName="Times-Bold", fontSize=8.5, leading=11, textColor=ORANGE_ENCRE)
    nom = ParagraphStyle("p_nom", fontName="Times-Bold", fontSize=22, leading=25, textColor=ENCRE)
    poste = ParagraphStyle("p_poste", fontName="Times-Italic", fontSize=11.5, leading=14, textColor=ENCRE_DOUCE, alignment=TA_LEFT)
    repere = ParagraphStyle("p_repere", fontName="Times-Roman", fontSize=9.5, leading=12.5, textColor=ENCRE)
    grade = " · ".join(part for part in (agent.grade, f"échelon {agent.echelon}" if agent.echelon else "") if part)
    reperes = [
        ("Matricule", agent.matricule),
        ("Grade", grade),
        ("Situation", agent.situation),
        ("Téléphone", agent.telephone),
        ("Courriel", agent.courriel),
    ]
    ligne = "  ·  ".join(f"<font color='#6b5d50'>{xml(libelle)}</font> <b>{xml(valeur)}</b>" for libelle, valeur in reperes if valeur)
    structure = " · ".join(part for part in (agent.direction or agent.structure, agent.service or agent.sous_direction) if part)
    droite = [
        Paragraph("DOSSIER INDIVIDUEL DE L'AGENT", kicker),
        Spacer(1, 1 * mm),
        Paragraph(xml(agent.nom_complet), nom),
        Paragraph(xml(agent.fonction or agent.emploi or ""), poste),
        Paragraph(xml(structure), poste),
        Spacer(1, 2.4 * mm),
        Paragraph(ligne, repere),
    ]
    bloc = Table([[visuel, droite]], colWidths=[cote + 8 * mm, UTILE - cote - 8 * mm])
    bloc.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), FOND_ORANGE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, -1), 6 * mm), ("RIGHTPADDING", (0, 0), (0, -1), 2 * mm),
        ("LEFTPADDING", (1, 0), (1, -1), 2 * mm), ("RIGHTPADDING", (1, 0), (1, -1), 5 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 5 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 5 * mm),
    ]))
    return bloc


def _chiffres(cases: list[tuple[str, str]]) -> Table:
    """Chiffres clés sur une ligne, filets fins entre eux."""
    petit = ParagraphStyle("k_lib", fontName="Times-Roman", fontSize=8.5, leading=10, textColor=ENCRE_DOUCE)
    fort = ParagraphStyle("k_val", fontName="Times-Bold", fontSize=15, leading=18, textColor=ORANGE_ENCRE)
    cellules = [[Paragraph(xml(valeur or "—"), fort), Paragraph(xml(libelle), petit)] for libelle, valeur in cases]
    part = UTILE / len(cellules)
    bande = Table([cellules], colWidths=[part] * len(cellules))
    bande.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 3 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
        ("LINEBEFORE", (1, 0), (-1, -1), 0.4, PECHE),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, PECHE),
    ]))
    return bande


def _conge(agent) -> list:
    acquis, reliquat = agent.conges_acquis or 0, agent.reliquat_conges or 0
    legende = ParagraphStyle("c_leg", fontName="Times-Roman", fontSize=9, leading=11, textColor=ENCRE_DOUCE)
    detail = f" sur {acquis} j de droits acquis, {agent.conges_consommes} j consommés" if acquis else ""
    return [
        Paragraph(f"<b>{reliquat} j</b> de reliquat{detail}", legende),
        Spacer(1, 1.6 * mm),
        _Jauge(reliquat / acquis if acquis else 0, UTILE),
        Spacer(1, 3 * mm),
    ]


def _corps(feuille, agent) -> list:
    from ..present import projection, situation_administrative
    from .documents import (
        _entier,
        _fiche_sociale,
        _iso,
        _jour,
        _sections_profil,
        _valeur_situation,
    )

    proj = projection(agent)
    actes = list(agent.actes.all())
    absences = list(agent.absences.all())
    formations = list(agent.formations.all())
    prestations = list(agent.prestations.all())
    pieces = list(agent.pieces.all())
    demandes = list(agent.demandes.all())
    visas = list(agent.visas_dossier.all())
    parcours = _parcours(agent)

    histoire = [
        _presentation(agent),
        Spacer(1, 3 * mm),
        _chiffres([
            ("Actes au dossier", str(len(actes))),
            ("Pièces versées", str(len(pieces))),
            ("Reliquat de congés", f"{agent.reliquat_conges} j"),
            ("Radiation prévue", _iso(proj["date_radiation"]) if proj else "—"),
        ]),
        Spacer(1, 6 * mm),
        *section(feuille, "Situation administrative"),
        fiche(feuille, [(ligne["libelle"], _valeur_situation(ligne["valeur"])) for ligne in situation_administrative(agent)], UTILE),
    ]
    if proj:
        histoire += [
            Spacer(1, 2 * mm),
            *texte(
                feuille,
                f"Projection indicative : prochain échelon {proj['prochain_echelon'] or '—'} le {_iso(proj['date_prochain_echelon'])}, "
                f"radiation des cadres le {_iso(proj['date_radiation'])} (limite d'âge {proj['age_limite']} ans, {proj['service_restant']}).",
            ),
        ]
    if parcours:
        histoire += [Spacer(1, 4 * mm), *section(feuille, "Parcours dans la fonction publique"), _Frise(parcours, UTILE)]
    histoire += [
        Spacer(1, 4 * mm),
        *_sections_profil(feuille, agent),
        Spacer(1, 4 * mm),
        *section(feuille, "Actes et décisions"),
        tableau(
            feuille, ["Référence", "Nature", "Effet", "Statut"],
            [[item.reference, item.nature, _jour(item.date_effet), item.get_statut_display()] for item in actes],
            [1.6, 2.2, 1.6, 1.4], compact=True,
        ),
        Spacer(1, 4 * mm),
        *section(feuille, "Congés et absences"),
        *_conge(agent),
        tableau(
            feuille, ["Début", "Fin", "Jours", "Nature", "Statut"],
            [[_jour(item.debut), _jour(item.fin), f"{item.jours} j", item.nature, item.statut] for item in absences],
            [1.4, 1.4, 0.8, 2, 1.4], compact=True,
        ),
        Spacer(1, 4 * mm),
        *section(feuille, "Formations suivies"),
        tableau(
            feuille, ["Intitulé", "Organisme", "Début", "Heures", "Statut"],
            [[item.intitule, item.organisme, _jour(item.debut), str(item.heures), item.statut] for item in formations],
            [2, 1.6, 1.4, 0.8, 1.2], compact=True,
        ),
        Spacer(1, 4 * mm),
        *section(feuille, "Action sociale"),
        *_fiche_sociale(feuille, agent),
        tableau(
            feuille, ["Référence", "Nature", "Demandée le", "Montant (FCFA)", "Statut"],
            [[item.reference, item.nature, _jour(item.date_demande), _entier(item.montant), item.statut] for item in prestations],
            [1.4, 1.6, 1.4, 1.3, 1.3], compact=True,
        ),
        Spacer(1, 4 * mm),
        *section(feuille, "Pièces versées au dossier"),
        tableau(
            feuille, ["Intitulé", "Catégorie", "Dépôt", "Contrôle"],
            [[item.intitule, item.categorie, _jour(item.date_depot), "Vérifiée" if item.verifiee else "À vérifier"] for item in pieces],
            [2.4, 1.4, 1.6, 1.2], compact=True,
        ),
        Spacer(1, 2 * mm),
        *texte(feuille, "Les scans restent consultables dans le dossier numérique. Le présent état en dresse la situation administrative à la date d'édition."),
        Spacer(1, 3 * mm),
        KeepTogether([
            *section(feuille, "Demandes"),
            tableau(
                feuille, ["Référence", "Nature", "Étape", "Échéance"],
                [[item.reference, item.nature, item.etape, item.echeance] for item in demandes],
                [1.4, 1.8, 2, 1.4], compact=True,
            ),
        ]),
        Spacer(1, 4 * mm),
        KeepTogether([
            *section(feuille, "Visas du dossier"),
            tableau(
                feuille, ["Instance", "Avis", "Date", "Référence"],
                [[item.instance, item.avis, _jour(item.date), item.reference] for item in visas],
                [2, 1.4, 1.6, 1.6], compact=True,
            ),
        ]),
    ]
    if agent.ayants_droit.exists():
        histoire += [
            Spacer(1, 4 * mm),
            KeepTogether([
                *section(feuille, "Ayants droit"),
                tableau(
                    feuille, ["Nom", "Lien", "Statut"],
                    [[item.nom, item.lien, item.statut] for item in agent.ayants_droit.all()],
                    [2.2, 1.6, 1.4], compact=True,
                ),
            ]),
        ]
    return histoire


def _authenticite(feuille, reference: str, agent, edition: str, signataire, url_verification: str = "", empreinte: str = "") -> list:
    """Signature, puis QR code d'authenticité."""
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing

    contenu = url_verification or f"SIGRH-MPEEP|{reference}|{agent.matricule}|{timezone.localdate().isoformat()}"
    widget = QrCodeWidget(contenu, barLevel="M")
    x0, y0, x1, y1 = widget.getBounds()
    cote = 24 * mm
    dessin = Drawing(cote, cote, transform=[cote / (x1 - x0), 0, 0, cote / (y1 - y0), 0, 0])
    dessin.add(widget)
    legende = ParagraphStyle("qr_legende", fontName="Times-Roman", fontSize=7.5, leading=9.5, textColor=ENCRE_DOUCE)
    bloc = Table([[dessin, [
        Paragraph("<b>Authenticité</b>", ParagraphStyle("qr_titre", fontName="Times-Bold", fontSize=9, leading=11, textColor=ORANGE_ENCRE)),
        Paragraph(xml(f"Référence {reference}"), legende),
        Paragraph(xml(f"Édité le {edition}"), legende),
        *([Paragraph(xml(f"Empreinte du contenu : {' '.join(empreinte[i:i + 4] for i in range(0, 12, 4)).upper()}"), legende)] if empreinte else []),
        Paragraph("Scannez le code pour vérifier que cet état a bien été délivré par le SIGRH ; le dossier numérique fait foi.", legende),
    ]]], colWidths=[cote + 3 * mm, 60 * mm], hAlign="LEFT")
    bloc.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return [signature(feuille, signataire, edition), Spacer(1, 6 * mm), bloc]


def rendre_dossier_cv(agent, signataire=None, url_verification: str = "", empreinte: str = "") -> bytes:
    """PDF du dossier de l'agent : en-tête officiel, présentation, puis les rubriques l'une sous l'autre sur toute la largeur."""
    edition = date_longue(timezone.localdate())
    reference = f"DOS-{agent.matricule}"
    tampon = BytesIO()
    doc = BaseDocTemplate(
        tampon, pagesize=A4, title=f"Dossier individuel {agent.nom_complet}", subject="Dossier individuel de l'agent",
        author="SIGRH — Ministère du Portefeuille de l'État et des Entreprises Publiques",
    )
    doc.pageCompression = 0

    def zone(haut, nom):
        return Frame(MARGE, BAS, UTILE, HAUTEUR - haut - BAS, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id=nom, showBoundary=0)

    def page_une(canvas, doc_):
        canvas.saveState()
        _pied(canvas, doc_, reference, edition)
        canvas.restoreState()

    def page_suite(canvas, doc_):
        canvas.saveState()
        canvas.setFillColor(ENCRE_DOUCE)
        canvas.setFont("Times-Italic", 8.5)
        canvas.drawString(MARGE, HAUTEUR - 11 * mm, f"Dossier individuel · {agent.nom_complet} · {agent.matricule}")
        canvas.setStrokeColor(ORANGE)
        canvas.setLineWidth(0.8)
        canvas.line(MARGE, HAUTEUR - 13.5 * mm, LARGEUR - MARGE, HAUTEUR - 13.5 * mm)
        _pied(canvas, doc_, reference, edition)
        canvas.restoreState()

    doc.addPageTemplates([
        PageTemplate(id="premiere", frames=[zone(HAUT_PREMIERE, "premiere")], onPage=page_une, autoNextPageTemplate="suite"),
        PageTemplate(id="suite", frames=[zone(HAUT_SUITE, "suite")], onPage=page_suite),
    ])

    feuille = styles()
    feuille["section"] = ParagraphStyle("section_cv", parent=feuille["section"], textColor=ORANGE_ENCRE, fontSize=10)
    feuille["label"] = ParagraphStyle("label_cv", parent=feuille["label"], textColor=ENCRE_DOUCE)
    teinte = fixer_teinte(ORANGE, FOND_ORANGE, REPORT, clair=True)
    jeton = fixer_colonne(UTILE)
    try:
        histoire = [
            _en_tete_officiel(feuille),
            Spacer(1, 5 * mm),
            *_corps(feuille, agent),
            Spacer(1, 8 * mm),
            KeepTogether(_authenticite(feuille, reference, agent, edition, signataire, url_verification, empreinte)),
        ]
        doc.build(histoire)
    finally:
        relacher_colonne(jeton)
        relacher_teinte(teinte)
    return tampon.getvalue()
