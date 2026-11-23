import { api, mediaUrl } from "../api/client";
import { srcArmoiries } from "./Logo";

/**
 * Logos de l'en-tête des feuilles Excel. Armoiries et logo sont ronds, côte à côte
 * à gauche du bandeau, et repris dans l'en-tête de page à partir de la deuxième page.
 */

const NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships";
const TAILLE = 640080;
/** Unités de largeur Excel : le bandeau couvre la grille d'un écran large. */
export const LARGEUR_VISIBLE = 300;

export function couvrirLargeurs(largeurs: number[]): number[] {
  const etendues = largeurs.length ? [...largeurs] : [12];
  while (etendues.reduce((somme, valeur) => somme + valeur, 0) < LARGEUR_VISIBLE && etendues.length < 40) etendues.push(12);
  return etendues;
}

export type FichiersClasseur = Record<string, string | Uint8Array>;

type Entete = { octets: Uint8Array; largeur: number; hauteur: number };

export async function poserLogos(fichiers: FichiersClasseur): Promise<void> {
  zoneImpression(fichiers);
  const entete = await charger();
  if (!entete) return;
  fichiers["xl/media/entete.png"] = entete.octets;
  fichiers["xl/drawings/vmlEntete.vml"] = vml(entete.largeur, entete.hauteur);
  fichiers["xl/drawings/_rels/vmlEntete.vml.rels"] = relsImages();
  const feuilles = numeros(fichiers);
  const cx = Math.round((TAILLE * entete.largeur) / entete.hauteur);
  for (const numero of feuilles) {
    const chemin = `xl/worksheets/sheet${numero}.xml`;
    const xml = fichiers[chemin];
    if (typeof xml !== "string" || xml.includes("headerFooter")) continue;
    rattacherDessin(fichiers, numero, xml, ancre(cx));
    fichiers[chemin] = injecter(typeof fichiers[chemin] === "string" ? fichiers[chemin] : xml);
  }
  types(fichiers, feuilles);
}

function numeros(fichiers: FichiersClasseur): number[] {
  return Object.keys(fichiers)
    .map((nom) => /^xl\/worksheets\/sheet(\d+)\.xml$/.exec(nom)?.[1])
    .filter((valeur): valeur is string => Boolean(valeur))
    .map(Number)
    .sort((a, b) => a - b);
}

function derniereColonne(xml: string): number {
  const lettres = /<mergeCell ref="A1:([A-Z]+)1"/.exec(xml)?.[1];
  if (!lettres) return 0;
  return Math.max(0, indiceColonne(lettres) - 1);
}

function indiceColonne(lettres: string): number {
  return [...lettres].reduce((indice, caractere) => indice * 26 + caractere.charCodeAt(0) - 64, 0);
}

function lettreColonne(indice: number): string {
  let nom = "";
  let reste = indice;
  while (reste) {
    const modulo = (reste - 1) % 26;
    nom = String.fromCharCode(65 + modulo) + nom;
    reste = Math.floor((reste - 1) / 26);
  }
  return nom;
}

function zoneImpression(fichiers: FichiersClasseur): void {
  const classeur = fichiers["xl/workbook.xml"];
  if (typeof classeur !== "string" || classeur.includes("_xlnm.Print_Area")) return;
  const noms = [...classeur.matchAll(/<sheet name="([^"]*)"/g)].map((correspondance) => correspondance[1]);
  const zones = noms.flatMap((nom, index) => {
    const xml = fichiers[`xl/worksheets/sheet${index + 1}.xml`];
    if (typeof xml !== "string") return [];
    const formule = formuleZone(xml, nom, fichiers, index + 1);
    return formule ? [`<definedName name="_xlnm.Print_Area" localSheetId="${index}">${formule.replace(/&/g, "&amp;")}</definedName>`] : [];
  });
  if (zones.length) fichiers["xl/workbook.xml"] = classeur.replace("</workbook>", `<definedNames>${zones.join("")}</definedNames></workbook>`);
}

