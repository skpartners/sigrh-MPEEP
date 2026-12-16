"""Génère les Word du dossier de cadrage SIGRH depuis les Markdown de docs/sigrh/.

Écrit dans le dossier donné en argument, sans toucher aux Markdown : voir actualiser.ps1 et README.md.
Tous les documents partent du même modèle (modele/modele-cadrage.docx : page de garde, fiche de contrôle,
styles, en-tête et pied de page). Le corps est reconstruit depuis le Markdown ; la version et la date
viennent de l'en-tête du Markdown. Les fiches (intitulé, objet, documents liés, diffusion) se règlent dans DOCS.
"""
import copy, datetime, math, re, sys
from pathlib import Path
import docx
import docx.shared
from docx.image.image import Image
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from xml.sax.saxutils import escape

sys.stdout.reconfigure(encoding="utf8")
HERE = Path(__file__).resolve().parent
MD = HERE.parent
MODELE = HERE / "modele" / "modele-cadrage.docx"
LOGO = HERE.parents[2] / "client/public/logo.png"
PRODUIT = "SIGRH"
MINISTERE = "Ministère du Portefeuille de l’État et des Entreprises Publiques"

# code : (fichier Markdown, intitulé, sous-titre de page de garde, en-tête court, objet (paragraphes), documents liés, diffusion)
DOCS = {
    "00": ("00-contexte.md", "Note de contexte", "Le ministère, le produit, les acteurs, les circuits métier et les décisions", "Note de contexte",
           ["La présente note situe SIGRH : le ministère, le problème de départ, les ensembles fonctionnels, les rôles, les circuits métier et le cycle de la carrière.", "Elle fixe aussi les décisions prises et les décisions ouvertes."],
           "Exigences produit (CAD-01) ; Architecture technique (CAD-02)", "Restreinte — direction, DRH, DSI"),
    "01": ("01-PRD.md", "Spécification des exigences produit", "Exigences fonctionnelles par module, règles métier et critères de succès", "Exigences produit",
           ["La présente spécification décrit ce que doit faire SIGRH pour chaque module.", "Elle est établie sur le code au 7 décembre 2026 ; ce qui n’est pas vérifié est marqué « à confirmer »."],
           "Note de contexte (CAD-00) ; Parcours utilisateurs (CAD-03)", "Restreinte — direction, DRH, DSI"),
    "02": ("02-TRD.md", "Dossier d’architecture technique", "Décisions d’architecture, pile, exigences non fonctionnelles et risques", "Architecture technique",
           ["Le présent dossier décrit l’architecture en place de SIGRH : API Django, application React, tâches de fond, mode hors ligne, déploiement Windows.", "Il rassemble les exigences non fonctionnelles et les risques techniques."],
           "Exigences produit (CAD-01) ; Exigences de sécurité (CAD-06)", "Restreinte — DSI, équipe de développement"),
    "03": ("03-AppFlow.md", "Description des parcours utilisateurs", "Les parcours, les droits requis, les états et les notifications", "Parcours utilisateurs",
           ["Le présent document décrit, parcours par parcours, ce que font les acteurs de SIGRH.", "Il donne les états principaux et la matrice des droits."],
           "Exigences produit (CAD-01) ; Guide d’utilisation (CAD-08)", "Restreinte — direction, DRH, DSI"),
    "04": ("04-UI-UX.md", "Charte d’interface et d’expérience utilisateur", "Principes, navigation et inventaire des écrans", "Interface et expérience",
           ["La présente charte décrit l’interface existante de SIGRH : principes, navigation et écrans principaux.", "Le détail visuel reste dans le code et les maquettes du dépôt."],
           "Parcours utilisateurs (CAD-03)", "Restreinte — DSI, équipe de développement"),
    "06": ("06-securite.md", "Exigences de sécurité du système d’information", "Ce qui est en place, les réserves et les priorités", "Exigences de sécurité",
           ["Le présent document fixe les exigences de sécurité de SIGRH et constate leur état.", "Il distingue ce que le code applique des réserves restant à lever : pas de verrouillage de connexion, jetons sans expiration, pas d’audit global."],
           "Architecture technique (CAD-02) ; Guide de la sécurité (CAD-09) ; Sauvegarde (CAD-10)", "Restreinte — DSI, administrateurs"),
    "08": ("08-guide-utilisation.md", "Guide d’utilisation de la plateforme", "Module par module et sous-module, avec captures d’écran", "Guide d’utilisation",
           ["Le présent guide explique, par profil, comment utiliser SIGRH : connexion, demandes, dossiers en cours, fin de carrière, distinctions, statistiques.", "Il s’adresse à tous les agents habilités."],
           "Parcours utilisateurs (CAD-03) ; Guide de la sécurité (CAD-09)", "Tous les agents habilités"),
    "09": ("09-guide-securite.md", "Guide de la sécurité de la plateforme", "Ce qui protège les données et ce que chacun doit faire", "Guide de la sécurité",
           ["Le présent guide explique, sans jargon, comment SIGRH protège les dossiers du personnel et les gestes attendus de chacun.", "Il dit aussi ce qui reste à mettre en place."],
           "Exigences de sécurité (CAD-06) ; Guide d’utilisation (CAD-08)", "Tous les agents habilités"),
    "10": ("10-sauvegarde.md", "Politique de sauvegarde et de restauration", "Ce qu’il faut sauvegarder et comment restaurer", "Sauvegarde et restauration",
           ["La présente politique fixe ce qu’il faut sauvegarder de SIGRH et comment restaurer.", "Aucune sauvegarde automatique n’existe à ce jour : le document propose la mise en place."],
           "Architecture technique (CAD-02) ; Exigences de sécurité (CAD-06)", "Restreinte — DSI, exploitation"),
    "11": ("11-statistiques.md", "Statistiques et tableau croisé", "Le cube de données, le tableau croisé dynamique et les états", "Statistiques",
           ["Le présent document décrit le module Statistiques : cube, tableau croisé, filtrage croisé, états enregistrés et exports.", "Il fixe les limites et les points à valider avec la DRH."],
           "Exigences produit (CAD-01) ; Guide d’utilisation (CAD-08)", "Restreinte — DRH, DSI"),
    "12": ("12-cas-d-usage.md", "Cas d’usage", "Histoires fictives de bout en bout", "Cas d’usage",
           ["Le présent document raconte des cas d’usage fictifs : congé, courrier confidentiel, départ à la retraite, distinction, programmation, statistiques, hors ligne.", "Les personnes sont inventées pour l’explication."],
           "Guide d’utilisation (CAD-08) ; Parcours utilisateurs (CAD-03)", "Tous les agents habilités"),
    "13": ("13-installation.md", "Guide d’installation", "Poste de développement et serveur de production", "Installation",
           ["Le présent guide décrit l’installation de SIGRH : poste de développement et serveur de production.", "Il rappelle la procédure de migration en production."],
           "Architecture technique (CAD-02) ; Sauvegarde (CAD-10)", "Restreinte — DSI, exploitation"),
}

MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
W = nsdecls("w")
CODE_FONT = '<w:rFonts w:ascii="Consolas" w:eastAsia="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
BORDER = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="DEC1AF"/>' for s in ("top", "left", "bottom", "right"))
TBL_BORDERS = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="auto"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
LOOK = '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
TOKEN = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|(?<![\w*])\*[^*\s][^*]*\*(?![\w*]))")



TITLES = {mdname: f"{titre} (CAD-{code})" for code, (mdname, titre, *_r) in DOCS.items()}
# Documents sans Word (réservés à l'équipe de développement) : cités par leur nom.
TITLES["05-backend.md"] = "Spécification du backend (document 05, Markdown)"
TITLES["07-conventions.md"] = "Conventions (document 07, Markdown)"


def refs(text):
    """Les renvois entre documents portent le nom du document, comme dans le dossier Word."""
    def link(m):
        label, target = m.group(1), m.group(2).split("#")[0]
        if target in TITLES:
            return TITLES[target] if label.endswith(".md") else f"{label} ({TITLES[target]})"
        return m.group(0)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
    for name, title in TITLES.items():
        text = text.replace("`" + name + "`", title).replace(name, title)
    return text


def rpr(bold=False, italic=False, code=False, size=None, color=None):
    s = ""
    if code:
        s += CODE_FONT
    if bold:
        s += "<w:b/><w:bCs/>"
    if italic:
        s += "<w:i/><w:iCs/>"
    if code and not color:
        color = "954A00"
    if color:
        s += f'<w:color w:val="{color}"/>'
    if code:
        size = (size - 2) if size else 19
    if size:
        s += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    return f"<w:rPr>{s}</w:rPr>" if s else ""


