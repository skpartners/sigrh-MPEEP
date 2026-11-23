"""Logos de l'en-tête des feuilles Excel : armoiries et logo de la structure.

Ils sont ronds, côte à côte à gauche du bandeau, visibles à l'ouverture, et dans
l'en-tête de page qui se répète à l'impression à partir de la deuxième page.
"""

import re
from io import BytesIO
from pathlib import Path

_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
_TAILLE = 640080  # 0,7 pouce, tient dans les trois lignes du bandeau.
# Unités de largeur Excel. 300 couvre la grille d'un écran large, sans dépasser un portable.
LARGEUR_VISIBLE = 300
PAS_BORD = 12


def couvrir(largeurs: list[float]) -> list[float]:
    """Complète les colonnes pour que le bandeau aille jusqu'au bord de la fenêtre."""
    etendues = [float(valeur) for valeur in largeurs] or [float(PAS_BORD)]
    while sum(etendues) < LARGEUR_VISIBLE and len(etendues) < 40:
        etendues.append(PAS_BORD)
    return etendues


def poser_logos(fichiers: dict[str, str | bytes]) -> None:
    _zone_impression(fichiers)
    entete = _entete()
    if entete is None:
        return
    octets, largeur, hauteur = entete
    fichiers["xl/media/entete.png"] = octets
    fichiers["xl/drawings/vmlEntete.vml"] = _vml(largeur, hauteur)
    fichiers["xl/drawings/_rels/vmlEntete.vml.rels"] = _rels_images()
    feuilles = sorted(_feuilles(fichiers))
    cx = int(_TAILLE * largeur / hauteur)
    for numero in feuilles:
        chemin = f"xl/worksheets/sheet{numero}.xml"
        xml = fichiers.get(chemin)
        if not isinstance(xml, str) or "headerFooter" in xml:
            continue
        fichiers[f"xl/drawings/entete{numero}.xml"] = _dessin(cx)
        fichiers[f"xl/drawings/_rels/entete{numero}.xml.rels"] = _rels_images()
        fichiers[f"xl/worksheets/_rels/sheet{numero}.xml.rels"] = _rels_feuille(numero)
        fichiers[chemin] = _injecter(xml)
    _types(fichiers, feuilles)


def _entete() -> tuple[bytes, int, int] | None:
    """Armoiries, puis le logo de la structure s'il est distinct, en sceaux ronds."""
    try:
        from .rapports.papier import LOGO, _logo_source

        structure = _logo_source()
        armes = LOGO if Path(LOGO).exists() else structure
        if not Path(structure).exists():
            return None
        if not Path(armes).exists():
            armes = structure
        sceaux = [_sceau(armes)]
        if Path(structure).resolve() != Path(armes).resolve():
            sceaux.append(_sceau(structure))
        return _assembler(sceaux)
    except Exception:
        return None


