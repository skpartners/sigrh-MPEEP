import type { SessionUser } from "../api/types";

export type AccesMenu = { module: string; fonction?: string };
export type EnfantNav = { to: string; libelle: string; end?: boolean; icone: string; acces: AccesMenu; groupe?: string; sousGroupe?: string; sousRubrique?: string };
/** Icône de la ligne d'une rubrique qui ouvre une fenêtre de pages au survol (menu latéral). */
export const ICONES_SOUS_RUBRIQUE: Record<string, string> = { Formation: "school", Recrutement: "group_add" };
/** Sous-rubriques prévues mais sans page pour l'instant : elles s'affichent juste avant la sous-rubrique indiquée. */
export const SOUS_RUBRIQUES_A_VENIR: Record<string, string[]> = {};

export type LienNav = {
  to: string;
  end?: boolean;
  icone: string;
  libelle: string;
  resume: string;
  /** Une phrase pour la carte de l'accueil, quand le résumé est trop long pour tenir dessus. */
  accroche?: string;
  acces: AccesMenu;
  enfants?: EnfantNav[];
  /** Visible au menu mais non ouvrant : le module n'est pas encore livré. */
  bientot?: boolean;
  /** Absent des cartes de l'accueil : on y accède par un autre chemin (menu de l'agent). */
  horsAccueil?: boolean;
};
export type SectionNav = { groupe: string; liens: LienNav[] };

/** Ouvert à tout agent : son propre dossier, et ce qui relève de son équipe. */
/** « Mon équipe » (tableau de bord, demandes à valider, Ma team) : la rubrique « Tableau de bord » de la matrice des habilitations décide, rien d'autre. */
export const ACCES_EQUIPE: AccesMenu = { module: "Statistiques & RBAC", fonction: "Tableau de bord" };
const ACCES_PROFIL: AccesMenu = { module: "Dossier Agent", fonction: "Consultation du dossier" };
/** Groupe des rubriques d'encadrement dans Mon espace. */
export const MON_EQUIPE = "Pilotage et validations";

/**
 * Le menu principal tient en deux cartes : « GRH » (la gestion des ressources humaines, documents publics,
 * projets et études, statistiques) et « Mon espace » (tableau de bord et profil agent).
 * Le Secrétariat et le Service courrier ont leur carte (grisée, « Hors de votre habilitation », pour les autres) ; Paramètres n'a ni onglet ni carte sur l'accueil général : sa carte est sur l'accueil GRH (« horsAccueil »).
 */
