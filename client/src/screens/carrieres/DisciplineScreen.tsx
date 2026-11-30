import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Fragment, useEffect, useMemo, useState, type CSSProperties } from "react";
import { ApiError, api, mediaUrl, telecharger } from "../../api/client";
import type { AgentBrief, EntiteTutelle } from "../../api/types";
import { ouvreAuClic } from "../../ui/clicLigne";
import { useFeedback } from "../../ui/Feedback";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";
import { Skeleton } from "../../ui/Motion";
import { AppChrome } from "../AppChrome";
import { Icone } from "../../ui/Icone";
import { Select } from "../../ui/Select";

type Avis = "instruction" | "recevable" | "attente_reponse" | "visa_rapporteur" | "delibere" | "sanction" | "classee";
type Procedure = {
  id: number;
  reference: string;
  agent: AgentBrief & { fonction: string };
  saisine: string;
  echeance: string;
  jours_restants: number;
  grief: string;
  description: string;
  degre: number;
  rapporteur: string;
  stade: string;
  stade_detail: string;
  avis: Avis;
  avis_libelle: string;
  phase: string;
  phase_libelle: string;
  decision: string;
  sanction_nature: string;
  sanction_libelle: string;
  date_decision: string;
  executee_le: string;
  /** Durée de la sanction, dans l'unité choisie. */
  duree_jours: number | null;
  duree_unite: "jours" | "mois" | "annees";
  reintegre_le: string;
  /** Exclusion temporaire en cours : réintégration manuelle possible, ou automatique à la date de reprise. */
  exclusion_en_cours: boolean;
  reprise_le: string;
  jours_avant_reprise: number | null;
  arrete_url: string;
  arrete_nom: string;
};
type Teinte = "primary" | "secondary" | "error";
type DegreEchelle = {
  degre: number; rang: string; teinte: Teinte; autorite: string; intitule: string;
  description: string; pied: string; pied_valeur: string; option: string;
};
type Registre = {
  exercice: number;
  regles: { delai_jours: number; effacement_ans: number; horizon_jours: number };
  entete: { fil?: string[]; titre?: string; chapeau?: string };
  echelle: { titre?: string; reference?: string; principe?: string; degres?: DegreEchelle[] };
  registre_texte: { titre?: string; texte?: string };
  calendrier: { titre?: string; texte?: string };
  amnistie: { titre?: string; sous_titre?: string; regle?: string; texte?: string; mention?: string; vide?: string };
  indicateurs: { instruction: number; dans_les_delais: number; sanctions_premier_degre: number; avertissements: number; blames: number; sessions: number; second_degre: number; decisions: number; decisions_premier_degre: number; decisions_second_degre: number; non_lieu: number };
  regularite: { taux?: number; detail?: string; controle?: string; visa?: string };
  procedures: Procedure[];
  etats_session: { code: string; libelle: string }[];
  phases: { code: string; libelle: string }[];
  avis_possibles: { code: string; libelle: string }[];
  natures_sanction: { code: string; libelle: string; degre: number }[];
  sessions: { code: string; intitule: string; date: string; etat: "convoquee" | "a_confirmer" | "tenue"; etat_libelle: string; ordre_du_jour: string; description: string; composition: string[]; lieu: string }[];
  effacements: { agent: AgentBrief; nature: string; annee: number; le: string }[];
  agents: { matricule: string; nom_complet: string; organisme_sigle: string }[];
};

const ROUTE = "/api/v1/carrieres/discipline/";
const PAR_PAGE = 4;
const ICONE_AVIS: Record<Avis, string> = {
  instruction: "hourglass_empty",
  recevable: "verified",
  attente_reponse: "hourglass_top",
  visa_rapporteur: "done",
  delibere: "pending",
  sanction: "gavel",
  classee: "folder_off",
};
const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

function jourLocal(): string {
  const quand = new Date();
  return `${quand.getFullYear()}-${String(quand.getMonth() + 1).padStart(2, "0")}-${String(quand.getDate()).padStart(2, "0")}`;
}

function dateCourte(iso: string): string {
  const [annee, mois, jour] = iso.slice(0, 10).split("-").map(Number);
  return `${String(jour).padStart(2, "0")} ${MOIS[mois - 1]} ${annee}`;
}

function deuxChiffres(valeur: number | undefined): string {
  return valeur === undefined ? "—" : String(valeur).padStart(2, "0");
}

function enfantsDe(structures: EntiteTutelle[], parent: string): EntiteTutelle[] {
  return structures
    .filter((item) => (item.parent || "") === parent)
    .sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
}

/** Noms de la structure choisie et de toutes celles qu'elle contient. */
function nomsSous(structures: EntiteTutelle[], code: string): string[] {
  const parCode = new Map(structures.map((item) => [item.code, item]));
  const noms: string[] = [];
  const vus = new Set<string>();
  const pile = [code];
  while (pile.length > 0) {
    const courant = pile.pop();
    if (!courant || vus.has(courant)) continue;
    vus.add(courant);
    const item = parCode.get(courant);
    if (item) noms.push(item.nom);
    for (const enfant of enfantsDe(structures, courant)) pile.push(enfant.code);
  }
  return noms;
}

function cheminVers(structures: EntiteTutelle[], code: string): string[] {
  const parCode = new Map(structures.map((item) => [item.code, item]));
  const suite: string[] = [];
  let courant = parCode.get(code);
  while (courant) {
    suite.unshift(courant.code);
    courant = courant.parent ? parCode.get(courant.parent) : undefined;
  }
  return suite;
}

function libelleNiveau(options: EntiteTutelle[]): string {
  const libelles = [...new Set(options.flatMap((item) => (item.niveau_libelle ? [item.niveau_libelle] : [])))];
  return libelles.length === 1 ? libelles[0] : "Structure";
}

