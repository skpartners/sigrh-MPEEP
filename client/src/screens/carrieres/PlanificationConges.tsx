import { tamponner } from "../../ui/Tampon";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { ApiError, api } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";
import { Pagination, usePagination } from "../../ui/Pagination";
import { Icone } from "../../ui/Icone";
import { annoncerAttente } from "../../hors-ligne/dossier";
import { apiHorsLigne } from "../../hors-ligne/envoi";
import { CalendrierAnnuel, PERIODES_VIDES, resumePeriodes, totalJours, type Collegue, type Periodes } from "../../ui/CalendrierAnnuel";

type Mouvement = { auteur: string; action: string; motif: string; debut: string | null; fin: string | null; debut2?: string | null; fin2?: string | null; quand: string };
type Plan = {
  id: number;
  exercice: number;
  matricule: string;
  nom: string;
  fonction: string;
  structure: string;
  debut: string;
  fin: string;
  debut2: string | null;
  fin2: string | null;
  origine: string;
  origine_libelle: string;
  palier: string;
  palier_libelle: string;
  chez: string;
  moi: boolean;
  droit: number | null;
  traitable: boolean;
  blocage: string;
  /** Parcours de validation : fait, en cours (avec la personne chez qui il se trouve) ou en attente. */
  etapes: { libelle: string; etat: "fait" | "en_cours" | "attente"; chez: string }[];
  mouvements: Mouvement[];
};
type AgentSansDate = { matricule: string; nom: string; fonction: string; droit: number | null };
type Reprise = { id: number; plan: number; agent: string; demandeur: string; debut: string; fin: string; debut2: string | null; fin2: string | null; motif: string; palier: string; traitable: boolean };
type Chevauchement = { agents: { matricule: string; nom: string }[]; debut: string; fin: string; jours: number };
type Centralise = {
  participants: number;
  deposes: number;
  sans_calendrier: number;
  structures: { structure: string; plans: number; par_palier: Record<string, number>; chevauchements: Chevauchement[] }[];
};
type Tableau = {
  /**
   * `final` : le DRH, qui englobe les fonctions du sous-directeur du personnel, ou le DAAF qui assume son intérim tant qu'il n'est pas nommé.
   * `sd` : le sous-directeur du personnel, qui valide avant le DAAF tant que le DRH n'est pas nommé.
   */
  role: "final" | "sd" | "drh" | "rh" | "chef" | "agent";
  exercice: number;
  exercices: number[];
  droit_moi: number | null;
  collegues: Collegue[];
  formulaire: boolean;
  sans_dates: AgentSansDate[];
  chevauchements: Chevauchement[];
  compteurs: { chez_moi: number; chez_hierarchie: number; chez_rh: number; chez_sd: number; chez_final: number; publies: number };
  valideur_final: string;
  /** Étape du sous-directeur du personnel : active seulement tant que le DRH n'est pas nommé. */
  etape_sd: boolean;
  /** Qui reçoit les calendriers après l'équipe RH. */
  apres_rh: string;
  centralise?: Centralise;
  plans: Plan[];
  reprises: Reprise[];
};

const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
export const CLE = ["planification-conges"];

function iso(annee: number, mois: number, jour: number): string {
  return `${annee}-${String(mois + 1).padStart(2, "0")}-${String(jour).padStart(2, "0")}`;
}

function lire(valeur: string): { annee: number; mois: number } {
  const [annee, mois] = valeur.split("-").map(Number);
  return { annee, mois: mois - 1 };
}

function dateCourte(valeur: string): string {
  return `${valeur.slice(8, 10)}/${valeur.slice(5, 7)}/${valeur.slice(0, 4)}`;
}

function couvre(jourIso: string, debut: string, fin: string): boolean {
  return Boolean(debut && fin && jourIso >= debut && jourIso <= fin);
}

function message(erreur: unknown): string {
  return erreur instanceof ApiError ? erreur.message : "L'opération n'a pas abouti.";
}

