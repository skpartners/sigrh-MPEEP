import { useQuery } from "@tanstack/react-query";
import { ApiError, api } from "../../../api/client";
import { Icone } from "../../../ui/Icone";
import { type ColonnesInstructions, type ContenuFiche, type NatureDossier } from "../BordereauFiche";
import { type Personne } from "../SelecteurPersonnes";

export const CARTE = "rounded-xl border border-hairline bg-surface-container-lowest";

export const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

export const ZONE = `${CHAMP} resize-y`;

type Fiche = Personne;

export type Ligne = {
  id: number;
  reference: string;
  nature: NatureDossier;
  nature_libelle: string;
  objet: string;
  provenance: string;
  reference_courrier: string;
  date_courrier: string | null;
  recu_le: string;
  traitement: string;
  delai: string | null;
  jours_restants: number | null;
  en_retard: boolean;
  prochaine_relance: string | null;
  a_relancer: boolean;
  statut: "en_attente" | "en_cours" | "traite_provisoire" | "traite";
  statut_libelle: string;
  cycle: number;
  cloture_auto: boolean;
  confidentiel: boolean;
  urgent: boolean;
  jours_ouvert: number;
  enregistre_par: Fiche | null;
  responsable_suivi: Fiche | null;
  responsable_execution: Fiche | null;
  imputes: { nom_complet: string; terminee: boolean }[];
  piece_nom: string;
  roles: string[];
  a_traiter_par_moi: boolean;
};

export type Imputation = {
  id: number;
  de: Fiche | null;
  a: Fiche;
  a_service: string;
  saisie_par: Fiche | null;
  instruction: string;
  instructions_cochees: string[];
  delai: string | null;
  imputee_le: string;
  vue_le: string;
  terminee_le: string;
  compte_rendu: string;
  jours: number;
  moi: boolean;
};

export type Detail = Ligne & {
  imputations: Imputation[];
  journal: { auteur: string; nature: string; nature_libelle: string; texte: string; cree_le: string }[];
  droits: { imputer: boolean; avancer: boolean; changer_statut: boolean; traiter_definitivement: boolean; relancer: boolean; rouvrir: boolean; modifier: boolean };
  fiche: ContenuFiche;
};

export type Liste = { peut_enregistrer: boolean; peut_confier_tache: boolean; instructions: ColonnesInstructions; dossiers: Ligne[] };

type Onglet = "a_traiter" | "suivis" | "traites";

export type FiltreNature = "toutes" | NatureDossier;

/** Les champs qui n'existent que pour un courrier : une tâche n'a ni expéditeur, ni référence, ni date d'arrivée. */
export const COURRIER_SEULEMENT = ["provenance", "reference_courrier", "date_courrier", "recu_le"];

/** Les mots qui changent selon que le dossier est un courrier imputé ou une tâche confiée. */
export const MOTS = {
  courrier: { verbe: "Imputer", fait: "imputé", dossier: "dossier", action: "Dossier imputé" },
  tache: { verbe: "Confier", fait: "confié", dossier: "tâche", action: "Tâche confiée" },
} as const;

export const TON_STATUT: Record<Ligne["statut"], string> = {
  en_attente: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
  en_cours: "bg-primary/10 text-primary",
  traite_provisoire: "bg-secondary-container text-on-secondary-container",
  traite: "bg-surface-container text-on-surface-variant",
};

export const messageErreur = (cause: unknown, defaut: string) => (cause instanceof ApiError ? cause.message : defaut);

const RANG_STATUT: Record<Ligne["statut"], number> = { en_cours: 0, en_attente: 1, traite_provisoire: 2, traite: 3 };