def run(text, **kw):
    return f'<w:r>{rpr(**kw)}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>' if text else ""


def inline(text, bold=False, italic=False, size=None, color=None):
    out = ""
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out += inline(part[2:-2], True, italic, size, color)
        elif part.startswith("`") and part.endswith("`"):
            out += run(part[1:-1], bold=bold, italic=italic, code=True, size=size)
        elif part.startswith("[") and re.fullmatch(r"\[[^\]]+\]\([^)]+\)", part):
            out += inline(part[1 : part.index("]")], bold, italic, size, color)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out += inline(part[1:-1], bold, True, size, color)
        else:
            out += run(part, bold=bold, italic=italic, size=size, color=color)
    return out


def plain(text):
    return re.sub(r"\*\*|`|\*(?=\S)", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)).strip()


def P(ppr, runs):
    return parse_xml(f"<w:p {W}><w:pPr>{ppr}</w:pPr>{runs}</w:p>")


def blank():
    return parse_xml(f'<w:p {W}><w:pPr><w:spacing w:after="120"/></w:pPr></w:p>')


def normal(text):
    return P('<w:spacing w:after="120" w:line="288" w:lineRule="auto"/><w:jc w:val="both"/>', inline(text))


def single_box(lines, fill, bar, title=None, keep=False, mar=(120, 200, 120, 200), rows_xml=None):
    bars = (f'<w:top w:val="none" w:sz="0" w:space="0" w:color="FFFFFF"/><w:left w:val="single" w:sz="24" w:space="0" w:color="{bar}"/>'
            '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="FFFFFF"/><w:right w:val="none" w:sz="0" w:space="0" w:color="FFFFFF"/>')
    m = f'<w:top w:w="{mar[0]}" w:type="dxa"/><w:left w:w="{mar[1]}" w:type="dxa"/><w:bottom w:w="{mar[2]}" w:type="dxa"/><w:right w:w="{mar[3]}" w:type="dxa"/>'
    body = ""
    if title:
        body += f'<w:p><w:pPr><w:spacing w:after="60"/></w:pPr>{title}</w:p>'
    body += rows_xml if rows_xml else "".join(
        f'<w:p><w:pPr><w:spacing w:after="60" w:line="276" w:lineRule="auto"/><w:jc w:val="both"/></w:pPr>{inline(l, size=20)}</w:p>' for l in lines)
    tr = "<w:trPr><w:cantSplit/></w:trPr>" if keep else ""
    return parse_xml(f'<w:tbl {W}><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>{TBL_BORDERS}</w:tblBorders>{LOOK}</w:tblPr>'
                     f'<w:tblGrid><w:gridCol w:w="9638"/></w:tblGrid><w:tr>{tr}<w:tc><w:tcPr><w:tcW w:w="9638" w:type="dxa"/>'
                     f'<w:tcBorders>{bars}</w:tcBorders><w:shd w:val="clear" w:color="auto" w:fill="{fill}"/><w:tcMar>{m}</w:tcMar></w:tcPr>{body}</w:tc></w:tr></w:tbl>')


def note(lines):
    t = run("À noter", bold=True, color="006D40", size=20)
    return single_box(lines, "E8F3EC", "006D40", t)


def transition(items):
    t = run("➜  Passage au module suivant", bold=True, color="FF8200", size=20)
    return single_box(["▸  " + i for i in items], "FFF3E6", "FF8200", t)


def code_box(lines):
    rp = dict(code=True, bold=True, color="006D40", size=20)  # code ramène à 18
    x = "".join(f'<w:p><w:pPr><w:spacing w:line="300" w:lineRule="auto"/></w:pPr>{run(l or " ", **rp)}</w:p>' for l in lines)
    return single_box(None, "F3F6F1", "006D40", keep=True, mar=(140, 220, 140, 160), rows_xml=x)


CM = '<w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/>'


