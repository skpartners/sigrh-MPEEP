import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ApiError, api, chargerMedia, telecharger } from "../../api/client";
import { dateCourte } from "../../ui/format";
import { Chargement } from "../../ui/Chargement";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { Pagination, usePagination } from "../../ui/Pagination";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";
import { AppChrome } from "../AppChrome";
import { LISTE_FIXE, PAGE } from "../grh/ui";
import { BordereauLecture, CasesInstructions, ChoixImputation, EnTeteBordereau, sansNumero, type ColonnesInstructions, type ContenuFiche, type NatureDossier } from "./BordereauFiche";
import { FilJournal, ParcoursEtapes } from "./ParcoursDossier";
import { SelecteurPersonnes, type Personne, type Service } from "./SelecteurPersonnes";

const CARTE = "rounded-xl border border-hairline bg-surface-container-lowest";
const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const ZONE = `${CHAMP} resize-y`;

type Fiche = Personne;
type Ligne = {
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
type Imputation = {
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
type Detail = Ligne & {
  imputations: Imputation[];
  journal: { auteur: string; nature: string; nature_libelle: string; texte: string; cree_le: string }[];
  droits: { imputer: boolean; avancer: boolean; changer_statut: boolean; traiter_definitivement: boolean; relancer: boolean; rouvrir: boolean; modifier: boolean };
  fiche: ContenuFiche;
};
type Liste = { peut_enregistrer: boolean; peut_confier_tache: boolean; instructions: ColonnesInstructions; dossiers: Ligne[] };
type Onglet = "a_traiter" | "suivis" | "traites";
type FiltreNature = "toutes" | NatureDossier;

/** Les champs qui n'existent que pour un courrier : une tâche n'a ni expéditeur, ni référence, ni date d'arrivée. */
const COURRIER_SEULEMENT = ["provenance", "reference_courrier", "date_courrier", "recu_le"];

/** Les mots qui changent selon que le dossier est un courrier imputé ou une tâche confiée. */
const MOTS = {
  courrier: { verbe: "Imputer", fait: "imputé", dossier: "dossier", action: "Dossier imputé" },
  tache: { verbe: "Confier", fait: "confié", dossier: "tâche", action: "Tâche confiée" },
} as const;

const TON_STATUT: Record<Ligne["statut"], string> = {
  en_attente: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
  en_cours: "bg-primary/10 text-primary",
  traite_provisoire: "bg-secondary-container text-on-secondary-container",
  traite: "bg-surface-container text-on-surface-variant",
};

const messageErreur = (cause: unknown, defaut: string) => (cause instanceof ApiError ? cause.message : defaut);

const RANG_STATUT: Record<Ligne["statut"], number> = { en_cours: 0, en_attente: 1, traite_provisoire: 2, traite: 3 };

/** Ordre des listes de suivi : urgence signalée d'abord, puis les dossiers en cours, puis le délai le plus proche (les retards en tête, sans délai à la fin). */
function comparerDossiers(a: Ligne, b: Ligne): number {
  const urgence = Number(b.urgent && b.statut !== "traite") - Number(a.urgent && a.statut !== "traite");
  if (urgence) return urgence;
  const statut = RANG_STATUT[a.statut] - RANG_STATUT[b.statut];
  if (statut) return statut;
  const delaiA = a.delai ?? "9999-12-31";
  const delaiB = b.delai ?? "9999-12-31";
  return delaiA < delaiB ? -1 : delaiA > delaiB ? 1 : 0;
}

function delaiTexte(dossier: Pick<Ligne, "jours_restants" | "en_retard" | "statut">): string {
  if (dossier.statut === "traite" || dossier.jours_restants === null) return "";
  if (dossier.en_retard) return `En retard de ${-dossier.jours_restants} j`;
  if (dossier.jours_restants === 0) return "À rendre aujourd'hui";
  return `${dossier.jours_restants} j restants`;
}

const jours = (nombre: number) => `${nombre} jour${nombre > 1 ? "s" : ""}`;

/** Les cases « Instructions » du bordereau, données par le serveur avec la liste (même requête : le cache est partagé). */
function useCasesInstructions(): ColonnesInstructions {
  const liste = useQuery({ queryKey: ["dossiers"], queryFn: () => api<Liste>("/api/v1/dossiers/") });
  return liste.data?.instructions ?? [];
}

type Vue = Onglet | "retard" | "relance";

/** Ce que montre la table selon l'indicateur choisi, et ce qu'elle dit quand elle est vide. */
const VUES: Record<Vue, { titre: string; vide: string }> = {
  a_traiter: { titre: "À traiter par vous", vide: "Aucun dossier ni aucune tâche ne vous est confié en ce moment." },
  suivis: { titre: "Suivis", vide: "Vous ne suivez aucun autre dossier ni aucune autre tâche en cours." },
  traites: { titre: "Traités", vide: "Rien de traité pour le moment." },
  retard: { titre: "En retard", vide: "Aucun dossier ni aucune tâche en retard." },
  relance: { titre: "À relancer", vide: "Aucune relance à faire pour le moment." },
};

/**
 * Mon espace › Dossiers en cours : la boussole du travail. Le courrier reçu est enregistré, imputé à des agents qui peuvent
 * l'imputer à leur tour ; chacun voit où en est le dossier, depuis combien de jours, et qui est dessus.
 * La page montre d'abord un petit tableau de bord (les indicateurs choisissent ce que la table affiche), puis la table ;
 * un clic sur une ligne ouvre le détail du dossier (adresse « ?dossier=… », le retour du navigateur revient à la table).
 */
export function DossiersEnCoursScreen() {
  const [params, setParams] = useSearchParams();
  const client = useQueryClient();
  const liste = useQuery({ queryKey: ["dossiers"], queryFn: () => api<Liste>("/api/v1/dossiers/") });
  const [choix, setChoix] = useState<Vue | null>(null);
  const [creation, setCreation] = useState<NatureDossier | null>(null);
  const [nature, setNature] = useState<FiltreNature>("toutes");
  const [recherche, setRecherche] = useState("");
  const idRecherche = useId();
  const choisi = Number(params.get("dossier")) || null;

  const donnees = liste.data;
  const ensemble = donnees?.dossiers ?? [];
  // Le filtre n'a de sens que si les deux sortes de dossiers sont là.
  const melange = ensemble.some((item) => item.nature === "courrier") && ensemble.some((item) => item.nature === "tache");
  const tous = melange && nature !== "toutes" ? ensemble.filter((item) => item.nature === nature) : ensemble;
  const aTraiter = tous.filter((item) => item.a_traiter_par_moi);
  const suivis = tous.filter((item) => item.statut !== "traite" && !item.a_traiter_par_moi);
  const traites = tous.filter((item) => item.statut === "traite");
  const ouverts = tous.filter((item) => item.statut !== "traite");
  const enRetard = ouverts.filter((item) => item.en_retard);
  const aRelancer = ouverts.filter((item) => item.a_relancer);
  const parVue: Record<Vue, Ligne[]> = { a_traiter: aTraiter, suivis, traites, retard: enRetard, relance: aRelancer };
  const vue: Vue = choix ?? (aTraiter.length > 0 ? "a_traiter" : "suivis");
  const terme = recherche.trim().toLowerCase();
  const lignes = (terme
    ? parVue[vue].filter((item) =>
        [item.reference, item.objet, item.provenance, item.reference_courrier, item.traitement, ...item.imputes.map((imputee) => imputee.nom_complet)].join(" ").toLowerCase().includes(terme),
      )
    : parVue[vue]
  ).slice().sort(comparerDossiers);

  // Dix dossiers par page ; la page revient à la première quand l'indicateur, la nature ou la recherche changent.
  const pagination = usePagination(lignes, `${vue}|${nature}|${terme}`, 10);

  const plusAncien = enRetard.reduce((pire, item) => Math.max(pire, -(item.jours_restants ?? 0)), 0);
  const delaiMoyen = traites.length ? Math.round(traites.reduce((somme, item) => somme + item.jours_ouvert, 0) / traites.length) : null;
  const aTraiterEnRetard = aTraiter.filter((item) => item.en_retard).length;
  const sorte = (groupe: Ligne[]) => {
    const courriers = groupe.filter((item) => item.nature === "courrier").length;
    const taches = groupe.length - courriers;
    return [courriers ? `${courriers} courrier${courriers > 1 ? "s" : ""}` : "", taches ? `${taches} tâche${taches > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ") || "Aucun";
  };
  const indicateurs: { vue: Vue; icone: string; libelle: string; valeur: number; detail: string; ton: string }[] = [
    {
      vue: "a_traiter",
      icone: "inbox",
      libelle: "À traiter par vous",
      valeur: aTraiter.length,
      detail: aTraiterEnRetard ? `dont ${aTraiterEnRetard} en retard` : aTraiter.length ? "dans les délais" : "rien en attente",
      ton: "bg-primary/10 text-primary",
    },
    {
      vue: "retard",
      icone: "schedule",
      libelle: "En retard",
      valeur: enRetard.length,
      detail: plusAncien > 0 ? `le plus ancien : ${jours(plusAncien)}` : "aucun retard",
      ton: "bg-error-container text-on-error-container",
    },
    {
      vue: "relance",
      icone: "notifications_active",
      libelle: "À relancer",
      valeur: aRelancer.length,
      detail: aRelancer.length ? "relance échue" : "aucune relance due",
      ton: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
    },
    { vue: "suivis", icone: "visibility", libelle: "Suivis", valeur: suivis.length, detail: sorte(suivis), ton: "bg-surface-container text-on-surface-variant" },
    {
      vue: "traites",
      icone: "task_alt",
      libelle: "Traités",
      valeur: traites.length,
      detail: delaiMoyen !== null ? `en ${jours(delaiMoyen)} en moyenne` : "aucun pour l'instant",
      ton: "bg-secondary-container text-on-secondary-container",
    },
  ];

  const ouvrir = (id: number) => setParams({ dossier: String(id) });

  const boutonsCreation = (
    <>
      {donnees?.peut_enregistrer ? (
        <button type="button" className={BOUTON_PRIMAIRE} onClick={() => setCreation("courrier")}>
          <Icone nom="mail" className="text-lg" />Imputer un courrier
        </button>
      ) : null}
      {donnees?.peut_confier_tache ? (
        <button type="button" className={donnees.peut_enregistrer ? BOUTON_SECONDAIRE : BOUTON_PRIMAIRE} onClick={() => setCreation("tache")}>
          <Icone nom="assignment" className="text-lg" />Confier une tâche
        </button>
      ) : null}
    </>
  );

  return (
    <AppChrome actions={choisi ? undefined : boutonsCreation}>
      <div className={PAGE}>
        {choisi ? (
          <>
            <div>
              <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setParams({})}>
                <Icone nom="arrow_back" className="text-lg" />Retour aux dossiers
              </button>
            </div>
            <DetailDossier id={choisi} />
          </>
        ) : (
          <>
            {liste.isPending ? <Chargement libelle="Chargement des dossiers…" /> : null}
            {liste.isError ? <p className="font-body-md text-body-md text-error" role="alert">{messageErreur(liste.error, "Les dossiers n'ont pas pu être chargés.")}</p> : null}

            {donnees ? (
              <>
                <section aria-label="Tableau de bord" className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
                  {indicateurs.map((item) => (
                    <button
                      key={item.vue}
                      type="button"
                      aria-pressed={vue === item.vue}
                      onClick={() => setChoix(item.vue)}
                      className={`flex items-center gap-3 rounded-xl border bg-surface-container-lowest p-4 text-left transition-colors hover:bg-surface-container-low ${vue === item.vue ? "border-primary ring-1 ring-primary" : "border-hairline"}`}
                    >
                      <span className={`flex size-10 shrink-0 items-center justify-center rounded-lg text-xl ${item.ton}`} aria-hidden="true">
                        <Icone nom={item.icone} />
                      </span>
                      <span className="min-w-0">
                        <span className={`block font-headline-sm text-headline-sm font-bold leading-none tabular-nums ${item.valeur ? "text-on-surface" : "text-on-surface-variant"}`}>{item.valeur}</span>
                        <span className="mt-1 block font-label-md text-label-md text-on-surface">{item.libelle}</span>
                        <span className="block truncate font-label-sm text-label-sm text-on-surface-variant">{item.detail}</span>
                      </span>
                    </button>
                  ))}
                </section>

                <section className={`${CARTE} overflow-hidden`} aria-label={VUES[vue].titre}>
                  <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                    <h2 className="flex items-center gap-2 font-headline-sm text-headline-sm font-bold text-on-surface">
                      {VUES[vue].titre}
                      <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-surface-container px-1.5 font-label-md text-label-md font-bold text-on-surface-variant">{lignes.length}</span>
                    </h2>
                    <div className="flex flex-wrap items-center gap-3">
                      {melange ? (
                        <div className="inline-flex flex-wrap gap-1 rounded-lg bg-surface-container-low p-1" role="group" aria-label="Nature">
                          {([
                            ["toutes", "Tout"],
                            ["courrier", "Courriers"],
                            ["tache", "Tâches"],
                          ] as [FiltreNature, string][]).map(([code, libelle]) => (
                            <button
                              key={code}
                              type="button"
                              aria-pressed={nature === code}
                              onClick={() => setNature(code)}
                              className={`rounded px-3 py-1 font-label-md text-label-md ${nature === code ? "bg-surface-container-lowest font-bold text-primary shadow-sm" : "text-on-surface-variant hover:text-on-surface"}`}
                            >
                              {libelle}
                            </button>
                          ))}
                        </div>
                      ) : null}
                      <div className="relative w-full sm:w-64">
                        <label htmlFor={idRecherche} className="sr-only">Rechercher un dossier</label>
                        <Icone nom="search" className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-lg text-on-surface-variant" />
                        <input
                          id={idRecherche}
                          type="search"
                          value={recherche}
                          onChange={(event) => setRecherche(event.target.value)}
                          placeholder="Objet, référence, agent…"
                          className="w-full rounded-lg border border-outline-variant bg-surface-container-lowest py-1.5 pl-9 pr-3 font-body-md text-body-md text-on-surface placeholder:text-on-surface-variant focus:outline-none focus:ring-2 focus:ring-primary"
                        />
                      </div>
                    </div>
                  </div>
                  {lignes.length === 0 ? (
                    <p className="border-t border-hairline px-4 py-8 text-center font-body-md text-body-md text-on-surface-variant">
                      {terme ? "Aucun résultat pour cette recherche." : VUES[vue].vide}
                    </p>
                  ) : (
                    <>
                      <TableDossiers lignes={pagination.visibles} traites={vue === "traites"} tachesSeules={lignes.every((item) => item.nature === "tache")} onOuvrir={ouvrir} />
                      <Pagination page={pagination.page} pages={pagination.pages} total={pagination.total} aller={pagination.aller} libelle="dossier" />
                    </>
                  )}
                </section>
              </>
            ) : null}
          </>
        )}

        {creation ? (
          <EnregistrerDossier
            nature={creation}
            onClose={() => setCreation(null)}
            onFait={(dossier) => {
              void client.invalidateQueries({ queryKey: ["dossiers"] });
              void client.invalidateQueries({ queryKey: ["dossiers-compteur"] });
              client.setQueryData(["dossier", dossier.id], dossier);
              setChoix("suivis");
              setNature("toutes");
              setRecherche("");
              setParams({ dossier: String(dossier.id) });
              setCreation(null);
            }}
          />
        ) : null}
      </div>
    </AppChrome>
  );
}

/**
 * La table des dossiers : une ligne par dossier, la ligne entière ouvre le détail. L'objet est un vrai lien (clavier, clic du
 * milieu, nouvel onglet) ; le clic ailleurs sur la ligne fait la même chose. Un liseré rouge marque les dossiers en retard.
 */
function TableDossiers({ lignes, traites, tachesSeules, onOuvrir }: { lignes: Ligne[]; traites: boolean; tachesSeules: boolean; onOuvrir: (id: number) => void }) {
  const entete = "whitespace-nowrap px-4 py-2.5 text-left font-label-sm text-label-sm font-semibold text-on-surface-variant";
  return (
    <div className="overflow-x-auto border-t border-hairline">
      <table className="w-full min-w-[60rem] border-collapse">
        <thead className="bg-surface-container-low">
          <tr>
            <th scope="col" className={entete}>Référence</th>
            <th scope="col" className={entete}>Objet</th>
            <th scope="col" className={entete}>{tachesSeules ? "Confiée à" : "Imputé à"}</th>
            <th scope="col" className={entete}>Statut</th>
            <th scope="col" className={entete}>Délai</th>
            <th scope="col" className={entete}>{traites ? "Traité en" : "Ouvert depuis"}</th>
            <th scope="col" className="w-10 px-2"><span className="sr-only">Ouvrir</span></th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((item) => {
            const retard = item.en_retard && item.statut !== "traite";
            const detail = item.nature === "tache" ? item.traitement : item.provenance;
            const autres = item.imputes.length - 2;
            return (
              <tr
                key={item.id}
                onClick={(event) => {
                  // Le lien de l'objet navigue déjà : ne pas ouvrir deux fois.
                  if (!(event.target as HTMLElement).closest("a")) onOuvrir(item.id);
                }}
                className="group cursor-pointer border-t border-hairline transition-colors hover:bg-surface-container-low"
              >
                <td className={`whitespace-nowrap px-4 py-3 align-top ${retard ? "shadow-[inset_3px_0_0_var(--color-error)]" : ""}`}>
                  <span className="block font-code-num text-label-sm text-on-surface-variant">{item.reference}</span>
                  <span className="mt-1 flex flex-wrap gap-1">
                    <BadgeNature nature={item.nature} libelle={item.nature_libelle} />
                    {item.urgent && item.statut !== "traite" ? <span className="rounded bg-error-container px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-error-container">Urgent</span> : null}
                  </span>
                </td>
                <td className="max-w-[26rem] px-4 py-3 align-top">
                  <Link
                    to={`?dossier=${item.id}`}
                    className="block font-label-lg text-label-lg font-bold text-on-surface group-hover:text-primary focus-visible:underline focus-visible:outline-none"
                  >
                    {item.objet}
                  </Link>
                  {detail ? <span className="mt-0.5 line-clamp-1 block font-body-sm text-body-sm text-on-surface-variant">{detail}</span> : null}
                </td>
                <td className="px-4 py-3 align-top">
                  {item.imputes.length === 0 ? (
                    <span className="font-body-sm text-body-sm italic text-on-surface-variant">{item.nature === "tache" ? "Pas encore confiée" : "Pas encore imputé"}</span>
                  ) : (
                    <ul className="space-y-0.5 font-body-sm text-body-sm text-on-surface">
                      {item.imputes.slice(0, 2).map((imputee) => (
                        <li key={imputee.nom_complet} className="flex items-center gap-1">
                          {imputee.terminee ? <Icone nom="check" className="shrink-0 text-base text-succes" /> : null}
                          <span className={imputee.terminee ? "text-on-surface-variant" : ""}>{imputee.nom_complet}</span>
                        </li>
                      ))}
                      {autres > 0 ? <li className="text-on-surface-variant">+ {autres} autre{autres > 1 ? "s" : ""}</li> : null}
                    </ul>
                  )}
                </td>
                <td className="px-4 py-3 align-top">
                  <span className={`inline-block rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[item.statut]}`}>{item.statut_libelle}</span>
                  {item.a_relancer ? <span className="mt-1 block font-label-sm text-label-sm font-bold text-on-tertiary-fixed-variant">À relancer</span> : null}
                </td>
                <td className="whitespace-nowrap px-4 py-3 align-top font-body-sm text-body-sm">
                  {delaiTexte(item) ? <span className={`block font-bold ${item.en_retard ? "text-error" : "text-on-surface"}`}>{delaiTexte(item)}</span> : null}
                  <span className="block text-on-surface-variant">{item.delai ? dateCourte(item.delai) : delaiTexte(item) ? "" : "—"}</span>
                </td>
                <td className="whitespace-nowrap px-4 py-3 align-top font-body-sm text-body-sm text-on-surface">{jours(item.jours_ouvert)}</td>
                <td className="px-2 py-3 align-middle text-on-surface-variant">
                  <Icone nom="chevron_right" className="text-xl transition-transform group-hover:translate-x-0.5 group-hover:text-primary max-lg:hidden" />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Courrier ou tâche, d'un coup d'œil dans la liste et sur la fiche. */
function BadgeNature({ nature, libelle }: { nature: NatureDossier; libelle: string }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-label-sm text-label-sm ${nature === "tache" ? "bg-secondary-container text-on-secondary-container" : "bg-surface-container text-on-surface-variant"}`}>
      <Icone nom={nature === "tache" ? "assignment" : "mail"} className="text-sm" />{libelle}
    </span>
  );
}

type Action = "imputer" | "note" | "provisoire" | "definitif" | "relancer" | "rouvrir" | "modifier" | "fiche" | { terminer: Imputation };

/** Le bordereau d'imputation en PDF : le fichier est lu avec le jeton de l'utilisateur, puis affiché depuis une URL locale. */
function ApercuFiche({ id, reference, onClose }: { id: number; reference: string; onClose: () => void }) {
  const [etat, setEtat] = useState<{ statut: "chargement" } | { statut: "erreur"; message: string } | { statut: "pret"; url: string }>({ statut: "chargement" });
  const cadre = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    let annule = false;
    let local = "";
    chargerMedia(`/api/v1/dossiers/${id}/fiche/`)
      .then((blob) => {
        local = URL.createObjectURL(new Blob([blob], { type: "application/pdf" }));
        if (annule) URL.revokeObjectURL(local);
        else setEtat({ statut: "pret", url: local });
      })
      .catch((cause) => {
        if (!annule) setEtat({ statut: "erreur", message: messageErreur(cause, "Le bordereau n'a pas pu être chargé.") });
      });
    return () => {
      annule = true;
      if (local) URL.revokeObjectURL(local);
    };
  }, [id]);
  return (
    <Modale
      titre="Bordereau d'imputation"
      sousTitre={reference}
      icone="picture_as_pdf"
      taille="2xl"
      onClose={onClose}
      pied={
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Fermer</button>
          <button type="button" className={BOUTON_SECONDAIRE} disabled={etat.statut !== "pret"} onClick={() => cadre.current?.contentWindow?.print()}>
            <Icone nom="print" className="text-lg" />Imprimer
          </button>
          <button type="button" className={BOUTON_PRIMAIRE} onClick={() => void telecharger(`/api/v1/dossiers/${id}/fiche/`, `bordereau-${reference}.pdf`)}>
            <Icone nom="download" className="text-lg" />Télécharger
          </button>
        </>
      }
    >
      {etat.statut === "chargement" ? <Chargement libelle="Mise en page du bordereau…" /> : null}
      {etat.statut === "erreur" ? <p className="py-16 text-center font-body-md text-error" role="alert">{etat.message}</p> : null}
      {etat.statut === "pret" ? <iframe ref={cadre} src={etat.url} title={`Bordereau d'imputation ${reference}`} className="h-[70vh] w-full rounded-lg bg-surface-container-low" /> : null}
    </Modale>
  );
}

