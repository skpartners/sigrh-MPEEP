import { useEffect } from "react";
import { api, chargerMedia } from "../api/client";
import type { SessionUser } from "../api/types";
import { ACCES_EQUIPE, menuAutorise } from "../screens/navigation";
import { dejaGarde, reponseGardee } from "./archive";
import { etatConnexion, useEnLigne } from "./connexion";
import type { Droits } from "./droits";
import { queryClient } from "./queryClient";

/** Laisse la première page s'afficher avant de charger les autres. */
const DELAI_MS = 2_000;
const SIMULTANEES = 3;

type Page = [cle: readonly unknown[], route: string];

const CARRIERES = "Carrières & Actes";
const STATISTIQUES = "Statistiques & RBAC";
/** Les tableaux affichés à l'ouverture des Statistiques (champs triés, comme dans la clé de l'écran). */
const TABLEAUX_STATISTIQUES = [
  "direction_cabinet,direction_generale,sexe", "programme,sexe", "categorie_fonction,sexe", "categorie_statutaire,grade,sexe",
  "sexe,tranche_age_detail", "annee_depart_retraite,sexe", "famille_emploi,sexe", "emploi,sexe", "sexe,type_agent",
];

/** Les données d'ouverture de chaque page de la GRH, du secrétariat et du courrier, sous la rubrique qui l'autorise. */
const MODULES: { module: string; fonction: string; pages: Page[] }[] = [
  {
    module: CARRIERES, fonction: "Accueil", pages: [
      [["dashboard", "grh"], "/api/v1/grh/tableau-de-bord/"],
      [["dashboard-etats", "/api/v1/grh/tableau-de-bord/etats/", "2024", "2030"], "/api/v1/grh/tableau-de-bord/etats/?debut=2024&fin=2030"],
    ],
  },
  { module: CARRIERES, fonction: "Situation administrative", pages: [[["agents", ""], "/api/v1/agents/"]] },
  { module: CARRIERES, fonction: "Procédures disciplinaires", pages: [[["carrieres-discipline"], "/api/v1/carrieres/discipline/"], [["structures"], "/api/v1/structures/"]] },
  { module: CARRIERES, fonction: "Congés", pages: [[["carrieres-conges"], "/api/v1/carrieres/conges/"]] },
  { module: CARRIERES, fonction: "Absences", pages: [[["carrieres-absences"], "/api/v1/carrieres/absences/"]] },
  { module: CARRIERES, fonction: "Bilan de carrière", pages: [[["grh-bilan-carriere"], "/api/v1/grh/bilan-carriere/"]] },
  { module: CARRIERES, fonction: "Fin de carrière", pages: [[["carrieres-fin-carriere"], "/api/v1/carrieres/fin-de-carriere/"]] },
  { module: CARRIERES, fonction: "Distinctions", pages: [[["carrieres-fin-carriere"], "/api/v1/carrieres/fin-de-carriere/"]] },
  { module: "Formations", fonction: "Formation continue", pages: [[["formation"], "/api/v1/formation/"]] },
  { module: "Formations", fonction: "Suivi du plan", pages: [[["grh-formation-suivi"], "/api/v1/grh/formation/suivi/"]] },
  { module: "Formations", fonction: "Bilan de la formation", pages: [[["grh-formation-suivi"], "/api/v1/grh/formation/suivi/"]] },
  { module: "GPEC", fonction: "Expression des besoins", pages: [[["besoins-centralisation"], "/api/v1/besoins/"]] },
  { module: "GPEC", fonction: "Conférence de programmation", pages: [[["grh-programmation", "conference"], "/api/v1/grh/programmation/conference/"]] },
  { module: "GPEC", fonction: "Catalogue des mesures nouvelles", pages: [[["grh-programmation", "catalogue"], "/api/v1/grh/programmation/catalogue/"]] },
  { module: "GPEC", fonction: "Recrutement", pages: [[["dotation-agents"], "/api/v1/dotation-agents/"]] },
  { module: "GPEC", fonction: "Bilan de satisfaction", pages: [[["grh-programmation-bilan"], "/api/v1/grh/programmation/bilan/"]] },
  {
    module: STATISTIQUES, fonction: "Communication", pages: [
      [["communication"], "/api/v1/communication/"],
      [["communication-responsables"], "/api/v1/communication/responsables/"],
    ],
  },
  { module: "Projets et études RH", fonction: "Projets et études", pages: [[["projets"], "/api/v1/projets/"]] },
  {
    module: STATISTIQUES, fonction: "Statistiques", pages: [
      [["tcd-catalogue"], "/api/v1/statistiques/catalogue/"],
      [["compositions-statistiques"], "/api/v1/statistiques/compositions/"],
      [["etats-statistiques"], "/api/v1/statistiques/etats/"],
      ...TABLEAUX_STATISTIQUES.map((champs): Page => [
        ["tcd-cube", "agents", champs, "", "{}"],
        `/api/v1/statistiques/cube/?source=agents&champs=${encodeURIComponent(champs)}&croisements=&periodes=%7B%7D`,
      ]),
    ],
  },
  { module: CARRIERES, fonction: "Secrétariat", pages: [[["secretariat"], "/api/v1/secretariat/"], [["actes-conges"], "/api/v1/conges/actes/"]] },
  { module: CARRIERES, fonction: "Courrier", pages: [[["actes-conges"], "/api/v1/conges/actes/"]] },
];

