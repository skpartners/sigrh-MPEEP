import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Fragment, useMemo, useState } from "react";
import { ApiError, api } from "../../api/client";
import type { AgentBrief } from "../../api/types";
import { ouvreAuClic } from "../../ui/clicLigne";
import { useFeedback } from "../../ui/Feedback";
import { Modale } from "../../ui/Modale";
import { Skeleton } from "../../ui/Motion";
import { Pagination, usePagination } from "../../ui/Pagination";
import { AppChrome } from "../AppChrome";
import { Icone } from "../../ui/Icone";
import { Select } from "../../ui/Select";
import { correspond } from "../../ui/recherche";

type Statut = "notifie" | "reception" | "fonction_publique" | "transmis" | "prevu";
type Dossier = {
  /** Sans identifiant : départ statutaire prévu, dont le dossier n'est pas encore ouvert. */
  id: number | null;
  prevu?: boolean;
  automatique: boolean;
  motif: { id: number; code: string; libelle: string } | null;
  agent: AgentBrief & { fonction: string };
  anciennete: string;
  date_limite: string | null;
  age: number | null;
  age_limite: number;
  age_statutaire: number;
  decret: string;
  date_decret: string | null;
  date_cessation: string | null;
  statut: Statut;
  statut_libelle: string;
  statut_detail: string;
  entree_service: string | null;
};
type Tableau = {
  exercice: number;
  annees: number;
  effectif: number;
  indicateurs: { departs_annee: number; departs_5_ans: number; receptions: number; fonction_publique: number; transmis: number; dossiers: number };
  pyramide: { code: string; libelle: string; effectif: number; part: number; hommes: number; femmes: number; cadres: number }[];
  dossiers: Dossier[];
  motifs: { id: number; code: string; libelle: string; automatique: boolean }[];
  statuts: { code: Statut; libelle: string }[];
  agents: { matricule: string; nom_complet: string; structure: string }[];
  renouvellement: { texte?: string };
  accompagnement: { actions?: { id: number; titre: string; detail: string; quand: string; valeur: string }[] };
  distinctions: { id: number; rang: string; titre: string; detail: string; etat: string }[];
};

type AgentChoix = Tableau["agents"][number];
type Motif = Tableau["motifs"][number];
type Distinction = Tableau["distinctions"][number];
type ActionRetraite = NonNullable<Tableau["accompagnement"]["actions"]>[number];
type Panneau =
  | { genre: "dossier"; dossier?: Dossier }
  | { genre: "distinction"; distinction?: Distinction }
  | { genre: "action"; action?: ActionRetraite };

const ROUTE = "/api/v1/carrieres/fin-de-carriere/";
const ICONE = "p-1.5 rounded text-on-surface-variant hover:text-primary hover:bg-surface-container transition-colors";
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
const STATUT_TON: Record<Statut, string> = {
  notifie: "bg-secondary-fixed text-on-secondary-fixed",
  reception: "bg-primary-fixed text-on-primary-fixed",
  fonction_publique: "bg-tertiary-fixed text-on-tertiary-fixed",
  transmis: "bg-[#16a34a]/15 text-[#166534]",
  prevu: "bg-surface-container text-on-surface-variant",
};

function dateLongue(iso: string): string {
  const [annee, mois, jour] = iso.split("-").map(Number);
  return `${String(jour).padStart(2, "0")} ${MOIS[mois - 1]} ${annee}`;
}

