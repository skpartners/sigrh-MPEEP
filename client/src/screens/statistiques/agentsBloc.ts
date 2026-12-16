import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { FeuilleX } from "../../ui/classeurXlsx";
import { champsUtilises, type ConfigTcd, type SourceCatalogue } from "./moteur";

/** Une ligne par agent, avec la valeur de chaque champ demandé (dans l'ordre de `champs`). */
export type AgentLigne = { matricule: string; nom: string; prenoms: string; valeurs: string[] };
export type AgentsReponse = { champs: { code: string; libelle: string }[]; lignes: AgentLigne[]; tronque: boolean };

/** Ce que l'on ajoute à chaque agent pour le reconnaître, du plus utile au moins utile : grade, structure, emploi, naissance et départ statutaire. */
const DETAIL = ["grade", "direction", "emploi", "categorie_statutaire", "sexe", "annee_naissance", "annee_depart_retraite", "service", "sous_direction", "type_agent"];
/** Le serveur refuse plus de huit champs par requête (MAX_CHAMPS) : les champs du bloc passent d'abord, le détail prend la place qui reste. */
const MAX_CHAMPS = 8;

/** Dans une source rattachée à l'agent (absences, formations…), les champs de l'agent portent le préfixe « agent. ». */
function detailDisponible(config: ConfigTcd, source: SourceCatalogue | undefined): string[] {
  const existe = (code: string) => (source ? source.champs.some((champ) => champ.code === code) : config.source === "agents");
  return DETAIL.map((code) => (existe(code) ? code : existe(`agent.${code}`) ? `agent.${code}` : "")).filter(Boolean);
}

function champsDemandes(config: ConfigTcd, source: SourceCatalogue | undefined): string[] {
  const base = [...new Set(champsUtilises(config))];
  const detail = detailDisponible(config, source).filter((code) => !base.includes(code)).slice(0, Math.max(0, MAX_CHAMPS - base.length));
  return [...base, ...detail].sort();
}

/** Les agents d'un bloc : chargés une fois, puis lus par les cellules du tableau et par l'export. */
export function useAgentsBloc(config: ConfigTcd, actif: boolean, source: SourceCatalogue | undefined) {
  const champs = champsDemandes(config, source);
  return useQuery({
    queryKey: ["etat-agents", config.source, champs.join(","), [...config.croisements].sort().join(","), JSON.stringify(config.periodes)],
    enabled: actif,
    staleTime: 60_000,
    queryFn: () => {
      const params = new URLSearchParams({
        source: config.source,
        champs: champs.join(","),
        croisements: [...config.croisements].sort().join(","),
        periodes: JSON.stringify(config.periodes),
      });
      return api<AgentsReponse>(`/api/v1/statistiques/agents/?${params}`);
    },
  });
}

function indexDe(corps: AgentsReponse): Map<string, number> {
  return new Map(corps.champs.map((champ, rang) => [champ.code, rang]));
}

function retenu(ligne: AgentLigne, index: Map<string, number>, config: ConfigTcd): boolean {
  for (const [code, choix] of Object.entries(config.selections)) {
    const rang = index.get(code);
    if (rang === undefined) continue;
    const valeur = ligne.valeurs[rang] ?? "";
    if (choix.inclus && !choix.inclus.includes(valeur)) return false;
    if (choix.exclus?.includes(valeur)) return false;
  }
  return true;
}

function porte(ligne: AgentLigne, index: Map<string, number>, champs: string[], chemin: string[]): boolean {
  return chemin.every((morceau, rang) => {
    const place = index.get(champs[rang]);
    return place !== undefined && ligne.valeurs[place] === morceau;
  });
}

/** Les agents du bloc, une fois chacun, qui répondent aux filtres du bloc. */
export function agentsDuBloc(corps: AgentsReponse, config: ConfigTcd): AgentLigne[] {
  const index = indexDe(corps);
  return corps.lignes.filter((ligne) => retenu(ligne, index, config));
}

/** Les agents d'une cellule : le chemin de la ligne (valeurs des champs de lignes) et celui de la colonne ; vides, ils couvrent tout. */
export function agentsDeCellule(corps: AgentsReponse, config: ConfigTcd, cheminLigne: string[], cheminColonne: string[]): AgentLigne[] {
  const index = indexDe(corps);
  const vus = new Set<string>();
  return corps.lignes.filter((ligne) => {
    if (!retenu(ligne, index, config)) return false;
    if (!porte(ligne, index, config.lignes, cheminLigne)) return false;
    if (!porte(ligne, index, config.colonnes, cheminColonne)) return false;
    if (vus.has(ligne.matricule)) return false;
    vus.add(ligne.matricule);
    return true;
  });
}

/** Feuille « Agents concernés » : chaque agent du bloc, classé selon les lignes du tableau, avec ses informations. */
export function feuilleAgentsBloc(nom: string, corps: AgentsReponse, config: ConfigTcd): FeuilleX {
  return feuilleAgents(nom, corps, config, agentsDuBloc(corps, config));
}

/** Feuille des agents donnés (ceux d'un chiffre du tableau, par exemple), avec leurs informations. */
export function feuilleAgents(nom: string, corps: AgentsReponse, config: ConfigTcd, agents: AgentLigne[]): FeuilleX {
  const index = indexDe(corps);
  const axes = [...config.lignes, ...config.colonnes];
  const codes = [...new Set([...axes, ...corps.champs.map((champ) => champ.code)])].filter((code) => index.has(code));
  const libelle = (code: string) => corps.champs[index.get(code) ?? 0]?.libelle ?? code;
  const valeur = (ligne: AgentLigne, code: string) => ligne.valeurs[index.get(code) ?? 0] ?? "";
  const tries = [...agents].sort((a, b) => {
    for (const code of config.lignes) {
      const ordre = valeur(a, code).localeCompare(valeur(b, code), "fr", { numeric: true });
      if (ordre) return ordre;
    }
    return `${a.nom} ${a.prenoms}`.localeCompare(`${b.nom} ${b.prenoms}`, "fr");
  });
  const entete = { gras: true, couleur: "FFFFFF", fond: "04532A", bordure: "fine" as const, retour: true };
  return {
    nom,
    largeurs: [16, 24, 28, ...codes.map(() => 26)],
    figer: { lignes: 1, colonnes: 3 },
    lignes: [
      { cellules: ["Matricule", "Nom", "Prénoms", ...codes.map(libelle)].map((v) => ({ v, s: entete })) },
      ...tries.map((ligne) => ({
        cellules: [{ v: ligne.matricule }, { v: ligne.nom }, { v: ligne.prenoms }, ...codes.map((code) => ({ v: valeur(ligne, code) }))],
      })),
    ],
  };
}

/** La valeur d'un champ pour un agent de la réponse (chaîne vide si le champ n'a pas été demandé). */
export function champDe(corps: AgentsReponse, ligne: AgentLigne, code: string): string {
  const trouve = corps.champs.findIndex((champ) => champ.code === code);
  const rang = trouve >= 0 ? trouve : corps.champs.findIndex((champ) => champ.code === `agent.${code}`);
  return rang < 0 ? "" : (ligne.valeurs[rang] ?? "");
}
