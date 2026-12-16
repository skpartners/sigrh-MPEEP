import type { SerieGraphique } from "../../ui/Graphique";
import {
  calculerTcd,
  champsUtilises,
  configComplete,
  configVide,
  seriesGraphique,
  type ConfigTcd,
  type Cube,
  type ResultatTcd,
  type SourceCatalogue,
} from "./moteur";

/**
 * États composés : une suite de blocs prêts à lire, chacun réunissant sur une même ligne un graphique, son tableau de données
 * et les points à retenir. Les blocs se recomposent (champs, graphique, couleurs, textes) et s'exportent dans un classeur
 * dont la première feuille porte les blocs et la seconde la synthèse.
 */

/** « programme » est la rédaction historique du bloc des structures ; « programmes » rédige l'effectif par programme. */
export type Redaction = "registre" | "programme" | "programmes" | "types_agents" | "grade" | "age" | "famille" | "emploi" | "retraite" | "statut" | "libre";

export type BlocEtat = {
  id: string;
  redaction: Redaction;
  /** Surtitre du bloc, par exemple « GRAPHIQUE 1 · STRUCTURES ». */
  kicker: string;
  titre: string;
  /** Tant qu'il est vrai, le titre est rédigé à partir des données. */
  titre_auto: boolean;
  sous_titre: string;
  /** Source affichée au pied du bloc, quand elle diffère de celle de l'état (un registre autre que les dossiers agents). */
  source_libelle?: string;
  /** null : points à retenir rédigés à partir des données ; une liste : texte de l'utilisateur. */
  commentaires: string[] | null;
  /** Anneau d'accompagnement : la répartition des totaux, à gauche du graphique. */
  anneau: boolean;
  config: ConfigTcd;
};

export type ConfigEtat = {
  titre: string;
  sous_titre: string;
  source: string;
  synthese: boolean;
  blocs: BlocEtat[];
};

/** Orange et vert du drapeau. */
export const BLEU_MARINE = "#FF8200";
export const VERT_EAU = "#009A44";
export const COULEURS_GENRE = ["#FF8200", "#009A44"];
export const COULEURS_ANNEAU = ["#FF8200", "#009A44", "#B95E00", "#04532A"];
/** Huit teintes pour les blocs dont la colonne compte plus de deux valeurs (natures, mentions, statuts). */
export const PALETTE_REGISTRE = ["#FF8200", "#009A44", "#B95E00", "#04532A", "#F5A623", "#5CB85C", "#7F7F7F", "#262626"];

export const MODELE_PERSONNEL = "etat-du-personnel";
export const MAX_BLOCS = 24;

const SOURCE_DEFAUT = "Dossiers agents du SIGRH — état du personnel. Parts calculées sur l'effectif total.";

function config(partiel: Partial<ConfigTcd>, graphique: Partial<ConfigTcd["graphique"]>, source = "agents"): ConfigTcd {
  const base = configVide(source);
  return configComplete({
    ...base,
    ...partiel,
    valeurs: [{ mesure: "nombre", agregat: "nombre", affichage: "valeur" }],
    options: { total_lignes: true, total_colonnes: true, sous_totaux: true },
    graphique: { ...base.graphique, legende: true, etiquettes: true, couleurs: COULEURS_GENRE, ...graphique },
    nom_auto: false,
  });
}