/**
 * Les pages principales de chacun : son dossier, son calendrier de congés, ses demandes, ses notifications, et son équipe
 * pour un responsable. Les clés sont celles des écrans, qui trouvent ainsi leurs données même sans connexion.
 */
function pagesDe(me: SessionUser): Page[] {
  const matricule = encodeURIComponent(me.matricule);
  const pages: Page[] = [
    [["agent", me.matricule], `/api/v1/agents/${matricule}/`],
    [["planification-conges", null], "/api/v1/conges/planification/"],
    [["planification-conges"], "/api/v1/conges/planification/"],
    [["demandes-actes"], "/api/v1/demandes-actes/"],
    [["notifications"], "/api/v1/notifications/"],
    [["mobilite"], "/api/v1/mobilite/"],
    [["evenements"], "/api/v1/evenements/"],
    [["dossiers-compteur"], "/api/v1/dossiers/compteur/"],
    [["dossiers"], "/api/v1/dossiers/"],
    [["sondage-courant"], "/api/v1/sondage/"],
    [["communication-compteur"], "/api/v1/communication/compteur/"],
  ];
  if (me.acces && menuAutorise(me.acces, ACCES_EQUIPE)) {
    pages.push(
      [["dashboard"], "/api/v1/dashboard/"],
      [["dashboard-equipe"], "/api/v1/dashboard/equipe/"],
      [["dashboard-etats", "/api/v1/dashboard/etats/", "2024", "2030"], "/api/v1/dashboard/etats/?debut=2024&fin=2030"],
      [["equipe", me.matricule], `/api/v1/agents/${matricule}/equipe/`],
      [["rattachements"], "/api/v1/equipe/rattachements/"],
      [["equipe-suivi-conges"], "/api/v1/dashboard/equipe/conges/"],
      [["mes-quorums"], "/api/v1/conges/mes-quorums/"],
      [["besoins-responsable", "courant"], "/api/v1/besoins/mes-fiches/"],
    );
  }
  for (const rubrique of MODULES) {
    if (me.acces && menuAutorise(me.acces, rubrique)) pages.push(...rubrique.pages);
  }
  return pages;
}

/** Au-delà, les fiches et les pièces restent à la demande : un poste ne reçoit pas tout le ministère d'un coup. */
const FICHES_MAX = 300;
const PIECES_MAX = 150;
/** Une copie de moins de douze heures n'est pas redemandée. */
const FRAICHEUR_MS = 12 * 3600 * 1000;

/** Traite la liste quelques éléments à la fois : plus vite qu'un par un, sans saturer le serveur à la connexion d'un service. */
async function parLots<T>(elements: T[], traiter: (element: T) => Promise<void>, arret: () => boolean): Promise<void> {
  const restants = [...elements];
  const ouvrier = async () => {
    for (let element = restants.shift(); element !== undefined && !arret(); element = restants.shift()) await traiter(element);
  };
  await Promise.all(Array.from({ length: SIMULTANEES }, ouvrier));
}

