import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import {
  POINTS,
  aStructure,
  dateLongue,
  designation,
  directionAgent,
  enCasseEmploi,
  enServiceA,
  fonctionSignataire,
  complete,
  date,
  iso,
  nombre,
  sansAnnee,
  veille,
  nomSignataire,
  ou,
  type AgentDocument,
  type Paragraphe,
  type Signataire,
} from "./DocumentOfficiel";

/*
 * Modèles de documents rédigés dans l'application : un texte riche où des champs {{nom}}, {{matricule}}… sont remplacés par
 * les informations du dossier au moment du document. Le serveur assainit le texte ; le client le refait avant de l'afficher.
 */

export type ContenuModele = {
  titre: string;
  taille_titre: number;
  avec_numero: boolean;
  titre_ampliations: string;
  ampliations: string[];
  corps: string;
};

export type ChampModele = { code: string; libelle: string; exemple: string };

export type ModelesPublies = Record<string, ContenuModele & { version: number }>;

/** Les modèles publiés : ce sont eux qui font foi pour les demandes des actes concernés. */
export function useModelesPublies(): ModelesPublies {
  const requete = useQuery({ queryKey: ["modeles-publies"], queryFn: () => api<ModelesPublies>("/api/v1/modeles-documents/publies/"), staleTime: 30_000 });
  return requete.data ?? {};
}

/** Variantes du certificat de cessation de service : un modèle rédigé par variante. */
export const CERTIFICATS_CESSATION: { code: string; modele: string; libelle: string; detail: string }[] = [
  { code: "certificat-cessation-annuel", modele: "annuel", libelle: "Congé annuel", detail: "Congé pris en une seule période" },
  { code: "certificat-cessation-tranche", modele: "tranche", libelle: "Congé annuel par tranche", detail: "Première ou dernière tranche du congé annuel" },
  { code: "certificat-cessation-maternite", modele: "maternite", libelle: "Congé de maternité", detail: "Durée en semaines" },
  { code: "certificat-cessation-paternite", modele: "paternite", libelle: "Congé de paternité", detail: "Durée en jours" },
  { code: "certificat-cessation-autre", modele: "autre", libelle: "Autres congés", detail: "Congés sans exemplaire propre (maladie, parental…)" },
];

// Horaires de service du ministère, tels qu'ils figurent sur les exemplaires.
export const HEURE_CESSATION = "16 heures 30 minutes";
export const HEURE_REPRISE = "07 heures 30 minutes";

/** Ce que le certificat de cessation retient du congé demandé. */
export type CongeChamps = { jours: number; exercice?: number | null; rang: number; periodes: number; libelle?: string };

export type EntreeChamps = { agent: AgentDocument; debut: string; fin: string; signataire: Signataire | null; conge?: CongeChamps };

/** Champs du certificat de cessation : dates du congé, durée, exercice, tranche. */
function champsConge(debut: string, fin: string, conge: CongeChamps | undefined, feminin: boolean): Record<string, string> {
  const dates = Boolean(debut && fin && fin > debut);
  const jours = conge?.jours ?? 0;
  const semaines = dates ? Math.round((date(fin).getTime() - date(debut).getTime()) / 86_400_000 / 7) : 0;
  const passe = dates && iso(new Date()) > veille(debut);
  return {
    conge: ou(conge?.libelle ?? "congé").toLowerCase(),
    jours: dates && jours > 0 ? String(jours) : POINTS,
    jours_lettres: dates && jours > 0 ? nombre(jours) : POINTS,
    semaines: semaines > 0 ? nombre(semaines) : POINTS,
    // Un congé pris en N est dû au titre de N-1, ou d'un exercice plus ancien quand il a été reporté : jamais de N.
    exercice: conge?.exercice ? String(conge.exercice) : debut ? String(Number(debut.slice(0, 4)) - 1) : POINTS,
    tranche: conge && conge.rang >= conge.periodes - 1 ? "dernière" : "première",
    du: debut ? sansAnnee(debut) : POINTS,
    dernier_jour: dates ? complete(veille(fin)) : POINTS,
    cessation: dates ? complete(veille(debut)) : POINTS,
    heure_cessation: HEURE_CESSATION,
    reprise: dates ? complete(fin) : POINTS,
    heure_reprise: HEURE_REPRISE,
    a_cesse: passe ? "a cessé" : "cessera",
    l_interesse: feminin ? "l'intéressée" : "l'intéressé",
  };
}

