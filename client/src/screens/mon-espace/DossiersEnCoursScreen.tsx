import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { Chargement } from "../../ui/Chargement";
import { Icone } from "../../ui/Icone";
import { Pagination, usePagination } from "../../ui/Pagination";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../../ui/Modale";
import { AppChrome } from "../AppChrome";
import { PAGE } from "../grh/ui";
import { type NatureDossier } from "./BordereauFiche";
import { DetailDossier } from "./dossiers-en-cours/DetailDossier";
import { EnregistrerDossier } from "./dossiers-en-cours/FormulairesDossier";
import { TableDossiers } from "./dossiers-en-cours/TableDossiers";
import { CARTE, type FiltreNature, type Ligne, type Liste, VUES, type Vue, comparerDossiers, jours, messageErreur } from "./dossiers-en-cours/commun";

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