function formuleZone(xml: string, nom: string, fichiers: FichiersClasseur, numero: number): string | null {
  const bandeau = derniereColonne(xml) + 1;
  const contenu = Math.max(colonneContenu(xml), colonneGraphique(fichiers, numero));
  if (contenu < 1 || bandeau <= contenu) return null;
  const lignes = [...xml.matchAll(/<row r="(\d+)"/g)].map((correspondance) => Number(correspondance[1]));
  const derniere = Math.max(1, ...lignes, ligneGraphique(fichiers, numero));
  const titre = nom.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/'/g, "''");
  return `'${titre}'!$A$1:$${lettreColonne(contenu)}$${derniere}`;
}

function colonneContenu(xml: string): number {
  const filtre = /autoFilter ref="[^"]*:([A-Z]+)\d+"/.exec(xml);
  let colonne = filtre ? indiceColonne(filtre[1]) : 0;
  for (const correspondance of xml.matchAll(/<c r="([A-Z]+)(\d+)"/g)) {
    if (Number(correspondance[2]) >= 5) colonne = Math.max(colonne, indiceColonne(correspondance[1]));
  }
  return colonne;
}

function dessinFeuille(fichiers: FichiersClasseur, numero: number): string {
  const rels = fichiers[`xl/worksheets/_rels/sheet${numero}.xml.rels`];
  if (typeof rels !== "string") return "";
  const cible = /Type="[^"]*\/drawing" Target="([^"]+)"/.exec(rels);
  if (!cible) return "";
  const dessin = fichiers[`xl/${cible[1].replace(/^\.\.\//, "")}`];
  return typeof dessin === "string" ? dessin : "";
}

function colonneGraphique(fichiers: FichiersClasseur, numero: number): number {
  const colonnes = [...dessinFeuille(fichiers, numero).matchAll(/<xdr:to><xdr:col>(\d+)<\/xdr:col>/g)].map((correspondance) => Number(correspondance[1]));
  return Math.max(-1, ...colonnes) + 1;
}

function ligneGraphique(fichiers: FichiersClasseur, numero: number): number {
  const lignes = [...dessinFeuille(fichiers, numero).matchAll(/<xdr:to><xdr:col>\d+<\/xdr:col><xdr:colOff>\d+<\/xdr:colOff><xdr:row>(\d+)<\/xdr:row>/g)]
    .map((correspondance) => Number(correspondance[1]));
  return Math.max(0, ...lignes) + 1;
}

function rattacherDessin(fichiers: FichiersClasseur, numero: number, xml: string, ancres: string): void {
  const relsFeuille = `xl/worksheets/_rels/sheet${numero}.xml.rels`;
  const existant = fichiers[relsFeuille];
  const deja = typeof existant === "string" ? /Type="[^"]*\/drawing" Target="([^"]+)"/.exec(existant) : null;
  if (deja) {
    const cible = deja[1].replace(/^\.\.\//, "xl/");
    const dessin = fichiers[cible];
    if (typeof dessin === "string" && dessin.includes("</xdr:wsDr>")) {
      fichiers[cible] = dessin.replace("</xdr:wsDr>", `${ancres}</xdr:wsDr>`);
    }
    const relsDessin = cible.replace("xl/drawings/", "xl/drawings/_rels/") + ".rels";
    const liens = fichiers[relsDessin];
    if (typeof liens === "string" && !liens.includes('Id="rIdLogo"')) {
      fichiers[relsDessin] = liens.replace("</Relationships>", `${relationsImages()}</Relationships>`);
    }
  } else {
    fichiers[`xl/drawings/entete${numero}.xml`] = (
      `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>` +
      `<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" ` +
      `xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="${NS_REL}">${ancres}</xdr:wsDr>`
    );
    fichiers[`xl/drawings/_rels/entete${numero}.xml.rels`] = relsImages();
  }
  const ajout = (
    (deja ? "" : `<Relationship Id="rIdDessin" Type="${NS_REL}/drawing" Target="../drawings/entete${numero}.xml"/>`) +
    `<Relationship Id="rIdHF" Type="${NS_REL}/vmlDrawing" Target="../drawings/vmlEntete.vml"/>`
  );
  if (typeof existant === "string") {
    fichiers[relsFeuille] = existant.includes('Id="rIdHF"') ? existant : existant.replace("</Relationships>", `${ajout}</Relationships>`);
  } else {
    fichiers[relsFeuille] = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="${NS_PKG}">${ajout}</Relationships>`;
  }
  void xml;
}

function injecter(xml: string): string {
  if (!xml.includes("xmlns:r=")) {
    xml = xml.replace("<worksheet ", '<worksheet xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ');
  }
  xml = xml.replace(
    /<pageMargins[^>]*\/>/,
    '<pageMargins left="0.5" right="0.5" top="1" bottom="0.6" header="0.3" footer="0.3"/>',
  );
  const entete =
    '<headerFooter differentFirst="1">' +
    "<oddHeader>&amp;L&amp;G</oddHeader><firstHeader></firstHeader></headerFooter>";
  const bas = '<legacyDrawingHF r:id="rIdHF"/>';
  const dessin = xml.match(/<drawing [^>]*\/>/);
  if (dessin) return xml.replace(dessin[0], `${entete}${dessin[0]}${bas}`);
  return xml.replace("</worksheet>", `${entete}<drawing r:id="rIdDessin"/>${bas}</worksheet>`);
}

function ancre(cx: number): string {
  return (
    `<xdr:oneCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>70000</xdr:colOff>` +
    `<xdr:row>0</xdr:row><xdr:rowOff>40000</xdr:rowOff></xdr:from><xdr:ext cx="${cx}" cy="${TAILLE}"/>` +
    `<xdr:pic><xdr:nvPicPr><xdr:cNvPr id="80" name="Emblemes"/>` +
    `<xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr><xdr:blipFill>` +
    `<a:blip r:embed="rIdLogo"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:xfrm>` +
    `<a:off x="0" y="0"/><a:ext cx="${cx}" cy="${TAILLE}"/></a:xfrm>` +
    `<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic><xdr:clientData/></xdr:oneCellAnchor>`
  );
}

function relsImages(): string {
  return (
    `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>` +
    `<Relationships xmlns="${NS_PKG}">${relationsImages()}</Relationships>`
  );
}

function relationsImages(): string {
  return (
    `<Relationship Id="rIdLogo" Type="${NS_REL}/image" Target="../media/entete.png"/>`
  );
}

function vml(largeur: number, hauteur: number): string {
  const largeurPt = Math.max(42, Math.round((42 * largeur) / hauteur));
  return (
    `<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel">` +
    `<o:shapelayout v:ext="edit"><o:idmap v:ext="edit" data="1"/></o:shapelayout>` +
    `<v:shapetype id="_x0000_t75" coordsize="21600,21600" o:spt="75" o:preferrelative="t" path="m@4@5l@4@11@9@11@9@5xe" filled="f" stroked="f">` +
    `<v:stroke joinstyle="miter"/><v:formulas>` +
    `<v:f eqn="if lineDrawn pixelLineWidth 0"/><v:f eqn="sum @0 1 0"/><v:f eqn="sum 0 0 @1"/><v:f eqn="prod @2 1 2"/>` +
    `<v:f eqn="prod @3 21600 pixelWidth"/><v:f eqn="prod @3 21600 pixelHeight"/><v:f eqn="sum @0 0 1"/><v:f eqn="prod @6 1 2"/>` +
    `<v:f eqn="prod @7 21600 pixelWidth"/><v:f eqn="sum @8 21600 0"/><v:f eqn="prod @7 21600 pixelHeight"/><v:f eqn="sum @10 21600 0"/>` +
    `</v:formulas><v:path o:extrusionok="f" gradientshapeok="t" o:connecttype="rect"/>` +
    `<o:lock v:ext="edit" aspectratio="t"/></v:shapetype>` +
    `<v:shape id="LH" o:spid="_x0000_s1025" type="#_x0000_t75" style="position:absolute;margin-left:0;margin-top:0;width:${largeurPt}pt;height:42pt;z-index:1">` +
    `<v:imagedata o:relid="rIdLogo" o:title="Emblèmes"/><o:lock v:ext="edit" rotation="t"/></v:shape></xml>`
  );
}

function types(fichiers: FichiersClasseur, feuilles: number[]): void {
  const contenu = fichiers["[Content_Types].xml"];
  if (typeof contenu !== "string") return;
  let typesXml = contenu;
  if (!typesXml.includes('Extension="png"')) {
    typesXml = typesXml.replace(
      '<Default Extension="rels"',
      '<Default Extension="png" ContentType="image/png"/>' +
        '<Default Extension="vml" ContentType="application/vnd.openxmlformats-officedocument.vmlDrawing"/>' +
        '<Default Extension="rels"',
    );
  }
  for (const numero of feuilles) {
    const partie = `/xl/drawings/entete${numero}.xml`;
    if (fichiers[`xl/drawings/entete${numero}.xml`] && !typesXml.includes(partie)) {
      typesXml = typesXml.replace(
        "</Types>",
        `<Override PartName="${partie}" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>`,
      );
    }
  }
  fichiers["[Content_Types].xml"] = typesXml;
}

async function charger(): Promise<Entete | null> {
  const armoiries = await image(srcArmoiries());
  if (!armoiries) return null;
  const sceaux = [armoiries];
  try {
    const identite = await api<{ logo_url: string }>("/api/v1/public/identite/");
    if (identite.logo_url) {
      const structure = await image(mediaUrl(identite.logo_url));
      if (structure) sceaux.push(structure);
    }
  } catch {
    /* les armoiries seules restent l'en-tête */
  }
  return composer(sceaux);
}

async function image(url: string): Promise<ImageBitmap | null> {
  try {
    const reponse = await fetch(url);
    if (!reponse.ok) return null;
    return await createImageBitmap(await reponse.blob());
  } catch {
    return null;
  }
}

const COTE = 240;
const ECART = 28;

async function composer(sceaux: ImageBitmap[]): Promise<Entete | null> {
  const largeur = sceaux.length * COTE + Math.max(0, sceaux.length - 1) * ECART;
  const canvas = document.createElement("canvas");
  canvas.width = largeur;
  canvas.height = COTE;
  const contexte = canvas.getContext("2d");
  if (!contexte) return null;
  sceaux.forEach((sceau, index) => dessinerSceau(contexte, sceau, index * (COTE + ECART)));
  const blob = await new Promise<Blob | null>((resoudre) => canvas.toBlob(resoudre, "image/png"));
  sceaux.forEach((sceau) => sceau.close());
  return blob ? { octets: new Uint8Array(await blob.arrayBuffer()), largeur, hauteur: COTE } : null;
}

function dessinerSceau(contexte: CanvasRenderingContext2D, image: ImageBitmap, x: number): void {
  contexte.save();
  contexte.beginPath();
  contexte.arc(x + COTE / 2, COTE / 2, COTE / 2 - 1, 0, Math.PI * 2);
  contexte.clip();
  contexte.fillStyle = "#ffffff";
  contexte.fillRect(x, 0, COTE, COTE);
  const boite = COTE * 0.76;
  const ratio = Math.min(boite / image.width, boite / image.height);
  const largeur = image.width * ratio;
  const hauteur = image.height * ratio;
  contexte.drawImage(image, x + (COTE - largeur) / 2, (COTE - hauteur) / 2, largeur, hauteur);
  contexte.restore();
}