def module_table(rows):
    trs = ""
    for k, v in rows:
        val = inline(v, size=19)
        trs += (f'<w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="1700" w:type="dxa"/><w:tcBorders>{BORDER}</w:tcBorders><w:shd w:val="clear" w:color="auto" w:fill="E8F3EC"/><w:tcMar>{CM}</w:tcMar></w:tcPr>'
                f'<w:p><w:pPr><w:keepNext/></w:pPr>{run(k, bold=True, color="006D40", size=19)}</w:p></w:tc>'
                f'<w:tc><w:tcPr><w:tcW w:w="7938" w:type="dxa"/><w:tcBorders>{BORDER}</w:tcBorders><w:tcMar>{CM}</w:tcMar></w:tcPr><w:p><w:pPr><w:keepNext/></w:pPr>{val}</w:p></w:tc></w:tr>')
    return parse_xml(f'<w:tbl {W}><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>{TBL_BORDERS}</w:tblBorders>{LOOK}</w:tblPr>'
                     f'<w:tblGrid><w:gridCol w:w="1700"/><w:gridCol w:w="7938"/></w:tblGrid>{trs}</w:tbl>')


def widths(rows):
    n = len(rows[0])
    w = []
    for c in range(n):
        lens = [len(plain(r[c])) for r in rows if c < len(r)]
        longest = max(max(len(x) for x in plain(r[c]).split()) if c < len(r) and plain(r[c]) else 0 for r in rows)
        w.append(max(math.sqrt(max(lens) + sum(lens) / len(lens)), longest * 0.75, 3))
    tot = 9638
    px = [max(900, int(tot * x / sum(w))) for x in w]
    px[px.index(max(px))] += tot - sum(px)
    return px


def data_table(rows):
    px = widths(rows)
    head = "".join(f'<w:gridCol w:w="{x}"/>' for x in px)
    mar = '<w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/>'
    trs = ""
    for i, r in enumerate(rows):
        tcs = ""
        fill = "006D40" if i == 0 else ("FAFAF5" if i % 2 == 0 else None)
        shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
        for c in range(len(px)):
            cell = r[c] if c < len(r) else ""
            ps = ""
            for piece in re.split(r"<br\s*/?>", cell) or [""]:
                runs = run(plain(piece), bold=True, color="FFFFFF", size=19) if i == 0 else inline(piece.strip(), size=19)
                ps += f'<w:p><w:pPr><w:spacing w:line="264" w:lineRule="auto"/></w:pPr>{runs}</w:p>'
            tcs += f'<w:tc><w:tcPr><w:tcW w:w="{px[c]}" w:type="dxa"/><w:tcBorders>{BORDER}</w:tcBorders>{shd}<w:tcMar>{mar}</w:tcMar><w:vAlign w:val="center"/></w:tcPr>{ps}</w:tc>'
        trp = "<w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>" if i == 0 else "<w:trPr><w:cantSplit/></w:trPr>"
        trs += f"<w:tr>{trp}{tcs}</w:tr>"
    return parse_xml(f'<w:tbl {W}><w:tblPr><w:tblW w:w="9638" w:type="dxa"/><w:tblBorders>{TBL_BORDERS}</w:tblBorders><w:tblLayout w:type="fixed"/>{LOOK}</w:tblPr>'
                     f"<w:tblGrid>{head}</w:tblGrid>{trs}</w:tbl>")


def mermaid(lines):
    labels = {}
    node = r"(\w+)(?:\[\"?([^\]]*?)\"?\])?"
    edges = []
    for l in lines:
        l = l.strip()
        if not l or l.startswith(("flowchart", "graph", "subgraph", "end")):
            continue
        solo = re.fullmatch(node, l)
        if solo:
            if solo.group(2):
                labels[solo.group(1)] = solo.group(2)
            continue
        m = re.match(rf"{node}\s*(-->|-\.->|==>)\s*(?:\|(.*?)\|\s*)?{node}$", l)
        if not m:
            raise ValueError("mermaid: " + l)
        a, al, kind, lab, b, bl = m.groups()
        if al:
            labels[a] = al
        if bl:
            labels[b] = bl
        edges.append((a, b, lab or "—", kind))
    nm = lambda x: labels.get(x, x).replace("\\n", " ").replace("<br/>", " ")
    if all(l == "—" for _, _, l, _ in edges):
        nice = lambda x: re.sub(r"(?<=[a-z])(?=[A-Z])", " ", nm(x)).replace("Postgre SQL", "PostgreSQL").replace("Clam AV", "ClamAV")
        groups = {}
        for a, b, _, _ in edges:
            groups.setdefault(a, []).append(nice(b))
        return "Flux entre les conteneurs", [["Composant", "Échange avec"]] + [[nice(a), ", ".join(v)] for a, v in groups.items()]
    rows = [["De", "Vers", "Passage", "Nature du lien"]]
    rows += [[nm(a), nm(b), l.replace("\\n", " "), "Appui (pointillé)" if k == "-.->" else "Chaîne principale"] for a, b, l, k in edges]
    return "Enchaînement des modules", rows