/** Un niveau de l'organigramme par liste : le choix ouvre le niveau suivant. */
function FiltreHierarchie({ structures, valeur, onChange }: { structures: EntiteTutelle[]; valeur: string; onChange: (code: string) => void }) {
  const racines = enfantsDe(structures, "");
  const ancre = racines.length === 1 ? racines[0].code : "";
  const chemin = (ancre ? cheminVers(structures, valeur).filter((code) => code !== ancre) : cheminVers(structures, valeur));
  const etages: { parent: string; options: EntiteTutelle[]; choix: string }[] = [];
  let parent = ancre;
  for (let index = 0; ; index += 1) {
    const options = enfantsDe(structures, parent);
    if (options.length === 0) break;
    const choix = chemin[index] ?? "";
    etages.push({ parent: parent || "racine", options, choix });
    if (!choix) break;
    parent = choix;
  }
  if (etages.length === 0) {
    return (
      <Select aria-label="Filtrer par structure" className="pl-9 pr-8 py-2 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded focus:outline-none min-w-56" value="">
        <option value="">Toutes les structures</option>
      </Select>
    );
  }
  return (
    <div className="flex flex-wrap items-end gap-2">
      {etages.map((etage, index) => {
        const libelle = libelleNiveau(etage.options);
        return (
          <Fragment key={etage.parent}>
            {index > 0 ? <Icone nom="chevron_right" className="mb-2.5 text-on-surface-variant text-base" /> : null}
            <label className="flex flex-col gap-1 min-w-52">
              <span className="px-1 font-label-sm text-label-sm text-on-surface-variant">{libelle}</span>
              <span className="relative block w-full">
                {index === 0 ? <Icone nom="filter_list" className="absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-base pointer-events-none" /> : null}
                <Select
                  recherche
                  aria-label={libelle}
                  className={`${index === 0 ? "pl-9" : "pl-3"} pr-8 py-2 w-full bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded focus:outline-none focus:bg-surface-container`}
                  value={etage.choix}
                  onChange={(event) => {
                    const code = event.target.value;
                    const suite = code ? [...chemin.slice(0, index), code] : chemin.slice(0, index);
                    onChange(suite.at(-1) ?? "");
                  }}
                >
                  <option value="">{index === 0 ? "Toutes les structures" : "Toutes"}</option>
                  {etage.options.map((item) => (
                    <option key={item.code} value={item.code}>{item.nom}</option>
                  ))}
                </Select>
              </span>
            </label>
          </Fragment>
        );
      })}
    </div>
  );
}