function phrase(donnees: Tableau): string {
  if (donnees.role === "final" || donnees.role === "drh" || donnees.role === "sd") return "Situation centralisée des congés. Le calendrier de chaque agent est validé par son N+1 : vous n'avez aucun visa à donner à cette étape.";
  if (donnees.role === "rh") return "Le calendrier de chaque agent est validé par son N+1. L'équipe RH ne valide que ceux des agents qui n'ont pas de N+1, et suit la situation centralisée.";
  if (donnees.role === "chef") return "Vous voyez les calendriers de tous vos collaborateurs et leurs chevauchements. Harmonisez-les, puis validez l'année pour toute l'équipe : le calendrier est validé dès votre validation.";
  return "";
}
/**
 * Calendrier annuel des congés, toujours ouvert chez l'agent : l'agent choisit ses dates, son N+1 voit les chevauchements,
 * harmonise et valide l'année pour son équipe : sa validation suffit. Le DRH ne voit que la situation centralisée.
 * `personnel` : la version de l'espace de l'agent (choix de ses dates et état de ses dates), sans la gestion.
 */
/** Calendriers annuels qui attendent la validation de l'utilisateur connecté (comptés avec ses demandes à viser). */
export function useCalendriersAValider(): number {
  const page = useQuery({ queryKey: [...CLE, null], queryFn: () => api<Tableau>("/api/v1/conges/planification/") });
  return page.data && page.data.role !== "agent" ? page.data.compteurs.chez_moi : 0;
}

