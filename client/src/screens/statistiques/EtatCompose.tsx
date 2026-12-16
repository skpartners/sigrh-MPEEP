import { keepPreviousData, useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ApiError, api } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Toile } from "../../ui/Graphique";
import { Icone } from "../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../../ui/Modale";
import { telechargerClasseur } from "../../ui/classeurXlsx";
import { nomFichierGraphique } from "../../ui/classeurGraphique";
import { Select } from "../../ui/Select";
import {
  basculerFiltre,
  BLEU_MARINE,
  blocVierge,
  COULEURS_ANNEAU,
  etatComplet,
  etatDuPersonnel,
  indicateurs,
  MAX_BLOCS,
  MODELE_PERSONNEL,
  restreindre,
  textesBloc,
  vueBloc,
  type BlocEtat,
  type ConfigEtat,
  type FiltreCroise,
  type VueBloc,
} from "./etat";
import { agentsDeCellule, champDe, feuilleAgents, feuilleAgentsBloc, useAgentsBloc, type AgentLigne, type AgentsReponse } from "./agentsBloc";
import { exporterBloc, exporterEtat } from "./exportEtat";
import { champsUtilises, enteteLignes, type ConfigTcd, lignesDeStructure, sourceEffective, type Catalogue, type SourceCatalogue } from "./moteur";
import { chargerCube, cleCube, TableauCroise } from "./TableauCroise";

const CLE_LISTE = ["etats-statistiques"] as const;
const CHAMP = "h-9 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-sm text-body-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const ZONE = "w-full px-3 py-2 rounded border border-outline-variant bg-surface-container-lowest font-body-sm text-body-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const BOUTON_ICONE = "inline-flex size-8 items-center justify-center rounded border border-outline-variant bg-surface-container-lowest text-on-surface hover:bg-surface-container-low disabled:opacity-40";
const nombre = (valeur: number) => valeur.toLocaleString("fr-FR");
/** Barres horizontales au-delà desquelles le graphique ne garde que les premières (triées) ; le tableau donne toutes les lignes. */
const PLAFOND_BARRES = 20;

type Enregistre = {
  id: number;
  nom: string;
  modele: string;
  configuration: Partial<ConfigEtat>;
  mien: boolean;
  auteur: string;
  modifiee_le: string | null;
};

type Courant = {
  id: number | null;
  nom: string;
  modele: string;
  config: ConfigEtat;
  mien: boolean;
  auteur: string;
  modifie: boolean;
};

function modeleInitial(): Courant {
  return { id: null, nom: "État du personnel", modele: MODELE_PERSONNEL, config: etatDuPersonnel(), mien: true, auteur: "", modifie: false };
}

function depuisServeur(item: Enregistre): Courant {
  return { id: item.id, nom: item.nom, modele: item.modele, config: etatComplet(item.configuration), mien: item.mien, auteur: item.auteur, modifie: false };
}