class Nums:
    def __init__(self, d):
        self.root = d.part.numbering_part.element
        self.nums = {n.get(qn("w:numId")): n for n in self.root.findall(qn("w:num"))}
        abst = {a.get(qn("w:abstractNumId")): a for a in self.root.findall(qn("w:abstractNum"))}
        used = {}
        for el in d.element.body.iter(qn("w:numId")):
            used[el.get(qn("w:val"))] = used.get(el.get(qn("w:val")), 0) + 1
        fmt = lambda n: abst[n.find(qn("w:abstractNumId")).get(qn("w:val"))].find(qn("w:lvl")).find(qn("w:numFmt")).get(qn("w:val"))
        bullets = [k for k, n in self.nums.items() if fmt(n) == "bullet"]
        decimals = [k for k, n in self.nums.items() if fmt(n) == "decimal"]
        self.bullet = max(bullets, key=lambda k: used.get(k, 0))
        self.next = max(int(k) for k in self.nums) + 1
        if decimals:
            self.proto = self.nums[max(decimals, key=lambda k: used.get(k, 0))]
        else:
            aid = max(int(k) for k in abst) + 1
            first = self.root.find(qn("w:num"))
            first.addprevious(parse_xml(
                f'<w:abstractNum {W} w:abstractNumId="{aid}"><w:multiLevelType w:val="hybridMultilevel"/>'
                '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
                '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'))
            self.proto = parse_xml(f'<w:num {W} w:numId="0"><w:abstractNumId w:val="{aid}"/></w:num>')

    def ordered(self, start):
        n = copy.deepcopy(self.proto)
        n.set(qn("w:numId"), str(self.next))
        for o in n.findall(qn("w:lvlOverride")):
            n.remove(o)
        n.append(parse_xml(f'<w:lvlOverride {W} w:ilvl="0"><w:startOverride w:val="{start}"/></w:lvlOverride>'))
        last = self.root.findall(qn("w:num"))[-1]
        last.addnext(n)
        self.next += 1
        return str(n.get(qn("w:numId")))


def list_item(text, num, lvl=0):
    # Case à cocher Markdown (`- [ ]`, `- [x]`) : une case imprimable, à cocher au stylo.
    text = re.sub(r"^\[ \]\s+", "☐ ", text)
    text = re.sub(r"^\[[xX]\]\s+", "☑ ", text)
    return P(f'<w:pStyle w:val="Paragraphedeliste"/><w:numPr><w:ilvl w:val="{lvl}"/><w:numId w:val="{num}"/></w:numPr><w:spacing w:after="60" w:line="276" w:lineRule="auto"/><w:jc w:val="both"/>', inline(text))


def heading(text, style):
    return P(f'<w:pStyle w:val="{style}"/>', run(plain(text)))


def step(n, title):
    x = ('<w:pStyle w:val="Titre1"/><w:pageBreakBefore/><w:pBdr><w:left w:val="single" w:sz="36" w:space="8" w:color="FF8200"/></w:pBdr>'
         '<w:shd w:val="clear" w:color="auto" w:fill="FFF3E6"/>')
    return P(x, run(f"ÉTAPE {n}", color="FF8200") + run(f"  —  {plain(title)}"))


def parse_row(l):
    l = l.strip()
    l = l[1:] if l.startswith("|") else l
    l = l[:-1] if l.endswith("|") else l
    cells, cur, in_code, k = [], "", False, 0
    while k < len(l):
        ch = l[k]
        if ch == "\\" and l[k + 1 : k + 2] == "|":
            cur += "|"
            k += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
        k += 1
    cells.append(cur.strip())
    return cells