/** Ordre des listes de suivi : urgence signalée d'abord, puis les dossiers en cours, puis le délai le plus proche (les retards en tête, sans délai à la fin). */
export function comparerDossiers(a: Ligne, b: Ligne): number {
  const urgence = Number(b.urgent && b.statut !== "traite") - Number(a.urgent && a.statut !== "traite");
  if (urgence) return urgence;
  const statut = RANG_STATUT[a.statut] - RANG_STATUT[b.statut];
  if (statut) return statut;
  const delaiA = a.delai ?? "9999-12-31";
  const delaiB = b.delai ?? "9999-12-31";
  return delaiA < delaiB ? -1 : delaiA > delaiB ? 1 : 0;
}

export function delaiTexte(dossier: Pick<Ligne, "jours_restants" | "en_retard" | "statut">): string {
  if (dossier.statut === "traite" || dossier.jours_restants === null) return "";
  if (dossier.en_retard) return `En retard de ${-dossier.jours_restants} j`;
  if (dossier.jours_restants === 0) return "À rendre aujourd'hui";
  return `${dossier.jours_restants} j restants`;
}

export const jours = (nombre: number) => `${nombre} jour${nombre > 1 ? "s" : ""}`;

/** Les cases « Instructions » du bordereau, données par le serveur avec la liste (même requête : le cache est partagé). */
export function useCasesInstructions(): ColonnesInstructions {
  const liste = useQuery({ queryKey: ["dossiers"], queryFn: () => api<Liste>("/api/v1/dossiers/") });
  return liste.data?.instructions ?? [];
}

export type Vue = Onglet | "retard" | "relance";

/** Ce que montre la table selon l'indicateur choisi, et ce qu'elle dit quand elle est vide. */
export const VUES: Record<Vue, { titre: string; vide: string }> = {
  a_traiter: { titre: "À traiter par vous", vide: "Aucun dossier ni aucune tâche ne vous est confié en ce moment." },
  suivis: { titre: "Suivis", vide: "Vous ne suivez aucun autre dossier ni aucune autre tâche en cours." },
  traites: { titre: "Traités", vide: "Rien de traité pour le moment." },
  retard: { titre: "En retard", vide: "Aucun dossier ni aucune tâche en retard." },
  relance: { titre: "À relancer", vide: "Aucune relance à faire pour le moment." },
};

/** Courrier ou tâche, d'un coup d'œil dans la liste et sur la fiche. */
export function BadgeNature({ nature, libelle }: { nature: NatureDossier; libelle: string }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-label-sm text-label-sm ${nature === "tache" ? "bg-secondary-container text-on-secondary-container" : "bg-surface-container text-on-surface-variant"}`}>
      <Icone nom={nature === "tache" ? "assignment" : "mail"} className="text-sm" />{libelle}
    </span>
  );
}

export type Action = "imputer" | "note" | "provisoire" | "definitif" | "relancer" | "rouvrir" | "modifier" | "fiche" | { terminer: Imputation };

export function Info({ libelle, valeur, large = false }: { libelle: string; valeur: string; large?: boolean }) {
  return (
    <div className={large ? "sm:col-span-2 lg:col-span-3" : ""}>
      <dt className="font-label-sm text-label-sm text-on-surface-variant">{libelle}</dt>
      <dd className="whitespace-pre-line font-body-md text-body-md text-on-surface">{valeur}</dd>
    </div>
  );
}

export function CaseClotureAuto({ valeur, onChange, tache = false }: { valeur: boolean; onChange: (valeur: boolean) => void; tache?: boolean }) {
  return (
    <label className="flex items-start gap-2 font-label-md text-label-md text-on-surface">
      <input type="checkbox" className="mt-1" checked={valeur} onChange={(event) => onChange(event.target.checked)} />
      <span>
        Clôture automatique
        <span className="block font-body-sm text-body-sm font-normal text-on-surface-variant">
          {tache
            ? "La tâche est traitée définitivement dès que chacun a rendu sa part. Sans effet si elle est « traitée, suite attendue »."
            : "Le dossier est traité définitivement dès que chacun a rendu sa part. Sans effet s'il est « traité, suite attendue »."}
        </span>
      </span>
    </label>
  );
}