/** L'état du personnel de la maquette STAT_graphiques : neuf blocs, du plus général au plus fin. */
export function etatDuPersonnel(): ConfigEtat {
  // Les départs à la retraite se lisent sur les dix années qui viennent, à compter de l'année en cours.
  const annee = new Date().getFullYear();
  const prochaines = Array.from({ length: 10 }, (_, rang) => String(annee + rang));
  // Les agents admis à faire valoir leurs droits se comptent sur la période de la liste des départs : l'année en cours et les quatre suivantes.
  const periode = prochaines.slice(0, 5);
  return {
    titre: "État du personnel — analyse graphique",
    sous_titre: "Hommes / femmes : orange = hommes, vert = femmes. Les titres et les points à retenir se recalculent à partir des données.",
    source: SOURCE_DEFAUT,
    synthese: true,
    blocs: [
      {
        id: "structures",
        redaction: "programme",
        kicker: "GRAPHIQUE 1  ·  STRUCTURES",
        titre: "",
        titre_auto: true,
        sous_titre: "Effectif par structure, selon le genre (nombre d'agents ; part dans l'effectif total) — directions générales, le Cabinet étant détaillé par ses directions, d'après la hiérarchie des paramètres",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["direction_generale", "direction_cabinet"], colonnes: ["sexe"], tri: { par: "valeur", sens: "desc" } },
          { forme: "empilee-horizontale", niveau: 1 },
        ),
      },
      {
        id: "programmes",
        redaction: "programmes",
        kicker: "GRAPHIQUE 2  ·  PROGRAMMES",
        titre: "",
        titre_auto: true,
        sous_titre: "Effectif par programme, selon le genre, trié par effectif décroissant (nombre d'agents ; part dans l'effectif total) — programme de la direction de rattachement, d'après la hiérarchie des paramètres",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["programme"], colonnes: ["sexe"], tri: { par: "valeur", sens: "desc" } },
          { forme: "empilee-horizontale" },
        ),
      },
      {
        id: "types-agents",
        redaction: "types_agents",
        kicker: "GRAPHIQUE 3  ·  TYPES D'AGENTS",
        titre: "",
        titre_auto: true,
        sous_titre: "À gauche : répartition par type d'agent (% de l'effectif) — à droite : effectif selon le genre. Conception : catégorie A ; application : B ; exécution : C et D",
        commentaires: null,
        anneau: true,
        config: config(
          { lignes: ["categorie_fonction"], colonnes: ["sexe"] },
          { forme: "empilee-horizontale" },
        ),
      },
      {
        id: "grades",
        redaction: "grade",
        kicker: "GRAPHIQUE 4  ·  CATÉGORIES ET GRADES",
        titre: "",
        titre_auto: true,
        sous_titre: "Effectif par catégorie et par grade, selon le genre (nombre d'agents ; part dans l'effectif total)",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["categorie_statutaire", "grade"], colonnes: ["sexe"] },
          { forme: "empilee", niveau: 1 },
        ),
      },
      {
        id: "ages",
        redaction: "age",
        kicker: "GRAPHIQUE 5  ·  PYRAMIDE DES ÂGES",
        titre: "",
        titre_auto: true,
        sous_titre: "Effectif par tranche d'âge — hommes à gauche, femmes à droite (nombre d'agents ; part dans l'effectif total)",
        commentaires: null,
        anneau: false,
        config: config({ lignes: ["tranche_age_detail"], colonnes: ["sexe"] }, { forme: "pyramide" }),
      },
      {
        id: "retraites",
        redaction: "retraite",
        kicker: "GRAPHIQUE 6  ·  DÉPARTS À LA RETRAITE",
        titre: "",
        titre_auto: true,
        sous_titre: `Agents qui atteignent l'âge limite de ${annee} à ${annee + 9}, par année de départ et selon le genre — 60 ans de D1 à A3 et sans grade, 65 ans de A4 à A7 ; tous partent le 31 décembre de l'année`,
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee_depart_retraite"], colonnes: ["sexe"], selections: { annee_depart_retraite: { inclus: prochaines } } },
          { forme: "empilee" },
        ),
      },
      {
        id: "familles",
        redaction: "famille",
        kicker: "GRAPHIQUE 7  ·  FAMILLES D'EMPLOI",
        titre: "",
        titre_auto: true,
        sous_titre: "Effectif par famille d'emploi, selon le genre, trié par effectif décroissant (nombre d'agents ; part)",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["famille_emploi"], colonnes: ["sexe"], tri: { par: "valeur", sens: "desc" } },
          { forme: "empilee-horizontale" },
        ),
      },
      {
        id: "emplois",
        redaction: "emploi",
        kicker: "GRAPHIQUE 8  ·  EMPLOIS",
        titre: "",
        titre_auto: true,
        sous_titre: "Effectif par emploi, selon le genre, trié par effectif décroissant (nombre d'agents ; part dans l'effectif total)",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["emploi"], colonnes: ["sexe"], tri: { par: "valeur", sens: "desc" } },
          { forme: "empilee-horizontale" },
        ),
      },
      {
        id: "statuts",
        redaction: "statut",
        kicker: "GRAPHIQUE 9  ·  STATUT",
        titre: "",
        titre_auto: true,
        sous_titre: "À gauche : répartition par statut (% de l'effectif) — à droite : effectif par statut selon le genre",
        commentaires: null,
        anneau: true,
        config: config(
          { lignes: ["type_agent"], colonnes: ["sexe"], tri: { par: "valeur", sens: "desc" } },
          { forme: "empilee-horizontale" },
        ),
      },
      {
        id: "projection-limite-age",
        redaction: "retraite",
        kicker: "GRAPHIQUE 10  ·  PROJECTION DE SORTIE DE CARRIÈRE POUR MOTIF DE LIMITE D'ÂGE",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee_depart_retraite"], colonnes: ["categorie_statutaire"], selections: { annee_depart_retraite: { inclus: prochaines } } },
          { forme: "empilee", couleurs: COULEURS_ANNEAU },
        ),
      },
      {
        id: "admis-retraite",
        redaction: "libre",
        kicker: "GRAPHIQUE 11  ·  AGENTS ADMIS À FAIRE VALOIR LEUR DROIT À LA RETRAITE SUR LA PÉRIODE",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        commentaires: null,
        anneau: false,
        config: config(
          {
            lignes: ["direction_generale", "direction_cabinet"],
            colonnes: ["sexe"],
            filtres: ["annee_depart_retraite"],
            selections: { annee_depart_retraite: { inclus: periode } },
            tri: { par: "valeur", sens: "desc" },
          },
          { forme: "empilee-horizontale", niveau: 1 },
        ),
      },
      {
        id: "registre-absences",
        redaction: "registre",
        kicker: "GRAPHIQUE 12  ·  ABSENCES ET PERMISSIONS PAR ANNÉE ET PAR NATURE",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Registre des absences et permissions du SIGRH. Chaque chiffre compte des absences.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee"], colonnes: ["nature"] },
          { forme: "empilee", couleurs: PALETTE_REGISTRE },
          "absences",
        ),
      },
      {
        id: "registre-formations",
        redaction: "registre",
        kicker: "GRAPHIQUE 13  ·  FORMATIONS SUIVIES PAR ANNÉE ET PAR STATUT",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Formations suivies par les agents, d'après le SIGRH. Chaque chiffre compte des formations.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee"], colonnes: ["statut"] },
          { forme: "empilee", couleurs: PALETTE_REGISTRE },
          "formations",
        ),
      },
      {
        id: "registre-notations",
        redaction: "registre",
        kicker: "GRAPHIQUE 14  ·  NOTATIONS PAR ANNÉE ET PAR MENTION",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Notations des agents, d'après le SIGRH. Chaque chiffre compte des notations.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee"], colonnes: ["mention"] },
          { forme: "empilee", couleurs: PALETTE_REGISTRE },
          "notations",
        ),
      },
      {
        id: "registre-procedures",
        redaction: "registre",
        kicker: "GRAPHIQUE 15  ·  PROCÉDURES DISCIPLINAIRES PAR ANNÉE ET PAR AVIS",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Procédures disciplinaires, d'après le SIGRH. Chaque chiffre compte des procédures.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee"], colonnes: ["avis"] },
          { forme: "empilee", couleurs: PALETTE_REGISTRE },
          "procedures",
        ),
      },
      {
        id: "registre-sanctions",
        redaction: "registre",
        kicker: "GRAPHIQUE 16  ·  SANCTIONS DISCIPLINAIRES PAR ANNÉE ET PAR NATURE",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Sanctions disciplinaires prononcées, d'après le SIGRH. Chaque chiffre compte des sanctions.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee"], colonnes: ["nature"] },
          { forme: "empilee", couleurs: PALETTE_REGISTRE },
          "sanctions",
        ),
      },
      {
        id: "registre-prestations",
        redaction: "registre",
        kicker: "GRAPHIQUE 17  ·  PRESTATIONS SOCIALES PAR ANNÉE ET PAR NATURE",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Prestations sociales demandées, d'après le SIGRH. Chaque chiffre compte des demandes.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["annee"], colonnes: ["nature"] },
          { forme: "empilee", couleurs: PALETTE_REGISTRE },
          "prestations",
        ),
      },
      {
        id: "registre-retraites",
        redaction: "registre",
        kicker: "GRAPHIQUE 18  ·  DOSSIERS DE RETRAITE PAR STATUT",
        titre: "",
        titre_auto: true,
        sous_titre: "",
        source_libelle: "Dossiers de retraite instruits par la sous-direction des carrières. Chaque chiffre compte des dossiers.",
        commentaires: null,
        anneau: false,
        config: config(
          { lignes: ["statut"] },
          { forme: "horizontale" },
          "retraites",
        ),
      },
    ],
  };
}