/** Procédures disciplinaires : registre, commission paritaire et effacement des sanctions. */
export function DisciplineScreen() {
  const registre = useQuery({ queryKey: ["carrieres-discipline"], queryFn: () => api<Registre>(ROUTE) });
  const annuaire = useQuery({ queryKey: ["structures"], queryFn: () => api<{ structures: EntiteTutelle[] }>("/api/v1/structures/") });
  const [entite, setEntite] = useState("");
  const [degre, setDegre] = useState("");
  const [page, setPage] = useState(1);
  const [saisie, setSaisie] = useState(false);
  const [dossier, setDossier] = useState<Procedure | null>(null);
  const [edition, setEdition] = useState<Procedure | null>(null);
  const donnees = registre.data;
  const indicateurs = donnees?.indicateurs;
  const procedures = donnees?.procedures ?? [];
  const structures = annuaire.data?.structures ?? [];
  const nomsStructure = useMemo(() => (entite ? nomsSous(structures, entite) : []), [structures, entite]);
  const filtrees = useMemo(
    () => procedures.filter((item) => {
      const memeStructure = !entite || nomsStructure.some((nom) => item.agent.structure.localeCompare(nom, "fr", { sensitivity: "accent" }) === 0);
      return memeStructure && (!degre || (degre === "1" ? item.degre === 1 : item.degre >= 2));
    }),
    [procedures, entite, nomsStructure, degre],
  );
  const pages = Math.max(1, Math.ceil(filtrees.length / PAR_PAGE));
  const pageCourante = Math.min(page, pages);
  const visibles = filtrees.slice((pageCourante - 1) * PAR_PAGE, pageCourante * PAR_PAGE);
  return (
    <AppChrome>
      <div className="flex flex-col w-full">
        <div className="px-6 lg:px-8 py-6 space-y-8 mx-auto w-full">
          <section className="bg-surface-container-lowest p-6 rounded-xl relative overflow-hidden flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 motion-rise">
            <div className="space-y-1.5">
              <nav className="flex flex-wrap items-center gap-2 font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">
                {(donnees?.entete.fil ?? []).map((etape, index, fil) => (
                  <Fragment key={etape}>
                    {index > 0 ? <Icone nom="chevron_right" className="text-xs" /> : null}
                    <span className={index === fil.length - 1 ? "text-primary font-bold" : undefined}>{etape}</span>
                  </Fragment>
                ))}
              </nav>
              <div className="flex flex-wrap items-baseline gap-3">
                <h1 className="font-headline-lg text-headline-lg text-on-surface tracking-tight">{donnees?.entete.titre}</h1>
                {donnees?.exercice ? (
                  <span className="px-2.5 py-0.5 rounded bg-primary-container text-on-primary-container font-label-sm text-label-sm uppercase font-semibold tracking-wider">
                    Exercice {donnees.exercice}
                  </span>
                ) : null}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <button className="inline-flex items-center gap-2 px-3 py-1.5 rounded bg-primary text-on-primary font-label-md text-label-md font-semibold hover:bg-primary-container transition-colors" type="button" onClick={() => setSaisie(true)}>
                <Icone nom="create_new_folder" className="text-lg" />
                <span>Ouvrir une procédure</span>
              </button>
            </div>
          </section>
          {/* Indicateurs */}
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
            <Indicateur index={0} titre="Dossiers en instruction" icone="pending_actions" liseret="bg-secondary-container" teinte="text-secondary" valeur={deuxChiffres(indicateurs?.instruction)} />
            <div className="lg:col-span-3 bg-surface-container-lowest p-5 rounded-xl shadow-sm relative overflow-hidden motion-card-appear" style={{ "--delay": "80ms" } as CSSProperties}>
              <div className="absolute top-0 left-0 w-1.5 h-full bg-primary" />
              <div className="flex items-start justify-between gap-2">
                <span className="font-label-md text-label-md text-on-surface-variant uppercase tracking-wider font-semibold">Décisions disciplinaires ({donnees?.exercice ?? ""})</span>
                <span className="w-8 h-8 rounded bg-surface-container-low flex items-center justify-center shrink-0 text-primary"><Icone nom="gavel" className="text-lg" /></span>
              </div>
              <div className="mt-3 flex flex-wrap items-end gap-x-8 gap-y-3">
                <span className="font-code-num text-3xl font-bold text-on-surface">{deuxChiffres(indicateurs?.decisions)}</span>
                <dl className="flex flex-wrap gap-3">
                  {([
                    ["1er degré", indicateurs?.decisions_premier_degre, "bg-secondary-fixed text-on-secondary-fixed"],
                    ["2nd degré", indicateurs?.decisions_second_degre, "bg-error-container text-on-error-container"],
                    ["Non-lieu", indicateurs?.non_lieu, "bg-surface-container text-on-surface-variant"],
                  ] as const).map(([libelle, valeur, ton]) => (
                    <div key={libelle} className={`rounded-lg px-4 py-2 ${ton}`}>
                      <dt className="font-label-sm text-label-sm font-semibold">{libelle}</dt>
                      <dd className="font-code-num text-xl font-bold">{deuxChiffres(valeur)}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </div>
          </div>
          {/* Registre des procédures */}
          <div className="bg-surface-container-lowest rounded-xl shadow-sm flex flex-col overflow-hidden">
            <div className="p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">{donnees?.registre_texte.titre}</h2>
                  <span className="px-2 py-0.5 rounded bg-surface-container font-code-num text-code-num font-bold text-primary">{indicateurs?.instruction ?? 0} ACTIFS</span>
                </div>
                <p className="font-body-sm text-body-sm text-on-surface-variant">{donnees?.registre_texte.texte}</p>
              </div>
              <div className="flex flex-wrap items-end gap-2.5">
                <FiltreHierarchie structures={structures} valeur={entite} onChange={(code) => { setEntite(code); setPage(1); }} />
                <Select aria-label="Filtrer par degré de sanction" className="px-3 py-2 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded focus:outline-none" value={degre} onChange={(event) => { setDegre(event.target.value); setPage(1); }}>
                  <option value="">Tous degrés confondus</option>
                  <option value="1">1er degré</option>
                  <option value="2">2nd degré (conseil convoqué)</option>
                </Select>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="bg-surface-container-low text-on-surface-variant font-label-md text-label-md tracking-wider uppercase">
                    <th className="py-3 px-6 font-semibold">Procédure</th>
                    <th className="py-3 px-6 font-semibold">Agent</th>
                    <th className="py-3 px-6 font-semibold">Faute</th>
                    <th className="py-3 px-6 font-semibold">Phase</th>
                    <th className="py-3 px-6 text-right font-semibold"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody className="text-on-surface font-body-sm text-body-sm">
                  {registre.isPending ? (
                    <tr>
                      <td colSpan={5} className="py-4 px-6"><Skeleton className="h-10 w-full" /></td>
                    </tr>
                  ) : registre.isError ? (
                    <tr>
                      <td colSpan={5} className="py-6 px-6 text-error">Le registre disciplinaire n'a pas pu être chargé.</td>
                    </tr>
                  ) : visibles.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-6 px-6 text-on-surface-variant">Aucune procédure ne correspond à ces filtres.</td>
                    </tr>
                  ) : (
                    visibles.map((item) => <LigneProcedure key={item.id} procedure={item} onOuvrir={() => setDossier(item)} onModifier={() => setEdition(item)} />)
                  )}
                </tbody>
              </table>
            </div>
            <div className="p-4 bg-surface-container-low flex flex-col sm:flex-row items-center justify-between gap-3 font-label-sm text-label-sm text-on-surface-variant">
              <span>
                {filtrees.length ? `Affichage de ${visibles.length} sur ${filtrees.length} procédure${filtrees.length > 1 ? "s" : ""} • année ${donnees?.exercice ?? ""}` : "Aucune procédure affichée"}
              </span>
              <div className="flex items-center gap-2">
                <button className="px-3 py-1.5 rounded bg-surface-container-lowest text-on-surface shadow-sm font-semibold hover:bg-surface transition-colors disabled:opacity-50" type="button" disabled={pageCourante <= 1} onClick={() => setPage(pageCourante - 1)}>Précédent</button>
                {Array.from({ length: pages }, (_, index) => index + 1).map((numero) => (
                  <button key={numero} type="button" aria-current={numero === pageCourante ? "page" : undefined} className={`px-3 py-1.5 rounded font-semibold ${numero === pageCourante ? "bg-primary text-on-primary" : "bg-surface-container-lowest text-on-surface shadow-sm hover:bg-surface"}`} onClick={() => setPage(numero)}>
                    {numero}
                  </button>
                ))}
                <button className="px-3 py-1.5 rounded bg-surface-container-lowest text-on-surface shadow-sm font-semibold hover:bg-surface transition-colors disabled:opacity-50" type="button" disabled={pageCourante >= pages} onClick={() => setPage(pageCourante + 1)}>Suivant</button>
              </div>
            </div>
          </div>
        </div>
      </div>
      {saisie ? <SaisineCommission agents={donnees?.agents ?? []} fautes={fautesConnues(procedures)} onClose={() => setSaisie(false)} /> : null}
      {edition && donnees ? <ModifierProcedure procedure={edition} registre={donnees} onClose={() => setEdition(null)} /> : null}
      {dossier ? <DossierInstruction procedure={dossier} onClose={() => setDossier(null)} /> : null}
    </AppChrome>
  );
}

function Indicateur({ titre, icone, liseret, teinte, valeur, valeurCouleur = "text-on-surface", index = 0 }: {
  titre: string; icone: string; liseret: string; teinte: string; valeur: string; valeurCouleur?: string; index?: number;
}) {
  return (
    <div className="bg-surface-container-lowest p-5 rounded-xl shadow-sm flex flex-col justify-between relative overflow-hidden motion-card-appear" style={{ "--delay": `${index * 80}ms` } as CSSProperties}>
      <div className={`absolute top-0 left-0 w-1.5 h-full ${liseret}`} />
      <div className="flex items-start justify-between gap-2">
        <span className="font-label-md text-label-md text-on-surface-variant uppercase tracking-wider font-semibold">{titre}</span>
        <span className={`w-8 h-8 rounded bg-surface-container-low flex items-center justify-center shrink-0 ${teinte}`}>
          <Icone nom={icone} className="text-lg" />
        </span>
      </div>
      <div className="mt-4">
        <span className={`font-code-num text-3xl font-bold ${valeurCouleur}`}>{valeur}</span>
      </div>
    </div>
  );
}

/** Natures de faute déjà utilisées dans le registre, sans doublon : proposées pendant la saisie pour éviter de les retaper. */
function fautesConnues(procedures: Procedure[]): string[] {
  const vues = new Map<string, string>();
  for (const item of procedures) {
    const faute = item.grief.trim();
    if (faute && !vues.has(faute.toLowerCase())) vues.set(faute.toLowerCase(), faute);
  }
  return [...vues.values()].sort((a, b) => a.localeCompare(b, "fr"));
}

function libelleSanction(code: string, natures: { code: string; libelle: string }[]): string {
  if (!code) return "";
  return natures.find((item) => item.code === code)?.libelle ?? code;
}

function estExclusion(valeur: string): boolean {
  const plie = valeur.trim().toLocaleLowerCase("fr").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return plie === "exclusion" || plie === "exclusion temporaire";
}

/** « 1er degré », « 2e degré » ; 0 est le non-lieu. */
function libelleDegre(degre: number): string {
  return degre === 0 ? "Non-lieu" : `${degre}${degre === 1 ? "er" : "e"} degré`;
}

type UniteDuree = "jours" | "mois" | "annees";

function libelleDuree(valeur: number, unite: UniteDuree = "jours"): string {
  if (unite === "mois") return `${valeur} mois`;
  if (unite === "annees") return `${valeur} an${valeur > 1 ? "s" : ""}`;
  return `${valeur} jour${valeur > 1 ? "s" : ""}`;
}

/** Jour de reprise : le lendemain du dernier jour, en jours, en mois ou en années civiles. */
function finSanction(debut: string, valeur: string, unite: UniteDuree): string {
  const duree = Number(valeur);
  if (!debut || !Number.isInteger(duree) || duree < 1) return "";
  const reprise = new Date(`${debut}T00:00:00`);
  if (unite === "jours") reprise.setDate(reprise.getDate() + duree);
  else {
    const jour = reprise.getDate();
    const mois = unite === "annees" ? duree * 12 : duree;
    reprise.setDate(1);
    reprise.setMonth(reprise.getMonth() + mois);
    const dernier = new Date(reprise.getFullYear(), reprise.getMonth() + 1, 0).getDate();
    reprise.setDate(Math.min(jour, dernier));
  }
  return `${reprise.getFullYear()}-${String(reprise.getMonth() + 1).padStart(2, "0")}-${String(reprise.getDate()).padStart(2, "0")}`;
}

function convocationDe(procedure: Procedure): Promise<void> {
  return telecharger(`${ROUTE}${procedure.id}/convocation/`, `convocation-${procedure.reference}.pdf`);
}

function LigneProcedure({ procedure, onOuvrir, onModifier }: { procedure: Procedure; onOuvrir: () => void; onModifier: () => void }) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const supprimer = useMutation({
    mutationFn: () => feedback.run("Suppression de la procédure…", () => api(`${ROUTE}${procedure.id}/`, { method: "DELETE" }), { success: { title: "Procédure supprimée", message: procedure.reference } }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-discipline"] });
    },
    onError: (erreur) => feedback.toast("Suppression impossible", erreur instanceof ApiError ? erreur.message : undefined, "error"),
  });
  const reintegrer = useMutation({
    mutationFn: () => feedback.run(
      "Réintégration de l'agent…",
      () => api<Procedure>(`${ROUTE}${procedure.id}/reintegrer/`, { method: "POST" }),
      { success: { title: "Agent réintégré", message: `${procedure.agent.nom_complet} reprend son poste. L'équipe RH est alertée.` } },
    ),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-discipline"] });
    },
    onError: (erreur) => feedback.toast("Réintégration impossible", erreur instanceof ApiError ? erreur.message : undefined, "error"),
  });
  async function reintegrerAgent() {
    const reprise = procedure.reprise_le ? `Elle était prévue le ${dateCourte(procedure.reprise_le)} (réintégration automatique, avec alerte de l'équipe RH).` : "L'exclusion n'a pas de terme : elle ne prend fin que par la réintégration.";
    if (await feedback.confirm(`Réintégrer ${procedure.agent.nom_complet} maintenant ?`, { message: `${reprise} L'agent reprend son poste aujourd'hui et l'équipe RH en est alertée.`, confirmLabel: "Réintégrer" })) reintegrer.mutate();
  }
  async function retirer() {
    if (await feedback.confirm(`Supprimer la procédure ${procedure.reference} ?`, { message: "Elle disparaît aussi du profil de l'agent, avec la sanction qu'elle a produite.", confirmLabel: "Supprimer" })) supprimer.mutate();
  }
  const { agent } = procedure;
  const close = procedure.avis === "sanction" || procedure.avis === "classee";
  return (
    <tr title={`Modifier la procédure ${procedure.reference}`} onClick={ouvreAuClic(onModifier)} className="cursor-pointer hover:bg-surface-container-low/50 transition-colors">
      <td className="py-3 px-6 align-top">
        <span className="block font-code-num text-code-num text-primary font-bold">{procedure.reference}</span>
        <span className="font-label-sm text-label-sm text-on-surface-variant">{dateCourte(procedure.saisine)}</span>
      </td>
      <td className="py-3 px-6 align-top">
        <span className="block font-label-lg text-label-lg font-semibold text-on-surface leading-tight">{agent.nom_complet}</span>
        <span className="font-label-sm text-label-sm text-on-surface-variant">{agent.organisme_sigle}</span>
      </td>
      <td className="py-3 px-6 align-top">
        <span className="block text-on-surface">{procedure.grief}</span>
        <span className={`mt-1 inline-block px-2 py-0.5 rounded font-label-sm text-label-sm font-semibold ${procedure.degre >= 2 ? "bg-error-container text-on-error-container" : "bg-secondary-fixed text-on-secondary-fixed"}`}>
          {libelleDegre(procedure.degre)}
        </span>
      </td>
      <td className="py-3 px-6 align-top">
        <span className="block font-label-md text-label-md font-semibold text-on-surface">{procedure.phase_libelle}</span>
        <span className={`mt-1 inline-flex items-center gap-1 px-2 py-0.5 rounded font-label-sm text-label-sm font-semibold ${close ? "bg-surface-container-high text-on-surface" : "bg-secondary-fixed text-on-secondary-fixed-variant"}`}>
          <Icone nom={ICONE_AVIS[procedure.avis]} className="text-xs" />
          {procedure.avis_libelle}
        </span>
        {procedure.exclusion_en_cours ? (
          <span className="mt-1 block font-label-sm text-label-sm font-semibold text-error">
            Exclu{procedure.reprise_le ? ` · reprise le ${dateCourte(procedure.reprise_le)}${procedure.jours_avant_reprise != null ? ` (J-${procedure.jours_avant_reprise})` : ""}` : " · jusqu'à la réintégration"}
          </span>
        ) : procedure.reintegre_le ? (
          <span className="mt-1 block font-label-sm text-label-sm text-on-surface-variant">Réintégré le {dateCourte(procedure.reintegre_le)}</span>
        ) : null}
      </td>
      <td className="py-3 px-6 align-top text-right">
        <div className="flex items-center justify-end gap-1">
          <button className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-surface-container rounded transition-colors" title="Consulter le dossier d'instruction" aria-label={`Consulter le dossier ${procedure.reference}`} type="button" onClick={onOuvrir}>
            <Icone nom="folder_open" className="text-lg" />
          </button>
          <button className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-surface-container rounded transition-colors" title="Modifier la procédure" aria-label={`Modifier la procédure ${procedure.reference}`} type="button" onClick={onModifier}>
            <Icone nom="edit" className="text-lg" />
          </button>
          <button className="p-1.5 text-on-surface-variant hover:text-error hover:bg-surface-container rounded transition-colors disabled:opacity-50" title="Supprimer la procédure" aria-label={`Supprimer la procédure ${procedure.reference}`} type="button" disabled={supprimer.isPending} onClick={() => void retirer()}>
            <Icone nom="delete" className="text-lg" />
          </button>
          {procedure.exclusion_en_cours ? (
            <button className="p-1.5 text-primary hover:bg-primary-fixed rounded transition-colors" title="Réintégrer l'agent maintenant" aria-label={`Réintégrer ${agent.nom_complet}`} type="button" disabled={reintegrer.isPending} onClick={() => void reintegrerAgent()}>
              <Icone nom="how_to_reg" className="text-lg" />
            </button>
          ) : null}
          <button className="p-1.5 text-on-surface-variant hover:text-primary hover:bg-surface-container rounded transition-colors" title="Générer la convocation" aria-label={`Générer la convocation ${procedure.reference}`} type="button" onClick={() => void feedback.run("Préparation de la convocation…", () => convocationDe(procedure), { success: { title: "Convocation prête", message: procedure.reference }, error: "La convocation n'a pas été générée." })}>
            <Icone nom="mark_email_read" className="text-lg" />
          </button>
        </div>
      </td>
    </tr>
  );
}