LIST = re.compile(r"^(\s*)(?:([-*])|(\d+)[.)])\s+(.*)$")


def build(md, d):
    nums = Nums(d)
    lines = refs(md.replace("\r\n", "\n")).split("\n")
    i = next(k for k, l in enumerate(lines) if l.startswith("## "))
    out = []
    skip = False
    n = len(lines)

    while i < n:
        l = lines[i]
        s = l.strip()
        if s.startswith("## "):
            title = s[3:].strip()
            skip = title.lower() == "sommaire"
            i += 1
            if skip:
                continue
            m = re.match(r"^Étape\s+(\S+)\s+—\s+(.*)$", title)
            out.append(step(m.group(1), m.group(2)) if m else heading(title, "Titre1"))
            continue
        if skip:
            i += 1
            continue
        if not s or re.fullmatch(r"-{3,}", s):
            i += 1
        elif s.startswith("!["):
            m = re.match(r"!\[(.*?)\]\((.*?)\)", s)
            para = d.add_paragraph()
            para.alignment = 1
            para.add_run().add_picture(str(MD / m.group(2)), width=docx.shared.Cm(15.5))
            para._p.getparent().remove(para._p)
            out.append(para._p)
            out.append(P('<w:spacing w:after="200"/><w:jc w:val="center"/>', inline("*" + m.group(1) + "*", size=18)))
            i += 1
        elif s.startswith("### "):
            out.append(heading(s[4:], "Titre2"))
            i += 1
        elif s.startswith("#### "):
            out.append(heading(s[5:], "Titre3"))
            i += 1
        elif s.startswith("```"):
            lang = s[3:].strip()
            i += 1
            buf = []
            while not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            i += 1
            if lang == "mermaid":
                caption, rows = mermaid(buf)
                out.append(P('<w:spacing w:after="80"/>', run(caption, italic=True, color="574235", size=19)))
                out.append(data_table(rows))
            else:
                out.append(code_box(buf))
            out.append(blank())
        elif s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(parse_row(lines[i]))
                i += 1
            rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c or "x") for c in r)]
            out.append(data_table(rows))
            out.append(blank())
        elif s.startswith(">"):
            paras, cur = [], []
            while i < n and lines[i].strip().startswith(">"):
                t = lines[i].strip()[1:].strip()
                i += 1
                if t:
                    cur.append(t)
                elif cur:
                    paras.append(" ".join(cur))
                    cur = []
            if cur:
                paras.append(" ".join(cur))
            out.append(note(paras))
            out.append(blank())
        elif s.startswith("**➜"):
            m = re.match(r"^\*\*➜ Transitions? :\*\*\s*(.*)$", s)
            if not m:
                raise ValueError("transition: " + s)
            items = [m.group(1)] if m.group(1) else []
            i += 1
            while i < n and ((not lines[i].strip() and not items) or LIST.match(lines[i])):
                g = LIST.match(lines[i])
                if g:
                    items.append(g.group(4))
                i += 1
            out.append(transition(items))
            out.append(blank())
        elif s.startswith("**Module :") or s.startswith("**Modules :"):
            rows = []
            m = re.match(r"^\*\*Modules? : (.*?)\*\*\s*(?:·\s*(.*))?$", s) or re.match(r"^\*\*Modules? : (.*?\*\* \(.*\))()$", s.replace("** (", "** (", 1))
            if not m:
                raise ValueError("module: " + s)
            rows.append(("Modules" if s.startswith("**Modules") else "Module", m.group(1).replace("**", "")))
            if m.group(2):
                rows.append(("Adresse", m.group(2)))
            i += 1
            while i < n and lines[i].strip().startswith("**"):
                a = re.match(r"^\*\*(Acteurs?|Publics?) : (.*?)\*\*$", lines[i].strip())
                if not a:
                    break
                rows.append((a.group(1), a.group(2)))
                i += 1
            out.append(module_table(rows))
            out.append(blank())
        elif LIST.match(l):
            ordered = None
            while i < n:
                g = LIST.match(lines[i])
                if g:
                    ind, bul, no, txt = g.groups()
                    lvl = 1 if len(ind) >= 2 else 0
                    i += 1
                    while i < n and lines[i].startswith("  ") and lines[i].strip() and not LIST.match(lines[i]):
                        txt += " " + lines[i].strip()
                        i += 1
                    if lvl:
                        out.append(list_item(txt, nums.bullet, 1))
                    elif no:
                        if ordered is None:
                            ordered = nums.ordered(int(no))
                        out.append(list_item(txt, ordered))
                    else:
                        out.append(list_item(txt, nums.bullet))
                elif not lines[i].strip() and i + 1 < n and re.match(r"^\s+(?:[-*]|\d+[.)])\s", lines[i + 1]):
                    i += 1
                else:
                    break
        else:
            buf = [s]
            i += 1
            while i < n:
                t = lines[i].strip()
                if not t or t.startswith(("#", "|", ">", "```", "**➜")) or LIST.match(lines[i]) or re.fullmatch(r"-{3,}", t):
                    break
                buf.append(t)
                i += 1
            for t in buf:
                out.append(normal(t))
    return out




