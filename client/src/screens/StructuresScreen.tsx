import { Chargement } from "../ui/Chargement";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, type CSSProperties } from "react";
import { ApiError, api } from "../api/client";
import type { EntiteTutelle } from "../api/types";
import { rangerStructures } from "../ui/Entites";
import { useNomenclature, type EmploiNomenclature, type GradeNomenclature, type Nomenclature } from "../ui/Nomenclature";
import { BOUTON_SECONDAIRE, Modale } from "../ui/Modale";
import { useAction } from "../ui/useAction";
import { useFeedback } from "../ui/Feedback";
import { Pagination, usePagination } from "../ui/Pagination";
import { ActionsImport } from "./ImportAgents";
import { AppChrome } from "./AppChrome";
import { Icone } from "../ui/Icone";
import { ouvreAuClic } from "../ui/clicLigne";
import { Select } from "../ui/Select";

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1 space-y-6";
const CARTE = "rounded-xl bg-surface-container-lowest border border-hairline";
const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const PRIMAIRE = "inline-flex items-center gap-2 px-3 py-1.5 rounded bg-primary text-on-primary hover:bg-primary-container font-label-md text-label-md";

type Pole = { code: string; nom: string; libelle: string };
type Annuaire = { structures: EntiteTutelle[]; poles: Pole[] };

const VIDE = { nom: "", pole: "", niveau: "direction-centrale", parent: "", quorum: "" };

const TEINTE_NIVEAU: Record<string, { pastille: string; puce: string }> = {
  ministere: { pastille: "bg-on-surface text-surface", puce: "bg-on-surface" },
  "direction-generale": { pastille: "bg-primary text-on-primary", puce: "bg-primary" },
  "direction-centrale": { pastille: "bg-primary-fixed text-on-primary-fixed", puce: "bg-primary-container" },
  "sous-direction": { pastille: "bg-tertiary-fixed text-on-tertiary-fixed", puce: "bg-tertiary-container" },
  service: { pastille: "bg-secondary-fixed text-on-secondary-fixed", puce: "bg-secondary" },
};

function teinteNiveau(niveau?: string) {
  return TEINTE_NIVEAU[niveau || ""] ?? { pastille: "bg-surface-container-high text-on-surface", puce: "bg-outline" };
}

function message(error: unknown): string {
  return error instanceof ApiError ? error.message : "L'enregistrement n'a pas abouti.";
}