function DetailDossier({ id }: { id: number }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const dossier = useQuery({ queryKey: ["dossier", id], queryFn: () => api<Detail>(`/api/v1/dossiers/${id}/`) });
  const [action, setAction] = useState<Action | null>(null);

  const apres = (reponse: Detail) => {
    client.setQueryData(["dossier", id], reponse);
    void client.invalidateQueries({ queryKey: ["dossiers"] });
    void client.invalidateQueries({ queryKey: ["dossiers-compteur"] });
    setAction(null);
  };
  const prendre = useMutation({
    mutationFn: () => api<Detail>(`/api/v1/dossiers/${id}/statut/`, { method: "POST", body: JSON.stringify({ statut: "en_cours" }) }),
    onSuccess: (reponse) => {
      apres(reponse);
      feedback.toast("Dossier pris en charge");
    },
    onError: (cause) => feedback.toast("Action impossible", messageErreur(cause, "Le statut n'a pas changé."), "error"),
  });

  if (dossier.isPending) return <Chargement libelle="Chargement du dossier…" />;
  if (dossier.isError) return <p className="font-body-md text-body-md text-error" role="alert">{messageErreur(dossier.error, "Le dossier n'a pas pu être chargé.")}</p>;
  const donnees = dossier.data;
  const { droits } = donnees;
  const ouvert = donnees.statut !== "traite";
  const tache = donnees.nature === "tache";
  const mots = MOTS[donnees.nature];

  return (
    <div className="space-y-5">
      <section className={`${CARTE} space-y-4 p-5`}>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-code-num text-label-sm text-on-surface-variant">{donnees.reference}</span>
            <BadgeNature nature={donnees.nature} libelle={donnees.nature_libelle} />
            {donnees.urgent && donnees.statut !== "traite" ? <span className="rounded bg-error-container px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-error-container">Urgent</span> : null}
            {donnees.confidentiel ? <span className="rounded bg-error-container px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-error-container">Confidentiel</span> : null}
            <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[donnees.statut]}`}>{donnees.statut_libelle}</span>
            {donnees.cycle > 1 ? <span className="rounded bg-surface-container px-2 py-0.5 font-label-sm text-label-sm text-on-surface-variant">Nouveau départ n° {donnees.cycle}</span> : null}
            {delaiTexte(donnees) ? <span className={`rounded px-2 py-0.5 font-label-sm text-label-sm font-bold ${donnees.en_retard ? "bg-error-container text-on-error-container" : "bg-surface-container text-on-surface-variant"}`}>{delaiTexte(donnees)}</span> : null}
          </div>
          <h2 className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{donnees.objet}</h2>
        </div>
        <ParcoursEtapes statut={donnees.statut} tache={tache} imputations={donnees.imputations.length} journal={donnees.journal} />
        <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
          <Info libelle={tache ? "TAF" : "Traitement à faire"} valeur={donnees.traitement || "—"} large />
          {tache ? (
            <Info libelle="Confiée le" valeur={dateCourte(donnees.recu_le)} />
          ) : (
            <>
              <Info libelle="Provenance" valeur={donnees.provenance || "Non précisée"} />
              <Info libelle="Reçu le" valeur={dateCourte(donnees.recu_le)} />
              <Info libelle="Référence du courrier" valeur={sansNumero(donnees.reference_courrier) ? `N° ${sansNumero(donnees.reference_courrier)}` : "—"} />
              <Info libelle="Date du courrier" valeur={dateCourte(donnees.date_courrier)} />
            </>
          )}
          <Info libelle="Délai" valeur={donnees.delai ? dateCourte(donnees.delai) : "—"} />
          <Info libelle={donnees.statut === "traite" ? "Traité en" : "Ouvert depuis"} valeur={jours(donnees.jours_ouvert)} />
          <Info libelle="Responsable du suivi" valeur={donnees.responsable_suivi?.nom_complet ?? "—"} />
          <Info libelle="Responsable de l'exécution" valeur={donnees.responsable_execution?.nom_complet ?? "—"} />
          <Info libelle={tache ? "Confiée par" : "Enregistré par"} valeur={donnees.enregistre_par?.nom_complet ?? "—"} />
          <Info libelle="Prochaine relance" valeur={donnees.prochaine_relance ? `${dateCourte(donnees.prochaine_relance)}, rappel automatique à cette date` : "—"} />
          <Info libelle="Clôture automatique" valeur={donnees.cloture_auto ? "Activée : traité dès que chacun a rendu sa part" : "Désactivée"} large />
        </dl>
        {donnees.piece_nom ? (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => void telecharger(`/api/v1/dossiers/${id}/piece/`, donnees.piece_nom)}>
            <Icone nom="download" className="text-lg" />{donnees.piece_nom}
          </button>
        ) : null}
        <div className="flex flex-wrap gap-2">
          {droits.changer_statut && donnees.statut === "en_attente" ? (
            <button type="button" className={BOUTON_PRIMAIRE} disabled={prendre.isPending} onClick={() => prendre.mutate()}>
              <Icone nom="play_arrow" className="text-lg" />Prendre en charge
            </button>
          ) : null}
          {droits.imputer ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("imputer")}><Icone nom="forward_to_inbox" className="text-lg" />{mots.verbe}</button> : null}
          {droits.avancer ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("note")}><Icone nom="edit_note" className="text-lg" />Noter l'avancement</button> : null}
          {droits.changer_statut && donnees.statut !== "traite_provisoire" ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("provisoire")}>Traité, suite attendue</button> : null}
          {droits.traiter_definitivement ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("definitif")}><Icone nom="task_alt" className="text-lg" />Traité définitivement</button> : null}
          {droits.relancer ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("relancer")}><Icone nom="notifications_active" className="text-lg" />Relancer</button> : null}
          {droits.rouvrir ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("rouvrir")}><Icone nom="restart_alt" className="text-lg" />Rouvrir (nouveau départ)</button> : null}
          {droits.modifier ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("modifier")}><Icone nom="edit" className="text-lg" />Modifier</button> : null}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 lg:items-start">
        <div className="min-w-0 space-y-5 lg:col-span-8">
          <section className="space-y-2" aria-labelledby="titre-imputations">
            <h3 id="titre-imputations" className="font-headline-sm text-headline-sm text-on-surface">{tache ? "Tâche confiée à" : "Imputations"}</h3>
            {donnees.imputations.length === 0 ? <p className={`${CARTE} p-4 font-body-sm text-body-sm text-on-surface-variant`}>{tache ? "Cette tâche n'est confiée à personne." : "Ce dossier n'est imputé à personne."}</p> : null}
            <ol className="space-y-2">
              {donnees.imputations.map((item) => (
                <li key={item.id} className={`${CARTE} p-4 ${item.moi && !item.terminee_le && ouvert ? "border-primary/50" : ""}`}>
                  <p className="flex flex-wrap items-center gap-x-2 font-label-lg text-label-lg font-semibold text-on-surface">
                    <span>{item.de?.nom_complet ?? "—"}</span>
                    <Icone nom="arrow_forward" className="text-base text-on-surface-variant" />
                    <span>{item.a.nom_complet}{item.a_service ? <span className="font-normal text-on-surface-variant"> (service {item.a_service})</span> : null}</span>
                    <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm font-normal ${item.terminee_le ? "bg-primary/10 text-primary" : "bg-surface-container text-on-surface-variant"}`}>
                      {item.terminee_le ? `Part terminée en ${jours(item.jours)}` : `${jours(item.jours)} chez lui`}
                    </span>
                  </p>
                  {item.instructions_cochees.length > 0 ? (
                    <p className="mt-1 font-label-sm text-label-sm text-on-surface-variant">
                      Cases cochées : {item.instructions_cochees.map((cle) => donnees.fiche.instructions.flat().find((caseInstruction) => caseInstruction.cle === cle)?.libelle ?? cle).join(", ")}
                    </p>
                  ) : null}
                  {item.instruction ? <p className="mt-1 whitespace-pre-line font-body-md text-body-md text-on-surface">{item.instruction}</p> : null}
                  <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
                    {tache ? "Confiée" : "Imputé"} le {item.imputee_le}
                    {item.saisie_par ? ` · saisi par ${item.saisie_par.nom_complet}` : ""}
                    {item.vue_le ? ` · vu le ${item.vue_le}` : " · pas encore vu"}
                    {item.delai ? ` · délai ${dateCourte(item.delai)}` : ""}
                  </p>
                  {item.compte_rendu ? <p className="mt-1 whitespace-pre-line rounded bg-surface-container-low px-3 py-2 font-body-sm text-body-sm text-on-surface">{item.compte_rendu}</p> : null}
                  {item.moi && !item.terminee_le && ouvert ? (
                    <button type="button" className={`${BOUTON_PRIMAIRE} mt-3`} onClick={() => setAction({ terminer: item })}>
                      <Icone nom="check" className="text-lg" />J'ai terminé ma part
                    </button>
                  ) : null}
                </li>
              ))}
            </ol>
          </section>

          <section className="space-y-2" aria-labelledby="titre-bordereau">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 id="titre-bordereau" className="font-headline-sm text-headline-sm text-on-surface">Bordereau d'imputation</h3>
              <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("fiche")}><Icone nom="picture_as_pdf" className="text-lg" />Ouvrir le PDF</button>
            </div>
            <details className={`${CARTE} p-3`} open>
              <summary className="cursor-pointer font-label-md text-label-md text-on-surface-variant">La fiche, comme sur le papier</summary>
              <div className="mt-3 overflow-x-auto"><BordereauLecture dossier={donnees} /></div>
            </details>
          </section>
        </div>

        {/* Le journal reste en place pendant que la colonne de gauche défile. */}
        <div className={`${LISTE_FIXE} lg:col-span-4`}>
          <section className={`${CARTE} space-y-3 p-4`} aria-labelledby="titre-journal">
            <h3 id="titre-journal" className="font-headline-sm text-headline-sm text-on-surface">Historique</h3>
            <FilJournal journal={donnees.journal} />
          </section>
        </div>
      </div>

      {action === "fiche" ? <ApercuFiche id={id} reference={donnees.reference} onClose={() => setAction(null)} /> : null}
      {action === "imputer" ? <ImputerModale dossier={donnees} onClose={() => setAction(null)} onFait={(reponse) => { apres(reponse); feedback.toast(mots.action); }} /> : null}
      {action === "note" ? (
        <ActionTexte
          titre="Noter l'avancement"
          sousTitre="Chacun de ceux qui suivent le dossier le voit dans le journal."
          libelle="Où en est le dossier ?"
          requis
          url={`/api/v1/dossiers/${id}/avancement/`}
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "provisoire" ? (
        <ActionTexte
          titre="Traité, suite attendue"
          sousTitre="Le dossier est traité mais pas bouclé : indiquez la suite attendue."
          libelle="Suite attendue"
          requis
          url={`/api/v1/dossiers/${id}/statut/`}
          corps={{ statut: "traite_provisoire" }}
          libelleValider="Enregistrer"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "definitif" ? (
        <ActionTexte
          titre="Traité définitivement"
          sousTitre="Le dossier sort du suivi. S'il revient, il pourra être rouvert : ce sera un nouveau départ."
          libelle="Conclusion (facultatif)"
          url={`/api/v1/dossiers/${id}/statut/`}
          corps={{ statut: "traite" }}
          libelleValider="Clore le dossier"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "modifier" ? <ModifierDossier dossier={donnees} onClose={() => setAction(null)} onFait={(reponse) => { apres(reponse); feedback.toast(tache ? "Tâche modifiée" : "Dossier modifié"); }} /> : null}
      {action === "rouvrir" ? (
        <ActionTexte
          titre="Rouvrir le dossier"
          sousTitre="C'est un nouveau départ : le décompte repart de zéro."
          libelle="Motif de la réouverture (facultatif)"
          url={`/api/v1/dossiers/${id}/statut/`}
          corps={{ statut: "en_cours" }}
          libelleValider="Rouvrir"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "relancer" ? (
        <ActionTexte
          titre="Relancer"
          sousTitre="Ceux à qui le dossier est imputé reçoivent une relance."
          libelle="Message (facultatif)"
          url={`/api/v1/dossiers/${id}/relancer/`}
          dateChamp={{ nom: "prochaine_relance", libelle: "Prochaine relance (facultatif)" }}
          libelleValider="Relancer"
          onClose={() => setAction(null)}
          onFait={(reponse) => { apres(reponse); feedback.toast("Relance envoyée"); }}
        />
      ) : null}
      {action && typeof action === "object" ? (
        <ActionTexte
          titre="J'ai terminé ma part"
          sousTitre="Votre temps de traitement s'arrête ; celui qui vous a imputé le dossier en est prévenu."
          libelle="Compte rendu (facultatif)"
          url={`/api/v1/dossiers/imputations/${action.terminer.id}/terminer/`}
          libelleValider="Rendre ma part"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
    </div>
  );
}

function Info({ libelle, valeur, large = false }: { libelle: string; valeur: string; large?: boolean }) {
  return (
    <div className={large ? "sm:col-span-2 lg:col-span-3" : ""}>
      <dt className="font-label-sm text-label-sm text-on-surface-variant">{libelle}</dt>
      <dd className="whitespace-pre-line font-body-md text-body-md text-on-surface">{valeur}</dd>
    </div>
  );
}

/** Une action du dossier qui n'attend qu'un texte (et parfois une date) : note, statut, relance, part terminée. */
function ActionTexte({ titre, sousTitre, libelle, requis = false, url, corps = {}, dateChamp, libelleValider = "Enregistrer", onClose, onFait }: {
  titre: string;
  sousTitre: string;
  libelle: string;
  requis?: boolean;
  url: string;
  corps?: Record<string, string>;
  dateChamp?: { nom: string; libelle: string };
  libelleValider?: string;
  onClose: () => void;
  onFait: (dossier: Detail) => void;
}) {
  const [texte, setTexte] = useState("");
  const [date, setDate] = useState("");
  const [erreur, setErreur] = useState("");
  const envoyer = useMutation({
    mutationFn: () => api<Detail>(url, { method: "POST", body: JSON.stringify({ ...corps, texte, ...(dateChamp ? { [dateChamp.nom]: date } : {}) }) }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, "L'action n'a pas abouti.")),
  });
  return (
    <Modale
      titre={titre}
      sousTitre={sousTitre}
      icone="edit_note"
      onClose={onClose}
      onSubmit={() => (requis && !texte.trim() ? setErreur("Ce champ est obligatoire.") : envoyer.mutate())}
      libelleValider={libelleValider}
      enCours={envoyer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          {libelle}
          <textarea className={`${ZONE} h-28`} maxLength={2000} value={texte} onChange={(event) => { setTexte(event.target.value); setErreur(""); }} />
        </label>
        {dateChamp ? (
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            {dateChamp.libelle}
            <input className={CHAMP} type="date" value={date} onChange={(event) => setDate(event.target.value)} />
          </label>
        ) : null}
      </div>
    </Modale>
  );
}

function ImputerModale({ dossier, onClose, onFait }: { dossier: Detail; onClose: () => void; onFait: (dossier: Detail) => void }) {
  const colonnes = useCasesInstructions();
  const [personnes, setPersonnes] = useState<Personne[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [auNomDe, setAuNomDe] = useState<Personne[]>([]);
  const [cochees, setCochees] = useState<string[]>([]);
  const [instruction, setInstruction] = useState("");
  const [delai, setDelai] = useState("");
  const [erreur, setErreur] = useState("");
  const tache = dossier.nature === "tache";
  // Celui qui a enregistré le dossier peut saisir l'imputation au nom de celui qui l'a décidée : le choix se fait alors dans son périmètre.
  const peutSaisirPourAutrui = dossier.roles.includes("enregistre");
  const de = auNomDe[0]?.matricule ?? "";
  const changerAuNomDe = (valeur: Personne[]) => {
    setAuNomDe(valeur);
    setPersonnes([]);
    setServices([]);
    setErreur("");
  };
  const imputer = useMutation({
    mutationFn: () =>
      api<Detail>(`/api/v1/dossiers/${dossier.id}/imputer/`, {
        method: "POST",
        body: JSON.stringify({ a: personnes.map((item) => item.matricule), services: services.map((item) => item.id), instruction, instructions_cochees: cochees, delai, impute_par: de }),
      }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, tache ? "La tâche n'a pas pu être confiée." : "L'imputation n'a pas abouti.")),
  });
  return (
    <Modale
      titre={tache ? "Confier la tâche" : "Imputer le dossier"}
      sousTitre={dossier.objet}
      icone="forward_to_inbox"
      taille="2xl"
      onClose={onClose}
      onSubmit={() => (personnes.length + services.length ? imputer.mutate() : setErreur("Cochez au moins un collaborateur ou un service."))}
      libelleValider={MOTS[dossier.nature].verbe}
      enCours={imputer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        {peutSaisirPourAutrui ? (
          <SelecteurPersonnes libelle="Imputé au nom de (facultatif)" valeur={auNomDe} onChange={changerAuNomDe} unique usage="de" aide="Si vous saisissez l'imputation pour le compte de celui qui l'a décidée : vous choisissez alors parmi ses collaborateurs et ses services." />
        ) : null}
        <div className="bordereau">
          <p className="bd-section" style={{ marginTop: 0 }}>{tache ? "I. TÂCHE CONFIÉE À" : "I. IMPUTATION DU COURRIER / DRH"}</p>
          <ChoixImputation de={de} personnes={personnes} onPersonnes={setPersonnes} services={services} onServices={setServices} />
          <p className="bd-section">II. INSTRUCTIONS</p>
          <CasesInstructions colonnes={colonnes} cochees={cochees} onChange={setCochees} />
          <div className="bd-obs">
            <label>
              <span className="bd-etiquette">Observations :</span>
              <textarea rows={4} maxLength={2000} value={instruction} onChange={(event) => setInstruction(event.target.value)} placeholder="Ce que l'on attend des personnes choisies." />
            </label>
          </div>
        </div>
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Délai (facultatif)
          <input className={CHAMP} type="date" value={delai} onChange={(event) => setDelai(event.target.value)} />
        </label>
      </div>
    </Modale>
  );
}

/**
 * Création d'un dossier sur le bordereau d'imputation. Courrier : le courrier reçu, ce qu'il faut en faire, et à qui il est imputé.
 * Tâche : pas de courrier (ni expéditeur, ni référence, ni date d'arrivée), seulement ce qu'il y a à faire, pour quand et à qui.
 * Le suivi (relance, responsables, clôture automatique) est le même ; il ne fait pas partie de la feuille et reste à part.
 */
function EnregistrerDossier({ nature, onClose, onFait }: { nature: NatureDossier; onClose: () => void; onFait: (dossier: Detail) => void }) {
  const tache = nature === "tache";
  const colonnes = useCasesInstructions();
  const aujourdhui = new Date().toISOString().slice(0, 10);
  const [saisie, setSaisie] = useState({ objet: "", provenance: "", reference_courrier: "", date_courrier: "", recu_le: aujourdhui, traitement: "", delai: "", instruction: "", prochaine_relance: "" });
  const [suivi, setSuivi] = useState<Personne[]>([]);
  const [execution, setExecution] = useState<Personne[]>([]);
  const [personnes, setPersonnes] = useState<Personne[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [cochees, setCochees] = useState<string[]>([]);
  const [auNomDe, setAuNomDe] = useState<Personne[]>([]);
  const [fichier, setFichier] = useState<File | null>(null);
  const [cloture, setCloture] = useState(true);
  const [confidentiel, setConfidentiel] = useState(false);
  const [erreur, setErreur] = useState("");
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  // Le périmètre est celui de celui qui a décidé l'imputation : soi-même, ou le responsable au nom de qui l'on saisit.
  const de = auNomDe[0]?.matricule ?? "";
  const changerAuNomDe = (valeur: Personne[]) => {
    setAuNomDe(valeur);
    setPersonnes([]);
    setServices([]);
    setSuivi([]);
    setExecution([]);
    setErreur("");
  };

  const creer = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("nature", nature);
      for (const [cle, valeur] of Object.entries(saisie)) if (valeur && !(tache && COURRIER_SEULEMENT.includes(cle))) form.set(cle, valeur);
      if (suivi[0]) form.set("responsable_suivi", suivi[0].matricule);
      if (execution[0]) form.set("responsable_execution", execution[0].matricule);
      if (de) form.set("impute_par", de);
      for (const personne of personnes) form.append("impute_a", personne.matricule);
      for (const service of services) form.append("impute_services", String(service.id));
      for (const cle of cochees) form.append("instructions_cochees", cle);
      if (fichier) form.set("fichier", fichier);
      form.set("cloture_auto", cloture ? "true" : "false");
      return api<Detail>("/api/v1/dossiers/", { method: "POST", body: form });
    },
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, tache ? "La tâche n'a pas été confiée." : "Le dossier n'a pas été enregistré.")),
  });

  const valider = () => {
    if (!saisie.objet.trim()) return setErreur(tache ? "Indiquez l'objet de la tâche." : "Indiquez l'objet du dossier.");
    if (tache && personnes.length + services.length === 0 && !execution[0]) return setErreur("Choisissez à qui confier la tâche : cochez au moins un collaborateur ou un service.");
    creer.mutate();
  };

  return (
    <Modale
      titre={tache ? "Confier une tâche" : "Imputer un courrier"}
      sousTitre={tache ? "Une tâche à faire, sans courrier : ce qu'il y a à faire, pour quand et à qui vous la confiez." : "Le bordereau d'imputation : le courrier reçu, ce qu'il faut en faire, et à qui il est imputé."}
      icone={tache ? "assignment" : "mail"}
      taille="2xl"
      onClose={onClose}
      onSubmit={valider}
      libelleValider={tache ? "Confier la tâche" : "Enregistrer"}
      enCours={creer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-6">
        <article className="bordereau" aria-label={tache ? "Bordereau d'imputation d'une tâche" : "Bordereau d'imputation du courrier"}>
          <EnTeteBordereau nature={nature} confidentiel={confidentiel} onConfidentiel={setConfidentiel} />
          <table className="bd-id tableau-fixe">
            <tbody>
              {tache ? null : (
                <>
                  <tr>
                    <td colSpan={2}>
                      <label>
                        <span className="bd-etiquette">Expéditeur :</span>
                        <input type="text" maxLength={200} value={saisie.provenance} onChange={champ("provenance")} placeholder="Qui a adressé le courrier" />
                      </label>
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <label>
                        <span className="bd-etiquette">Référence : N°</span>
                        <input type="text" maxLength={80} value={saisie.reference_courrier} onChange={champ("reference_courrier")} placeholder="2026/0456/DGBF" />
                      </label>
                    </td>
                    <td>
                      <label>
                        <span className="bd-etiquette">Date d'arrivée :</span>
                        <input type="date" value={saisie.recu_le} onChange={champ("recu_le")} />
                      </label>
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <label>
                        <span className="bd-etiquette">Date du courrier :</span>
                        <input type="date" value={saisie.date_courrier} onChange={champ("date_courrier")} />
                      </label>
                    </td>
                    <td>
                      <span className="bd-etiquette">Enregistrement :</span> <span className="bd-stylo">attribué à l'enregistrement</span>
                    </td>
                  </tr>
                </>
              )}
              <tr>
                <td colSpan={2}>
                  <label>
                    <span className="bd-etiquette">Objet :</span>
                    <input type="text" required maxLength={240} value={saisie.objet} onChange={champ("objet")} placeholder={tache ? "Par exemple : Mettre à jour le tableau des congés" : "Par exemple : Demande de communiqué sur la procédure disciplinaire"} />
                  </label>
                </td>
              </tr>
              {tache ? (
                <tr>
                  <td colSpan={2}>
                    <label>
                      <span className="bd-etiquette">Ce qu'il y a à faire :</span>
                      <textarea rows={3} maxLength={2000} value={saisie.traitement} onChange={champ("traitement")} placeholder="Décrivez la tâche attendue." />
                    </label>
                  </td>
                </tr>
              ) : null}
              <tr>
                <td>
                  <label>
                    <span className="bd-etiquette">Délai de traitement :</span>
                    <input type="date" value={saisie.delai} onChange={champ("delai")} />
                  </label>
                </td>
                <td>
                  <SelecteurPersonnes
                    libelle={tache ? "Demandé par (facultatif)" : "Imputation décidée par (facultatif)"}
                    valeur={auNomDe}
                    onChange={changerAuNomDe}
                    unique
                    usage="de"
                    aide={tache ? "Vous-même par défaut ; le responsable au nom de qui vous confiez la tâche." : "Vous-même par défaut ; le responsable au nom de qui vous saisissez l'imputation."}
                  />
                </td>
              </tr>
            </tbody>
          </table>

          <p className="bd-section">{tache ? "I. TÂCHE CONFIÉE À" : "I. IMPUTATION DU COURRIER / DRH"}</p>
          <ChoixImputation de={de} personnes={personnes} onPersonnes={setPersonnes} services={services} onServices={setServices} />

          <p className="bd-section">II. INSTRUCTIONS</p>
          <CasesInstructions colonnes={colonnes} cochees={cochees} onChange={setCochees} />

          <div className="bd-obs">
            <label>
              <span className="bd-etiquette">Observations :</span>
              <textarea rows={4} maxLength={2000} value={saisie.instruction} onChange={champ("instruction")} placeholder={tache ? "Précisions pour ceux qui reçoivent la tâche." : "Ce que l'on attend des personnes choisies."} />
            </label>
          </div>
        </article>

        {/* Hors bordereau : ce bloc ne figure pas sur la feuille, il règle le suivi du dossier (rappel, clôture, responsables). */}
        <section className="space-y-4 border-t-2 border-dashed border-outline-variant pt-5" aria-labelledby="titre-suivi">
          <div>
            <h3 id="titre-suivi" className="flex items-center gap-2 font-label-lg text-label-lg font-bold text-on-surface">
              <Icone nom="tune" className="text-lg" />Suivi {tache ? "de la tâche" : "du dossier"}
            </h3>
            <p className="font-body-sm text-body-sm text-on-surface-variant">Ces réglages ne figurent pas sur le bordereau : ils servent au rappel automatique, à la clôture et au suivi.</p>
          </div>
          <div className="space-y-4 rounded-lg border border-hairline bg-surface-container-low p-4">
            {tache ? null : (
              <label className="block space-y-1 font-label-md text-label-md text-on-surface">
                Traitement à faire
                <textarea className={`${ZONE} h-20`} maxLength={2000} value={saisie.traitement} onChange={champ("traitement")} />
              </label>
            )}
            <label className="block space-y-1 font-label-md text-label-md text-on-surface">
              Prochaine relance (facultatif)
              <input className={CHAMP} type="date" value={saisie.prochaine_relance} onChange={champ("prochaine_relance")} />
            </label>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <SelecteurPersonnes
                libelle="Responsable du suivi"
                valeur={suivi}
                onChange={(choix) => {
                  // Par défaut, le responsable du suivi est aussi celui de l'exécution, tant qu'on n'a pas choisi quelqu'un d'autre.
                  if (!execution[0] || execution[0].matricule === suivi[0]?.matricule) setExecution(choix);
                  setSuivi(choix);
                }}
                unique
                de={de}
              />
              <SelecteurPersonnes
                libelle="Responsable de l'exécution"
                valeur={execution}
                onChange={setExecution}
                unique
                de={de}
                aide={tache ? "Sans personne cochée sur le bordereau, il reçoit la tâche." : "Sans imputation sur le bordereau, il reçoit le dossier."}
              />
            </div>
            <label className="block space-y-1 font-label-md text-label-md text-on-surface">
              {tache ? "Document joint (facultatif)" : "Pièce jointe (le courrier numérisé)"}
              <input className={`${CHAMP} py-1.5`} type="file" accept=".pdf,.doc,.docx,.odt,.png,.jpg,.jpeg,.webp" onChange={(event) => setFichier(event.target.files?.[0] ?? null)} />
            </label>
            <CaseClotureAuto valeur={cloture} onChange={setCloture} tache={tache} />
          </div>
        </section>
      </div>
    </Modale>
  );
}

function CaseClotureAuto({ valeur, onChange, tache = false }: { valeur: boolean; onChange: (valeur: boolean) => void; tache?: boolean }) {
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

/** Correction des informations d'un dossier après sa création : chaque changement est consigné au journal. */
function ModifierDossier({ dossier, onClose, onFait }: { dossier: Detail; onClose: () => void; onFait: (dossier: Detail) => void }) {
  const tache = dossier.nature === "tache";
  const [saisie, setSaisie] = useState({
    objet: dossier.objet,
    provenance: dossier.provenance,
    reference_courrier: dossier.reference_courrier,
    date_courrier: dossier.date_courrier ?? "",
    recu_le: dossier.recu_le,
    traitement: dossier.traitement,
    delai: dossier.delai ?? "",
    prochaine_relance: dossier.prochaine_relance ?? "",
  });
  const [suivi, setSuivi] = useState<Personne[]>(dossier.responsable_suivi ? [dossier.responsable_suivi] : []);
  const [execution, setExecution] = useState<Personne[]>(dossier.responsable_execution ? [dossier.responsable_execution] : []);
  const [cloture, setCloture] = useState(dossier.cloture_auto);
  const [confidentiel, setConfidentiel] = useState(dossier.confidentiel);
  const [fichier, setFichier] = useState<File | null>(null);
  const [retirer, setRetirer] = useState(false);
  // Les responsables se choisissent dans le périmètre de celui qui a décidé l'imputation.
  const de = dossier.imputations[0]?.de?.matricule ?? "";
  const [erreur, setErreur] = useState("");
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => { setSaisie({ ...saisie, [cle]: event.target.value }); setErreur(""); };

  const enregistrer = useMutation({
    mutationFn: () => {
      // Tout part, y compris les champs vides : une clé vide efface le délai, la relance ou un responsable.
      const form = new FormData();
      for (const [cle, valeur] of Object.entries(saisie)) if (!(tache && COURRIER_SEULEMENT.includes(cle))) form.set(cle, valeur);
      form.set("responsable_suivi", suivi[0]?.matricule ?? "");
      form.set("responsable_execution", execution[0]?.matricule ?? "");
      form.set("cloture_auto", cloture ? "true" : "false");
      form.set("confidentiel", confidentiel ? "true" : "false");
      if (fichier) form.set("fichier", fichier);
      else if (retirer) form.set("retirer_piece", "true");
      return api<Detail>(`/api/v1/dossiers/${dossier.id}/`, { method: "PATCH", body: form });
    },
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, tache ? "La tâche n'a pas pu être modifiée." : "Le dossier n'a pas pu être modifié.")),
  });

  return (
    <Modale
      titre={tache ? "Modifier la tâche" : "Modifier le dossier"}
      sousTitre={`${dossier.reference} : chaque changement est consigné au journal ; les personnes nouvellement désignées sont prévenues.`}
      icone="edit"
      taille="2xl"
      onClose={onClose}
      onSubmit={() => (saisie.objet.trim() ? enregistrer.mutate() : setErreur(tache ? "L'objet de la tâche ne peut pas être vide." : "L'objet du dossier ne peut pas être vide."))}
      libelleValider="Enregistrer les modifications"
      enCours={enregistrer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Objet
          <input className={CHAMP} required maxLength={240} value={saisie.objet} onChange={champ("objet")} />
        </label>
        {tache ? null : (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <label className="block space-y-1 font-label-md text-label-md text-on-surface sm:col-span-2">
                Provenance du courrier
                <input className={CHAMP} maxLength={200} value={saisie.provenance} onChange={champ("provenance")} />
              </label>
              <label className="block space-y-1 font-label-md text-label-md text-on-surface">
                Reçu le
                <input className={CHAMP} type="date" required value={saisie.recu_le} onChange={champ("recu_le")} />
              </label>
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <label className="block space-y-1 font-label-md text-label-md text-on-surface sm:col-span-2">
                Référence du courrier
                <input className={CHAMP} maxLength={80} value={saisie.reference_courrier} onChange={champ("reference_courrier")} placeholder="2026/0456/DGBF" />
              </label>
              <label className="block space-y-1 font-label-md text-label-md text-on-surface">
                Date du courrier
                <input className={CHAMP} type="date" value={saisie.date_courrier} onChange={champ("date_courrier")} />
              </label>
            </div>
          </>
        )}
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          {tache ? "TAF" : "Traitement à faire"}
          <textarea className={`${ZONE} h-20`} maxLength={2000} value={saisie.traitement} onChange={champ("traitement")} />
        </label>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Délai de traitement
            <input className={CHAMP} type="date" value={saisie.delai} onChange={champ("delai")} />
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Prochaine relance
            <input className={CHAMP} type="date" value={saisie.prochaine_relance} onChange={champ("prochaine_relance")} />
            <span className="block font-body-sm text-body-sm font-normal text-on-surface-variant">À cette date, un rappel part automatiquement à ceux qui ont le dossier.</span>
          </label>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <SelecteurPersonnes
            libelle="Responsable du suivi"
            valeur={suivi}
            onChange={(choix) => {
              if (!execution[0] || execution[0].matricule === suivi[0]?.matricule) setExecution(choix);
              setSuivi(choix);
            }}
            unique
            de={de}
          />
          <SelecteurPersonnes libelle="Responsable de l'exécution" valeur={execution} onChange={setExecution} unique de={de} />
        </div>
        <div className="space-y-2">
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            {dossier.piece_nom ? `Remplacer la pièce jointe (${dossier.piece_nom})` : tache ? "Document joint (facultatif)" : "Pièce jointe (le courrier numérisé)"}
            <input className={`${CHAMP} py-1.5`} type="file" accept=".pdf,.doc,.docx,.odt,.png,.jpg,.jpeg,.webp" onChange={(event) => setFichier(event.target.files?.[0] ?? null)} />
          </label>
          {dossier.piece_nom && !fichier ? (
            <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
              <input type="checkbox" checked={retirer} onChange={(event) => setRetirer(event.target.checked)} />
              Retirer la pièce jointe actuelle
            </label>
          ) : null}
        </div>
        <CaseClotureAuto valeur={cloture} onChange={setCloture} tache={tache} />
        <label className="flex items-center gap-2 font-label-md text-label-md text-on-surface">
          <input type="checkbox" checked={confidentiel} onChange={(event) => setConfidentiel(event.target.checked)} />
          Confidentiel (mention portée sur le bordereau)
        </label>
      </div>
    </Modale>
  );
}