export function blocVierge(rang: number): BlocEtat {
  return {
    id: `bloc-${Date.now().toString(36)}${rang}`,
    redaction: "libre",
    kicker: `GRAPHIQUE ${rang + 1}`,
    titre: "",
    titre_auto: true,
    sous_titre: "",
    commentaires: null,
    anneau: false,
    config: config({ lignes: ["programme"], colonnes: ["sexe"] }, { forme: "empilee-horizontale" }),
  };
}

/** Complète un état reçu du serveur (ou d'une ancienne version) avec les réglages par défaut. */
export function etatComplet(brut: Partial<ConfigEtat> | null | undefined): ConfigEtat {
  const base = etatDuPersonnel();
  if (!brut) return base;
  return {
    titre: brut.titre ?? base.titre,
    sous_titre: brut.sous_titre ?? "",
    source: brut.source ?? "",
    synthese: brut.synthese !== false,
    blocs: (brut.blocs ?? []).map((bloc, rang) => ({
      ...blocVierge(rang),
      ...bloc,
      commentaires: Array.isArray(bloc.commentaires) ? bloc.commentaires : null,
      anneau: bloc.anneau === true,
      config: configComplete(bloc.config),
    })),
  };
}

// --- Lecture des données d'un bloc ----------------------------------------------------------

export type LigneVue = {
  libelle: string;
  chemin: string[];
  niveau: number;
  groupe: boolean;
  /** Une valeur par colonne du tableau croisé (hommes, femmes…). */
  valeurs: number[];
  total: number;
  part: number | null;
};

export type VueBloc = {
  vide: boolean;
  colonnes: string[];
  /** Le chemin de chaque colonne (une valeur par champ de colonnes), pour retrouver les agents d'une cellule. */
  cheminsColonnes: string[][];
  lignes: LigneVue[];
  /** Lignes sans enfant : celles qui se comptent une fois chacune. */
  feuilles: LigneVue[];
  total: number;
  totaux: number[];
  categories: string[];
  series: SerieGraphique[];
  /** Répartition des totaux, pour l'anneau. */
  repartition: SerieGraphique[];
  forage: boolean;
  /** Ce que filtre le clic sur chaque catégorie du graphique (ou ligne du tableau), par libellé : un champ et sa valeur par niveau. */
  cibles: Record<string, Cible[]>;
};

const nombre = (valeur: number | null) => valeur ?? 0;