def _sceau(chemin: Path, cote: int = 240):
    from PIL import Image, ImageChops, ImageDraw

    toile = Image.new("RGBA", (cote, cote), (0, 0, 0, 0))
    ImageDraw.Draw(toile).ellipse((1, 1, cote - 2, cote - 2), fill=(255, 255, 255, 255))
    source = Image.open(chemin).convert("RGBA")
    source.thumbnail((int(cote * 0.76), int(cote * 0.76)), Image.Resampling.LANCZOS)
    toile.alpha_composite(source, ((cote - source.width) // 2, (cote - source.height) // 2))
    masque = Image.new("L", (cote, cote), 0)
    ImageDraw.Draw(masque).ellipse((1, 1, cote - 2, cote - 2), fill=255)
    toile.putalpha(ImageChops.multiply(toile.getchannel("A"), masque))
    return toile


def _assembler(sceaux) -> tuple[bytes, int, int]:
    from PIL import Image

    ecart = 28
    largeur = sum(sceau.width for sceau in sceaux) + ecart * (len(sceaux) - 1)
    hauteur = max(sceau.height for sceau in sceaux)
    toile = Image.new("RGBA", (largeur, hauteur), (0, 0, 0, 0))
    x = 0
    for sceau in sceaux:
        toile.alpha_composite(sceau, (x, (hauteur - sceau.height) // 2))
        x += sceau.width + ecart
    tampon = BytesIO()
    toile.save(tampon, format="PNG")
    return tampon.getvalue(), largeur, hauteur


def _feuilles(fichiers: dict[str, str | bytes]) -> list[int]:
    numeros = []
    for nom in fichiers:
        correspondance = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", nom)
        if correspondance:
            numeros.append(int(correspondance.group(1)))
    return numeros


def _derniere_colonne(xml: str) -> int:
    correspondance = re.search(r'<mergeCell ref="A1:([A-Z]+)1"', xml)
    if correspondance is None:
        return 0
    return max(0, _indice(correspondance.group(1)) - 1)


def _indice(lettres: str) -> int:
    indice = 0
    for caractere in lettres:
        indice = indice * 26 + ord(caractere) - 64
    return indice


def _lettre(indice: int) -> str:
    nom = ""
    while indice:
        indice, reste = divmod(indice - 1, 26)
        nom = chr(65 + reste) + nom
    return nom


def _zone_impression(fichiers: dict[str, str | bytes]) -> None:
    """L'impression s'arrête aux colonnes utiles : le bandeau, plus large, ne rétrécit pas le tableau."""
    classeur = fichiers.get("xl/workbook.xml")
    if not isinstance(classeur, str) or "_xlnm.Print_Area" in classeur:
        return
    noms = re.findall(r'<sheet name="([^"]*)"', classeur)
    zones = []
    for index, nom in enumerate(noms):
        xml = fichiers.get(f"xl/worksheets/sheet{index + 1}.xml")
        if not isinstance(xml, str):
            continue
        formule = _formule_zone(xml, nom, fichiers, index + 1)
        if formule:
            zones.append(
                f'<definedName name="_xlnm.Print_Area" localSheetId="{index}">{_xml(formule)}</definedName>'
            )
    if zones:
        fichiers["xl/workbook.xml"] = classeur.replace(
            "</workbook>", f"<definedNames>{''.join(zones)}</definedNames></workbook>", 1,
        )


def _formule_zone(xml: str, nom: str, fichiers: dict[str, str | bytes], numero: int) -> str | None:
    bandeau = _derniere_colonne(xml) + 1
    contenu = max(_colonne_contenu(xml), _colonne_graphique(fichiers, numero))
    if contenu < 1 or bandeau <= contenu:
        return None
    lignes = [int(valeur) for valeur in re.findall(r'<row r="(\d+)"', xml)]
    derniere = max([*lignes, _ligne_graphique(fichiers, numero)], default=1)
    titre = _xml_texte(nom).replace("'", "''")
    return f"'{titre}'!$A$1:${_lettre(contenu)}${derniere}"


def _colonne_contenu(xml: str) -> int:
    filtre = re.search(r'autoFilter ref="[^"]*:([A-Z]+)\d+"', xml)
    colonne = _indice(filtre.group(1)) if filtre else 0
    for lettres, ligne in re.findall(r'<c r="([A-Z]+)(\d+)"', xml):
        if int(ligne) >= 5:
            colonne = max(colonne, _indice(lettres))
    return colonne


def _dessin_feuille(fichiers: dict[str, str | bytes], numero: int) -> str:
    rels = fichiers.get(f"xl/worksheets/_rels/sheet{numero}.xml.rels")
    if not isinstance(rels, str):
        return ""
    cible = re.search(r'Type="[^"]*/drawing" Target="([^"]+)"', rels)
    if cible is None:
        return ""
    chemin = "xl/" + cible.group(1).removeprefix("../")
    dessin = fichiers.get(chemin)
    return dessin if isinstance(dessin, str) else ""


def _colonne_graphique(fichiers: dict[str, str | bytes], numero: int) -> int:
    colonnes = [int(valeur) for valeur in re.findall(r"<xdr:to><xdr:col>(\d+)</xdr:col>", _dessin_feuille(fichiers, numero))]
    return max(colonnes, default=-1) + 1


def _ligne_graphique(fichiers: dict[str, str | bytes], numero: int) -> int:
    lignes = [
        int(valeur)
        for valeur in re.findall(
            r"<xdr:to><xdr:col>\d+</xdr:col><xdr:colOff>\d+</xdr:colOff><xdr:row>(\d+)</xdr:row>",
            _dessin_feuille(fichiers, numero),
        )
    ]
    return max(lignes, default=0) + 1


def _xml_texte(valeur: str) -> str:
    return valeur.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')


def _xml(valeur: str) -> str:
    return valeur.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _injecter(xml: str) -> str:
    if "xmlns:r=" not in xml:
        xml = xml.replace(
            "<worksheet ",
            '<worksheet xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ',
            1,
        )
    xml = re.sub(
        r"<pageMargins[^>]*/>",
        '<pageMargins left="0.5" right="0.5" top="1" bottom="0.6" header="0.3" footer="0.3"/>',
        xml,
        count=1,
    )
    entete = (
        '<headerFooter differentFirst="1">'
        "<oddHeader>&amp;L&amp;G</oddHeader>"
        "<firstHeader></firstHeader>"
        "</headerFooter>"
    )
    dessin = '<drawing r:id="rIdDessin"/>'
    bas = '<legacyDrawingHF r:id="rIdHF"/>'
    correspondance = re.search(r"<drawing [^>]*/>", xml)
    if correspondance:
        return xml.replace(correspondance.group(0), f"{entete}{correspondance.group(0)}{bas}", 1)
    return xml.replace("</worksheet>", f"{entete}{dessin}{bas}</worksheet>", 1)


def _dessin(cx: int) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        f'xmlns:r="{_NS_REL}">'
        f"{_ancre(cx)}</xdr:wsDr>"
    )


def _ancre(cx: int) -> str:
    return (
        '<xdr:oneCellAnchor>'
        "<xdr:from>"
        "<xdr:col>0</xdr:col><xdr:colOff>70000</xdr:colOff>"
        "<xdr:row>0</xdr:row><xdr:rowOff>40000</xdr:rowOff>"
        "</xdr:from>"
        f'<xdr:ext cx="{cx}" cy="{_TAILLE}"/>'
        "<xdr:pic><xdr:nvPicPr>"
        '<xdr:cNvPr id="1" name="Emblemes"/>'
        '<xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr>'
        "</xdr:nvPicPr><xdr:blipFill>"
        '<a:blip r:embed="rIdLogo"/>'
        "<a:stretch><a:fillRect/></a:stretch>"
        "</xdr:blipFill><xdr:spPr>"
        "<a:xfrm>"
        '<a:off x="0" y="0"/>'
        f'<a:ext cx="{cx}" cy="{_TAILLE}"/>'
        "</a:xfrm>"
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        "</xdr:spPr></xdr:pic><xdr:clientData/></xdr:oneCellAnchor>"
    )


def _rels_images() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_NS_PKG}">'
        f'<Relationship Id="rIdLogo" Type="{_NS_REL}/image" Target="../media/entete.png"/>'
        "</Relationships>"
    )


def _rels_feuille(numero: int) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_NS_PKG}">'
        f'<Relationship Id="rIdDessin" Type="{_NS_REL}/drawing" Target="../drawings/entete{numero}.xml"/>'
        f'<Relationship Id="rIdHF" Type="{_NS_REL}/vmlDrawing" Target="../drawings/vmlEntete.vml"/>'
        "</Relationships>"
    )