function DossierInstruction({ procedure, onClose }: { procedure: Procedure; onClose: () => void }) {
  const feedback = useFeedback();
  const { agent } = procedure;
  const faits = [
    ["Agent", `${agent.nom_complet} · ${agent.matricule}`],
    ["Entité", `${agent.organisme_sigle}${agent.fonction ? ` · ${agent.fonction}` : ""}`],
    ["Faute", procedure.grief],
    ["Degré", libelleDegre(procedure.degre)],
    ["Suivi du dossier", procedure.rapporteur || "Non désigné"],
    ["Saisine", dateCourte(procedure.saisine)],
    ["Échéance", dateCourte(procedure.echeance)],
    ["Phase", procedure.phase_libelle],
    ...(procedure.decision ? [
      ["Décision", `${procedure.decision}${procedure.sanction_libelle ? ` (${procedure.sanction_libelle})` : ""} · ${dateCourte(procedure.date_decision)}`],
      ["Exécution", procedure.executee_le ? dateCourte(procedure.executee_le) : "Non exécutée"],
      ...(procedure.duree_jours ? [["Durée de la sanction", libelleDuree(procedure.duree_jours, procedure.duree_unite)]] : []),
      ...(procedure.reprise_le ? [["Reprise de poste", dateCourte(procedure.reprise_le)]] : []),
      ...(procedure.reintegre_le ? [["Réintégré le", dateCourte(procedure.reintegre_le)]] : []),
    ] : []),
  ];
  return (
    <Modale
      titre={procedure.reference}
      sousTitre="Dossier d'instruction"
      icone="folder_open"
      taille="lg"
      onClose={onClose}
      pied={(
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Fermer</button>
          <button type="button" className={BOUTON_PRIMAIRE} onClick={() => void feedback.run("Préparation de la convocation…", () => convocationDe(procedure), { success: { title: "Convocation prête", message: procedure.reference }, error: "La convocation n'a pas été générée." })}>
            <Icone nom="mark_email_read" className="text-lg" />
            Générer la convocation
          </button>
        </>
      )}
    >
      {procedure.arrete_url ? (
        <a href={mediaUrl(procedure.arrete_url)} target="_blank" rel="noreferrer" className="mb-4 inline-flex items-center gap-1 font-label-md text-label-md text-primary underline">
          <Icone nom="attach_file" className="text-base" />
          {procedure.arrete_nom || "Arrêté de décision"}
        </a>
      ) : null}
      <dl className="space-y-3">
        {faits.map(([libelle, valeur]) => (
          <div key={libelle} className="grid grid-cols-1 sm:grid-cols-[9rem_1fr] gap-1 sm:gap-3">
            <dt className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wide">{libelle}</dt>
            <dd className="font-body-sm text-body-sm text-on-surface">{valeur}</dd>
          </div>
        ))}
        <div className="grid grid-cols-1 sm:grid-cols-[9rem_1fr] gap-1 sm:gap-3">
          <dt className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wide">Faits reprochés</dt>
          <dd className="font-body-sm text-body-sm text-on-surface whitespace-pre-wrap">{procedure.description}</dd>
        </div>
      </dl>
    </Modale>
  );
}