/** `equipe` : Mon espace. Un responsable y voit les calendriers de ses collaborateurs ; un rôle de validation centrale (RH, sous-directeur, validation finale) n'y reçoit que ce qu'il doit valider. La situation de tout le personnel est dans GRH › Suivi des congés. */
export function PlanificationConges({ personnel = false, equipe = false }: { personnel?: boolean; equipe?: boolean }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [exercice, setExercice] = useState<number | null>(null);
  const page = useQuery({
    queryKey: [...CLE, exercice],
    queryFn: () => api<Tableau>(`/api/v1/conges/planification/${exercice ? `?exercice=${exercice}` : ""}`),
    // Les calendriers, validés ou non, se mettent à jour d'eux-mêmes.
    refetchInterval: 15_000,
  });
  const donnees = page.data;
  const annee = donnees?.exercice ?? new Date().getFullYear();
  const maintenant = new Date();
  const [mois, setMois] = useState({ annee: maintenant.getFullYear(), mois: maintenant.getMonth() });
  const [periodes, setPeriodes] = useState<Periodes>(PERIODES_VIDES);
  const { debut, fin } = periodes;
  const [choix, setChoix] = useState<Plan | null>(null);
  const [manquant, setManquant] = useState<AgentSansDate | null>(null);
  const [motif, setMotif] = useState("");
  const [reprise, setReprise] = useState(false);
  const [chevauchementsVus, setChevauchementsVus] = useState(false);

  const invalider = () => void client.invalidateQueries({ queryKey: CLE });
  const corps = (autre: Record<string, unknown> = {}) => JSON.stringify({ exercice: annee, ...autre });
  const deposer = useMutation({
    mutationFn: () => apiHorsLigne("/api/v1/conges/planification/deposer/", { corps: { exercice: annee, ...periodes }, libelle: `Calendrier de congés ${annee}`, capacite: "conge" }),
    onSuccess: (resultat) => {
      // Sans connexion, les dates choisies restent affichées : elles ne sont pas encore chez le supérieur.
      if (resultat.enAttente) annoncerAttente(feedback, resultat.action);
      else { feedback.toast("Dates transmises à votre supérieur"); setPeriodes(PERIODES_VIDES); }
      invalider();
    },
  });
  const fixer = useMutation({
    mutationFn: () => api("/api/v1/conges/planification/fixer/", { method: "POST", body: corps({ matricule: manquant?.matricule, ...periodes }) }),
    onSuccess: () => { feedback.toast("Dates fixées, l'agent est notifié"); setManquant(null); setPeriodes(PERIODES_VIDES); invalider(); },
  });
  const validerEquipe = useMutation({
    mutationFn: () => api("/api/v1/conges/planification/valider-equipe/", { method: "POST", body: corps({ chevauchements_acceptes: chevauchementsVus }) }),
    onSuccess: () => { tamponner("Validé"); feedback.toast("Calendrier de l'équipe validé et transmis"); setChevauchementsVus(false); invalider(); },
  });
  const soumettre = useMutation({
    mutationFn: () => api("/api/v1/conges/planification/soumettre/", { method: "POST", body: corps() }),
    onSuccess: () => { feedback.toast("Calendriers transmis à la validation finale"); invalider(); },
  });
  const transmettreFinal = useMutation({
    mutationFn: () => api("/api/v1/conges/planification/transmettre-final/", { method: "POST", body: corps() }),
    onSuccess: () => { feedback.toast(`Calendriers transmis au ${donnees?.valideur_final ?? "valideur final"}`); invalider(); },
  });
  const publier = useMutation({
    mutationFn: () => api("/api/v1/conges/planification/publier/", { method: "POST", body: corps() }),
    onSuccess: () => { tamponner("Validé"); feedback.toast("Calendriers validés et notifiés"); invalider(); },
  });
  const transmettre = useMutation({
    mutationFn: (plan: Plan) => api(`/api/v1/conges/planification/${plan.id}/transmettre/`, { method: "POST", body: JSON.stringify({ ...periodes, debut: debut || plan.debut, fin: fin || plan.fin, motif }) }),
    onSuccess: () => { feedback.toast("Plan transmis"); setChoix(null); setMotif(""); invalider(); },
  });
  const renvoyer = useMutation({
    mutationFn: (plan: Plan) => api(`/api/v1/conges/planification/${plan.id}/renvoyer/`, { method: "POST", body: JSON.stringify({ ...periodes, debut: debut || plan.debut, fin: fin || plan.fin, motif }) }),
    onSuccess: () => { feedback.toast("Plan renvoyé à l'équipe RH"); setChoix(null); setMotif(""); invalider(); },
  });
  const demander = useMutation({
    mutationFn: (plan: Plan) => api(`/api/v1/conges/planification/${plan.id}/reprise/`, { method: "POST", body: JSON.stringify({ ...periodes, motif }) }),
    onSuccess: () => { feedback.toast("Demande transmise à votre hiérarchie"); setReprise(false); setMotif(""); invalider(); },
  });
  const suivre = useMutation({
    mutationFn: ({ id, sens }: { id: number; sens: string }) => api(`/api/v1/conges/planification/reprises/${id}/`, { method: "POST", body: JSON.stringify({ sens, motif }) }),
    onSuccess: () => { feedback.toast("Demande traitée"); setMotif(""); invalider(); },
  });

  const plans = donnees?.plans ?? [];
  const pages = usePagination(plans, `${mois.annee}-${mois.mois}`, 6);
  const longueur = useMemo(() => new Date(mois.annee, mois.mois + 1, 0).getDate(), [mois]);

  function ouvrirPlan(plan: Plan) {
    setManquant(null);
    setChoix(plan);
    setPeriodes({ debut: plan.debut, fin: plan.fin, debut2: plan.debut2 ?? "", fin2: plan.fin2 ?? "" });
    setMotif("");
    setMois(lire(plan.debut));
  }

  function ouvrirManquant(agent: AgentSansDate) {
    setChoix(null);
    setManquant(agent);
    setPeriodes(PERIODES_VIDES);
    setMotif("");
  }

  if (page.isLoading || !donnees) return null;
  // Hors de l'espace personnel, ce bloc ne sert qu'à celui qui valide : un agent sans équipe n'y voit rien.
  if (!personnel && donnees.role === "agent") return null;
  const validationCentrale = equipe && !personnel && donnees.role !== "chef";
  if (validationCentrale && !(donnees.compteurs.chez_rh > 0 || donnees.compteurs.chez_sd > 0 || donnees.compteurs.chez_final > 0)) return null;
  const droitMoi = donnees.droit_moi;
  const joursChoisis = totalJours(periodes);
  // Pourquoi « Planifier mes congés » est désactivé ; vide quand le bouton est actif.
  const raisonValidation = deposer.isPending
    ? "Envoi de vos dates en cours."
    : !debut || !fin
      ? "Choisissez d'abord vos dates sur le calendrier : cliquez sur le premier jour, puis sur le dernier."
      : droitMoi && joursChoisis > droitMoi
        ? `Vous dépassez votre droit de ${joursChoisis - droitMoi} jour${joursChoisis - droitMoi > 1 ? "s" : ""} : réduisez vos périodes à ${droitMoi} jours au plus.`
        : "";
  const moi = donnees.plans.find((plan) => plan.moi);
  const gestion = !personnel && donnees.role !== "agent";
  const gabarit = (plan: Plan) => ({ debut: plan.debut, fin: plan.fin, debut2: plan.debut2 ?? "", fin2: plan.fin2 ?? "" });
  const erreur = deposer.error || fixer.error || validerEquipe.error || soumettre.error || transmettreFinal.error || publier.error || transmettre.error || renvoyer.error || demander.error;

  return (
    <section className="rounded-xl border border-hairline bg-surface-container-lowest p-5 space-y-4" aria-labelledby="titre-planification">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-3">
        <div>
          <h2 id="titre-planification" className="font-headline-sm text-headline-sm text-on-surface">Calendrier annuel des congés {annee}</h2>
          {phrase(donnees) ? <p className="font-body-sm text-body-sm text-on-surface-variant mt-1 max-w-3xl">{phrase(donnees)}</p> : null}
        </div>
        {personnel ? null : (
          <div className="flex flex-wrap items-center gap-2">
            {donnees.exercices.length > 1 ? (
              <label className="flex items-center gap-2 font-label-md text-label-md text-on-surface">
                Exercice
                <select className="h-10 px-2 rounded border border-outline-variant bg-surface-container-lowest" value={annee} onChange={(event) => setExercice(Number(event.target.value))}>
                  {donnees.exercices.map((item) => <option key={item} value={item}>{item}</option>)}
                </select>
              </label>
            ) : null}
            {donnees.role === "rh" && donnees.compteurs.chez_rh > 0 ? (
              <button type="button" className={BOUTON_PRIMAIRE} disabled={soumettre.isPending} onClick={() => soumettre.mutate()}>
                Valider {donnees.compteurs.chez_rh} calendrier{donnees.compteurs.chez_rh > 1 ? "s" : ""} sans N+1
              </button>
            ) : null}
            {donnees.role === "sd" && donnees.compteurs.chez_sd > 0 ? (
              <button type="button" className={BOUTON_PRIMAIRE} disabled={transmettreFinal.isPending} onClick={() => transmettreFinal.mutate()}>
                Valider {donnees.compteurs.chez_sd} calendrier{donnees.compteurs.chez_sd > 1 ? "s" : ""} et les transmettre au {donnees.valideur_final}
              </button>
            ) : null}
            {donnees.role === "final" && donnees.compteurs.chez_final > 0 ? (
              <button type="button" className={BOUTON_PRIMAIRE} disabled={publier.isPending} onClick={() => publier.mutate()}>
                Valider {donnees.compteurs.chez_final} calendrier{donnees.compteurs.chez_final > 1 ? "s" : ""}
              </button>
            ) : null}
          </div>
        )}
      </div>
      {erreur ? <p className="text-error font-body-sm text-body-sm" role="alert">{message(erreur)}</p> : null}

      {/* Le formulaire personnel est dans le profil de l'agent ; les écrans de gestion n'affichent que l'équipe. */}
      {donnees.formulaire && personnel ? (
        <div className="space-y-3">
          {/* Plié par défaut : le calendrier est grand, on ne l'ouvre que pour choisir ses dates. */}
          <details className="group rounded-xl border border-hairline p-3">
            <summary className="flex cursor-pointer flex-wrap items-center gap-2 font-label-lg text-label-lg font-bold text-on-surface">
              <Icone nom="expand_more" className="text-xl transition-transform group-open:rotate-180" />
              Mon calendrier {annee} · {moi ? "modifier mes dates" : "choisir mes dates"}
              <span className="font-body-sm text-body-sm font-normal text-on-surface-variant">{resumePeriodes(periodes) || "Aucune période choisie"}</span>
            </summary>
            <div className="mt-3 space-y-3">
              <CalendrierAnnuel annee={annee} valeur={periodes} onChange={setPeriodes} droit={donnees.droit_moi} collegues={donnees.collegues} />
            </div>
          </details>
          <div className="flex flex-wrap items-center justify-end gap-3">
            {/* L'infobulle est portée par l'enveloppe : un bouton désactivé ne reçoit pas le survol. */}
            <span title={raisonValidation} className={raisonValidation ? "cursor-not-allowed" : undefined}>
              <button type="button" className={BOUTON_PRIMAIRE} disabled={Boolean(raisonValidation)} aria-describedby={raisonValidation ? "raison-validation" : undefined} onClick={() => deposer.mutate()}>Planifier mes congés</button>
            </span>
            {raisonValidation ? <span id="raison-validation" className="sr-only">{raisonValidation}</span> : null}
          </div>
        </div>
      ) : null}

      {personnel && !donnees.formulaire && donnees.collegues.length > 0 ? (
        <details open className="rounded-xl border border-hairline p-3">
          <summary className="cursor-pointer font-label-lg text-label-lg font-bold text-on-surface">Calendrier de ma structure</summary>
          <div className="mt-3">
            <CalendrierAnnuel annee={annee} valeur={moi ? gabarit(moi) : PERIODES_VIDES} onChange={() => undefined} lecture collegues={donnees.collegues} />
          </div>
        </details>
      ) : null}

      {moi && personnel && moi.palier === "publie" ? (
        <details className="rounded-lg bg-surface-container-low px-4 py-2.5 font-body-sm text-body-sm text-on-surface">
          <summary className="flex cursor-pointer flex-wrap items-center gap-2">
            <Icone nom="check_circle" className="text-lg text-primary" />
            <span><span className="font-label-md text-label-md font-bold">Calendrier {annee} validé</span> : {resumePeriodes(gabarit(moi))}</span>
            <button type="button" className="ml-auto rounded px-3 py-1 font-label-sm text-label-sm font-bold text-primary hover:bg-surface-container" onClick={(evenement) => { evenement.preventDefault(); ouvrirPlan(moi); setReprise(true); }}>
              Demander une modification
            </button>
          </summary>
          <ol className="mt-3 space-y-1.5" aria-label="Étapes de validation de votre planification">
            {moi.etapes.map((etape) => (
              <li key={etape.libelle} className="flex items-center gap-2">
                <Icone nom="check_circle" className="text-lg text-primary" />
                <span className="font-semibold text-on-surface">{etape.libelle}</span>
              </li>
            ))}
          </ol>
        </details>
      ) : moi && personnel ? (
        <div className="rounded-lg bg-surface-container-low p-4 font-body-sm text-body-sm text-on-surface">
          <span className="font-label-md text-label-md font-bold">Vos congés {annee}</span> : {resumePeriodes(gabarit(moi))} · {moi.palier_libelle}{moi.chez ? ` (chez ${moi.chez})` : ""}.
          {moi.palier === "hierarchie" ? " Votre responsable ne les a pas encore validés : vous pouvez les modifier." : ""}
          <ol className="mt-3 space-y-1.5" aria-label="Étapes de validation de votre planification">
            {moi.etapes.map((etape) => (
              <li key={etape.libelle} className="flex items-center gap-2">
                <Icone
                  nom={etape.etat === "fait" ? "check_circle" : etape.etat === "en_cours" ? "pending" : "radio_button_unchecked"}
                  className={`text-lg ${etape.etat === "fait" ? "text-primary" : etape.etat === "en_cours" ? "text-attention" : "text-on-surface-variant"}`}
                />
                <span className={etape.etat === "attente" ? "text-on-surface-variant" : "font-semibold text-on-surface"}>{etape.libelle}</span>
                {etape.etat === "en_cours" ? <span className="text-on-surface-variant">· en ce moment{etape.chez ? ` chez ${etape.chez}` : ""}</span> : null}
              </li>
            ))}
          </ol>
        </div>
      ) : null}

      {gestion && donnees.role === "chef" && donnees.chevauchements.length > 0 ? (
        <Chevauchements titre="Chevauchements dans votre équipe" liste={donnees.chevauchements} />
      ) : null}

      {gestion && donnees.role === "chef" && donnees.compteurs.chez_moi > 0 ? (
        <div className="rounded-lg border border-hairline p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-2">
            <p className="font-label-lg text-label-lg text-on-surface">{donnees.compteurs.chez_moi} calendrier{donnees.compteurs.chez_moi > 1 ? "s" : ""} de votre équipe attendent votre validation</p>
            {donnees.chevauchements.length > 0 ? (
              <label className="flex items-center gap-2 font-label-md text-label-md text-on-surface">
                <input type="checkbox" checked={chevauchementsVus} onChange={(event) => setChevauchementsVus(event.target.checked)} />
                J'ai examiné les chevauchements et je les accepte
              </label>
            ) : null}
          </div>
          <button type="button" className={BOUTON_PRIMAIRE} disabled={validerEquipe.isPending || (donnees.chevauchements.length > 0 && !chevauchementsVus)} onClick={() => validerEquipe.mutate()}>
            Valider l'année pour mon équipe
          </button>
        </div>
      ) : null}

      {gestion && !validationCentrale && donnees.sans_dates.length > 0 ? (
        <div className="space-y-3">
          <h3 className="font-label-lg text-label-lg text-on-surface">Collaborateurs sans calendrier</h3>
          <ul className="flex flex-wrap gap-2">
            {donnees.sans_dates.map((agent) => (
              <li key={agent.matricule}>
                <button type="button" className={manquant?.matricule === agent.matricule ? BOUTON_PRIMAIRE : BOUTON_SECONDAIRE} onClick={() => ouvrirManquant(agent)}>{agent.nom}</button>
              </li>
            ))}
          </ul>
          {manquant ? (
            <div className="space-y-3">
              <CalendrierAnnuel annee={annee} valeur={periodes} onChange={setPeriodes} droit={manquant.droit} />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="font-body-sm text-body-sm text-on-surface-variant">{debut && fin ? `${manquant.nom} · ${resumePeriodes(periodes)}` : `Choisissez la période de ${manquant.nom}.`}</p>
                <button type="button" className={BOUTON_PRIMAIRE} disabled={!debut || !fin || (Boolean(manquant.droit) && totalJours(periodes) !== manquant.droit) || fixer.isPending} onClick={() => fixer.mutate()}>Fixer ces congés</button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {gestion && !validationCentrale && donnees.centralise ? <SituationCentralisee centralise={donnees.centralise} etapeSd={donnees.etape_sd} /> : null}

      {gestion && !validationCentrale && plans.length > 0 ? (
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <h3 className="font-label-lg text-label-lg text-on-surface">Calendrier {MOIS[mois.mois]} {mois.annee}</h3>
            <Mois mois={mois} setMois={setMois} />
          </div>
          <div className="overflow-x-auto">
            <table className="tableau-fixe w-full border-separate border-spacing-0.5 text-center">
              <thead>
                <tr>
                  <th className="text-left font-label-sm text-label-sm text-on-surface-variant px-2">Agent</th>
                  {Array.from({ length: longueur }, (_, index) => (
                    <th key={index} className="font-label-sm text-label-sm text-on-surface-variant w-6">{index + 1}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {pages.visibles.map((plan) => (
                  <tr key={plan.id}>
                    <th className="text-left font-body-sm text-body-sm text-on-surface font-medium px-2 whitespace-nowrap">
                      <button type="button" className="hover:underline" onClick={() => ouvrirPlan(plan)}>{plan.nom}</button>
                    </th>
                    {Array.from({ length: longueur }, (_, index) => {
                      const jour = iso(mois.annee, mois.mois, index + 1);
                      const actif = couvre(jour, plan.debut, plan.fin) || Boolean(plan.debut2 && plan.fin2 && couvre(jour, plan.debut2, plan.fin2));
                      return <td key={jour} className={`h-6 rounded-sm ${actif ? "bg-primary" : "bg-surface-container-low"}`} title={actif ? plan.nom : undefined} />;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={pages.page} pages={pages.pages} total={pages.total} aller={pages.aller} libelle="plan" />
        </div>
      ) : null}

      {choix ? (
        <div className="rounded-lg border border-hairline p-4 space-y-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <p className="font-label-lg text-label-lg text-on-surface">{choix.nom}</p>
              <p className="font-body-sm text-body-sm text-on-surface-variant">{choix.fonction} · {choix.palier_libelle}{choix.chez ? ` · ${choix.chez}` : ""}{choix.origine === "chef" ? ` · ${choix.origine_libelle}` : ""}</p>
            </div>
            <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setChoix(null)}>Fermer</button>
          </div>
          <CalendrierAnnuel annee={annee} valeur={periodes} onChange={setPeriodes} droit={choix.droit} lecture={!(choix.traitable || choix.palier === "publie")} />
          {choix.mouvements.length > 0 ? (
            <ul className="space-y-1">
              {choix.mouvements.map((item) => (
                <li key={`${item.quand}-${item.action}`} className="font-body-sm text-body-sm text-on-surface-variant">
                  {item.quand} · {item.auteur} · {item.action}{item.motif ? ` — ${item.motif}` : ""}
                </li>
              ))}
            </ul>
          ) : null}
          {choix.blocage ? <p className="font-body-sm text-body-sm text-on-surface-variant">{choix.blocage}</p> : null}
          {choix.traitable ? (
            <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
              Explication, obligatoire si les dates changent
              <textarea className="h-20 px-3 py-2 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md" value={motif} onChange={(event) => setMotif(event.target.value)} />
            </label>
          ) : null}
          <div className="flex flex-wrap gap-2">
            {choix.traitable && choix.palier === "hierarchie" ? <button type="button" className={BOUTON_PRIMAIRE} onClick={() => transmettre.mutate(choix)}>Valider ce calendrier</button> : null}
            {choix.traitable && (choix.palier === "rh" || choix.palier === "sd" || choix.palier === "drh") ? <button type="button" className={BOUTON_PRIMAIRE} onClick={() => transmettre.mutate(choix)}>Enregistrer la modification</button> : null}
            {choix.traitable && (choix.palier === "sd" || choix.palier === "drh") ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => renvoyer.mutate(choix)}>Renvoyer à l'équipe RH</button> : null}
            {choix.palier === "publie" && (choix.moi || donnees.role === "rh") ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setReprise(true)}>Demander une modification</button> : null}
          </div>
        </div>
      ) : null}

      {donnees.reprises.length > 0 ? (
        <ul className="space-y-2">
          {donnees.reprises.map((item) => (
            <li key={item.id} className="rounded-lg bg-surface-container-low p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <p className="font-body-sm text-body-sm text-on-surface">{item.agent} demande {resumePeriodes({ debut: item.debut, fin: item.fin, debut2: item.debut2 ?? "", fin2: item.fin2 ?? "" })}. {item.motif}</p>
              {item.traitable ? (
                <span className="flex gap-2">
                  {item.palier === "sd" ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => suivre.mutate({ id: item.id, sens: "transmettre" })}>Transmettre</button> : null}
                  {item.palier !== "sd" ? <button type="button" className={BOUTON_PRIMAIRE} onClick={() => suivre.mutate({ id: item.id, sens: "accepter" })}>Accepter</button> : null}
                  {item.palier !== "sd" ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => suivre.mutate({ id: item.id, sens: "refuser" })}>Refuser</button> : null}
                </span>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}

      {reprise && choix ? (
        <Modale titre="Demander une modification" sousTitre="Votre supérieur (N+1) juge la demande ; l'équipe RH la voit." icone="edit_calendar" onClose={() => setReprise(false)} onSubmit={() => demander.mutate(choix)} enCours={demander.isPending} erreur={demander.isError ? message(demander.error) : undefined} libelleValider="Transmettre">
          <p className="font-body-sm text-body-sm text-on-surface-variant">{resumePeriodes(periodes) || "Aucune période choisie"}. Choisissez les jours sur le calendrier avant d'ouvrir cette fenêtre, ou indiquez le motif.</p>
          <label className="mt-3 flex flex-col gap-1 font-label-md text-label-md">Motif<textarea className={`${CHAMP} h-24 py-2`} required value={motif} onChange={(event) => setMotif(event.target.value)} /></label>
        </Modale>
      ) : null}
    </section>
  );
}

const CHAMP = "h-10 w-full px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface";

function Chevauchements({ titre, liste }: { titre: string; liste: Chevauchement[] }) {
  return (
    <div className="rounded-lg border border-error/40 bg-error-container/30 p-4 space-y-2" role="status">
      <h3 className="font-label-lg text-label-lg text-on-surface">{titre}</h3>
      <ul className="space-y-1">
        {liste.map((item) => (
          <li key={`${item.debut}-${item.agents.map((agent) => agent.matricule).join("-")}`} className="font-body-sm text-body-sm text-on-surface">
            {item.agents.map((agent) => agent.nom).join(" et ")} · du {dateCourte(item.debut)} au {dateCourte(item.fin)} ({item.jours} j)
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Situation centralisée : pour chaque structure, où en sont les calendriers et où ils se chevauchent. */
function SituationCentralisee({ centralise, etapeSd }: { centralise: Centralise; etapeSd: boolean }) {
  const donnees_sd = etapeSd;
  return (
    <div className="space-y-3">
      <h3 className="font-label-lg text-label-lg text-on-surface">Situation centralisée des congés</h3>
      <p className="font-body-sm text-body-sm text-on-surface-variant">
        {centralise.deposes} calendrier{centralise.deposes > 1 ? "s" : ""} déposé{centralise.deposes > 1 ? "s" : ""} sur {centralise.participants} agents · {centralise.sans_calendrier} sans calendrier.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left font-body-sm text-body-sm">
          <thead>
            <tr className="text-on-surface-variant font-label-sm text-label-sm">
              <th className="px-2 py-1">Structure</th>
              <th className="px-2 py-1">Calendriers</th>
              <th className="px-2 py-1">Chez l'agent</th>
              <th className="px-2 py-1">Chez le responsable</th>
              <th className="px-2 py-1">Équipe RH</th>
              {donnees_sd ? <th className="px-2 py-1">Sous-directeur</th> : null}
              <th className="px-2 py-1">Validation finale</th>
              <th className="px-2 py-1">Validés</th>
              <th className="px-2 py-1">Chevauchements</th>
            </tr>
          </thead>
          <tbody>
            {centralise.structures.map((ligne) => (
              <tr key={ligne.structure} className="border-t border-hairline align-top">
                <td className="px-2 py-1 text-on-surface">{ligne.structure}</td>
                <td className="px-2 py-1">{ligne.plans}</td>
                <td className="px-2 py-1">{ligne.par_palier.agent ?? 0}</td>
                <td className="px-2 py-1">{ligne.par_palier.hierarchie ?? 0}</td>
                <td className="px-2 py-1">{ligne.par_palier.rh ?? 0}</td>
                {donnees_sd ? <td className="px-2 py-1">{ligne.par_palier.sd ?? 0}</td> : null}
                <td className="px-2 py-1">{ligne.par_palier.drh ?? 0}</td>
                <td className="px-2 py-1">{ligne.par_palier.publie ?? 0}</td>
                <td className="px-2 py-1">
                  {ligne.chevauchements.length === 0 ? "Aucun" : (
                    <details>
                      <summary className="cursor-pointer text-error">{ligne.chevauchements.length}</summary>
                      <ul className="mt-1 space-y-0.5">
                        {ligne.chevauchements.map((item) => (
                          <li key={`${item.debut}-${item.agents.map((agent) => agent.matricule).join("-")}`}>
                            {item.agents.map((agent) => agent.nom).join(" et ")} · {dateCourte(item.debut)} – {dateCourte(item.fin)}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Mois({ mois, setMois }: { mois: { annee: number; mois: number }; setMois: (valeur: { annee: number; mois: number }) => void }) {
  function aller(delta: number) {
    const date = new Date(mois.annee, mois.mois + delta, 1);
    setMois({ annee: date.getFullYear(), mois: date.getMonth() });
  }
  return (
    <div className="flex items-center gap-2">
      <button type="button" className={BOUTON_SECONDAIRE} onClick={() => aller(-1)} aria-label="Mois précédent">‹</button>
      <span className="font-label-md text-label-md text-on-surface capitalize min-w-36 text-center">{MOIS[mois.mois]} {mois.annee}</span>
      <button type="button" className={BOUTON_SECONDAIRE} onClick={() => aller(1)} aria-label="Mois suivant">›</button>
    </div>
  );
}