export const NAV: SectionNav[] = [
  {
    groupe: "GRH",
    liens: [
      {
        to: "/app/grh",
        end: true,
        icone: "hub",
        libelle: "GRH",
        resume: "Gestion des ressources humaines : carrières, action sociale, formation continue, recrutement, documents publics et communication, projets et études RH, statistiques.",
        accroche: "Carrières, formation, recrutement, projets RH et statistiques du personnel.",
        acces: { module: "Carrières & Actes", fonction: "Accueil" },
        enfants: [
          { to: "/app/grh", end: true, icone: "hub", libelle: "Accueil GRH", acces: { module: "Carrières & Actes", fonction: "Accueil" } },
          // Le tableau de bord de Mon espace, mais sur tout le personnel : réservé aux gestionnaires du personnel.
          { to: "/app/grh/tableau-de-bord", icone: "dashboard", libelle: "Tableau de bord du personnel", acces: { module: "Carrières & Actes", fonction: "Accueil" }, groupe: "Tableau de bord" },
          { to: "/app/gpec/cartographie", icone: "account_tree", libelle: "Cartographie des postes de travail", acces: { module: "GPEC", fonction: "Expression des besoins" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Cartographie" },
          { to: "/app/gpec/mobilite-interne", icone: "swap_horiz", libelle: "Mobilité interne", acces: { module: "GPEC", fonction: "Expression des besoins" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs" },
          { to: "/app/formation", icone: "edit_calendar", libelle: "Élaboration du plan de formation", acces: { module: "Formations", fonction: "Formation continue" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Formation" },
          { to: "/app/grh/formation/suivi", icone: "fact_check", libelle: "Mise en œuvre du plan de formation", acces: { module: "Formations", fonction: "Suivi du plan" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Formation" },
          { to: "/app/grh/formation/bilan", icone: "analytics", libelle: "Bilan de la formation", acces: { module: "Formations", fonction: "Bilan de la formation" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Formation" },
          { to: "/app/gpec/expression-des-besoins", icone: "post_add", libelle: "Besoins en personnel exprimés par les structures", acces: { module: "GPEC", fonction: "Expression des besoins" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Recrutement" },
          { to: "/app/grh/programmation/conference", icone: "how_to_vote", libelle: "Besoins retenus en Conférence interne", acces: { module: "GPEC", fonction: "Conférence de programmation" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Recrutement" },
          { to: "/app/grh/programmation/catalogue", icone: "menu_book", libelle: "Catalogue des mesures nouvelles", acces: { module: "GPEC", fonction: "Catalogue des mesures nouvelles" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Recrutement" },
          { to: "/app/gpec/recrutement", icone: "domain_add", libelle: "Dotation", acces: { module: "GPEC", fonction: "Recrutement" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Recrutement" },
          { to: "/app/grh/programmation/bilan", icone: "balance", libelle: "Bilan de satisfaction des besoins", acces: { module: "GPEC", fonction: "Bilan de satisfaction" }, groupe: "I. Gestion des Postes, Effectifs et Compétences", sousGroupe: "Gestion des effectifs", sousRubrique: "Recrutement" },
          { to: "/app/carrieres/situation-administrative", icone: "badge", libelle: "Situation administrative", acces: { module: "Carrières & Actes", fonction: "Situation administrative" }, groupe: "II. Gestion administrative" },
          { to: "/app/carrieres/procedures-disciplinaires", icone: "gavel", libelle: "Procédures disciplinaires", acces: { module: "Carrières & Actes", fonction: "Procédures disciplinaires" }, groupe: "II. Gestion administrative" },
          { to: "/app/carrieres/conges", icone: "beach_access", libelle: "Suivi des congés", acces: { module: "Carrières & Actes", fonction: "Congés" }, groupe: "II. Gestion administrative" },
          { to: "/app/carrieres/absences", icone: "event_busy", libelle: "Suivi des absences", acces: { module: "Carrières & Actes", fonction: "Absences" }, groupe: "II. Gestion administrative" },
          { to: "/app/carrieres/fin-de-carriere", icone: "military_tech", libelle: "Gestion des fins de carrière", acces: { module: "Carrières & Actes", fonction: "Fin de carrière" }, groupe: "II. Gestion administrative" },
          { to: "/app/grh/bilan-carriere", icone: "analytics", libelle: "Bilan de la gestion de carrière", acces: { module: "Carrières & Actes", fonction: "Bilan de carrière" }, groupe: "II. Gestion administrative" },
          { to: "/app/grh/distinctions", icone: "workspace_premium", libelle: "Distinctions", acces: { module: "Carrières & Actes", fonction: "Distinctions" }, groupe: "IV. Gestion des politiques de motivation du personnel" },
          { to: "/app/communication", icone: "campaign", libelle: "Gestion des documents publics & communication", acces: { module: "Statistiques & RBAC", fonction: "Communication" }, groupe: "V. Gestion des documents publics & communication" },
          { to: "/app/projets-etudes-rh", icone: "assignment", libelle: "Gestion des projets et études RH", acces: { module: "Projets et études RH", fonction: "Projets et études" }, groupe: "VI. Gestion des projets et études RH" },
          { to: "/app/statistiques", icone: "bar_chart", libelle: "Statistiques", acces: { module: "Statistiques & RBAC", fonction: "Statistiques" }, groupe: "VII. Statistiques" },
        ],
      },
      {
        to: "/app/secretariat",
        icone: "assignment_ind",
        libelle: "Secrétariat",
        resume: "Les secrétaires impriment les documents validés, les font signer et versent l'original.",
        accroche: "Imprimer les documents validés, les faire signer et verser l'original.",
        acces: { module: "Carrières & Actes", fonction: "Secrétariat" },
      },
      {
        to: "/app/courrier",
        icone: "mark_email_read",
        libelle: "Service courrier",
        resume: "Le service courrier reçoit l'acte de congé signé, le date, le scanne pour l'archivage et le remet à l'agent.",
        accroche: "Recevoir l'acte de congé signé, le dater, le scanner et le remettre à l'agent.",
        acces: { module: "Carrières & Actes", fonction: "Courrier" },
      },
      {
        to: "/app/parametres",
        end: true,
        horsAccueil: true,
        icone: "tune",
        libelle: "Paramètres",
        resume: "L'identité de la ministre, les délais, les couleurs, les circuits, les habilitations, les comptes et les structures.",
        acces: { module: "Statistiques & RBAC", fonction: "Paramètres" },
        enfants: [
          { to: "/app/parametres", end: true, icone: "tune", libelle: "Accueil", acces: { module: "Statistiques & RBAC", fonction: "Paramètres" } },
          { to: "/app/circuits", icone: "approval_delegation", libelle: "Circuits de validation", acces: { module: "Statistiques & RBAC", fonction: "Circuits et habilitations" } },
          { to: "/app/habilitations", icone: "admin_panel_settings", libelle: "Habilitations", acces: { module: "Statistiques & RBAC", fonction: "Habilitations" } },
          { to: "/app/utilisateurs", icone: "manage_accounts", libelle: "Gestion des utilisateurs", acces: { module: "Statistiques & RBAC", fonction: "Comptes utilisateurs" } },
          { to: "/app/structures", icone: "account_tree", libelle: "Structures du ministère", acces: { module: "Statistiques & RBAC", fonction: "Structures du ministère" } },
        ],
      },
    ],
  },
  {
    groupe: "Mon espace",
    liens: [
      {
        // L'accueil de Mon espace montre deux cartes : Profil agent, et Mon équipe pour qui encadre ou vise des demandes.
        // Les autres agents arrivent directement sur leur profil.
        to: "/app/mon-espace",
        end: true,
        icone: "person",
        libelle: "Mon espace",
        resume: "Le profil agent (informations personnelles, familiales et professionnelles, demandes de congé, de permission, d’actes et de mutation, documents administratifs), les dossiers en cours qui vous sont imputés et, pour qui encadre ou vise, Pilotage et validations : tableau de bord, demandes en attente de validation et Ma team.",
        accroche: "Votre dossier, vos demandes, le travail qui vous est confié et votre équipe.",
        acces: ACCES_PROFIL,
        enfants: [
          { to: "/app/mon-espace", end: true, icone: "person", libelle: "Accueil", acces: ACCES_PROFIL },
          { to: "/app/agents", icone: "badge", libelle: "Profil agent", acces: ACCES_PROFIL },
          // La boussole du travail : le courrier reçu, imputé, suivi. Ouverte à tout agent à qui un dossier est imputé.
          { to: "/app/mon-espace/dossiers", icone: "folder_open", libelle: "Dossiers en cours", acces: ACCES_PROFIL },
          { to: "/app/tableau-de-bord", end: true, icone: "dashboard", libelle: "Tableau de bord", acces: ACCES_EQUIPE, groupe: MON_EQUIPE },
          { to: "/app/mon-equipe/validations", icone: "rule", libelle: "Demandes en attente de validation", acces: ACCES_EQUIPE, groupe: MON_EQUIPE },
          { to: "/app/mon-equipe/ma-team", icone: "groups", libelle: "Ma team", acces: ACCES_EQUIPE, groupe: MON_EQUIPE },
        ],
      },
    ],
  },
];

export function droitMenu(acces: SessionUser["acces"], cle: AccesMenu): string {
  if (!acces) return "lecture";
  if (cle.fonction) {
    const detail = acces.fonctions[`${cle.module}|${cle.fonction}`];
    if (detail) return detail;
  }
  return acces.modules[cle.module] ?? "refus";
}

export function menuAutorise(acces: SessionUser["acces"], cle: AccesMenu): boolean {
  return droitMenu(acces, cle) !== "refus";
}

/** Le module s'ouvre dès qu'une de ses rubriques est autorisée. */
export function moduleAutorise(acces: SessionUser["acces"], lien: LienNav): boolean {
  return menuAutorise(acces, lien.acces) || sousMenus(lien).some((enfant) => menuAutorise(acces, enfant.acces));
}

/** L'accueil du module, ou la première rubrique encore ouverte. Jamais une page refusée. */
export function destinationModule(acces: SessionUser["acces"], lien: LienNav): string {
  if (menuAutorise(acces, lien.acces)) return lien.to;
  return sousMenus(lien).find((enfant) => menuAutorise(acces, enfant.acces))?.to ?? "/app";
}

/** Quand l'adresse courante est refusée, la première page encore ouverte du même module. */
export function repliHabilitation(pathname: string, hash: string, acces: SessionUser["acces"]): string | null {
  if (!acces || !pageHorsHabilitation(pathname, hash, acces)) return null;
  const menu = menuCourant(pathname, hash);
  if (!menu) return "/app";
  const ouvert = [menu, ...sousMenus(menu)].find((item) => menuAutorise(acces, item.acces));
  return ouvert?.to ?? "/app";
}

const ANCRES = NAV.flatMap((section) =>
  section.liens.flatMap((lien) => [lien.to, ...(lien.enfants ?? []).map((enfant) => enfant.to)]),
).filter((to) => to.includes("#"));

/**
 * NavLink ignore l'ancre : deux liens du même chemin seraient actifs ensemble.
 * Un lien à ancre n'est actif que sur son ancre ; le lien parent lui cède alors la place.
 */
export function lienActif(to: string, end: boolean | undefined, pathname: string, hash: string): boolean {
  const [chemin, ancre] = to.split("#");
  if (ancre) return pathname === chemin && hash === `#${ancre}`;
  if (ANCRES.includes(`${pathname}${hash}`)) return false;
  return end ? pathname === chemin : pathname === chemin || pathname.startsWith(`${chemin}/`);
}

function pageCourante(pathname: string, hash: string): { acces: AccesMenu; libelle: string } | null {
  const candidats: { to: string; end?: boolean; acces: AccesMenu; libelle: string }[] = [];
  for (const section of NAV) {
    for (const lien of section.liens) {
      candidats.push(lien);
      for (const enfant of lien.enfants ?? []) candidats.push(enfant);
    }
  }
  const actifs = candidats.filter((item) => lienActif(item.to, item.end, pathname, hash));
  actifs.sort((a, b) => b.to.length - a.to.length);
  return actifs[0] ?? null;
}

/** Pages hors menu dont l'accès suit tout de même une rubrique de la matrice (RBAC). */
const PAGES_HORS_MENU: { chemin: string; acces: AccesMenu }[] = [{ chemin: "/app/dossiers", acces: ACCES_PROFIL }];

export function pageHorsHabilitation(pathname: string, hash: string, acces: SessionUser["acces"]): boolean {
  if (!acces) return false;
  const hors = PAGES_HORS_MENU.find((page) => pathname === page.chemin || pathname.startsWith(`${page.chemin}/`));
  if (hors) return !menuAutorise(acces, hors.acces);
  const choisi = pageCourante(pathname, hash);
  return choisi ? !menuAutorise(acces, choisi.acces) : false;
}

export function libellePage(pathname: string, hash: string): string | null {
  return pageCourante(pathname, hash)?.libelle ?? null;
}

/** Un enfant qui ne fait que répéter la page du menu n'est pas un sous-menu. */
export function sousMenus(lien: LienNav): EnfantNav[] {
  const enfants = lien.enfants ?? [];
  return enfants.some((enfant) => enfant.to !== lien.to) ? enfants : [];
}

/** Grand menu dont la page courante est l'accueil ou l'un des sous-menus. */
export function menuCourant(pathname: string, hash: string): LienNav | null {
  let choisi: LienNav | null = null;
  let score = -1;
  for (const section of NAV) {
    for (const lien of section.liens) {
      for (const cible of [lien, ...(lien.enfants ?? [])]) {
        if (!lienActif(cible.to, cible.end, pathname, hash)) continue;
        if (cible.to.length > score) {
          score = cible.to.length;
          choisi = lien;
        }
      }
    }
  }
  return choisi;
}

/**
 * Les rubriques d'un menu groupé (GRH) regroupées par domaine : chaque domaine devient une carte
 * de l'accueil du menu, ouverte sur sa première rubrique.
 */
export function domainesDuMenu(lien: LienNav, resumes: Record<string, { icone: string; resume: string }>): LienNav[] {
  const domaines: LienNav[] = [];
  for (const enfant of lien.enfants ?? []) {
    if (!enfant.groupe) continue;
    let domaine = domaines.find((item) => item.libelle === enfant.groupe);
    if (!domaine) {
      const infos = resumes[enfant.groupe] ?? { icone: enfant.icone, resume: "" };
      domaine = { to: enfant.to, icone: infos.icone, libelle: enfant.groupe, resume: infos.resume, acces: enfant.acces, enfants: [] };
      domaines.push(domaine);
    }
    domaine.enfants = [...(domaine.enfants ?? []), enfant];
  }
  return domaines;
}

/** Les numéros romains des rubriques (« I. », « IV. ») servent de clés internes, pas d'affichage. */
export const sansNumero = (libelle: string) => libelle.replace(/^[IVX]+\.\s*/, "");