const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary";
const LIBELLE = "block font-label-md text-label-md text-on-surface font-semibold mb-1";
/** Autorité saisie à l'ouverture : le degré encouru en découle et reste la valeur enregistrée. */
const AUTORITES_DISCIPLINAIRES = [
  { degre: "2", libelle: "Ministère fonction publique (2ème degré encouru)" },
  { degre: "1", libelle: "Ministre de tutelle (1er degré encouru)" },
];

/** Ouvrir une procédure : le dossier s'ouvre en instruction, avec son rapporteur et un délai de 30 jours. La sanction vient à la décision. */
function SaisineCommission({ agents, fautes, onClose }: { agents: Registre["agents"]; fautes: string[]; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({ matricule: "", grief: "", description: "", degre: "1", rapporteur: "" });
  // Le rapporteur par défaut est l'agent connecté, tant qu'il n'a pas été changé et qu'il n'est pas lui-même mis en cause.
  const moi = useQuery({ queryKey: ["me"], queryFn: () => api<{ matricule: string }>("/api/v1/me/"), staleTime: Infinity });
  const [rapporteurChoisi, setRapporteurChoisi] = useState(false);
  const rapporteurParDefaut = moi.data && agents.some((agent) => agent.matricule === moi.data.matricule) ? moi.data.matricule : "";
  useEffect(() => {
    if (!rapporteurChoisi && rapporteurParDefaut && saisie.matricule !== rapporteurParDefaut && saisie.rapporteur !== rapporteurParDefaut) {
      setSaisie((actuelle) => ({ ...actuelle, rapporteur: rapporteurParDefaut }));
    }
  }, [rapporteurChoisi, rapporteurParDefaut, saisie.matricule, saisie.rapporteur]);
  const envoi = useMutation({
    mutationFn: () => feedback.run(
      "Ouverture de la procédure…",
      () => api<Procedure>(ROUTE, { method: "POST", body: JSON.stringify({ ...saisie, degre: Number(saisie.degre) }) }),
    ),
    onSuccess: async (item) => {
      await client.invalidateQueries({ queryKey: ["carrieres-discipline"] });
      feedback.toast("Procédure ouverte", `${item.reference} · ${item.agent.nom_complet}`);
      onClose();
    },
  });
  const rapporteurs = agents.filter((agent) => agent.matricule !== saisie.matricule);
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => {
    const valeur = event.target.value;
    setSaisie({
      ...saisie,
      [cle]: valeur,
      ...(cle === "matricule" && valeur === saisie.rapporteur ? { rapporteur: "" } : {}),
    });
  };
  return (
    <Modale
      titre="Ouvrir une procédure"
      sousTitre="La procédure s'ouvre en instruction : l'agent dispose de 30 jours pour le contradictoire."
      icone="add_moderator"
      taille="lg"
      onClose={onClose}
      onSubmit={() => envoi.mutate()}
      libelleValider="Ouvrir la procédure"
      enCours={envoi.isPending}
      erreur={envoi.error instanceof ApiError ? envoi.error.message : envoi.isError ? "La procédure n'a pas été ouverte." : undefined}
    >
      <div className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="block">
            <span className={LIBELLE}>Agent mis en cause <span className="text-error">*</span></span>
            <Select className={CHAMP} required value={saisie.matricule} onChange={champ("matricule")}>
              <option value="">Choisir un agent…</option>
              {agents.map((agent) => (
                <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.organisme_sigle}</option>
              ))}
            </Select>
          </label>
          <label className="block">
            <span className={LIBELLE}>Autorité disciplinaire saisie <span className="text-error">*</span></span>
            <Select className={CHAMP} value={saisie.degre} onChange={champ("degre")}>
              {AUTORITES_DISCIPLINAIRES.map((autorite) => (
                <option key={autorite.degre} value={autorite.degre}>{autorite.libelle}</option>
              ))}
            </Select>
          </label>
        </div>
        <label className="block">
          <span className={LIBELLE}>Nature de la faute statutaire <span className="text-error">*</span></span>
          <input className={CHAMP} required maxLength={160} list="fautes-existantes" autoComplete="off" value={saisie.grief} onChange={champ("grief")} placeholder="Ex. : abandon de poste, insubordination hiérarchique, manquement au secret professionnel" />
          <datalist id="fautes-existantes">{fautes.map((faute) => <option key={faute} value={faute} />)}</datalist>
          {fautes.length ? <span className="mt-1 block font-label-sm text-label-sm text-on-surface-variant">{fautes.length} faute{fautes.length > 1 ? "s" : ""} déjà enregistrée{fautes.length > 1 ? "s" : ""} : elle{fautes.length > 1 ? "s" : ""} s’affiche{fautes.length > 1 ? "nt" : ""} pendant la saisie.</span> : null}
        </label>
        <label className="block">
          <span className={LIBELLE}>Faits reprochés <span className="text-error">*</span></span>
          <textarea className={`${CHAMP} h-auto py-2`} required rows={3} value={saisie.description} onChange={champ("description")} placeholder="Ex. : absence continue de plus de 15 jours, sans justificatif ni autorisation du chef de service." />
        </label>
        <label className="block">
          <span className={LIBELLE}>Personne chargée du suivi du dossier <span className="font-normal text-on-surface-variant">— facultatif</span></span>
          <Select className={CHAMP} value={saisie.rapporteur} onChange={(event) => { setRapporteurChoisi(true); champ("rapporteur")(event); }}>
            <option value="">Aucune personne désignée pour l'instant</option>
            {rapporteurs.map((agent) => (
              <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.organisme_sigle}</option>
            ))}
          </Select>
        </label>
      </div>
    </Modale>
  );
}