/** Les chiffres d'un bloc : tableau (avec parts) et séries du graphique, à partir du cube déjà chargé. */
export function vueBloc(cube: Cube | undefined, bloc: BlocEtat, source: SourceCatalogue | undefined): VueBloc {
  const resultat = calculerTcd(cube, bloc.config);
  return vueDepuisResultat(resultat, bloc.config, source);
}

export function vueDepuisResultat(resultat: ResultatTcd, cfg: ConfigTcd, source: SourceCatalogue | undefined): VueBloc {
  const avecColonnes = cfg.colonnes.length > 0;
  const colonnes = avecColonnes ? resultat.colonnes : [];
  const total = nombre(resultat.totalGeneral(0));
  const lignes: LigneVue[] = resultat.lignes
    .filter((ligne) => !ligne.cachee)
    .map((ligne) => {
      const valeurs = colonnes.map((colonne) => nombre(resultat.cellule(ligne.noeud.cle, colonne.cle, 0)));
      const ligneTotal = nombre(resultat.totalLigne(ligne.noeud.cle, 0));
      return {
        libelle: ligne.noeud.libelle,
        chemin: ligne.noeud.chemin,
        niveau: ligne.noeud.niveau,
        groupe: ligne.groupe && !ligne.replie,
        valeurs,
        total: ligneTotal,
        part: total ? ligneTotal / total : null,
      };
    });
  const { categories, series, cles } = seriesGraphique(resultat, cfg, source);
  const feuilles = lignes.filter((ligne) => !ligne.groupe);
  const noeuds = new Map(resultat.lignes.map((ligne) => [ligne.noeud.cle, ligne.noeud]));
  const cibleDe = (chemin: string[]): Cible[] => chemin.map((valeur, rang) => ({ champ: cfg.lignes[rang], valeur })).filter((cible) => cible.champ);
  const cibles: Record<string, Cible[]> = {};
  for (const ligne of feuilles) cibles[ligne.libelle] = cibleDe(ligne.chemin);
  categories.forEach((nom, rang) => {
    const noeud = noeuds.get(cles[rang] ?? "\u0000");
    if (noeud) cibles[nom] = cibleDe(noeud.chemin);
  });
  return {
    vide: resultat.vide || total === 0,
    colonnes: colonnes.map((colonne) => colonne.chemin.join(" · ")),
    cheminsColonnes: colonnes.map((colonne) => colonne.chemin),
    lignes,
    feuilles,
    total,
    totaux: colonnes.map((colonne) => nombre(resultat.totalColonne(colonne.cle, 0))),
    categories,
    series,
    repartition: [{ nom: "Part de l'effectif", points: feuilles.map((ligne) => ({ libelle: ligne.libelle, total: ligne.part === null ? 0 : Math.round(ligne.part * 1000) / 10 })) }],
    forage: false,
    cibles,
  };
}

// --- Filtrage croisé -----------------------------------------------------------------------------------------------

/** Un champ et la valeur retenue : « programme = Programme 1 ». */
export type Cible = { champ: string; valeur: string };

/** Filtre posé par un clic sur une barre ou une part d'un bloc ; il s'applique à tous les autres blocs. */
export type FiltreCroise = {
  /** Bloc où l'on a cliqué : il garde toutes ses barres. */
  origine: string;
  /** Source des données du bloc d'origine : seuls les blocs de la même source sont filtrés. */
  source: string;
  libelle: string;
  /** Texte de la pastille : « Structure : Direction du budget ». */
  intitule: string;
  cibles: Cible[];
};

/** Limite du serveur pour un tableau croisé (statistiques_dynamiques.MAX_CHAMPS). */
const CHAMPS_MAX = 8;
/** Champs distincts que peuvent porter ensemble les filtres croisés : un bloc garde ainsi de la place pour ses propres champs. */
const CHAMPS_FILTRES_MAX = 4;

/** Ajoute (ou remplace) un filtre croisé ; un second clic sur la même catégorie le retire. */
export function basculerFiltre(actuels: FiltreCroise[], nouveau: FiltreCroise): FiltreCroise[] {
  const meme = actuels.find((filtre) => filtre.origine === nouveau.origine);
  if (meme && meme.libelle === nouveau.libelle) return actuels.filter((filtre) => filtre !== meme);
  const champs = new Set(nouveau.cibles.map((cible) => cible.champ));
  let suite = [...actuels.filter((filtre) => filtre.origine !== nouveau.origine && !filtre.cibles.some((cible) => champs.has(cible.champ))), nouveau];
  const distincts = (liste: FiltreCroise[]) => new Set(liste.flatMap((filtre) => filtre.cibles.map((cible) => cible.champ))).size;
  while (suite.length > 1 && distincts(suite) > CHAMPS_FILTRES_MAX) suite = suite.slice(1);
  return suite;
}

/**
 * Le bloc lu à travers les filtres croisés des autres blocs : chaque filtre devient une sélection du tableau, et son champ
 * s'ajoute au calcul s'il n'y était pas. Renvoie null quand le bloc n'est pas concerné (autre source, champ absent de la source,
 * ou trop de champs pour le serveur) : il garde alors ses chiffres.
 */