export function StructuresScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const { agir } = useAction();
  const annuaire = useQuery({ queryKey: ["structures"], queryFn: () => api<Annuaire>("/api/v1/structures/") });
  const [pole, setPole] = useState("");
  const [formulaire, setFormulaire] = useState<typeof VIDE | null>(null);
  const [edition, setEdition] = useState<string | null>(null);
  const [formulairePole, setFormulairePole] = useState<{ nom: string } | null>(null);
  const [editionPole, setEditionPole] = useState<string | null>(null);
  const [volet, setVolet] = useState<"structures" | "grades" | "emplois">("structures");

  const data = annuaire.data;
  const visibles = useMemo(() => {
    const filtre = (data?.structures ?? []).filter((item) => !pole || item.pole === pole);
    return rangerStructures(filtre);
  }, [data, pole]);

  // Branches repliées (code de la structure) : leurs structures filles ne sont pas affichées.
  const [repliees, setRepliees] = useState<ReadonlySet<string>>(new Set());
  const lignes = useMemo(() => {
    const resultat: { item: EntiteTutelle; profondeur: number; filles: number; repliee: boolean }[] = [];
    let masquees: number | null = null; // profondeur de la branche repliée en cours
    visibles.forEach(({ item, profondeur }, rang) => {
      if (masquees !== null) {
        if (profondeur > masquees) return;
        masquees = null;
      }
      let filles = 0;
      while ((visibles[rang + 1 + filles]?.profondeur ?? 0) > profondeur) filles += 1;
      const repliee = filles > 0 && repliees.has(item.code);
      resultat.push({ item, profondeur, filles, repliee });
      if (repliee) masquees = profondeur;
    });
    return resultat;
  }, [visibles, repliees]);
  const avecFilles = useMemo(() => visibles.filter((ligne, rang) => (visibles[rang + 1]?.profondeur ?? 0) > ligne.profondeur), [visibles]);

  function basculer(code: string) {
    setRepliees((actuelles) => {
      const suite = new Set(actuelles);
      if (!suite.delete(code)) suite.add(code);
      return suite;
    });
  }

  /** Ne garde affichés que le sommet et son premier niveau : chaque branche au-dessous est repliée. */
  function toutReduire() {
    setRepliees(new Set(avecFilles.filter((ligne) => ligne.profondeur >= 1).map((ligne) => ligne.item.code)));
  }

  /** Dévoile une structure : déplie les branches qui la contiennent (après un ajout, ou une modification). */
  function devoiler(structure: EntiteTutelle) {
    const parCode = new Map((data?.structures ?? []).map((item) => [item.code, item]));
    const ancetres = new Set<string>();
    for (let parent = parCode.get(structure.parent ?? ""); parent && !ancetres.has(parent.code); parent = parCode.get(parent.parent ?? "")) {
      ancetres.add(parent.code);
    }
    setRepliees((actuelles) => new Set([...actuelles].filter((code) => !ancetres.has(code))));
  }
  const pagePoles = usePagination(data?.poles ?? [], String(data?.poles.length ?? 0));

  const enregistrer = useMutation({
    mutationFn: () => {
      if (!formulaire) return Promise.reject(new Error("Formulaire vide"));
      const corps = JSON.stringify({
        nom: formulaire.nom.trim(),
        pole: formulaire.pole,
        niveau: formulaire.niveau,
        parent: formulaire.niveau === "ministere" ? "" : formulaire.parent,
        quorum_presence_pourcent: formulaire.quorum.trim() === "" ? null : Number(formulaire.quorum),
      });
      if (edition) {
        return api<EntiteTutelle>(`/api/v1/structures/${encodeURIComponent(edition)}/`, { method: "PATCH", body: corps });
      }
      return api<EntiteTutelle>("/api/v1/structures/", { method: "POST", body: corps });
    },
    onSuccess: async (structure) => {
      await client.invalidateQueries({ queryKey: ["structures"] });
      await client.invalidateQueries({ queryKey: ["utilisateurs"] });
      await client.invalidateQueries({ queryKey: ["dotation"] });
      await client.invalidateQueries({ queryKey: ["besoins"] });
      const renommage = structure.renommage;
      const agents = (n: number) => `${n} agent${n > 1 ? "s" : ""}`;
      const detail = [
        structure.nom,
        renommage?.agents ? `${agents(renommage.agents)} rattaché${renommage.agents > 1 ? "s" : ""} mis à jour` : "",
        renommage?.agents_laisses ? `${agents(renommage.agents_laisses)} laissé${renommage.agents_laisses > 1 ? "s" : ""} à l'ancien nom (une autre structure le porte)` : "",
        renommage?.agents_a_verifier ? `${agents(renommage.agents_a_verifier)} à vérifier (une autre structure porte le nouveau nom)` : "",
      ].filter(Boolean).join(" · ");
      feedback.toast(edition ? "Structure mise à jour" : "Structure ajoutée", detail);
      devoiler(structure);
      setFormulaire(null);
      setEdition(null);
    },
  });

  const enregistrerPole = useMutation({
    mutationFn: () => {
      if (!formulairePole) return Promise.reject(new Error("Formulaire vide"));
      const corps = JSON.stringify({ nom: formulairePole.nom.trim() });
      if (editionPole) {
        return api<Pole>(`/api/v1/poles/${encodeURIComponent(editionPole)}/`, { method: "PATCH", body: corps });
      }
      return api<Pole>("/api/v1/poles/", { method: "POST", body: corps });
    },
    onSuccess: async (cree) => {
      await client.invalidateQueries({ queryKey: ["structures"] });
      await client.invalidateQueries({ queryKey: ["utilisateurs"] });
      await client.invalidateQueries({ queryKey: ["dotation"] });
      await client.invalidateQueries({ queryKey: ["besoins"] });
      feedback.toast(editionPole ? "Programme mis à jour" : "Programme ajouté", cree.nom);
      setFormulairePole(null);
      setEditionPole(null);
    },
  });

  function ouvrirCreation() {
    setEdition(null);
    setFormulairePole(null);
    setEditionPole(null);
    setFormulaire({ ...VIDE, pole: data?.poles[0]?.code ?? "" });
    enregistrer.reset();
  }

  function ouvrirPole(item?: Pole) {
    setFormulaire(null);
    setEdition(null);
    setEditionPole(item?.code ?? null);
    setFormulairePole({ nom: item?.libelle || item?.nom || "" });
    enregistrerPole.reset();
  }

  function ouvrirEdition(item: EntiteTutelle) {
    setEdition(item.code);
    setFormulaire({ nom: item.nom, pole: item.pole, niveau: item.niveau || "direction-centrale", parent: item.parent || "", quorum: item.quorum_presence_pourcent != null ? String(item.quorum_presence_pourcent) : "" });
    enregistrer.reset();
  }

  function fermer() {
    if (!enregistrer.isPending) {
      setFormulaire(null);
      setEdition(null);
    }
  }

  function supprimerPole(item: Pole) {
    void agir({
      confirmation: `Supprimer le programme « ${item.libelle || item.nom} » ?`,
      confirmLabel: "Supprimer",
      attente: "Suppression du programme…",
      route: `/api/v1/poles/${encodeURIComponent(item.code)}/`,
      methode: "DELETE",
      succes: "Programme supprimé",
    });
  }

  function supprimer(item: EntiteTutelle) {
    void agir<{ comptes: number; vers: string; interims: number }>({
      confirmation: `Supprimer la structure « ${item.nom} » ?${item.parent_nom ? ` Les comptes qui lui sont rattachés passeront à « ${item.parent_nom} ».` : ""}`,
      confirmLabel: "Supprimer",
      attente: "Suppression de la structure…",
      route: `/api/v1/structures/${encodeURIComponent(item.code)}/`,
      methode: "DELETE",
      succes: "Structure supprimée",
      detail: (reponse) => [
        reponse?.comptes ? `${reponse.comptes} compte${reponse.comptes > 1 ? "s" : ""} rattaché${reponse.comptes > 1 ? "s" : ""} à « ${reponse.vers} »` : "",
        reponse?.interims ? `${reponse.interims} intérim${reponse.interims > 1 ? "s" : ""} retiré${reponse.interims > 1 ? "s" : ""}` : "",
      ].filter(Boolean).join(" · "),
    });
  }

  if (annuaire.isLoading) {
    return <AppChrome><div className={PAGE}><Chargement libelle="Chargement des structures…" /></div></AppChrome>;
  }
  if (!data) {
    return <AppChrome><p className={`${PAGE} text-error`}>Les structures n'ont pas pu être chargées.</p></AppChrome>;
  }

  return (
    <AppChrome>
      <div className={PAGE}>
        <section className={`${CARTE} p-6 motion-rise`} style={{ "--delay": "0ms" } as CSSProperties}>
          <p className="flex flex-wrap items-center gap-2 font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wide">
            <span>Gouvernance</span>
            <Icone nom="chevron_right" className="text-xs" />
            <span className="font-bold text-primary">Structures du ministère</span>
          </p>
          <div className="mt-3 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="max-w-3xl font-body-md text-body-md text-on-surface-variant">
                {data.poles.length} programme{data.poles.length > 1 ? "s" : ""}, {data.structures.length} structure{data.structures.length > 1 ? "s" : ""}. Les grades et les emplois de cette page alimentent les dossiers et les besoins.
              </p>
            </div>
            <div className="flex w-full flex-col gap-2 self-end sm:w-fit">
              <ActionsImport
                classe="grid grid-cols-1 gap-2 sm:grid-cols-2 [&>button]:w-full [&>button]:justify-center"
                modeleUrl="/api/v1/structures/import/modele/"
                modeleNom="modele-structures.xlsx"
                importUrl="/api/v1/structures/import/"
                titre="Importer le référentiel"
                sousTitre="Une ligne crée ou met à jour un programme, une structure, un grade ou un emploi."
                aide="Le modèle a une feuille par liste : Programmes, Structures, Grades et Emplois. Le niveau et le rattachement placent la structure dans la hiérarchie. Une cellule vide, sur une ligne déjà connue, conserve la valeur enregistrée."
                toastTitre="Référentiel mis à jour"
                invalidations={[["structures"], ["nomenclature"], ["utilisateurs"], ["dotation"], ["besoins"]]}
              />
              {volet === "structures" && (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <button type="button" className={`${PRIMAIRE} w-full justify-center`} onClick={() => ouvrirPole()}>
                    <Icone nom="add" className="text-lg" />
                    Ajouter un programme
                  </button>
                  <button type="button" className={`${PRIMAIRE} w-full justify-center`} onClick={ouvrirCreation}>
                    <Icone nom="add" className="text-lg" />
                    Ajouter une structure
                  </button>
                </div>
              )}
            </div>
          </div>
          <div className="mt-5 flex flex-wrap gap-2" role="tablist" aria-label="Référentiel du ministère">
            {([
              ["structures", "Structures"],
              ["grades", "Grades"],
              ["emplois", "Emplois"],
            ] as const).map(([code, libelle]) => (
              <button
                key={code}
                type="button"
                role="tab"
                aria-selected={volet === code}
                className={`px-4 py-2 rounded font-label-md text-label-md ${volet === code ? "bg-primary text-on-primary" : "bg-surface-container-low text-on-surface hover:bg-surface-container"}`}
                onClick={() => setVolet(code)}
              >
                {libelle}
              </button>
            ))}
          </div>
        </section>

        {volet === "grades" && <VoletGrades />}
        {volet === "emplois" && <VoletEmplois />}
        {volet === "structures" && (
        <>

        <section className={`${CARTE} overflow-hidden motion-rise`} style={{ "--delay": "80ms" } as CSSProperties}>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-left">
              <thead className="bg-surface-container-low font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">
                <tr>
                  <th className="px-4 py-3">Programme</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.poles.length === 0 ? (
                  <tr>
                    <td colSpan={2} className="px-4 py-8 text-center font-body-sm text-body-sm text-on-surface-variant">Aucun programme. Ajoutez-en un avant de créer une structure.</td>
                  </tr>
                ) : pagePoles.visibles.map((item) => (
                  <tr key={item.code} className="cursor-pointer border-t border-hairline hover:bg-surface-container-low/70" title={`Modifier ${item.libelle || item.nom}`} onClick={ouvreAuClic(() => ouvrirPole(item))}>
                    <td className="px-4 py-3 font-body-md text-body-md text-on-surface">{item.libelle || item.nom}</td>
                    <td className="px-4 py-3 text-right">
                      <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => ouvrirPole(item)}>Modifier</button>
                      <button type="button" className="ml-3 font-label-md text-label-md text-error hover:underline" onClick={() => supprimerPole(item)}>Supprimer</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={pagePoles.page} pages={pagePoles.pages} total={pagePoles.total} aller={pagePoles.aller} libelle="programme" />
        </section>

        <section className={`${CARTE} overflow-hidden motion-rise`} style={{ "--delay": "160ms" } as CSSProperties}>
          <div className="flex flex-wrap items-center justify-between gap-3 p-4">
            <Select className={`${CHAMP} max-w-sm`} value={pole} aria-label="Filtrer par programme" onChange={(event) => setPole(event.target.value)}>
              <option value="">Tous les programmes</option>
              {data.poles.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
            </Select>
            <div className="flex items-center gap-2">
              <button type="button" className={`${BOUTON_SECONDAIRE} inline-flex items-center gap-2`} onClick={toutReduire} disabled={avecFilles.length === 0}>
                <Icone nom="unfold_less" className="text-lg" />
                Tout réduire
              </button>
              <button type="button" className={`${BOUTON_SECONDAIRE} inline-flex items-center gap-2`} onClick={() => setRepliees(new Set())} disabled={repliees.size === 0}>
                <Icone nom="unfold_more" className="text-lg" />
                Tout développer
              </button>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[55rem] text-left">
              <thead className="bg-surface-container-low font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">
                <tr>
                  <th className="px-4 py-3">Structure</th>
                  <th className="px-4 py-3">Niveau</th>
                  <th className="px-4 py-3">Rattachement</th>
                  <th className="px-4 py-3">Programme</th>
                  <th className="px-4 py-3">Quorum</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {visibles.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center font-body-sm text-body-sm text-on-surface-variant">Aucune structure ne correspond à ce programme.</td>
                  </tr>
                ) : lignes.map(({ item, profondeur, filles, repliee }) => {
                  const teinte = teinteNiveau(item.niveau);
                  return (
                  <tr key={item.code} className="cursor-pointer border-t border-hairline hover:bg-surface-container-low/70" title={`Modifier ${item.nom}`} onClick={ouvreAuClic(() => ouvrirEdition(item))}>
                    <td className="px-4 py-3 font-body-md text-body-md text-on-surface" style={{ paddingLeft: `${16 + profondeur * 20}px` }}>
                      <span className="inline-flex items-center gap-2">
                        {filles > 0 ? (
                          <button
                            type="button"
                            className="-ml-1 inline-flex size-6 shrink-0 items-center justify-center rounded text-on-surface-variant hover:bg-surface-container hover:text-on-surface"
                            aria-expanded={!repliee}
                            aria-label={`${repliee ? "Développer" : "Réduire"} ${item.nom}`}
                            title={repliee ? "Développer cette branche" : "Réduire cette branche"}
                            onClick={() => basculer(item.code)}
                          >
                            <Icone nom={repliee ? "chevron_right" : "expand_more"} className="text-base" />
                          </button>
                        ) : (
                          <span className="-ml-1 inline-block size-6 shrink-0" aria-hidden="true" />
                        )}
                        <span className={`h-2 w-2 shrink-0 rounded-full ${teinte.puce}`} aria-hidden="true" />
                        {item.nom}
                        {repliee ? (
                          <span className="rounded-full bg-surface-container px-2 py-0.5 font-label-sm text-label-sm text-on-surface-variant">
                            {filles} masquée{filles > 1 ? "s" : ""}
                          </span>
                        ) : null}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex rounded-full px-2.5 py-0.5 font-label-sm text-label-sm ${teinte.pastille}`}>{item.niveau_libelle || "Direction centrale"}</span>
                    </td>
                    <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface-variant">{item.parent_nom || "—"}</td>
                    <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface-variant">{item.pole_libelle}</td>
                    <td className="px-4 py-3 font-body-sm text-body-sm">
                      {item.quorum_effectif != null ? (
                        <span className={item.quorum_herite ? "text-on-surface-variant" : "font-semibold text-on-surface"} title={item.quorum_herite ? "Hérité de la structure qui la contient ou du quorum par défaut" : "Défini pour cette structure"}>
                          {item.quorum_effectif} %{item.quorum_herite ? " (hérité)" : ""}
                        </span>
                      ) : "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => ouvrirEdition(item)}>Modifier</button>
                      <button type="button" className="ml-3 font-label-md text-label-md text-error hover:underline" onClick={() => supprimer(item)}>Supprimer</button>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {/* Pas de pagination : la hiérarchie se lit d'un seul tenant, le retrait de chaque ligne en montre le niveau. */}
          <p className="border-t border-hairline px-4 py-3 font-label-sm text-label-sm text-on-surface-variant">
            {lignes.length < visibles.length
              ? `${lignes.length} structure${lignes.length > 1 ? "s" : ""} affichée${lignes.length > 1 ? "s" : ""} sur ${visibles.length}`
              : `${visibles.length} structure${visibles.length > 1 ? "s" : ""}`}
          </p>
        </section>
        </>
        )}
      </div>

      {formulaire ? (
        <Modale
          titre={edition ? "Modifier la structure" : "Ajouter une structure"}
          sousTitre="Direction générale, direction centrale, sous-direction ou service."
          icone="account_tree"
          onClose={fermer}
          onSubmit={() => enregistrer.mutate()}
          enCours={enregistrer.isPending}
          erreur={enregistrer.isError ? message(enregistrer.error) : undefined}
          libelleValider={edition ? "Enregistrer" : "Ajouter"}
        >
          <div className="grid gap-4">
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Nom</span>
              <input className={CHAMP} required value={formulaire.nom} onChange={(event) => setFormulaire({ ...formulaire, nom: event.target.value })} />
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Programme</span>
              <Select
                className={CHAMP}
                required
                value={formulaire.pole}
                onChange={(event) => setFormulaire({ ...formulaire, pole: event.target.value, parent: "" })}
              >
                {data.poles.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
              </Select>
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Niveau</span>
              <Select
                className={CHAMP}
                required
                value={formulaire.niveau}
                onChange={(event) => setFormulaire({
                  ...formulaire,
                  niveau: event.target.value,
                  parent: event.target.value === "ministere" ? "" : formulaire.parent,
                })}
              >
                <option value="ministere">Ministère</option>
                <option value="direction-generale">Direction générale</option>
                <option value="direction-centrale">Direction centrale</option>
                <option value="sous-direction">Sous-direction</option>
                <option value="service">Service</option>
              </Select>
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Quorum de présence (%)</span>
              <input
                className={CHAMP}
                type="number"
                min={1}
                max={100}
                step={1}
                inputMode="numeric"
                placeholder="Hérité de la structure qui la contient"
                value={formulaire.quorum}
                onChange={(event) => setFormulaire({ ...formulaire, quorum: event.target.value })}
              />
              <span className="block font-label-sm text-label-sm text-on-surface-variant">
                Présence minimale des agents de cette structure pour accorder un congé. Laissez vide pour reprendre celui de la structure qui la contient, puis le quorum par défaut des Paramètres.
              </span>
            </label>
            {formulaire.niveau !== "ministere" ? (
              <label className="block space-y-1">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Rattachement</span>
                <Select
                  className={CHAMP}
                  required={formulaire.niveau === "direction-generale"}
                  value={formulaire.parent}
                  onChange={(event) => setFormulaire({ ...formulaire, parent: event.target.value })}
                >
                  {formulaire.niveau === "direction-generale" ? null : <option value="">Aucun</option>}
                  {data.structures
                    .filter((item) => item.code !== edition && (
                      formulaire.niveau === "direction-generale" ? item.niveau === "ministere"
                        : item.pole === formulaire.pole && (
                          formulaire.niveau === "direction-centrale" ? item.niveau === "direction-generale"
                            : formulaire.niveau === "sous-direction" ? item.niveau === "direction-centrale"
                              : item.niveau === "sous-direction" || item.niveau === "direction-centrale"
                        )
                    ))
                    .map((item) => <option key={item.code} value={item.code}>{item.nom}</option>)}
                </Select>
              </label>
            ) : null}
          </div>
        </Modale>
      ) : null}

      {formulairePole ? (
        <Modale
          titre={editionPole ? "Modifier le programme" : "Ajouter un programme"}
          sousTitre="Regroupe les directions générales du ministère."
          icone="account_tree"
          onClose={() => { if (!enregistrerPole.isPending) { setFormulairePole(null); setEditionPole(null); } }}
          onSubmit={() => enregistrerPole.mutate()}
          enCours={enregistrerPole.isPending}
          erreur={enregistrerPole.isError ? message(enregistrerPole.error) : undefined}
          libelleValider={editionPole ? "Enregistrer" : "Ajouter"}
        >
          <label className="block space-y-1">
            <span className="font-label-sm text-label-sm text-on-surface-variant">Nom</span>
            <input className={CHAMP} required value={formulairePole.nom} onChange={(event) => setFormulairePole({ nom: event.target.value })} />
          </label>
        </Modale>
      ) : null}
    </AppChrome>
  );
}

const TAILLE = 8;

function normaliser(texte: string): string {
  return texte.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function VoletGrades() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const { agir } = useAction();
  const page = useNomenclature();
  const [categorie, setCategorie] = useState("");
  const [edition, setEdition] = useState<string | null>(null);
  const [formulaire, setFormulaire] = useState<{ code: string; categorie: string; libelle: string; en_vigueur: boolean } | null>(null);
  const enregistrer = useMutation({
    mutationFn: () => {
      if (!formulaire) return Promise.reject(new Error("Formulaire vide"));
      const corps = JSON.stringify({
        code: formulaire.code.trim(),
        categorie: formulaire.categorie,
        libelle: formulaire.libelle.trim(),
        en_vigueur: formulaire.en_vigueur,
      });
      if (edition) return api<GradeNomenclature>(`/api/v1/grades/${encodeURIComponent(edition)}/`, { method: "PATCH", body: corps });
      return api<GradeNomenclature>("/api/v1/grades/", { method: "POST", body: corps });
    },
    onSuccess: async (grade) => {
      await client.invalidateQueries({ queryKey: ["nomenclature"] });
      feedback.toast(edition ? "Grade mis à jour" : "Grade ajouté", grade.code);
      setFormulaire(null);
      setEdition(null);
    },
  });
  const data = page.data;
  const visibles = (data?.grades ?? []).filter((item) => !categorie || item.categorie === categorie);
  const liste = usePagination(visibles, `${categorie}|${data?.grades.length ?? 0}`);
  if (page.isLoading) return <Chargement libelle="Chargement des grades…" />;
  if (!data) return <p className="text-error">Les grades n'ont pas pu être chargés.</p>;
  return (
    <section className={`${CARTE} overflow-hidden`}>
      <div className="p-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="max-w-3xl font-body-sm text-body-sm text-on-surface-variant">{data.source} Chaque grade comporte quatre classes : exceptionnelle, principale, première et deuxième.</p>
          <Select className={`${CHAMP} mt-3 max-w-sm`} value={categorie} aria-label="Filtrer par catégorie" onChange={(event) => setCategorie(event.target.value)}>
            <option value="">Toutes les catégories</option>
            <option value="A">Catégorie A</option>
            <option value="B">Catégorie B</option>
            <option value="C">Catégorie C</option>
            <option value="D">Catégorie D</option>
          </Select>
        </div>
        <button
          type="button"
          className={PRIMAIRE}
          onClick={() => {
            setEdition(null);
            setFormulaire({ code: "", categorie: "A", libelle: "", en_vigueur: true });
            enregistrer.reset();
          }}
        >
          <Icone nom="add" className="text-lg" />
          Ajouter un grade
        </button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[45rem] text-left">
          <thead className="bg-surface-container-low font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">
            <tr>
              <th className="px-4 py-3">Grade</th>
              <th className="px-4 py-3">Catégorie</th>
              <th className="px-4 py-3">Définition</th>
              <th className="px-4 py-3 text-right">Emplois</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {liste.visibles.map((item) => (
              <tr key={item.code} className="cursor-pointer border-t border-hairline hover:bg-surface-container-low/70" title={`Modifier le grade ${item.code}`} onClick={ouvreAuClic(() => { setEdition(item.code); setFormulaire({ code: item.code, categorie: item.categorie, libelle: item.libelle, en_vigueur: item.en_vigueur }); enregistrer.reset(); })}>
                <td className="px-4 py-3 font-body-md text-body-md text-on-surface whitespace-nowrap">
                  {item.code}
                  {!item.en_vigueur && <span className="ml-2 font-label-sm text-label-sm text-on-surface-variant">Ancien</span>}
                </td>
                <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface">{item.categorie}</td>
                <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface-variant">{item.libelle}</td>
                <td className="px-4 py-3 text-right font-body-sm text-body-sm text-on-surface">{item.emplois}</td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  <button
                    type="button"
                    className="font-label-md text-label-md text-primary hover:underline"
                    onClick={() => {
                      setEdition(item.code);
                      setFormulaire({ code: item.code, categorie: item.categorie, libelle: item.libelle, en_vigueur: item.en_vigueur });
                      enregistrer.reset();
                    }}
                  >
                    Modifier
                  </button>
                  <button
                    type="button"
                    className="ml-3 font-label-md text-label-md text-error hover:underline"
                    onClick={() => void agir({
                      confirmation: `Supprimer le grade ${item.code} ?`,
                      confirmLabel: "Supprimer",
                      attente: "Suppression du grade…",
                      route: `/api/v1/grades/${encodeURIComponent(item.code)}/`,
                      methode: "DELETE",
                      succes: "Grade supprimé",
                    })}
                  >
                    Supprimer
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination page={liste.page} pages={liste.pages} total={liste.total} aller={liste.aller} libelle="grade" />
      {formulaire && (
        <Modale
          titre={edition ? `Modifier le grade ${edition}` : "Ajouter un grade"}
          sousTitre="Ce grade sera proposé dans les dossiers et les besoins."
          icone="badge"
          onClose={() => { if (!enregistrer.isPending) { setFormulaire(null); setEdition(null); } }}
          onSubmit={() => enregistrer.mutate()}
          enCours={enregistrer.isPending}
          erreur={enregistrer.isError ? message(enregistrer.error) : undefined}
          libelleValider={edition ? "Enregistrer" : "Ajouter"}
        >
          <div className="grid gap-4">
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Code</span>
              <input className={CHAMP} required maxLength={8} value={formulaire.code} disabled={Boolean(edition)} onChange={(event) => setFormulaire({ ...formulaire, code: event.target.value.toUpperCase() })} />
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Catégorie</span>
              <Select className={CHAMP} value={formulaire.categorie} onChange={(event) => setFormulaire({ ...formulaire, categorie: event.target.value })}>
                <option value="A">A — conception et direction</option>
                <option value="B">B — application</option>
                <option value="C">C — exécution</option>
                <option value="D">D — exécution</option>
              </Select>
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Définition</span>
              <textarea className={`${CHAMP} h-28 py-2`} required maxLength={320} value={formulaire.libelle} onChange={(event) => setFormulaire({ ...formulaire, libelle: event.target.value })} />
            </label>
            <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
              <input type="checkbox" checked={formulaire.en_vigueur} onChange={(event) => setFormulaire({ ...formulaire, en_vigueur: event.target.checked })} />
              Grille en vigueur
            </label>
          </div>
        </Modale>
      )}
    </section>
  );
}

function VoletEmplois() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const { agir } = useAction();
  const page = useNomenclature();
  const [recherche, setRecherche] = useState("");
  const [famille, setFamille] = useState("");
  const [grade, setGrade] = useState("");
  const [pageCourante, setPageCourante] = useState(0);
  const [signature, setSignature] = useState("");
  const [edition, setEdition] = useState<string | null>(null);
  const [formulaire, setFormulaire] = useState<{ libelle: string; famille: string; grade: string } | null>(null);
  const enregistrer = useMutation({
    mutationFn: () => {
      if (!formulaire) return Promise.reject(new Error("Formulaire vide"));
      const corps = JSON.stringify({ libelle: formulaire.libelle.trim(), famille: formulaire.famille, grade: formulaire.grade });
      if (edition) return api<EmploiNomenclature>(`/api/v1/emplois/${encodeURIComponent(edition)}/`, { method: "PATCH", body: corps });
      return api<EmploiNomenclature>("/api/v1/emplois/", { method: "POST", body: corps });
    },
    onSuccess: async (emploi) => {
      await client.invalidateQueries({ queryKey: ["nomenclature"] });
      feedback.toast(edition ? "Emploi mis à jour" : "Emploi ajouté", emploi.libelle);
      setFormulaire(null);
      setEdition(null);
    },
  });
  const data = page.data;
  const cle = `${recherche}|${famille}|${grade}`;
  if (signature !== cle) {
    setSignature(cle);
    setPageCourante(0);
  }
  const correspond = (data?.emplois ?? []).filter((item) => {
    if (famille && item.famille !== famille) return false;
    if (grade && item.grade !== grade) return false;
    if (recherche && !normaliser(`${item.libelle} ${item.grade} ${item.famille_libelle}`).includes(normaliser(recherche))) return false;
    return true;
  });
  const pages = Math.max(1, Math.ceil(correspond.length / TAILLE));
  const courante = Math.min(pageCourante, pages - 1);
  const visibles = correspond.slice(courante * TAILLE, courante * TAILLE + TAILLE);
  if (page.isLoading) return <Chargement libelle="Chargement des emplois…" />;
  if (!data) return <p className="text-error">Les emplois n'ont pas pu être chargés.</p>;
  return (
    <ListeEmplois
      data={data}
      recherche={recherche}
      setRecherche={setRecherche}
      famille={famille}
      setFamille={setFamille}
      grade={grade}
      setGrade={setGrade}
      visibles={visibles}
      total={correspond.length}
      courante={courante}
      pages={pages}
      aller={setPageCourante}
      onCreer={() => {
        setEdition(null);
        setFormulaire({ libelle: "", famille: data.familles[0]?.code ?? "", grade: data.grades.find((item) => item.en_vigueur)?.code ?? "" });
        enregistrer.reset();
      }}
      onEditer={(item) => {
        setEdition(item.code);
        setFormulaire({ libelle: item.libelle, famille: item.famille, grade: item.grade });
        enregistrer.reset();
      }}
      onSupprimer={(item) => void agir({
        confirmation: `Supprimer l'emploi « ${item.libelle} » ?`,
        confirmLabel: "Supprimer",
        attente: "Suppression de l'emploi…",
        route: `/api/v1/emplois/${encodeURIComponent(item.code)}/`,
        methode: "DELETE",
        succes: "Emploi supprimé",
      })}
      formulaire={formulaire}
      setFormulaire={setFormulaire}
      edition={edition}
      setEdition={setEdition}
      enregistrer={() => enregistrer.mutate()}
      enCours={enregistrer.isPending}
      erreur={enregistrer.isError ? message(enregistrer.error) : undefined}
    />
  );
}

function ListeEmplois({
  data, recherche, setRecherche, famille, setFamille, grade, setGrade, visibles, total, courante, pages, aller,
  onCreer, onEditer, onSupprimer, formulaire, setFormulaire, edition, setEdition, enregistrer, enCours, erreur,
}: {
  data: Nomenclature;
  recherche: string;
  setRecherche: (valeur: string) => void;
  famille: string;
  setFamille: (valeur: string) => void;
  grade: string;
  setGrade: (valeur: string) => void;
  visibles: EmploiNomenclature[];
  total: number;
  courante: number;
  pages: number;
  aller: (page: number) => void;
  onCreer: () => void;
  onEditer: (item: EmploiNomenclature) => void;
  onSupprimer: (item: EmploiNomenclature) => void;
  formulaire: { libelle: string; famille: string; grade: string } | null;
  setFormulaire: (valeur: { libelle: string; famille: string; grade: string } | null) => void;
  edition: string | null;
  setEdition: (valeur: string | null) => void;
  enregistrer: () => void;
  enCours: boolean;
  erreur?: string;
}) {
  return (
    <section className={`${CARTE} overflow-hidden`}>
      <div className="p-4 space-y-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <p className="max-w-3xl font-body-sm text-body-sm text-on-surface-variant">
            {total} emploi{total > 1 ? "s" : ""} affiché{total > 1 ? "s" : ""}. Six familles, du décret de classification. Le choix d'un emploi renseigne le grade dans le dossier.
          </p>
          <button type="button" className={PRIMAIRE} onClick={onCreer}>
            <Icone nom="add" className="text-lg" />
            Ajouter un emploi
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <input className={CHAMP} value={recherche} onChange={(event) => setRecherche(event.target.value)} placeholder="Rechercher un emploi" aria-label="Rechercher un emploi" />
          <Select className={CHAMP} value={famille} aria-label="Filtrer par famille" onChange={(event) => setFamille(event.target.value)}>
            <option value="">Toutes les familles</option>
            {data.familles.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
          </Select>
          <Select className={CHAMP} value={grade} aria-label="Filtrer par grade" onChange={(event) => setGrade(event.target.value)}>
            <option value="">Tous les grades</option>
            {data.grades.map((item) => <option key={item.code} value={item.code}>{item.code}{item.en_vigueur ? "" : " (ancien)"}</option>)}
          </Select>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[45rem] text-left">
          <thead className="bg-surface-container-low font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">
            <tr>
              <th className="px-4 py-3">Emploi</th>
              <th className="px-4 py-3">Famille</th>
              <th className="px-4 py-3" data-min="">Grade</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {visibles.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center font-body-sm text-body-sm text-on-surface-variant">Aucun emploi ne correspond.</td>
              </tr>
            ) : visibles.map((item) => (
              <tr key={item.code} className="cursor-pointer border-t border-hairline hover:bg-surface-container-low/70" title={`Modifier ${item.libelle}`} onClick={ouvreAuClic(() => onEditer(item))}>
                <td className="px-4 py-3 font-body-md text-body-md text-on-surface">{item.libelle}</td>
                <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface-variant">{item.famille_libelle}</td>
                <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface">{item.grade}</td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => onEditer(item)}>Modifier</button>
                  <button type="button" className="ml-3 font-label-md text-label-md text-error hover:underline" onClick={() => onSupprimer(item)}>Supprimer</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center justify-between gap-3 px-4 py-3 border-t border-hairline">
        <p className="font-label-sm text-label-sm text-on-surface-variant">Page {courante + 1} / {pages}</p>
        {pages > 1 && (
          <div className="flex gap-2">
            <button type="button" className="font-label-md text-label-md text-primary hover:underline disabled:opacity-40" disabled={courante === 0} onClick={() => aller(courante - 1)}>Précédent</button>
            <button type="button" className="font-label-md text-label-md text-primary hover:underline disabled:opacity-40" disabled={courante >= pages - 1} onClick={() => aller(courante + 1)}>Suivant</button>
          </div>
        )}
      </div>
      {formulaire && (
        <Modale
          titre={edition ? "Modifier l'emploi" : "Ajouter un emploi"}
          sousTitre="L'emploi sera proposé partout où un dossier ou un besoin le demande."
          icone="work"
          onClose={() => { if (!enCours) { setFormulaire(null); setEdition(null); } }}
          onSubmit={enregistrer}
          enCours={enCours}
          erreur={erreur}
          libelleValider={edition ? "Enregistrer" : "Ajouter"}
        >
          <div className="grid gap-4">
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Nom</span>
              <input className={CHAMP} required maxLength={220} value={formulaire.libelle} onChange={(event) => setFormulaire({ ...formulaire, libelle: event.target.value })} />
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Famille</span>
              <Select className={CHAMP} required value={formulaire.famille} onChange={(event) => setFormulaire({ ...formulaire, famille: event.target.value })}>
                {data.familles.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
              </Select>
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Grade</span>
              <Select className={CHAMP} required value={formulaire.grade} onChange={(event) => setFormulaire({ ...formulaire, grade: event.target.value })}>
                {data.grades.map((item) => <option key={item.code} value={item.code}>{item.code} — catégorie {item.categorie}</option>)}
              </Select>
            </label>
          </div>
        </Modale>
      )}
    </section>
  );
}