/** Fait avancer la procédure : demande d'explication, instruction devant le conseil, décision et exécution. */
function ModifierProcedure({ procedure, registre, onClose }: { procedure: Procedure; registre: Registre; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({
    phase: procedure.phase,
    grief: procedure.grief,
    description: procedure.description,
    degre: String(procedure.degre),
    rapporteur: "",
    decision: procedure.decision,
    sanction_nature: libelleSanction(procedure.sanction_nature, registre.natures_sanction),
    date_decision: procedure.date_decision,
    executee_le: procedure.executee_le,
    duree_jours: procedure.duree_jours != null ? String(procedure.duree_jours) : "",
    duree_unite: procedure.duree_unite || "jours",
  });
  const [arrete, setArrete] = useState<File | null>(null);
  const decision = saisie.phase === "decision";
  const audience = saisie.phase === "audience";
  const dossierFige = audience || decision;
  const nonLieu = saisie.degre === "0";
  const envoi = useMutation({
    mutationFn: () => {
      const charge = {
        ...saisie,
        grief: dossierFige ? procedure.grief : saisie.grief,
        description: dossierFige ? procedure.description : saisie.description,
        degre: Number(saisie.degre),
        duree_jours: nonLieu || !saisie.duree_jours ? null : Number(saisie.duree_jours),
        duree_unite: saisie.duree_unite,
      };
      const corps = decision && arrete
        ? (() => {
          const form = new FormData();
          form.append("phase", charge.phase);
          form.append("grief", charge.grief);
          form.append("description", charge.description);
          form.append("degre", String(charge.degre));
          if (!dossierFige && saisie.rapporteur) form.append("rapporteur", saisie.rapporteur);
          form.append("decision", charge.decision);
          form.append("sanction_nature", charge.sanction_nature);
          form.append("date_decision", charge.date_decision);
          form.append("executee_le", charge.executee_le);
          if (charge.duree_jours != null) form.append("duree_jours", String(charge.duree_jours));
          form.append("duree_unite", charge.duree_unite);
          form.append("arrete", arrete);
          return form;
        })()
        : JSON.stringify({ ...charge, rapporteur: dossierFige ? undefined : saisie.rapporteur || undefined });
      return feedback.run("Enregistrement de la procédure…", () => api<Procedure>(`${ROUTE}${procedure.id}/`, { method: "PATCH", body: corps }));
    },
    onSuccess: async (item) => {
      await client.invalidateQueries({ queryKey: ["carrieres-discipline"] });
      feedback.toast("Procédure mise à jour", `${item.reference} · ${item.phase_libelle}`);
      onClose();
    },
  });
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  return (
    <Modale
      titre={`Modifier ${procedure.reference}`}
      sousTitre={`${procedure.agent.nom_complet} · l'agent suit ces étapes depuis son profil`}
      icone="edit"
      taille="lg"
      onClose={onClose}
      onSubmit={() => envoi.mutate()}
      enCours={envoi.isPending}
      erreur={envoi.error instanceof ApiError ? envoi.error.message : envoi.isError ? "La procédure n'a pas été mise à jour." : undefined}
    >
      <div className="space-y-4">
        <label className="block">
          <span className={LIBELLE}>Phase</span>
          <Select className={CHAMP} value={saisie.phase} onChange={(event) => {
            const phase = event.target.value;
            setSaisie({
              ...saisie,
              phase,
              ...(phase === "audience" || phase === "decision" ? { grief: procedure.grief, description: procedure.description, rapporteur: "" } : {}),
            });
          }}>
            {registre.phases.map((phase) => <option key={phase.code} value={phase.code}>{phase.libelle}</option>)}
          </Select>
          {audience ? <span className="mt-1 block font-label-sm text-label-sm text-on-surface-variant">En audience, le dossier se consulte sans modification.</span> : null}
        </label>
        {decision ? null : (
          <>
            <label className="block">
              <span className={LIBELLE}>Personne chargée du suivi du dossier <span className="font-normal text-on-surface-variant">— actuelle : {procedure.rapporteur || "non désignée"}</span></span>
              {dossierFige ? (
                <p className={`${CHAMP} flex items-center bg-surface-container-low text-on-surface-variant`}>{procedure.rapporteur || "Non désignée"}</p>
              ) : (
                <Select className={CHAMP} value={saisie.rapporteur} onChange={champ("rapporteur")}>
                  <option value="">Conserver la personne actuelle</option>
                  {registre.agents.filter((agent) => agent.matricule !== procedure.agent.matricule).map((agent) => (
                    <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.organisme_sigle}</option>
                  ))}
                </Select>
              )}
            </label>
            <label className="block">
              <span className={LIBELLE}>Nature de la faute {dossierFige ? null : <span className="text-error">*</span>}</span>
              <input className={`${CHAMP} read-only:bg-surface-container-low read-only:text-on-surface-variant read-only:cursor-default read-only:focus:ring-0`} required={!dossierFige} readOnly={dossierFige} maxLength={160} list="fautes-existantes-modif" autoComplete="off" value={dossierFige ? procedure.grief : saisie.grief} onChange={champ("grief")} />
              {dossierFige ? null : <datalist id="fautes-existantes-modif">{fautesConnues(registre.procedures).map((faute) => <option key={faute} value={faute} />)}</datalist>}
            </label>
            <label className="block">
              <span className={LIBELLE}>Faits reprochés {dossierFige ? null : <span className="text-error">*</span>}</span>
              <textarea className={`${CHAMP} h-auto py-2 read-only:bg-surface-container-low read-only:text-on-surface-variant read-only:cursor-default read-only:focus:ring-0`} required={!dossierFige} readOnly={dossierFige} rows={3} value={dossierFige ? procedure.description : saisie.description} onChange={champ("description")} />
            </label>
          </>
        )}
        {decision ? (
          <div className="space-y-4 rounded-lg bg-surface-container-low p-4">
            <label className="block">
              <span className={LIBELLE}>Issue de la décision <span className="text-error">*</span></span>
              <Select className={CHAMP} value={nonLieu ? "non_lieu" : "sanction"} onChange={(event) => {
                const classeSansSuite = event.target.value === "non_lieu";
                setSaisie({
                  ...saisie,
                  degre: classeSansSuite ? "0" : String(procedure.degre > 0 ? procedure.degre : 1),
                  ...(classeSansSuite ? { executee_le: "", duree_jours: "" } : {}),
                });
              }}>
                <option value="sanction">Sanction</option>
                <option value="non_lieu">Non-lieu</option>
              </Select>
            </label>
            {nonLieu ? (
              <p className="rounded-lg bg-surface-container px-3 py-2 font-body-sm text-body-sm text-on-surface-variant">Non-lieu : la procédure est classée sans sanction.</p>
            ) : (
              <label className="block">
                <span className={LIBELLE}>Sanction prononcée <span className="text-error">*</span></span>
                <input className={CHAMP} required maxLength={160} list={`sanctions-autorite-${procedure.id}`} autoComplete="off" value={saisie.sanction_nature} onChange={champ("sanction_nature")} placeholder={procedure.degre >= 2 ? "Ex. : déplacement d'office, rétrogradation, exclusion temporaire" : "Ex. : avertissement, blâme"} />
                <datalist id={`sanctions-autorite-${procedure.id}`}>
                  {registre.natures_sanction.filter((nature) => nature.degre === (procedure.degre >= 2 ? 2 : 1)).map((nature) => <option key={nature.code} value={nature.libelle} />)}
                </datalist>
                <span className="mt-1 block font-label-sm text-label-sm text-on-surface-variant">
                  {procedure.degre >= 2 ? "Ministère fonction publique (2ème degré)" : "Ministre de tutelle (1er degré)"}. Une sanction absente de la liste la rejoint.
                </span>
              </label>
            )}
            <label className="block">
              <span className={LIBELLE}>Décision <span className="text-error">*</span></span>
              <input className={CHAMP} required maxLength={240} value={saisie.decision} onChange={champ("decision")} placeholder={nonLieu ? "Ex. : non-lieu prononcé par arrêté n°…" : "Ex. : blâme notifié par arrêté n°…"} />
            </label>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <label className="block">
                <span className={LIBELLE}>Date de la décision <span className="text-error">*</span></span>
                <input className={CHAMP} required type="date" max={jourLocal()} value={saisie.date_decision} onChange={champ("date_decision")} />
              </label>
              {nonLieu ? null : (
                <label className="block">
                  <span className={LIBELLE}>Date d'exécution</span>
                  <input className={CHAMP} type="date" min={saisie.date_decision || undefined} value={saisie.executee_le} onChange={champ("executee_le")} />
                </label>
              )}
            </div>
            {nonLieu ? null : (
              <label className="block">
                <span className={LIBELLE}>Durée de la sanction <span className="font-normal text-on-surface-variant">— facultatif</span></span>
                <div className="flex items-center gap-2">
                  <input className={`${CHAMP} max-w-28`} type="number" min={1} max={saisie.duree_unite === "annees" ? 10 : saisie.duree_unite === "mois" ? 120 : 3650} inputMode="numeric" value={saisie.duree_jours} onChange={champ("duree_jours")} placeholder={saisie.duree_unite === "annees" ? "Ex. : 1" : saisie.duree_unite === "mois" ? "Ex. : 3" : "Ex. : 30"} />
                  <Select aria-label="Unité de la durée" className={`${CHAMP} max-w-36`} value={saisie.duree_unite} onChange={champ("duree_unite")}>
                    <option value="jours">jours</option>
                    <option value="mois">mois</option>
                    <option value="annees">années</option>
                  </Select>
                </div>
                {estExclusion(saisie.sanction_nature) ? (
                  <span className="mt-1 block font-label-sm text-label-sm text-on-surface-variant">
                    {finSanction(saisie.executee_le || saisie.date_decision, saisie.duree_jours, saisie.duree_unite)
                      ? `Reprise de poste le ${dateCourte(finSanction(saisie.executee_le || saisie.date_decision, saisie.duree_jours, saisie.duree_unite))} : l'agent est alors réintégré automatiquement, et l'équipe RH alertée 7 jours puis 1 jour avant.`
                      : "Sans durée, l'exclusion dure jusqu'à la réintégration, à faire depuis la liste (bouton « Réintégrer »)."}
                  </span>
                ) : null}
              </label>
            )}
            <div>
              <label htmlFor={`arrete-${procedure.id}`} className={LIBELLE}>Arrêté de décision <span className="font-normal text-on-surface-variant">— facultatif</span></label>
              <input id={`arrete-${procedure.id}`} type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" onChange={(event) => setArrete(event.target.files?.[0] ?? null)}
                className="block w-full text-sm text-on-surface file:mr-4 file:rounded file:border-0 file:bg-primary file:px-3 file:py-2 file:text-on-primary file:font-label-md" />
              <p className="mt-1 font-label-sm text-label-sm text-on-surface-variant">
                PDF, PNG, JPG ou WEBP, 5 Mo maximum.
                {procedure.arrete_url && !arrete ? (
                  <> Arrêté actuel : <a className="text-primary underline" href={mediaUrl(procedure.arrete_url)} target="_blank" rel="noreferrer">{procedure.arrete_nom || "ouvrir"}</a>. Choisir un fichier le remplace.</>
                ) : null}
              </p>
            </div>
          </div>
        ) : null}
      </div>
    </Modale>
  );
}