/** Toutes les valeurs d'une réponse, quelle que soit sa forme. */
function* valeurs(objet: unknown, cle = ""): Generator<[string, unknown]> {
  if (Array.isArray(objet)) for (const element of objet) yield* valeurs(element, cle);
  else if (objet && typeof objet === "object") for (const [nom, valeur] of Object.entries(objet)) yield* valeurs(valeur, nom);
  else yield [cle, objet];
}

/**
 * Les fiches de détail que le compte a le droit d'ouvrir (la liste vient des écrans, déjà filtrée par le serveur) : son
 * équipe, les agents de la Situation administrative, ses dossiers en cours et ses projets ; puis les pièces qu'elles citent.
 */
async function prechargerFiches(me: SessionUser, annule: () => boolean): Promise<void> {
  const matricules = new Set<string>([me.matricule]);
  for (const cle of [["equipe", me.matricule], ["agents", ""]]) {
    for (const [nom, valeur] of valeurs(queryClient.getQueryData(cle))) {
      if (nom === "matricule" && typeof valeur === "string" && valeur) matricules.add(valeur);
    }
  }
  const projets = queryClient.getQueryData<{ projets?: { id: number }[] }>(["projets"])?.projets ?? [];
  const dossiers = queryClient.getQueryData<{ dossiers?: { id: number }[] }>(["dossiers"])?.dossiers ?? [];
  const routes = [
    ...[...matricules].slice(0, FICHES_MAX).map((matricule) => `/api/v1/agents/${encodeURIComponent(matricule)}/`),
    ...projets.map((projet) => `/api/v1/projets/${projet.id}/`),
    ...dossiers.map((dossier) => `/api/v1/dossiers/${dossier.id}/`),
  ];
  const pieces = new Set<string>();
  const arret = () => annule() || !etatConnexion();
  // Un refus (hors périmètre) ou une coupure sur une fiche est ignoré : les autres continuent.
  await parLots(routes, async (route) => {
    const fiche = (await dejaGarde(route, FRAICHEUR_MS))
      ? (await reponseGardee(route))?.reponse
      : await api<unknown>(route, { headers: { "X-Prechargement": "1" } }).catch(() => null);
    for (const [, valeur] of valeurs(fiche)) {
      if (typeof valeur === "string" && valeur.includes("/media/") && pieces.size < PIECES_MAX) pieces.add(valeur);
    }
  }, arret);
  await parLots([...pieces], async (piece) => {
    if (!(await dejaGarde(piece, FRAICHEUR_MS))) await chargerMedia(piece).catch(() => null);
  }, arret);
}

/**
 * Charge à l'ouverture de session les pages principales, pour qu'elles s'ouvrent même si le réseau tombe ensuite.
 * Rien n'est chargé si le rôle n'a pas le droit de lire hors ligne : la copie ne serait pas gardée.
 */
export function usePrechargement(me: SessionUser | undefined, droits: Droits | undefined): void {
  const enLigne = useEnLigne();
  const matricule = me?.matricule;
  const permis = enLigne && Boolean(me?.adhesion_complete) && !me?.mot_de_passe_a_changer && Boolean(droits?.capacites.includes("lecture"));

  useEffect(() => {
    if (!permis || !me) return;
    let annule = false;
    const attente = window.setTimeout(() => {
      // Une même route sous deux clés n'est demandée qu'une fois au serveur.
      const reponses = new Map<string, Promise<unknown>>();
      const charger = async ([cle, route]: Page) => {
        await queryClient.prefetchQuery({
          queryKey: cle,
          queryFn: () => {
            const reponse = reponses.get(route) ?? api<unknown>(route);
            reponses.set(route, reponse);
            return reponse;
          },
          staleTime: 5 * 60_000,
        });
      };
      void parLots(pagesDe(me), charger, () => annule).then(() => prechargerFiches(me, () => annule));
    }, DELAI_MS);
    return () => {
      annule = true;
      window.clearTimeout(attente);
    };
    // Relancé au changement de compte et au retour du réseau, pas à chaque relecture de la session.
  }, [permis, matricule]);
}