def set_text(p_el, text):
    """Remplace le texte d'un paragraphe en gardant la mise en forme de son premier segment."""
    ts = list(p_el.iter(qn("w:t")))
    if not ts:
        p_el.append(parse_xml(f'<w:r {W}><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'))
        return
    ts[0].text = text
    ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    for t in ts[1:]:
        r = t.getparent()
        r.getparent().remove(r)


def set_cell_text(cell, text):
    set_text(cell.paragraphs[0]._p, text)
    for p in cell.paragraphs[1:]:
        p._p.getparent().remove(p._p)


def find_table(d, first_row):
    for t in d.tables:
        if [c.text.strip() for c in t.rows[0].cells][: len(first_row)] == first_row:
            return t
    raise ValueError("tableau introuvable : " + repr(first_row))


def generate(code, md_text, version, date_fr, dest):
    mdname, titre, sous_titre, court, objet, lies, diffusion = DOCS[code]
    d = docx.Document(MODELE)
    body = d.element.body
    kids = list(body)
    fh = next(k for k, el in enumerate(kids) if el.tag == qn("w:p") and docx.text.paragraph.Paragraph(el, d).style.name == "Heading 1")
    ref = f"{PRODUIT} / CAD-{code}"

    # --- page de garde ---
    cover = d.tables[0]
    gauche = [
        "MINISTÈRE DU PORTEFEUILLE DE L’ÉTAT", "ET DES ENTREPRISES PUBLIQUES", "————————", "MPEEP",
        "————————", "SYSTÈME INTÉGRÉ DE GESTION", "DES RESSOURCES HUMAINES", "(SIGRH)",
    ]
    cell = cover.rows[0].cells[0]
    for p, txt in zip(cell.paragraphs, gauche):
        set_text(p._p, txt)
    set_text(kids[5], "PLATEFORME SIGRH")
    set_text(kids[7], titre.upper())
    set_text(kids[8], sous_titre)
    set_text(kids[12], MINISTERE)
    set_text(kids[13], "Système Intégré de Gestion des Ressources Humaines")
    statut = "Projet soumis à validation"
    t_cover = d.tables[2]
    for r in t_cover.rows:
        key = r.cells[0].text.strip()
        val = {"Référence": ref, "Version": version, "Statut": statut, "Date": date_fr,
               "Classification": "Diffusion restreinte — usage interne du ministère"}.get(key)
        if val is not None:
            set_cell_text(r.cells[1], val)

    # --- fiche de contrôle ---
    fiche = next(t for t in d.tables if t.rows[0].cells[0].text.strip() == "Référence" and len(t.rows) == 9)
    vals = {
        "Référence": ref, "Intitulé": titre,
        "Projet": "Plateforme SIGRH — état du code au 7 décembre 2026",
        "Version / statut": f"{version} — {statut}", "Date": date_fr,
        "Rédaction": "Équipe de cadrage SIGRH",
        "Approbation": "À désigner par le ministère",
        "Documents liés": lies, "Diffusion": diffusion,
    }
    for r in fiche.rows:
        v = vals.get(r.cells[0].text.strip())
        if v is not None:
            set_cell_text(r.cells[1], v)

    # --- historique des versions ---
    hist = find_table(d, ["Version", "Date", "Objet", "Visa"])
    for c, v in zip(hist.rows[-1].cells, (version, date_fr, "Première version.", "")):
        set_cell_text(c, v)

    # --- objet du document ---
    flat = list(body)
    h_obj = next(el for el in flat if el.tag == qn("w:p") and "".join(t.text or "" for t in el.iter(qn("w:t"))) == "Objet du document")
    p1 = h_obj.getnext()
    p2 = p1.getnext()
    set_text(p1, objet[0])
    set_text(p2, objet[1])

    # --- composition du dossier ---
    comp = find_table(d, ["Référence", "Document"])
    tr_model = copy.deepcopy(comp.rows[1]._tr)
    for r in list(comp.rows)[1:]:
        comp._tbl.remove(r._tr)
    for c, (_, t, *_rest) in DOCS.items():
        tr = copy.deepcopy(tr_model)
        comp._tbl.append(tr)
        row = comp.rows[-1]
        set_cell_text(row.cells[0], f"{PRODUIT} / CAD-{c}")
        set_cell_text(row.cells[1], t)

    # --- logo : celui d'SIGRH remplace celui du modèle ---
    blob = LOGO.read_bytes()
    img = Image.from_blob(blob)
    for blip in body.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        part = d.part.related_parts[rid]
        if len(part.blob) < 400000:  # le plus petit des deux : le logo (l'autre est les armoiries)
            part._blob = blob
            drawing = blip
            while drawing.tag != qn("w:drawing"):
                drawing = drawing.getparent()
            for ext in list(drawing.iter(qn("wp:extent"))) + list(drawing.iter(qn("a:ext"))):
                if ext.get("cx") and ext.get("cy"):
                    cx = int(ext.get("cx"))
                    ext.set("cy", str(int(cx * img.px_height / img.px_width)))

    # --- en-tête et pied de page ---
    for sec in d.sections:
        for f in (sec.header, sec.first_page_header):
            for blip in f._element.iter(qn("a:blip")):
                part = f.part.related_parts[blip.get(qn("r:embed"))]
                part._blob = blob
                drawing = blip
                while drawing.tag != qn("w:drawing"):
                    drawing = drawing.getparent()
                for ext in list(drawing.iter(qn("wp:extent"))) + list(drawing.iter(qn("a:ext"))):
                    if ext.get("cx") and ext.get("cy"):
                        ext.set("cy", str(int(int(ext.get("cx")) * img.px_height / img.px_width)))
        for f in (sec.header, sec.first_page_header):
            runs = [t for t in f._element.iter(qn("w:t"))]
            if len(runs) >= 2:
                runs[0].text = f"   {court}"
                runs[1].text = "Ministère du Portefeuille de l’État — MPEEP"
        for f in (sec.footer, sec.first_page_footer):
            runs = [t for t in f._element.iter(qn("w:t"))]
            if runs and "CAD-" in (runs[0].text or ""):
                runs[0].text = f"{ref} — v{version}"

    # --- propriétés du fichier ---
    cp = d.core_properties
    cp.title = f"{PRODUIT} — {titre}"
    cp.subject = "Dossier de cadrage"
    cp.author = "Équipe de cadrage SIGRH"
    cp.last_modified_by = "Équipe de cadrage SIGRH"
    cp.comments = ""
    cp.keywords = ""

    # --- corps ---
    new = build(md_text, d)
    sect = kids[-1]
    for el in kids[fh:-1]:
        body.remove(el)
    for el in new:
        sect.addprevious(el)
    d.save(dest)


def version_of(t):
    return re.search(r"^Version : (.*)$", t, re.M).group(1).strip()


def date_of(t):
    day = datetime.date.fromisoformat(re.search(r"^Date : (.*)$", t, re.M).group(1).strip())
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def file_name(code):
    import unicodedata
    titre = DOCS[code][1]
    slug = "".join(ch for ch in unicodedata.normalize("NFD", titre) if unicodedata.category(ch) != "Mn")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", slug).strip("-")
    return f"{PRODUIT}-CAD-{code}_{slug}.docx"


if __name__ == "__main__":
    OUT = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for code, spec in DOCS.items():
        t = (MD / spec[0]).read_text(encoding="utf8")
        generate(code, t, version_of(t), date_of(t), OUT / file_name(code))
        print(code, "OK")