def _vml(largeur: int, hauteur: int) -> str:
    forme = (
        '<v:shapetype id="_x0000_t75" coordsize="21600,21600" o:spt="75" o:preferrelative="t" '
        'path="m@4@5l@4@11@9@11@9@5xe" filled="f" stroked="f">'
        '<v:stroke joinstyle="miter"/>'
        "<v:formulas>"
        '<v:f eqn="if lineDrawn pixelLineWidth 0"/>'
        '<v:f eqn="sum @0 1 0"/><v:f eqn="sum 0 0 @1"/><v:f eqn="prod @2 1 2"/>'
        '<v:f eqn="prod @3 21600 pixelWidth"/><v:f eqn="prod @3 21600 pixelHeight"/>'
        '<v:f eqn="sum @0 0 1"/><v:f eqn="prod @6 1 2"/>'
        '<v:f eqn="prod @7 21600 pixelWidth"/><v:f eqn="sum @8 21600 0"/>'
        '<v:f eqn="prod @7 21600 pixelHeight"/><v:f eqn="sum @10 21600 0"/>'
        "</v:formulas>"
        '<v:path o:extrusionok="f" gradientshapeok="t" o:connecttype="rect"/>'
        '<o:lock v:ext="edit" aspectratio="t"/>'
        "</v:shapetype>"
    )
    largeur_pt = max(42, round(42 * largeur / hauteur))
    sceau = (
        '<v:shape id="LH" o:spid="_x0000_s1025" type="#_x0000_t75" '
        f'style="position:absolute;margin-left:0;margin-top:0;width:{largeur_pt}pt;height:42pt;z-index:1">'
        '<v:imagedata o:relid="rIdLogo" o:title="Emblèmes"/>'
        '<o:lock v:ext="edit" rotation="t"/>'
        "</v:shape>"
    )
    return (
        '<xml xmlns:v="urn:schemas-microsoft-com:vml" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:x="urn:schemas-microsoft-com:office:excel">'
        '<o:shapelayout v:ext="edit"><o:idmap v:ext="edit" data="1"/></o:shapelayout>'
        f"{forme}{sceau}</xml>"
    )


def _types(fichiers: dict[str, str | bytes], feuilles: list[int]) -> None:
    types = fichiers.get("[Content_Types].xml")
    if not isinstance(types, str):
        return
    if 'Extension="png"' not in types:
        types = types.replace(
            "<Types ",
            '<Types ',
        ).replace(
            "<Default Extension=\"rels\"",
            '<Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="vml" ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>'
            '<Default Extension="rels"',
            1,
        )
    for numero in feuilles:
        partie = f'/xl/drawings/entete{numero}.xml'
        if partie not in types:
            types = types.replace(
                "</Types>",
                f'<Override PartName="{partie}" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>',
                1,
            )
    fichiers["[Content_Types].xml"] = types