export function restreindre(cfg: ConfigTcd, filtres: FiltreCroise[], source: SourceCatalogue | undefined): ConfigTcd | null {
  const cibles = filtres.flatMap((filtre) => filtre.cibles);
  if (!cibles.length) return cfg;
  if (filtres.some((filtre) => filtre.source !== cfg.source)) return null;
  if (source && !cibles.every((cible) => source.champs.some((champ) => champ.code === cible.champ))) return null;
  const selections = { ...cfg.selections };
  const ajoutes: string[] = [];
  const presents = new Set(champsUtilises(cfg));
  for (const { champ, valeur } of cibles) {
    const actuel = selections[champ];
    const gardees = !actuel ? [valeur] : actuel.inclus ? actuel.inclus.filter((item) => item === valeur) : actuel.exclus?.includes(valeur) ? [] : [valeur];
    selections[champ] = { inclus: gardees };
    if (!presents.has(champ)) {
      presents.add(champ);
      ajoutes.push(champ);
    }
  }
  return presents.size > CHAMPS_MAX ? null : { ...cfg, filtres: [...cfg.filtres, ...ajoutes], selections };
}

// --- Rédaction automatique ----------------------------------------------------------------

const fr = (valeur: number, decimales = 0) => valeur.toLocaleString("fr-FR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
const pct = (valeur: number, decimales = 1) => `${fr(valeur * 100, decimales)} %`;
const agents = (valeur: number) => `${fr(valeur)} agent${valeur > 1 ? "s" : ""}`;
const ABSENT = /^non renseign/i;
const HORS_PROGRAMME = /^hors programme/i;

type Redigee = { titre: string; commentaires: string[] };

function plusGrandes(vue: VueBloc, nombreMax: number): LigneVue[] {
  return [...vue.feuilles].filter((ligne) => !ABSENT.test(ligne.libelle)).sort((a, b) => b.total - a.total).slice(0, nombreMax);
}

/** Indice de la colonne « femmes » : celle dont le libellé commence par « F ». */
function colonneFemmes(vue: VueBloc): number {
  return vue.colonnes.findIndex((nom) => /^f/i.test(nom));
}

function partFemmes(vue: VueBloc, ligne: LigneVue): number | null {
  const rang = colonneFemmes(vue);
  return rang < 0 || !ligne.total ? null : ligne.valeurs[rang] / ligne.total;
}

function nonRenseigne(vue: VueBloc, quoi: string): string | null {
  const ligne = vue.feuilles.find((item) => ABSENT.test(item.libelle));
  return ligne && ligne.total ? `${agents(ligne.total)} (${pct(ligne.part ?? 0)}) sans ${quoi} renseigné : une donnée à fiabiliser.` : null;
}

/** Féminisation : le groupe le plus féminin et le moins féminin parmi ceux qui comptent au moins dix agents. */
function ecartsGenre(vue: VueBloc, parmi: LigneVue[] = vue.feuilles): string | null {
  if (colonneFemmes(vue) < 0) return null;
  const candidats = parmi
    .filter((ligne) => ligne.total >= 10 && !ABSENT.test(ligne.libelle))
    .map((ligne) => ({ ligne, femmes: partFemmes(vue, ligne) ?? 0 }));
  if (candidats.length < 2) return null;
  const haut = candidats.reduce((a, b) => (b.femmes > a.femmes ? b : a));
  const bas = candidats.reduce((a, b) => (b.femmes < a.femmes ? b : a));
  if (haut.ligne === bas.ligne) return null;
  return `Écart de genre : ${pct(haut.femmes, 0)} de femmes pour « ${haut.ligne.libelle} », contre ${pct(bas.femmes, 0)} pour « ${bas.ligne.libelle} ».`;
}

export function rediger(bloc: BlocEtat, vue: VueBloc): Redigee {
  if (vue.vide) return { titre: "Aucune donnée pour ce bloc", commentaires: ["Aucun enregistrement ne correspond aux champs et aux filtres choisis."] };
  const haut = plusGrandes(vue, 3);
  const premier = haut[0];
  const trois = haut.reduce((somme, ligne) => somme + (ligne.part ?? 0), 0);
  const global = vue.total ? vue.totaux.map((valeur) => valeur / vue.total) : [];
  const femmes = colonneFemmes(vue) >= 0 ? global[colonneFemmes(vue)] : null;

  if (bloc.redaction === "programme") {
    const ensembles = vue.lignes.filter((ligne) => ligne.niveau === 0 && !ABSENT.test(ligne.libelle));
    const tete = [...ensembles].sort((a, b) => b.total - a.total);
    const titre = premier
      ? `La structure « ${premier.libelle} » concentre ${pct(premier.part ?? 0)} des effectifs${haut.length >= 3 ? ` ; avec « ${haut[1].libelle} » et « ${haut[2].libelle} », trois structures regroupent ${pct(trois)} du personnel` : ""}`
      : "Répartition des effectifs";
    const commentaires = [
      ...(tete.length ? [`Structure « ${tete[0].libelle} » : ${agents(tete[0].total)} (${pct(tete[0].part ?? 0)})${tete[1] ? ` ; « ${tete[1].libelle} » : ${agents(tete[1].total)} (${pct(tete[1].part ?? 0)})` : ""}.`] : []),
      ...(femmes !== null ? [`Les femmes représentent ${pct(femmes)} de l'effectif de ces structures (${agents(vue.totaux[colonneFemmes(vue)])} sur ${fr(vue.total)}).`] : []),
      ...(ecartsGenre(vue) ? [ecartsGenre(vue) as string] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "registre") {
    const rubriques = vue.feuilles.filter((ligne) => ligne.total > 0);
    const pic = [...rubriques].sort((a, b) => b.total - a.total)[0];
    const dominante = vue.colonnes
      .map((nom, rang) => ({ nom, total: vue.totaux[rang] ?? 0 }))
      .sort((a, b) => b.total - a.total)[0];
    const titre = vue.total ? `${fr(vue.total)} au total${pic && rubriques.length > 1 ? `, dont ${fr(pic.total)} en « ${pic.libelle} »` : ""}` : "Aucun enregistrement";
    const commentaires = [
      ...(vue.total ? [`Total : ${fr(vue.total)}.`] : []),
      ...(pic && rubriques.length > 1 ? [`Rubrique la plus chargée : « ${pic.libelle} », avec ${fr(pic.total)} (${pct(vue.total ? pic.total / vue.total : 0)}).`] : []),
      ...(dominante && vue.colonnes.length > 1 && dominante.total ? [`« ${dominante.nom} » domine : ${fr(dominante.total)} (${pct(vue.total ? dominante.total / vue.total : 0)}).`] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "programmes") {
    const hors = vue.feuilles.find((ligne) => HORS_PROGRAMME.test(ligne.libelle));
    const reels = vue.feuilles.filter((ligne) => !ABSENT.test(ligne.libelle) && !HORS_PROGRAMME.test(ligne.libelle)).sort((a, b) => b.total - a.total);
    const [grand, suivant] = reels;
    const titre = grand
      ? `Le programme « ${grand.libelle} » regroupe ${pct(grand.part ?? 0)} des effectifs${suivant ? ` ; avec « ${suivant.libelle} », deux programmes réunissent ${pct((grand.part ?? 0) + (suivant.part ?? 0))} du personnel` : ""}`
      : "Répartition des effectifs par programme";
    const commentaires = [
      ...(grand ? [`Programme « ${grand.libelle} » : ${agents(grand.total)} (${pct(grand.part ?? 0)})${suivant ? ` ; « ${suivant.libelle} » : ${agents(suivant.total)} (${pct(suivant.part ?? 0)})` : ""}.`] : []),
      ...(femmes !== null ? [`Les femmes représentent ${pct(femmes)} de l'effectif (${agents(vue.totaux[colonneFemmes(vue)])} sur ${fr(vue.total)}).`] : []),
      ...(ecartsGenre(vue, reels) ? [ecartsGenre(vue, reels) as string] : []),
      ...(hors && hors.total ? [`${agents(hors.total)} (${pct(hors.part ?? 0)}) ne relèvent d'aucun programme de l'organigramme : une donnée à fiabiliser.`] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "types_agents") {
    const ligneDe = (motif: RegExp) => vue.feuilles.find((ligne) => motif.test(ligne.libelle));
    const conception = ligneDe(/^conception/i);
    const application = ligneDe(/^application/i);
    const execution = ligneDe(/^ex[ée]cution/i);
    const nonClasse = ligneDe(/non class/i);
    const titre = conception && application && execution
      ? `${pct(conception.part ?? 0)} des agents occupent des emplois de conception, ${pct(application.part ?? 0)} d'application et ${pct(execution.part ?? 0)} d'exécution`
      : premier ? `Les agents de type « ${premier.libelle} » sont les plus nombreux (${pct(premier.part ?? 0)} des effectifs)` : "Répartition par type d'agent";
    const classes = [conception, application, execution].filter((ligne): ligne is LigneVue => ligne !== undefined);
    const commentaires = [
      ...classes.map((ligne) => {
        const part = partFemmes(vue, ligne);
        return `${ligne.libelle} : ${agents(ligne.total)} (${pct(ligne.part ?? 0)})${part !== null ? `, dont ${pct(part, 0)} de femmes` : ""}.`;
      }),
      ...(ecartsGenre(vue, classes) ? [ecartsGenre(vue, classes) as string] : []),
      ...(nonClasse && nonClasse.total ? [`${agents(nonClasse.total)} ont un grade hors des catégories A à D : une donnée à fiabiliser.`] : []),
      ...(nonRenseigne(vue, "grade") ? [nonRenseigne(vue, "grade") as string] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "grade") {
    const categories = vue.lignes.filter((ligne) => ligne.niveau === 0 && ligne.groupe);
    const categorieA = categories.find((ligne) => /\bA$/i.test(ligne.libelle.trim()));
    const gradesA = categorieA ? vue.feuilles.filter((ligne) => ligne.chemin[0] === categorieA.libelle && !ABSENT.test(ligne.libelle)).sort((a, b) => b.total - a.total) : [];
    const titre = categorieA
      ? `La catégorie A représente ${pct(categorieA.part ?? 0)} des effectifs${gradesA.length >= 2 ? `, portée par les grades ${gradesA[0].libelle} et ${gradesA[1].libelle} (${pct((gradesA[0].part ?? 0) + (gradesA[1].part ?? 0))})` : ""}`
      : premier ? `Le grade ${premier.libelle} est le plus représenté (${pct(premier.part ?? 0)} des effectifs)` : "Répartition par catégorie et par grade";
    const rangF = colonneFemmes(vue);
    const commentaires = [
      ...(gradesA[0] && partFemmes(vue, gradesA[0]) !== null ? [`Féminisation à l'entrée de la catégorie A : ${pct(partFemmes(vue, gradesA[0]) ?? 0, 0)} de femmes en ${gradesA[0].libelle}.`] : []),
      ...(rangF >= 0 && categorieA ? [`Dans la catégorie A : ${agents(categorieA.valeurs[rangF])} de sexe féminin sur ${fr(categorieA.total)}.`] : []),
      ...(nonRenseigne(vue, "grade") ? [nonRenseigne(vue, "grade") as string] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "age") {
    const dans = (ligne: LigneVue, motifs: RegExp) => motifs.test(ligne.libelle);
    const aines = vue.feuilles.filter((ligne) => dans(ligne, /^(45|55|60)/));
    const coeur = vue.feuilles.filter((ligne) => dans(ligne, /^(35|45) /));
    const sommeAines = aines.reduce((somme, ligne) => somme + ligne.total, 0);
    const sommeCoeur = coeur.reduce((somme, ligne) => somme + ligne.total, 0);
    const jeunes = vue.feuilles.filter((ligne) => dans(ligne, /^(moins|25)/)).reduce((somme, ligne) => somme + ligne.total, 0);
    const titre = vue.total ? `${pct(sommeAines / vue.total)} des agents ont 45 ans ou plus : un renouvellement des effectifs à anticiper dès maintenant` : "Pyramide des âges";
    const commentaires = [
      `Cœur de la pyramide : ${agents(sommeCoeur)} ont entre 35 et 54 ans (${pct(vue.total ? sommeCoeur / vue.total : 0)}).`,
      `Relève : ${agents(jeunes)} de moins de 35 ans (${pct(vue.total ? jeunes / vue.total : 0)}), contre ${agents(sommeAines)} de 45 ans et plus.`,
      ...(nonRenseigne(vue, "âge") ? [nonRenseigne(vue, "âge") as string] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "famille") {
    const famille = (ligne: LigneVue) => partFemmes(vue, ligne);
    const majoritaires = haut.filter((ligne) => (famille(ligne) ?? 0) > 0.5);
    const titre = haut.length >= 3
      ? `Trois familles concentrent ${pct(trois)} des effectifs, avec une forte différenciation hommes / femmes selon les métiers`
      : premier ? `${premier.libelle} : famille la plus représentée (${pct(premier.part ?? 0)})` : "Répartition par famille d'emploi";
    const commentaires = [
      ...(majoritaires[0] ? [`${majoritaires[0].libelle} : famille majoritairement féminine (${pct(famille(majoritaires[0]) ?? 0, 0)} de femmes).`] : []),
      ...(ecartsGenre(vue) ? [ecartsGenre(vue) as string] : []),
      ...(vue.feuilles.find((ligne) => /non class/i.test(ligne.libelle)) ? [`${agents(vue.feuilles.find((ligne) => /non class/i.test(ligne.libelle))?.total ?? 0)} sans famille d'emploi classée : une donnée à fiabiliser.`] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "emploi") {
    const titre = haut.length >= 3
      ? `${premier.libelle} est l'emploi le plus répandu (${pct(premier.part ?? 0)}) ; trois emplois réunissent ${pct(trois)} des effectifs`
      : premier ? `${premier.libelle} : emploi le plus répandu (${pct(premier.part ?? 0)})` : "Répartition par emploi";
    const commentaires = [
      ...(premier ? [`${premier.libelle} : ${agents(premier.total)} (${pct(premier.part ?? 0)} de l'effectif).`] : []),
      ...(ecartsGenre(vue) ? [ecartsGenre(vue) as string] : []),
      ...(nonRenseigne(vue, "emploi") ? [nonRenseigne(vue, "emploi") as string] : []),
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "retraite") {
    const annees = vue.feuilles.filter((ligne) => /^\d{4}$/.test(ligne.libelle));
    const sortants = annees.reduce((somme, ligne) => somme + ligne.total, 0);
    const pic = [...annees].sort((a, b) => b.total - a.total)[0];
    const prochaine = annees.find((ligne) => ligne.total > 0);
    const titre = pic
      ? `${agents(sortants)} atteignent l'âge de la retraite entre ${annees[0].libelle} et ${annees[annees.length - 1].libelle}, avec un pic en ${pic.libelle} (${agents(pic.total)})`
      : "Départs à la retraite à venir";
    const commentaires = [
      ...(prochaine ? [`Prochaine échéance : ${agents(prochaine.total)} au 31 décembre ${prochaine.libelle}.`] : []),
      ...(pic && annees.length > 1 ? [`Année la plus chargée : ${pic.libelle}, avec ${agents(pic.total)} (${pct(sortants ? pic.total / sortants : 0, 0)} des départs de la période).`] : []),
      ...(ecartsGenre(vue, annees) ? [ecartsGenre(vue, annees) as string] : []),
      "Règle : 60 ans de D1 à A3, 65 ans de A4 à A7 ; un âge repoussé par décret n'est pas pris en compte ici.",
    ];
    return { titre, commentaires };
  }

  if (bloc.redaction === "statut") {
    const second = haut[1];
    const titre = premier
      ? `${pct(premier.part ?? 0)} des agents sont « ${premier.libelle} »${second ? ` ; les « ${second.libelle} » représentent ${pct(second.part ?? 0)} de l'effectif` : ""}`
      : "Répartition par statut";
    const commentaires = [
      ...(premier ? [`Un effectif stable : ${agents(premier.total)} « ${premier.libelle} »${second ? ` pour ${fr(second.total)} « ${second.libelle} »` : ""}.`] : []),
      ...(premier && second && partFemmes(vue, premier) !== null && partFemmes(vue, second) !== null
        ? [`Taux de féminisation : ${pct(partFemmes(vue, premier) ?? 0, 0)} parmi les « ${premier.libelle} », ${pct(partFemmes(vue, second) ?? 0, 0)} parmi les « ${second.libelle} ».`]
        : []),
      ...(nonRenseigne(vue, "statut") ? [nonRenseigne(vue, "statut") as string] : []),
    ];
    return { titre, commentaires };
  }

  // Bloc libre : le plus grand groupe, l'écart de genre et les données manquantes.
  const titre = premier
    ? `${premier.libelle} : ${pct(premier.part ?? 0)} des effectifs${haut.length >= 3 ? ` ; trois groupes réunissent ${pct(trois)} du total` : ""}`
    : "Répartition des effectifs";
  const commentaires = [
    ...(premier ? [`${premier.libelle} : ${agents(premier.total)} (${pct(premier.part ?? 0)}).`] : []),
    ...(femmes !== null ? [`Part des femmes : ${pct(femmes)}.`] : []),
    ...(ecartsGenre(vue) ? [ecartsGenre(vue) as string] : []),
    ...(nonRenseigne(vue, "valeur") ? [nonRenseigne(vue, "valeur") as string] : []),
  ];
  return { titre, commentaires };
}

/** Titre et points à retenir d'un bloc : ceux de l'utilisateur, sinon ceux que les données suggèrent. */
export function textesBloc(bloc: BlocEtat, vue: VueBloc): { titre: string; commentaires: string[] } {
  const auto = rediger(bloc, vue);
  return {
    titre: bloc.titre_auto || !bloc.titre.trim() ? auto.titre : bloc.titre.trim(),
    commentaires: bloc.commentaires ?? auto.commentaires,
  };
}

// --- Synthèse -----------------------------------------------------------------------------

export type Indicateur = { libelle: string; valeur: string; detail: string };

/** Les chiffres clés de la feuille de synthèse, tirés des blocs présents (un bloc absent retire son indicateur). */
export function indicateurs(blocs: BlocEtat[], vues: Record<string, VueBloc | undefined>): Indicateur[] {
  const vueDe = (redaction: Redaction) => {
    const bloc = blocs.find((item) => item.redaction === redaction);
    return bloc ? vues[bloc.id] : undefined;
  };
  const sorties: Indicateur[] = [];
  const reference = blocs.map((bloc) => vues[bloc.id]).find((vue) => vue && !vue.vide);
  if (reference) {
    sorties.push({ libelle: "EFFECTIF TOTAL", valeur: fr(reference.total), detail: "agents" });
    const rang = colonneFemmes(reference);
    if (rang >= 0 && reference.total) {
      const part = reference.totaux[rang] / reference.total;
      const sur = part > 0 ? Math.round(1 / part) : 0;
      sorties.push({ libelle: "PART DES FEMMES", valeur: pct(part), detail: sur >= 2 && sur <= 10 ? `1 agent sur ${sur}` : "des agents" });
    }
  }
  const grades = vueDe("grade");
  if (grades && !grades.vide) {
    const categorieA = grades.lignes.find((ligne) => ligne.niveau === 0 && /\bA$/i.test(ligne.libelle.trim()));
    if (categorieA) sorties.push({ libelle: "CATÉGORIE A", valeur: pct(categorieA.part ?? 0), detail: "des effectifs" });
  }
  const ages = vueDe("age");
  if (ages && !ages.vide) {
    const aines = ages.feuilles.filter((ligne) => /^(45|55|60)/.test(ligne.libelle)).reduce((somme, ligne) => somme + ligne.total, 0);
    sorties.push({ libelle: "45 ANS ET PLUS", valeur: pct(ages.total ? aines / ages.total : 0), detail: "des agents" });
  }
  const statuts = vueDe("statut");
  if (statuts && !statuts.vide) {
    const premier = [...statuts.feuilles].filter((ligne) => !ABSENT.test(ligne.libelle)).sort((a, b) => b.total - a.total)[0];
    if (premier) sorties.push({ libelle: premier.libelle.toUpperCase(), valeur: pct(premier.part ?? 0), detail: "des agents" });
  }
  if (grades && !grades.vide) {
    const absent = grades.feuilles.find((ligne) => ABSENT.test(ligne.libelle));
    sorties.push({ libelle: "GRADE NON RENSEIGNÉ", valeur: pct(absent?.part ?? 0), detail: "à fiabiliser" });
  }
  return sorties.slice(0, 6);
}