/** Fin de carrière : départs à la retraite, pyramide des âges et suivi des dossiers jusqu'à la CGRAE. */
export function FinCarriereScreen() {
  const tableau = useQuery({ queryKey: ["carrieres-fin-carriere"], queryFn: () => api<Tableau>("/api/v1/carrieres/fin-de-carriere/") });
  const [entite, setEntite] = useState("");
  const [statut, setStatut] = useState("");
  const [annee, setAnnee] = useState("");
  const [recherche, setRecherche] = useState("");
  const [panneau, setPanneau] = useState<Panneau | null>(null);
  const retirer = useRetrait();
  const donnees = tableau.data;
  const indicateurs = donnees?.indicateurs;
  const derniereAnnee = (donnees?.exercice ?? new Date().getFullYear()) + (donnees?.annees ?? 5) - 1;
  const anneeDe = (item: Dossier) => (item.date_limite ? Number(item.date_limite.slice(0, 4)) : 0);
  // Les cinq prochaines années ; un dossier déjà ouvert pour une date plus ancienne reste affiché.
  const dossiers = useMemo(
    () => (donnees?.dossiers ?? []).filter((item) => anneeDe(item) <= derniereAnnee).sort((a, b) => (a.date_limite ?? "9999").localeCompare(b.date_limite ?? "9999")),
    [donnees, derniereAnnee],
  );
  const filtres = useMemo(() => {
    const terme = recherche.trim().toLowerCase();
    return dossiers.filter((item) =>
      (!entite || item.agent.structure === entite) &&
      (!statut || item.statut === statut) &&
      (!annee || String(anneeDe(item)) === annee) &&
      (!terme || [item.agent.nom_complet, item.agent.matricule, item.agent.fonction, item.agent.grade, item.motif?.libelle ?? ""].some((valeur) => correspond((valeur ?? ""), terme))),
    );
  }, [dossiers, entite, statut, annee, recherche]);
  const pageDossiers = usePagination(filtres, `${entite}|${statut}|${annee}|${recherche}`);
  const filtreActif = Boolean(entite || statut || annee || recherche);
  const annees = [...new Set(dossiers.map(anneeDe))].sort((a, b) => a - b);
  const parAnnee = (valeur: number) => dossiers.filter((item) => anneeDe(item) === valeur).length;
  const entites = [...new Set(dossiers.map((item) => item.agent.structure))].sort();
  const statuts = [...new Map(dossiers.map((item) => [item.statut, item.statut_libelle])).entries()];

  return (
    <AppChrome>
      <div className="flex flex-col w-full">
        <div className="px-6 lg:px-8 py-6 space-y-8 mx-auto w-full">
          {/* Indicateurs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <Indicateur titre="Départs de l'année en cours" icone="event_busy" liseret="bg-primary" teinte="bg-surface-container-low text-primary" valeur={indicateurs ? String(indicateurs.departs_annee) : "—"} unite="agents" gauche={`Exercice ${donnees?.exercice ?? ""}`} droite={indicateurs ? `${indicateurs.dossiers} dossier${indicateurs.dossiers > 1 ? "s" : ""}` : ""} />
            <Indicateur titre="Départs dans les 5 prochaines années" icone="groups" liseret="bg-secondary-container" teinte="bg-secondary-fixed text-on-secondary-fixed" valeur={indicateurs ? String(indicateurs.departs_5_ans) : "—"} unite="agents" gauche={donnees ? `${donnees.exercice} – ${donnees.exercice + donnees.annees - 1}` : ""} droite={indicateurs ? `${indicateurs.dossiers} dossier${indicateurs.dossiers > 1 ? "s" : ""} ouvert${indicateurs.dossiers > 1 ? "s" : ""}` : ""} />
            <Indicateur titre="Réception des dossiers" icone="inventory_2" liseret="bg-tertiary" teinte="bg-surface-container text-tertiary" valeur={indicateurs ? String(indicateurs.receptions) : "—"} unite="dossiers" gauche="Pièces reçues" droite={indicateurs && indicateurs.dossiers ? `${Math.round((indicateurs.receptions * 100) / indicateurs.dossiers)} %` : ""} />
            <Indicateur titre="Transmission à la Fonction publique" icone="account_balance" liseret="bg-secondary-container" teinte="bg-tertiary-fixed text-on-tertiary-fixed" valeur={indicateurs ? String(indicateurs.fonction_publique) : "—"} unite={indicateurs ? `sur ${indicateurs.dossiers} dossier${indicateurs.dossiers > 1 ? "s" : ""}` : ""} gauche="Dossier transmis" droite={indicateurs && indicateurs.dossiers ? `${Math.round((indicateurs.fonction_publique * 100) / indicateurs.dossiers)} %` : ""} />
            <Indicateur titre="Transmission à la CGRAE" icone="send" liseret="bg-primary" teinte="bg-primary-fixed text-on-primary-fixed" valeur={indicateurs ? String(indicateurs.transmis) : "—"} unite={indicateurs ? `sur ${indicateurs.dossiers} dossier${indicateurs.dossiers > 1 ? "s" : ""}` : ""} gauche="Instruction achevée" droite={indicateurs && indicateurs.dossiers ? `${Math.round((indicateurs.transmis * 100) / indicateurs.dossiers)} %` : ""} />
          </div>

          {/* Registre des départs */}
          <div className="bg-surface-container-lowest rounded shadow-sm overflow-hidden">
            <div className="p-6 flex flex-col gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-headline-sm text-headline-sm text-on-surface">Liste des agents admis à la retraite dans les 5 prochaines années</h2>
                  <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-code-num text-code-num">{dossiers.length} agent{dossiers.length > 1 ? "s" : ""}</span>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 w-full">
                <div className="relative">
                  <Icone nom="search" className="text-lg absolute left-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none" />
                  <input type="search" aria-label="Rechercher un dossier" placeholder="Nom, matricule, grade, motif…" className="w-64 pl-9 pr-8 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded border-0 focus:ring-1 focus:ring-primary [&::-webkit-search-cancel-button]:hidden" value={recherche} onChange={(event) => setRecherche(event.target.value)} />
                  {recherche ? (
                    <button className="absolute right-1.5 top-1/2 -translate-y-1/2 p-0.5 rounded text-on-surface-variant hover:text-primary" type="button" aria-label="Effacer la recherche" onClick={() => setRecherche("")}>
                      <Icone nom="close" className="text-base" />
                    </button>
                  ) : null}
                </div>
                <Select aria-label="Filtrer par année" className="px-3 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded border-0 focus:ring-1 focus:ring-primary cursor-pointer" value={annee} onChange={(event) => setAnnee(event.target.value)}>
                  <option value="">Toutes les années</option>
                  {annees.map((valeur) => (
                    <option key={valeur} value={valeur}>{valeur || "Sans date"} ({parAnnee(valeur)})</option>
                  ))}
                </Select>
                <Select aria-label="Filtrer par structure" className="px-3 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded border-0 focus:ring-1 focus:ring-primary cursor-pointer" value={entite} onChange={(event) => setEntite(event.target.value)}>
                  <option value="">Toutes les structures</option>
                  {entites.map((nom) => (
                    <option key={nom} value={nom}>{nom}</option>
                  ))}
                </Select>
                <Select aria-label="Filtrer par statut" className="px-3 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded border-0 focus:ring-1 focus:ring-primary cursor-pointer" value={statut} onChange={(event) => setStatut(event.target.value)}>
                  <option value="">Statut : tout afficher</option>
                  {statuts.map(([code, libelle]) => (
                    <option key={code} value={code}>{libelle}</option>
                  ))}
                </Select>
                {filtreActif ? (
                  <button className="inline-flex items-center gap-1 px-3 py-1.5 rounded text-primary font-label-sm text-label-sm font-semibold hover:bg-surface-container" type="button" onClick={() => { setRecherche(""); setEntite(""); setStatut(""); setAnnee(""); }}>
                    <Icone nom="filter_alt_off" className="text-sm" />
                    Réinitialiser
                  </button>
                ) : null}
                <button className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-primary text-on-primary font-label-sm text-label-sm font-semibold" type="button" onClick={() => setPanneau({ genre: "dossier" })}>
                  <Icone nom="add" className="text-sm" />
                  Enregistrer une cessation
                </button>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low text-on-surface-variant font-label-md text-label-md uppercase tracking-wider">
                    <th className="py-3 px-6 font-bold">Agent & matricule</th>
                    <th className="py-3 px-4 font-bold">Société / direction</th>
                    <th className="py-3 px-4 font-bold">Grade & ancienneté</th>
                    <th className="py-3 px-4 font-bold">Date limite / âge</th>
                    <th className="py-3 px-4 font-bold">Statut</th>
                    <th className="py-3 px-4 font-bold text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-container-low font-body-md text-body-md text-on-surface">
                  {tableau.isPending ? (
                    <tr>
                      <td colSpan={6} className="py-4 px-6"><Skeleton className="h-10 w-full" /></td>
                    </tr>
                  ) : filtres.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-6 px-6 text-on-surface-variant">{tableau.isError ? "Le registre n'a pas pu être chargé." : "Aucun dossier ne correspond à ces filtres."}</td>
                    </tr>
                  ) : (
                    pageDossiers.visibles.map((dossier, rang) => (
                      <Fragment key={dossier.id ?? `prevu-${dossier.agent.matricule}`}>
                      {rang === 0 || anneeDe(pageDossiers.visibles[rang - 1]) !== anneeDe(dossier) ? (
                        <tr className="bg-surface-container">
                          <th colSpan={6} className="py-2 px-6 text-left font-label-md text-label-md font-bold text-primary">
                            {anneeDe(dossier) || "Sans date"} <span className="font-normal text-on-surface-variant">· {parAnnee(anneeDe(dossier))} agent{parAnnee(anneeDe(dossier)) > 1 ? "s" : ""}</span>
                          </th>
                        </tr>
                      ) : null}
                      <tr title={dossier.prevu ? undefined : `Modifier le dossier de ${dossier.agent.nom_complet}`} onClick={dossier.prevu ? undefined : ouvreAuClic(() => setPanneau({ genre: "dossier", dossier }))} className={`${dossier.prevu ? "" : "cursor-pointer "}hover:bg-surface-container-low/50 transition-colors`}>
                        <td className="py-4 px-6">
                          <div className="flex items-center gap-3">
                            <span className="w-10 h-10 rounded-full shrink-0 bg-primary-fixed text-on-primary-fixed inline-flex items-center justify-center font-bold text-label-md" aria-hidden="true">{dossier.agent.initiales}</span>
                            <div className="min-w-0">
                              <p className="font-label-md text-label-md font-bold text-on-surface truncate">{dossier.agent.nom_complet}</p>
                              <span className="font-code-num text-code-num text-on-surface-variant">{dossier.agent.matricule}</span>
                            </div>
                          </div>
                        </td>
                        <td className="py-4 px-4">
                          <span className="font-medium text-on-surface block">{dossier.agent.structure}</span>
                          <span className="font-body-sm text-body-sm text-on-surface-variant">{dossier.agent.fonction}</span>
                        </td>
                        <td className="py-4 px-4">
                          <span className="px-2 py-0.5 rounded bg-surface-container text-primary font-code-num text-code-num font-bold">Grade {dossier.agent.grade}</span>
                          <span className="block font-body-sm text-body-sm text-on-surface-variant mt-0.5">{dossier.anciennete}</span>
                        </td>
                        <td className="py-4 px-4">
                          <span className="font-semibold text-on-surface font-code-num text-code-num block">{dossier.date_limite ? dateLongue(dossier.date_limite) : "—"}</span>
                          {dossier.automatique ? (
                            <span className="font-label-sm text-label-sm text-secondary font-bold">{dossier.decret ? `Report · décret ${dossier.decret}` : dossier.age === null ? "Âge inconnu" : `${dossier.age} ans`}</span>
                          ) : (
                            <span className="font-label-sm text-label-sm text-secondary font-bold">{dossier.motif?.libelle}</span>
                          )}
                        </td>
                        <td className="py-4 px-4">
                          <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 font-label-sm text-label-sm font-bold ${STATUT_TON[dossier.statut] ?? "bg-surface-container text-on-surface-variant"}`}>{dossier.statut_libelle}</span>
                          {dossier.statut_detail ? <span className="mt-1 block font-body-sm text-body-sm text-on-surface-variant">{dossier.statut_detail}</span> : null}
                        </td>
                        <td className="py-4 px-4 text-right">
                          {dossier.prevu ? null : <button className={ICONE} type="button" aria-label={`Modifier le dossier de ${dossier.agent.nom_complet}`} onClick={() => setPanneau({ genre: "dossier", dossier })}><Icone nom="edit" className="text-lg" /></button>}
                          {dossier.automatique ? null : (
                            <button className={ICONE} type="button" aria-label={`Supprimer le dossier de ${dossier.agent.nom_complet}`} onClick={() => void retirer(`${ROUTE}dossiers/${dossier.id}/`, `Retirer le dossier de ${dossier.agent.nom_complet} ?`)}><Icone nom="delete" className="text-lg" /></button>
                          )}
                        </td>
                      </tr>
                      </Fragment>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <Pagination page={pageDossiers.page} pages={pageDossiers.pages} total={pageDossiers.total} aller={pageDossiers.aller} libelle="dossier" />
          </div>
        </div>
      </div>
      {panneau && donnees ? (
        <Editeur panneau={panneau} donnees={donnees} onClose={() => setPanneau(null)} />
      ) : null}
    </AppChrome>
  );
}

function Indicateur({ titre, titreCouleur = "text-on-surface-variant", icone, liseret, teinte, valeur, valeurCouleur = "text-on-surface", unite, petite = false, gauche, droite }: {
  titre: string; titreCouleur?: string; icone: string; liseret: string; teinte: string; valeur: string; valeurCouleur?: string; unite: string; petite?: boolean; gauche: string; droite: string;
}) {
  return (
    <div className="bg-surface-container-lowest p-5 rounded shadow-sm relative overflow-hidden flex flex-col justify-between">
      <div className={`absolute left-0 top-0 bottom-0 w-1 ${liseret}`} />
      <div className="flex items-start justify-between gap-2">
        <span className={`font-label-sm text-label-sm font-bold uppercase tracking-wider ${titreCouleur}`}>{titre}</span>
        <div className={`w-8 h-8 rounded flex items-center justify-center shrink-0 ${teinte}`}>
          <Icone nom={icone} className="text-lg" />
        </div>
      </div>
      <div className="mt-4 flex items-baseline gap-2">
        <span className={`${petite ? "font-headline-md text-headline-md font-code-num" : "font-headline-xl text-headline-xl"} font-bold ${valeurCouleur}`}>{valeur}</span>
        <span className="font-label-sm text-label-sm text-on-surface-variant">{unite}</span>
      </div>
      <div className="mt-3 flex items-center justify-between gap-2 font-label-sm text-label-sm text-on-surface-variant">
        <span className="text-primary font-semibold">{gauche}</span>
        <span className="font-code-num text-code-num">{droite}</span>
      </div>
    </div>
  );
}

const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary";
const LIBELLE = "block font-label-md text-label-md text-on-surface font-semibold mb-1";

function useRetrait() {
  const client = useQueryClient();
  const feedback = useFeedback();
  return async (chemin: string, titre: string) => {
    if (!(await feedback.confirm(titre, { confirmLabel: "Supprimer" }))) return;
    await feedback.run("Suppression…", async () => {
      await api(chemin, { method: "DELETE" });
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
    }, { success: { title: "Enregistrement retiré" }, error: "La suppression n'a pas abouti." });
  };
}

function erreurDe(error: unknown, repli: string): string | undefined {
  if (error instanceof ApiError) return error.message;
  if (error) return repli;
  return undefined;
}

function Editeur({ panneau, donnees, onClose }: { panneau: Panneau; donnees: Tableau; onClose: () => void }) {
  if (panneau.genre === "dossier") return <FormulaireDossier dossier={panneau.dossier} agents={donnees.agents} occupes={donnees.dossiers.map((item) => item.agent.matricule)} statuts={donnees.statuts} motifs={donnees.motifs} onClose={onClose} />;
  if (panneau.genre === "distinction") return <FormulaireDistinction distinction={panneau.distinction} onClose={onClose} />;
  return <FormulaireAction action={panneau.action} onClose={onClose} />;
}

function ListeAgents({ agents, value, onChange, requis = false, disabled = false }: { agents: AgentChoix[]; value: string; onChange: (valeur: string) => void; requis?: boolean; disabled?: boolean }) {
  return (
    <Select className={CHAMP} required={requis} disabled={disabled} value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">{requis ? "Choisir un agent…" : "Aucun"}</option>
      {agents.map((agent) => (
        <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.structure}</option>
      ))}
    </Select>
  );
}

function FormulaireDossier({ dossier, agents, occupes, statuts, motifs, onClose }: { dossier?: Dossier; agents: AgentChoix[]; occupes: string[]; statuts: Tableau["statuts"]; motifs: Motif[]; onClose: () => void }) {
  if (dossier?.automatique) return <FormulaireAdmission dossier={dossier} statuts={statuts} onClose={onClose} />;
  return <FormulaireCessation dossier={dossier} agents={agents} occupes={occupes} motifs={motifs.filter((item) => !item.automatique)} onClose={onClose} />;
}

function FormulaireAdmission({ dossier, statuts, onClose }: { dossier: Dossier; statuts: Tableau["statuts"]; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({
    entree_service: dossier.entree_service ?? "",
    statut: dossier.statut,
    statut_detail: dossier.statut_detail,
    age: "",
    decret: "",
    date_decret: "",
  });
  const envoi = useMutation({
    mutationFn: () => {
      const corps: Record<string, unknown> = {
        entree_service: saisie.entree_service,
        statut: saisie.statut,
        statut_detail: saisie.statut_detail,
      };
      if (saisie.age) {
        corps.age_limite = Number(saisie.age);
        corps.decret = saisie.decret;
        corps.date_decret = saisie.date_decret;
      }
      return api(`${ROUTE}dossiers/${dossier.id}/`, { method: "PATCH", body: JSON.stringify(corps) });
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
      feedback.toast("Dossier mis à jour");
      onClose();
    },
  });
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  return (
    <Modale titre="Dossier d'admission à la retraite" sousTitre={`${dossier.agent.nom_complet} · limite statutaire ${dossier.age_statutaire} ans`} icone="elderly" taille="lg" onClose={onClose} onSubmit={() => envoi.mutate()} libelleValider="Enregistrer" enCours={envoi.isPending} erreur={erreurDe(envoi.error, "Le dossier n'a pas été enregistré.")}>
      <div className="space-y-4">
        <p className="font-body-sm text-body-sm text-on-surface-variant">Âge retenu : {dossier.age_limite} ans{dossier.decret ? ` · décret ${dossier.decret}${dossier.date_decret ? ` du ${dateLongue(dossier.date_decret)}` : ""}` : ""}. L'admission est automatique. Pour repousser la limite, citez le décret présidentiel.</p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="block"><span className={LIBELLE}>Entrée en service</span><input className={CHAMP} type="date" value={saisie.entree_service} onChange={champ("entree_service")} /></label>
          <label className="block">
            <span className={LIBELLE}>Statut</span>
            <Select className={CHAMP} value={saisie.statut} onChange={champ("statut")}>
              {statuts.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
            </Select>
          </label>
        </div>
        <label className="block"><span className={LIBELLE}>Précision</span><input className={CHAMP} maxLength={160} value={saisie.statut_detail} onChange={champ("statut_detail")} /></label>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <label className="block"><span className={LIBELLE}>Nouvel âge (report)</span><input className={CHAMP} type="number" min={dossier.age_statutaire + 1} max={75} value={saisie.age} onChange={champ("age")} placeholder={`${dossier.age_statutaire + 1} à 75`} /></label>
          <label className="block"><span className={LIBELLE}>Décret présidentiel</span><input className={CHAMP} maxLength={80} value={saisie.decret} onChange={champ("decret")} placeholder="2026-000/PR" required={Boolean(saisie.age)} /></label>
          <label className="block"><span className={LIBELLE}>Date du décret</span><input className={CHAMP} type="date" value={saisie.date_decret} onChange={champ("date_decret")} required={Boolean(saisie.age)} /></label>
        </div>
      </div>
    </Modale>
  );
}

function FormulaireCessation({ dossier, agents, occupes, motifs, onClose }: { dossier?: Dossier; agents: AgentChoix[]; occupes: string[]; motifs: Motif[]; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({
    motif: String(dossier?.motif?.id ?? motifs[0]?.id ?? ""),
    matricule: dossier?.agent.matricule ?? "",
    date_cessation: dossier?.date_cessation ?? "",
    statut_detail: dossier?.statut_detail ?? "",
  });
  const envoi = useMutation({
    mutationFn: () => api(dossier ? `${ROUTE}dossiers/${dossier.id}/` : `${ROUTE}dossiers/`, {
      method: dossier ? "PATCH" : "POST",
      body: JSON.stringify({ ...saisie, motif: Number(saisie.motif) }),
    }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
      feedback.toast(dossier ? "Cessation mise à jour" : "Cessation enregistrée");
      onClose();
    },
  });
  const choix = agents.filter((agent) => agent.matricule === saisie.matricule || !occupes.includes(agent.matricule));
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  return (
    <Modale titre={dossier ? "Modifier la cessation" : "Enregistrer une cessation"} sousTitre="Démission, licenciement, révocation, décès et les autres motifs saisis." icone="gavel" taille="lg" onClose={onClose} onSubmit={() => envoi.mutate()} libelleValider="Enregistrer" enCours={envoi.isPending} erreur={erreurDe(envoi.error, "La cessation n'a pas été enregistrée.")}>
      <div className="space-y-4">
        <label className="block">
          <span className={LIBELLE}>Motif <span className="text-error">*</span></span>
          <Select className={CHAMP} required value={saisie.motif} onChange={champ("motif")}>
            {motifs.map((item) => <option key={item.id} value={item.id}>{item.libelle}</option>)}
          </Select>
        </label>
        <label className="block"><span className={LIBELLE}>Agent <span className="text-error">*</span></span><ListeAgents agents={choix} value={saisie.matricule} onChange={(valeur) => setSaisie({ ...saisie, matricule: valeur })} requis disabled={Boolean(dossier)} /></label>
        <label className="block"><span className={LIBELLE}>Date d'effet <span className="text-error">*</span></span><input className={CHAMP} required type="date" value={saisie.date_cessation} onChange={champ("date_cessation")} /></label>
        <label className="block"><span className={LIBELLE}>Précision</span><input className={CHAMP} maxLength={160} value={saisie.statut_detail} onChange={champ("statut_detail")} /></label>
      </div>
    </Modale>
  );
}

function FormulaireDistinction({ distinction, onClose }: { distinction?: Distinction; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({ rang: distinction?.rang ?? "", titre: distinction?.titre ?? "", detail: distinction?.detail ?? "", etat: distinction?.etat ?? "" });
  const envoi = useMutation({
    mutationFn: () => api(distinction ? `${ROUTE}distinctions/${distinction.id}/` : `${ROUTE}distinctions/`, { method: distinction ? "PATCH" : "POST", body: JSON.stringify(saisie) }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
      feedback.toast(distinction ? "Distinction mise à jour" : "Distinction ajoutée");
      onClose();
    },
  });
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  return (
    <Modale titre={distinction ? "Modifier la distinction" : "Ajouter une distinction"} icone="military_tech" taille="lg" onClose={onClose} onSubmit={() => envoi.mutate()} enCours={envoi.isPending} erreur={erreurDe(envoi.error, "La distinction n'a pas été enregistrée.")}>
      <div className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="block"><span className={LIBELLE}>Rang <span className="text-error">*</span></span><input className={CHAMP} required maxLength={12} value={saisie.rang} onChange={champ("rang")} placeholder="OR" /></label>
          <label className="block"><span className={LIBELLE}>État</span><input className={CHAMP} maxLength={80} value={saisie.etat} onChange={champ("etat")} /></label>
        </div>
        <label className="block"><span className={LIBELLE}>Intitulé <span className="text-error">*</span></span><input className={CHAMP} required maxLength={200} value={saisie.titre} onChange={champ("titre")} /></label>
        <label className="block"><span className={LIBELLE}>Détail</span><input className={CHAMP} maxLength={240} value={saisie.detail} onChange={champ("detail")} /></label>
      </div>
    </Modale>
  );
}

function FormulaireAction({ action, onClose }: { action?: ActionRetraite; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({ titre: action?.titre ?? "", detail: action?.detail ?? "", quand: action?.quand ?? "", valeur: action?.valeur ?? "" });
  const envoi = useMutation({
    mutationFn: () => api(action ? `${ROUTE}actions/${action.id}/` : `${ROUTE}actions/`, { method: action ? "PATCH" : "POST", body: JSON.stringify(saisie) }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
      feedback.toast(action ? "Action mise à jour" : "Action ajoutée");
      onClose();
    },
  });
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  return (
    <Modale titre={action ? "Modifier l'action" : "Ajouter une action"} icone="volunteer_activism" taille="lg" onClose={onClose} onSubmit={() => envoi.mutate()} enCours={envoi.isPending} erreur={erreurDe(envoi.error, "L'action n'a pas été enregistrée.")}>
      <div className="space-y-4">
        <label className="block"><span className={LIBELLE}>Intitulé <span className="text-error">*</span></span><input className={CHAMP} required maxLength={160} value={saisie.titre} onChange={champ("titre")} /></label>
        <label className="block"><span className={LIBELLE}>Détail</span><input className={CHAMP} maxLength={200} value={saisie.detail} onChange={champ("detail")} /></label>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="block"><span className={LIBELLE}>Échéance</span><input className={CHAMP} maxLength={120} value={saisie.quand} onChange={champ("quand")} /></label>
          <label className="block"><span className={LIBELLE}>Indicateur</span><input className={CHAMP} maxLength={80} value={saisie.valeur} onChange={champ("valeur")} /></label>
        </div>
      </div>
    </Modale>
  );
}