function moisEntre(debut: string, fin: string): number {
  return Math.max(Math.round((date(fin).getTime() - date(debut).getTime()) / 86_400_000 / 30.4375), 0);
}

/** Valeur de chaque champ pour cet agent et cette demande ; des pointillés quand l'information manque. */
export function valeursChamps({ agent, debut, fin, signataire, conge }: EntreeChamps): Record<string, string> {
  const { civilite, feminin, nom } = designation(agent);
  const direction = directionAgent(agent);
  const depuisBrut = agent.situation_saisie.prise_service_ministere || agent.prise_service;
  const mois = debut && fin && fin > debut ? moisEntre(debut, fin) : 0;
  return {
    civilite,
    nom,
    matricule: ou(agent.matricule),
    emploi: ou(enCasseEmploi(agent.situation_saisie.emploi || agent.grade)),
    direction: ou(direction),
    en_service_a: enServiceA(direction),
    a_la_direction: aStructure(direction),
    depuis: /^\d{4}-\d{2}-\d{2}$/.test(depuisBrut ?? "") ? dateLongue(depuisBrut) : POINTS,
    debut: debut ? dateLongue(debut) : POINTS,
    fin: fin ? dateLongue(fin) : POINTS,
    duree_mois: mois > 0 ? nombre(mois) : POINTS,
    present: feminin ? "présente" : "présent",
    interesse: feminin ? "Intéressée" : "Intéressé",
    signataire: nomSignataire(signataire),
    fonction_signataire: fonctionSignataire(signataire),
    ...champsConge(debut, fin, conge, feminin),
  };
}

const BALISES = new Set(["P", "BR", "STRONG", "EM", "U", "UL", "OL", "LI"]);
const ALIAS: Record<string, string> = { B: "STRONG", I: "EM", DIV: "P" };
const ALIGNEMENTS = new Set(["left", "center", "right", "justify"]);

function echapper(texte: string): string {
  return texte.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function assainirNoeud(noeud: Node): string {
  if (noeud.nodeType === Node.TEXT_NODE) return echapper(noeud.textContent ?? "");
  if (noeud.nodeType !== Node.ELEMENT_NODE) return "";
  const element = noeud as HTMLElement;
  const nom = ALIAS[element.tagName] ?? element.tagName;
  if (element.tagName === "SCRIPT" || element.tagName === "STYLE") return "";
  const contenu = Array.from(element.childNodes).map(assainirNoeud).join("");
  if (!BALISES.has(nom)) return contenu;
  if (nom === "BR") return "<br>";
  const balise = nom.toLowerCase();
  const alignement = element.style?.textAlign;
  const style = (nom === "P" || nom === "LI") && alignement && ALIGNEMENTS.has(alignement) ? ` style="text-align:${alignement}"` : "";
  return `<${balise}${style}>${contenu}</${balise}>`;
}

/** Texte riche réduit à la mise en forme permise (gras, italique, souligné, listes, alignement). */
export function assainirCorps(html: string): string {
  const racine = new DOMParser().parseFromString(`<body>${html}</body>`, "text/html").body;
  return Array.from(racine.childNodes).map(assainirNoeud).join("");
}

/** Paragraphes de la feuille officielle : chaque bloc du texte, champs remplacés (en gras comme sur les exemplaires). */
export function paragraphesModele(corps: string, valeurs: Record<string, string>): Paragraphe[] {
  const propre = assainirCorps(corps);
  const racine = new DOMParser().parseFromString(`<body>${propre}</body>`, "text/html").body;
  const blocs: string[] = [];
  let courant = "";
  for (const noeud of Array.from(racine.childNodes)) {
    const balise = noeud.nodeType === Node.ELEMENT_NODE ? (noeud as HTMLElement).tagName : "";
    if (balise === "P" || balise === "UL" || balise === "OL") {
      if (courant.trim()) blocs.push(`<p>${courant}</p>`);
      courant = "";
      blocs.push((noeud as HTMLElement).outerHTML);
    } else {
      courant += noeud.nodeType === Node.ELEMENT_NODE ? (noeud as HTMLElement).outerHTML : echapper(noeud.textContent ?? "");
    }
  }
  if (courant.trim()) blocs.push(`<p>${courant}</p>`);
  return blocs.map((bloc) => ({
    morceaux: [],
    html: bloc.replace(/\{\{\s*([a-z_]+)\s*\}\}/g, (_tout, code: string) => `<strong>${echapper(valeurs[code] ?? POINTS)}</strong>`),
  }));
}