/** États composés : des blocs prêts à lire (graphique, tableau et points à retenir sur une même ligne), recomposables et exportables. */
export function EtatCompose({ catalogue }: { catalogue: Catalogue | undefined }) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const liste = useQuery({ queryKey: CLE_LISTE, queryFn: () => api<Enregistre[]>("/api/v1/statistiques/etats/") });
  const [courant, setCourant] = useState<Courant>(modeleInitial);
  const [edition, setEdition] = useState<string | null>(null);
  const blocs = courant.config.blocs;
  const [croise, setCroise] = useState<FiltreCroise[]>([]);
  // Un filtre dont le bloc d'origine a disparu (bloc retiré, autre état ouvert) ne compte plus.
  const actifs = useMemo(() => croise.filter((filtre) => blocs.some((bloc) => bloc.id === filtre.origine)), [croise, blocs]);
  // Chaque bloc se lit à travers les filtres des autres blocs ; celui qui en a posé un garde toutes ses barres, pour qu'on puisse en choisir une autre.
  const lectures = useMemo(
    () => blocs.map((bloc): { bloc: BlocEtat; filtres: FiltreCroise[]; independant: boolean } => {
      const autres = actifs.filter((filtre) => filtre.origine !== bloc.id);
      if (!autres.length) return { bloc, filtres: [], independant: false };
      const restreint = restreindre(bloc.config, autres, sourceEffective(catalogue, bloc.config));
      return restreint ? { bloc: { ...bloc, config: restreint }, filtres: autres, independant: false } : { bloc, filtres: [], independant: true };
    }),
    [blocs, actifs, catalogue],
  );

  const requetes = useQueries({
    queries: lectures.map(({ bloc }) => {
      const champs = champsUtilises(bloc.config);
      return {
        queryKey: cleCube(bloc.config, champs),
        queryFn: () => chargerCube(bloc.config, champs),
        placeholderData: keepPreviousData,
        staleTime: 60_000,
      };
    }),
  });
  const dernieres = useRef(new Map<string, VueBloc>());
  const donnees = useMemo(
    () => lectures.map(({ bloc }, rang) => {
      const source = sourceEffective(catalogue, bloc.config);
      const cube = requetes[rang]?.data;
      // Entre deux clics, le cube d'avant (sans le champ du nouveau filtre) ne suffit plus : le bloc garde sa dernière lecture jusqu'à l'arrivée du nouveau.
      const complet = cube !== undefined && cube.source.code === bloc.config.source && champsUtilises(bloc.config).every((code) => cube.champs.some((champ) => champ.code === code));
      const vue = complet ? vueBloc(cube, bloc, source) : (dernieres.current.get(bloc.id) ?? vueBloc(undefined, bloc, source));
      if (complet) dernieres.current.set(bloc.id, vue);
      return { bloc, source, vue, chargee: Boolean(cube) };
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [lectures, catalogue, requetes.map((requete) => requete.dataUpdatedAt).join(",")],
  );
  const attente = requetes.some((requete) => requete.isLoading);
  const actualisation = actifs.length > 0 && requetes.some((requete) => requete.isFetching);

  /** Clic sur une barre, une part ou une ligne d'un bloc : filtre tous les autres blocs ; un second clic retire le filtre. */
  function selectionner(rang: number, libelle: string) {
    const lecture = donnees[rang];
    const cibles = lecture?.vue.cibles[libelle];
    if (!lecture || !cibles?.length) return;
    const dernier = cibles[cibles.length - 1].champ;
    const champ = lecture.source?.champs.find((item) => item.code === dernier);
    const intitule = `${champ?.ensemble || champ?.libelle || dernier} : ${libelle}`;
    setCroise((actuels) => basculerFiltre(actuels.filter((filtre) => blocs.some((bloc) => bloc.id === filtre.origine)), { origine: lecture.bloc.id, source: lecture.bloc.config.source, libelle, intitule, cibles }));
  }

  function changer(modifier: (config: ConfigEtat) => ConfigEtat) {
    setCourant((actuel) => ({ ...actuel, config: modifier(actuel.config), modifie: true }));
  }
  function changerBloc(id: string, modifier: (bloc: BlocEtat) => BlocEtat) {
    changer((config) => ({ ...config, blocs: config.blocs.map((bloc) => (bloc.id === id ? modifier(bloc) : bloc)) }));
  }
  function deplacer(id: string, sens: -1 | 1) {
    changer((config) => {
      const rang = config.blocs.findIndex((bloc) => bloc.id === id);
      const cible = rang + sens;
      if (rang < 0 || cible < 0 || cible >= config.blocs.length) return config;
      const suite = [...config.blocs];
      [suite[rang], suite[cible]] = [suite[cible], suite[rang]];
      return { ...config, blocs: suite };
    });
  }
  async function retirer(bloc: BlocEtat) {
    if (!(await feedback.confirm(`Retirer le bloc « ${bloc.kicker || "sans titre"} » ?`, { message: "Le bloc disparaît de l'état et du classeur exporté.", confirmLabel: "Retirer" }))) return;
    setCroise((actuels) => actuels.filter((filtre) => filtre.origine !== bloc.id));
    changer((config) => ({ ...config, blocs: config.blocs.filter((item) => item.id !== bloc.id) }));
  }
  function dupliquer(bloc: BlocEtat) {
    changer((config) => {
      const rang = config.blocs.findIndex((item) => item.id === bloc.id);
      const copie = { ...structuredClone(bloc), id: `${bloc.id}-${Date.now().toString(36)}`, kicker: `${bloc.kicker} (copie)` };
      const suite = [...config.blocs];
      suite.splice(rang + 1, 0, copie);
      return { ...config, blocs: suite };
    });
  }
  function ajouter() {
    if (blocs.length >= MAX_BLOCS) return;
    const bloc = blocVierge(blocs.length);
    setCroise([]);
    changer((config) => ({ ...config, blocs: [...config.blocs, bloc] }));
    setEdition(bloc.id);
  }

  async function ouvrir(valeur: string) {
    if (courant.modifie && !(await feedback.confirm("Quitter cet état ?", { message: "Les modifications non enregistrées seront perdues.", confirmLabel: "Quitter" }))) return;
    setEdition(null);
    setCroise([]);
    dernieres.current.clear();
    if (valeur === "modele") {
      setCourant(modeleInitial());
      return;
    }
    const trouve = liste.data?.find((item) => String(item.id) === valeur);
    if (trouve) setCourant(depuisServeur(trouve));
  }

  async function retablir() {
    if (!(await feedback.confirm("Rétablir le modèle ?", { message: "Les blocs d'origine remplacent la composition actuelle.", confirmLabel: "Rétablir" }))) return;
    setEdition(null);
    setCroise([]);
    dernieres.current.clear();
    changer(() => etatDuPersonnel());
  }

  const enregistrer = useMutation({
    mutationFn: (cible: Courant) => {
      const corps = JSON.stringify({ nom: cible.nom.trim() || "État statistique", modele: cible.modele, configuration: cible.config });
      return cible.id !== null && cible.mien
        ? api<Enregistre>(`/api/v1/statistiques/etats/${cible.id}/`, { method: "PATCH", body: corps })
        : api<Enregistre>("/api/v1/statistiques/etats/", { method: "POST", body: corps });
    },
    onSuccess: (reponse) => {
      setCourant(depuisServeur(reponse));
      void client.invalidateQueries({ queryKey: CLE_LISTE });
      feedback.toast("État enregistré", `« ${reponse.nom} » se rouvre avec ses blocs, ses couleurs et ses textes.`);
    },
    onError: (erreur) => feedback.toast("Enregistrement impossible", erreur instanceof ApiError ? erreur.message : "L'état n'a pas été enregistré.", "error"),
  });

  async function supprimer() {
    if (courant.id === null) return;
    if (!(await feedback.confirm(`Supprimer l'état « ${courant.nom} » ?`, { message: "L'état est retiré pour tous les utilisateurs.", confirmLabel: "Supprimer" }))) return;
    try {
      await feedback.run(
        "Suppression de l'état…",
        () => api(`/api/v1/statistiques/etats/${courant.id}/`, { method: "DELETE" }),
        { success: { title: "État supprimé" }, error: "L'état n'a pas été supprimé." },
      );
    } catch {
      return;
    }
    void client.invalidateQueries({ queryKey: CLE_LISTE });
    setCourant(modeleInitial());
  }

  function exporter() {
    // Le classeur reprend ce qui est à l'écran : un filtre croisé actif y est rappelé dans la source de chaque bloc.
    const rappel = actifs.length ? ` Filtre croisé : ${actifs.map((filtre) => filtre.intitule).join(" ; ")}.` : "";
    exporterEtat({ ...courant.config, source: `${courant.config.source}${rappel}`.trim() }, donnees.map(({ bloc, vue, source }) => ({ bloc, vue, source })));
    feedback.toast("Classeur prêt", actifs.length ? "Le classeur reprend les chiffres filtrés ; le filtre croisé est rappelé dans la source de chaque bloc." : "La feuille Graphiques réunit chaque graphique, son tableau et ses points à retenir ; la synthèse suit.");
  }

  const blocEdite = blocs.find((bloc) => bloc.id === edition);
  if (blocEdite) {
    const rang = blocs.indexOf(blocEdite);
    return (
      <EditeurBloc
        bloc={blocEdite}
        catalogue={catalogue}
        vue={donnees[rang]?.vue}
        onChange={(modifier) => changerBloc(blocEdite.id, modifier)}
        onRetour={() => setEdition(null)}
      />
    );
  }

  const vues: Record<string, VueBloc | undefined> = Object.fromEntries(donnees.map(({ bloc, vue }) => [bloc.id, vue]));
  const chiffres = indicateurs(blocs, vues);

  return (
    <div className="space-y-5">
      {courant.config.synthese && chiffres.length > 0 && (
        <section className="space-y-4 rounded-xl border border-hairline bg-surface-container-lowest p-4 shadow-sm" aria-label="Synthèse">
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            {chiffres.map((chiffre) => (
              <li key={chiffre.libelle} className="rounded-lg bg-[#F2F5F8] p-3">
                <p className="font-label-sm text-label-sm font-bold text-secondary">{chiffre.libelle}</p>
                <p className="mt-1 text-2xl font-bold" style={{ color: BLEU_MARINE }}>{chiffre.valeur}</p>
                <p className="font-body-sm text-body-sm text-[#7F7F7F]">{chiffre.detail}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="space-y-3 rounded-xl border border-hairline bg-surface-container-lowest p-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 font-label-md text-label-md text-on-surface">
            État
            <Select aria-label="État composé" className={`${CHAMP} min-w-56`} value={courant.id === null ? "modele" : String(courant.id)} onChange={(event) => void ouvrir(event.target.value)}>
              <option value="modele">État du personnel (modèle)</option>
              {(liste.data ?? []).map((item) => (
                <option key={item.id} value={item.id}>{item.nom}{item.mien ? "" : ` — ${item.auteur}`}</option>
              ))}
            </Select>
          </label>
          <input aria-label="Nom de l'état" className={`${CHAMP} min-w-56 flex-1`} value={courant.nom} onChange={(event) => setCourant((actuel) => ({ ...actuel, nom: event.target.value, modifie: true }))} placeholder="Nom de l'état" />
          <button type="button" className={BOUTON_PRIMAIRE} disabled={enregistrer.isPending || (!courant.modifie && courant.id !== null)} onClick={() => enregistrer.mutate(courant.id !== null && !courant.mien ? { ...courant, nom: `${courant.nom} (copie)` } : courant)}>
            <Icone nom="save" className="text-lg" />
            {courant.id !== null && !courant.mien ? "Enregistrer une copie" : "Enregistrer"}
          </button>
          <button type="button" className={BOUTON_SECONDAIRE} disabled={attente || !blocs.length} onClick={exporter}>
            <Icone nom="download" className="text-lg" />
            Exporter (Excel)
          </button>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={ajouter} disabled={blocs.length >= MAX_BLOCS}>
            <Icone nom="add_chart" className="text-lg" />
            Ajouter un bloc
          </button>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => void retablir()}>
            <Icone nom="restart_alt" className="text-lg" />
            Rétablir le modèle
          </button>
          {courant.id !== null && courant.mien && (
            <button type="button" className={`${BOUTON_SECONDAIRE} text-error`} onClick={() => void supprimer()}>
              <Icone nom="delete" className="text-lg" />
              Supprimer
            </button>
          )}
        </div>
      </section>

      {actifs.length > 0 && (
        <section aria-label="Filtre croisé" className="flex flex-wrap items-center gap-2 rounded-xl border border-[#FF8200]/50 bg-[#FFF1E0] px-4 py-2.5">
          <span className="inline-flex items-center gap-1.5 font-label-md text-label-md font-bold text-[#262626]">
            <Icone nom="filter_alt" className="text-lg" />
            Filtre croisé
          </span>
          {actifs.map((filtre) => (
            <button
              key={filtre.origine}
              type="button"
              className="inline-flex items-center gap-1 rounded-full border border-[#FF8200] bg-surface-container-lowest px-3 py-1 font-label-sm text-label-sm text-[#262626] hover:bg-[#FFF8F0]"
              aria-label={`Retirer le filtre ${filtre.intitule}`}
              onClick={() => setCroise((actuels) => actuels.filter((item) => item !== filtre))}
            >
              {filtre.intitule}
              <Icone nom="close" className="text-base" />
            </button>
          ))}
          <button type="button" className="ml-auto font-label-sm text-label-sm font-bold text-[#262626] underline underline-offset-2" onClick={() => setCroise([])}>
            Tout effacer
          </button>
        </section>
      )}

      {blocs.map((bloc, rang) => (
        <BlocCarte
          key={bloc.id}
          bloc={lectures[rang]?.bloc ?? bloc}
          vue={donnees[rang]?.vue}
          source={donnees[rang]?.source}
          chargee={donnees[rang]?.chargee ?? false}
          texteSource={bloc.source_libelle ?? courant.config.source}
          etat={courant.config}
          premier={rang === 0}
          dernier={rang === blocs.length - 1}
          selection={actifs.find((filtre) => filtre.origine === bloc.id)}
          filtres={lectures[rang]?.filtres ?? []}
          independant={lectures[rang]?.independant ?? false}
          actualisation={actualisation}
          onSelection={(libelle) => selectionner(rang, libelle)}
          onEditer={() => {
            setCroise([]);
            setEdition(bloc.id);
          }}
          onMonter={() => deplacer(bloc.id, -1)}
          onDescendre={() => deplacer(bloc.id, 1)}
          onDupliquer={() => dupliquer(bloc)}
          onRetirer={() => void retirer(bloc)}
        />
      ))}
      {!blocs.length && (
        <p className="rounded-xl border border-dashed border-outline-variant p-8 text-center font-body-sm text-body-sm text-on-surface-variant">
          Cet état n'a plus de bloc. Ajoutez-en un, ou rétablissez le modèle.
        </p>
      )}
    </div>
  );
}

type Survol = { intitule: string; cheminLigne: string[]; cheminColonne: string[]; gauche: number; haut?: number; bas?: number; hauteurMax: number };

const AGENTS_VISIBLES = 12;

/** Les agents d'un chiffre du tableau, en bulle près du curseur : nom, matricule, grade et structure. */
function PopupAgents({ survol, corps, config, chargement }: { survol: Survol; corps: AgentsReponse | null; config: ConfigTcd; chargement: boolean }) {
  const liste: AgentLigne[] | null = corps ? agentsDeCellule(corps, config, survol.cheminLigne, survol.cheminColonne) : null;
  const visibles = liste?.slice(0, AGENTS_VISIBLES) ?? [];
  const reste = (liste?.length ?? 0) - visibles.length;
  return createPortal(
    <div role="tooltip" className="pointer-events-none fixed z-[1000] w-[22rem] max-w-[calc(100vw-1rem)] overflow-hidden rounded-lg border border-hairline bg-white p-3 text-left shadow-lg" style={{ left: survol.gauche, top: survol.haut, bottom: survol.bas, maxHeight: survol.hauteurMax }}>
      <p className="font-label-md text-label-md font-bold text-on-surface">{survol.intitule}</p>
      {liste === null ? (
        <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">{chargement ? "Chargement des agents…" : "Les agents ne sont pas disponibles."}</p>
      ) : liste.length === 0 ? (
        <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">Aucun agent.</p>
      ) : (
        <>
          <p className="font-label-sm text-label-sm text-on-surface-variant">{liste.length} agent{liste.length > 1 ? "s" : ""} · cliquer pour exporter (Excel)</p>
          <ul className="mt-2 space-y-1.5">
            {visibles.map((agent) => (
              <li key={agent.matricule} className="leading-tight">
                <span className="font-body-sm text-body-sm font-semibold text-on-surface">{`${agent.nom} ${agent.prenoms}`.trim()}</span>
                <span className="block font-label-sm text-label-sm text-on-surface-variant">
                  {[agent.matricule, corps ? champDe(corps, agent, "grade") : "", corps ? champDe(corps, agent, "direction") : ""].filter(Boolean).join(" · ")}
                </span>
              </li>
            ))}
          </ul>
          {reste > 0 ? <p className="mt-2 font-label-sm text-label-sm text-on-surface-variant">et {reste} autre{reste > 1 ? "s" : ""} : la liste complète est dans l'export du bloc.</p> : null}
        </>
      )}
    </div>,
    document.body,
  );
}

function BlocCarte({ bloc, vue, source, chargee, texteSource, etat, premier, dernier, selection, filtres, independant, actualisation, onSelection, onEditer, onMonter, onDescendre, onDupliquer, onRetirer }: {
  bloc: BlocEtat;
  vue: VueBloc | undefined;
  source: SourceCatalogue | undefined;
  chargee: boolean;
  texteSource: string;
  etat: ConfigEtat;
  premier: boolean;
  dernier: boolean;
  /** Filtre posé depuis ce bloc : sa catégorie reste en avant, les autres s'estompent. */
  selection: FiltreCroise | undefined;
  /** Filtres posés depuis les autres blocs et appliqués à celui-ci. */
  filtres: FiltreCroise[];
  /** Un filtre croisé est actif mais ne concerne pas ce bloc (autre source, champ absent). */
  independant: boolean;
  actualisation: boolean;
  onSelection: (libelle: string) => void;
  onEditer: () => void;
  onMonter: () => void;
  onDescendre: () => void;
  onDupliquer: () => void;
  onRetirer: () => void;
}) {
  const textes = vue && !vue.vide ? textesBloc(bloc, vue) : null;
  const graphique = bloc.config.graphique;
  const coin = enteteLignes(bloc.config.lignes, source) || "Total";
  // Des noms de structures longs ne tiennent pas sur l'axe : ils s'y écrivent en sigles, et le graphique s'allonge pour que chaque barre garde son nom.
  const sigles = lignesDeStructure(bloc.config.lignes, source);
  const horizontale = graphique.forme === "horizontale" || graphique.forme === "empilee-horizontale" || graphique.forme === "pyramide";
  const lignesGraphique = vue?.series[0]?.points.length ?? 0;
  const tronque = horizontale && lignesGraphique > PLAFOND_BARRES;
  const seriesAffichees = vue && tronque ? vue.series.map((serie) => ({ ...serie, points: serie.points.slice(0, PLAFOND_BARRES) })) : vue?.series;
  const hauteurGraphique = horizontale ? Math.max(340, Math.min(lignesGraphique, PLAFOND_BARRES) * 24 + 60) : 340;
  const choisie = selection ? selection.cibles.map((cible) => cible.valeur).join("\u0001") : null;
  const feedback = useFeedback();
  const agents = useAgentsBloc(bloc.config, Boolean(vue && !vue.vide), source);
  const [survol, setSurvol] = useState<Survol | null>(null);
  const [export_, setExport] = useState(false);

  /** Ouvre, près de la cellule visée, la liste des agents qu'elle compte. */
  function survoler(cible: HTMLElement, intitule: string, cheminLigne: string[], cheminColonne: string[]) {
    const boite = cible.getBoundingClientRect();
    // La bulle s'ouvre du côté où il y a le plus de place, et ne dépasse jamais de l'écran.
    const placeDessous = window.innerHeight - boite.bottom - 14;
    const placeDessus = boite.top - 14;
    const dessous = placeDessous >= 280 || placeDessous >= placeDessus;
    setSurvol({
      intitule,
      cheminLigne,
      cheminColonne,
      gauche: Math.max(8, Math.min(boite.left, window.innerWidth - 360)),
      haut: dessous ? boite.bottom + 6 : undefined,
      bas: dessous ? undefined : window.innerHeight - boite.top + 6,
      hauteurMax: Math.max(120, Math.min(420, dessous ? placeDessous : placeDessus)),
    });
  }
  /** Un clic sur un chiffre : les agents qu'il compte, avec leurs informations, dans un classeur Excel. */
  async function exporterCellule(intitule: string, cheminLigne: string[], cheminColonne: string[]) {
    try {
      const corps = agents.data ?? (await agents.refetch()).data;
      if (!corps) throw new Error("agents indisponibles");
      const liste = agentsDeCellule(corps, bloc.config, cheminLigne, cheminColonne);
      if (liste.length === 0) {
        feedback.toast("Aucun agent à exporter", intitule);
        return;
      }
      await telechargerClasseur([feuilleAgents("Agents concernés", corps, bloc.config, liste)], nomFichierGraphique(`${bloc.kicker} ${intitule}`));
      feedback.toast("Classeur prêt", `${liste.length} agent${liste.length > 1 ? "s" : ""} · ${intitule}`);
    } catch {
      feedback.toast("L'export n'a pas abouti", "Les agents n'ont pas pu être chargés.", "error");
    }
  }
  const cellule = (intitule: string, cheminLigne: string[], cheminColonne: string[]) => ({
    tabIndex: 0,
    role: "button" as const,
    onClick: () => void exporterCellule(intitule, cheminLigne, cheminColonne),
    onKeyDown: (event: React.KeyboardEvent<HTMLElement>) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        void exporterCellule(intitule, cheminLigne, cheminColonne);
      }
    },
    onMouseEnter: (event: React.MouseEvent<HTMLElement>) => survoler(event.currentTarget, intitule, cheminLigne, cheminColonne),
    onFocus: (event: React.FocusEvent<HTMLElement>) => survoler(event.currentTarget, intitule, cheminLigne, cheminColonne),
    onMouseLeave: () => setSurvol(null),
    onBlur: () => setSurvol(null),
  });

  async function exporter() {
    if (!vue) return;
    setExport(true);
    try {
      const corps = agents.data ?? (await agents.refetch()).data;
      exporterBloc(etat, { bloc, vue, source }, corps ? feuilleAgentsBloc("Agents concernés", corps, bloc.config) : null);
    } finally {
      setExport(false);
    }
  }
  return (
    <section className={`rounded-xl border border-hairline bg-surface-container-lowest p-4 shadow-sm transition-opacity ${actualisation ? "opacity-70" : ""}`} aria-label={bloc.kicker} aria-busy={actualisation}>
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="text-lg font-bold leading-snug" style={{ color: BLEU_MARINE }}>{bloc.kicker}</h3>
          {filtres.length > 0 && (
            <p className="mt-1 inline-flex items-center gap-1 rounded bg-[#FFF1E0] px-2 py-0.5 font-label-sm text-label-sm text-[#262626]">
              <Icone nom="filter_alt" className="text-base" />
              Filtré : {filtres.map((filtre) => filtre.intitule).join(" · ")}
            </p>
          )}
          {independant && <p className="mt-1 font-body-sm text-xs italic text-[#7F7F7F]">Ce bloc ne dépend pas du filtre croisé (autres données).</p>}
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button type="button" className={BOUTON_SECONDAIRE} disabled={!vue || vue.vide || export_} title="Exporter ce bloc avec le détail du personnel concerné" onClick={() => void exporter()}>
            <Icone nom={export_ ? "progress_activity" : "download"} className={`text-lg ${export_ ? "motion-spin" : ""}`} />
            Exporter
          </button>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onEditer}>
            <Icone nom="tune" className="text-lg" />
            Modifier
          </button>
          <button type="button" className={BOUTON_ICONE} title="Monter" aria-label="Monter le bloc" disabled={premier} onClick={onMonter}><Icone nom="arrow_upward" /></button>
          <button type="button" className={BOUTON_ICONE} title="Descendre" aria-label="Descendre le bloc" disabled={dernier} onClick={onDescendre}><Icone nom="arrow_downward" /></button>
          <button type="button" className={BOUTON_ICONE} title="Dupliquer" aria-label="Dupliquer le bloc" onClick={onDupliquer}><Icone nom="content_copy" /></button>
          <button type="button" className={`${BOUTON_ICONE} text-error`} title="Retirer" aria-label="Retirer le bloc" onClick={onRetirer}><Icone nom="delete" /></button>
        </div>
      </div>

      {vue && !vue.vide ? (
        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,5fr)_minmax(0,3fr)]">
          <div className="min-w-0 max-h-[34rem] overflow-auto rounded-lg border border-hairline">
            <table className="w-full border-collapse font-body-sm text-body-sm">
              <thead>
                <tr style={{ backgroundColor: BLEU_MARINE }} className="text-on-primary">
                  <th scope="col" className="px-2 py-1.5 text-left font-label-sm text-label-sm">{coin}</th>
                  {vue.colonnes.map((nom) => <th key={nom} scope="col" className="px-2 py-1.5 text-right font-label-sm text-label-sm">{nom}</th>)}
                  <th scope="col" className="px-2 py-1.5 text-right font-label-sm text-label-sm">Total</th>
                  <th scope="col" className="px-2 py-1.5 text-right font-label-sm text-label-sm">Part</th>
                </tr>
              </thead>
              <tbody>
                {vue.lignes.map((ligne) => (
                  <tr key={ligne.chemin.join("\u0001")} className={`border-t border-hairline ${ligne.groupe ? "bg-[#F2F5F8] font-bold" : ""} ${choisie !== null && !ligne.groupe && ligne.chemin.join("\u0001") === choisie ? "bg-[#FFF1E0] font-bold" : ""}`}>
                    <th scope="row" className="px-2 py-1 text-left font-normal" style={{ paddingLeft: `${0.5 + ligne.niveau * 0.9}rem`, fontWeight: ligne.groupe ? 700 : 400 }}>{ligne.libelle}</th>
                    {ligne.valeurs.map((valeur, rang) => <td key={vue.colonnes[rang]} className="px-2 py-1 text-right tabular-nums cursor-pointer hover:bg-[#FFF1E0] focus:bg-[#FFF1E0] focus:outline-none" {...cellule(`${ligne.libelle} · ${vue.colonnes[rang]}`, ligne.chemin, vue.cheminsColonnes[rang] ?? [])}>{nombre(valeur)}</td>)}
                    <td className="px-2 py-1 text-right font-bold tabular-nums cursor-pointer hover:bg-[#FFF1E0] focus:bg-[#FFF1E0] focus:outline-none" {...cellule(ligne.libelle, ligne.chemin, [])}>{nombre(ligne.total)}</td>
                    <td className="px-2 py-1 text-right tabular-nums whitespace-nowrap">{ligne.part === null ? "" : `${(ligne.part * 100).toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} %`}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="border-t-2 border-on-surface-variant bg-[#F2F5F8] font-bold">
                  <th scope="row" className="px-2 py-1.5 text-left">Total</th>
                  {vue.totaux.map((valeur, rang) => <td key={vue.colonnes[rang]} className="px-2 py-1.5 text-right tabular-nums cursor-pointer hover:bg-[#FFF1E0] focus:bg-[#FFF1E0] focus:outline-none" {...cellule(`Total · ${vue.colonnes[rang]}`, [], vue.cheminsColonnes[rang] ?? [])}>{nombre(valeur)}</td>)}
                  <td className="px-2 py-1.5 text-right tabular-nums cursor-pointer hover:bg-[#FFF1E0] focus:bg-[#FFF1E0] focus:outline-none" {...cellule("Total", [], [])}>{nombre(vue.total)}</td>
                  <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">100,0 %</td>
                </tr>
              </tfoot>
            </table>
          </div>

          <div className={`min-w-0 ${bloc.anneau ? "grid gap-2 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:grid-cols-1 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]" : ""}`}>
            {bloc.anneau && (
              <Toile forme="anneau" series={vue.repartition} etiquettes legende hauteur={340} titre={`${bloc.kicker} — répartition`} couleurs={COULEURS_ANNEAU} onSelection={onSelection} miseEnAvant={selection?.libelle} />
            )}
            {graphique.visible && (
              <Toile forme={graphique.forme} series={seriesAffichees ?? vue.series} etiquettes={graphique.etiquettes} legende={graphique.legende} hauteur={hauteurGraphique} titre={bloc.kicker} couleurs={graphique.couleurs} abreger={sigles} onSelection={onSelection} miseEnAvant={selection?.libelle} />
            )}
            {tronque && graphique.visible && (
              <p className="font-body-sm text-xs italic text-[#7F7F7F]">Le graphique montre les {PLAFOND_BARRES} premières lignes sur {lignesGraphique} ; le tableau les donne toutes.</p>
            )}
          </div>

          <aside className="min-w-0 rounded-lg bg-[#F2F5F8] p-3" aria-label="À retenir">
            <p className="font-label-sm text-label-sm font-bold tracking-wide text-secondary">À RETENIR</p>
            <ul className="mt-2 space-y-3 font-body-sm text-body-sm text-[#262626]">
              {(textes?.commentaires ?? []).map((texte) => (
                <li key={texte} className="flex gap-2"><span aria-hidden="true">▪</span><span>{texte}</span></li>
              ))}
              {textes && !textes.commentaires.length && <li className="italic text-[#7F7F7F]">Aucun point à retenir. Ajoutez-en dans « Modifier ».</li>}
            </ul>
          </aside>
        </div>
      ) : (
        <p className="mt-4 rounded-lg bg-surface-container-low p-6 text-center font-body-sm text-body-sm text-on-surface-variant">
          {chargee ? (filtres.length ? "Aucun agent ne correspond au filtre croisé pour ce bloc. Retirez un filtre pour le retrouver." : "Aucun enregistrement ne correspond aux champs et aux filtres de ce bloc. Ouvrez « Modifier » pour les ajuster.") : "Calcul des chiffres…"}
        </p>
      )}
      {texteSource && <p className="mt-3 font-body-sm text-xs italic text-[#7F7F7F]">Source : {texteSource}</p>}
      {survol ? <PopupAgents survol={survol} corps={agents.data ?? null} config={bloc.config} chargement={agents.isLoading} /> : null}
    </section>
  );
}

function EditeurBloc({ bloc, catalogue, vue, onChange, onRetour }: {
  bloc: BlocEtat;
  catalogue: Catalogue | undefined;
  vue: VueBloc | undefined;
  onChange: (modifier: (bloc: BlocEtat) => BlocEtat) => void;
  onRetour: () => void;
}) {
  const automatiques = vue && !vue.vide ? textesBloc({ ...bloc, titre_auto: true, commentaires: null }, vue) : null;
  const points = bloc.commentaires;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-hairline bg-surface-container-lowest p-3 shadow-sm">
        <button type="button" className={BOUTON_PRIMAIRE} onClick={onRetour}>
          <Icone nom="arrow_back" className="text-lg" />
          Retour à l'état
        </button>
        <div className="min-w-0">
          <p className="font-label-sm text-label-sm text-on-surface-variant">Modification du bloc</p>
          <p className="truncate font-label-md text-label-md font-bold text-on-surface">{bloc.kicker}</p>
        </div>
      </div>

      <section className="grid gap-4 rounded-xl border border-hairline bg-surface-container-lowest p-4 shadow-sm md:grid-cols-2">
        <label className="space-y-1 font-label-sm text-label-sm text-on-surface-variant">
          Surtitre du bloc
          <input className={`${CHAMP} w-full`} value={bloc.kicker} onChange={(event) => onChange((courant) => ({ ...courant, kicker: event.target.value }))} />
        </label>
        <label className="space-y-1 font-label-sm text-label-sm text-on-surface-variant">
          Légende sous le titre
          <input className={`${CHAMP} w-full`} value={bloc.sous_titre} onChange={(event) => onChange((courant) => ({ ...courant, sous_titre: event.target.value }))} />
        </label>

        <div className="space-y-1.5">
          <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
            <input type="checkbox" checked={bloc.titre_auto} onChange={(event) => onChange((courant) => ({ ...courant, titre_auto: event.target.checked, titre: event.target.checked || courant.titre ? courant.titre : (automatiques?.titre ?? "") }))} />
            Titre rédigé à partir des données
          </label>
          <textarea
            className={ZONE}
            rows={3}
            disabled={bloc.titre_auto}
            aria-label="Titre du bloc"
            value={bloc.titre_auto ? (automatiques?.titre ?? "") : bloc.titre}
            onChange={(event) => onChange((courant) => ({ ...courant, titre: event.target.value }))}
          />
        </div>

        <div className="space-y-1.5">
          <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
            <input
              type="checkbox"
              checked={points === null}
              onChange={(event) => onChange((courant) => ({ ...courant, commentaires: event.target.checked ? null : (automatiques?.commentaires ?? []) }))}
            />
            Points à retenir rédigés à partir des données
          </label>
          <textarea
            className={ZONE}
            rows={5}
            disabled={points === null}
            aria-label="Points à retenir, un par ligne"
            placeholder="Un point à retenir par ligne"
            value={points === null ? (automatiques?.commentaires ?? []).join("\n") : points.join("\n")}
            onChange={(event) => onChange((courant) => ({ ...courant, commentaires: event.target.value.split("\n") }))}
            onBlur={() => onChange((courant) => (courant.commentaires ? { ...courant, commentaires: courant.commentaires.map((ligne) => ligne.trim()).filter(Boolean) } : courant))}
          />
        </div>

        <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface md:col-span-2">
          <input type="checkbox" checked={bloc.anneau} onChange={(event) => onChange((courant) => ({ ...courant, anneau: event.target.checked }))} />
          Ajouter un anneau de répartition (part de chaque ligne dans l'effectif) à gauche du graphique
        </label>
      </section>

      <TableauCroise
        integre
        feuille={{ cle: bloc.id, id: null, nom: bloc.kicker, config: bloc.config, mien: true, auteur: "", modifiee: false }}
        catalogue={catalogue}
        enregistrement={false}
        onChange={(modifier) => onChange((courant) => ({
          ...courant,
          config: modifier({ cle: courant.id, id: null, nom: courant.kicker, config: courant.config, mien: true, auteur: "", modifiee: false }).config,
        }))}
        onEnregistrer={onRetour}
        onDupliquer={onRetour}
        onSupprimer={onRetour}
      />
    </div>
  );
}
