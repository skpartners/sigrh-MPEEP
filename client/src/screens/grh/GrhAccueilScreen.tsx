import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { SessionUser } from "../../api/types";
import { AppChrome } from "../AppChrome";
import { ACCENTS, CarteModule } from "../HubScreen";
import { destinationModule, domainesDuMenu, moduleAutorise, NAV, type LienNav } from "../navigation";
import { PAGE } from "./ui";

const RESUMES: Record<string, { icone: string; resume: string }> = {
  "Tableau de bord": {
    icone: "dashboard",
    resume: "Effectifs, absences, formation, visas en attente et états de tout le personnel du ministère, avec le rapport 360.",
  },
  "II. Gestion administrative": {
    icone: "assignment",
    resume: "Parcours fonction Publique, discipline, congés et absences, fins de carrière, puis le bilan de la gestion de carrière.",
  },
  "III. Gestion de l'Action Sociale": {
    icone: "volunteer_activism",
    resume: "",
  },
  "IV. Gestion des politiques de motivation du personnel": {
    icone: "workspace_premium",
    resume: "Distinctions : ordre du mérite et prix d'excellence.",
  },
  "I. Gestion des Postes, Effectifs et Compétences": {
    icone: "groups",
    resume: "Plan de formation, besoins exprimés, Conférence interne, catalogue, dotation et bilans.",
  },
  "V. Gestion des documents publics & communication": {
    icone: "campaign",
    resume: "Les notes, circulaires et annonces, du brouillon jusqu'à la publication.",
  },
  "VI. Gestion des projets et études RH": {
    icone: "assignment",
    resume: "Les projets et les études menés en ressources humaines.",
  },
  "VII. Statistiques": {
    icone: "bar_chart",
    resume: "Tableaux croisés dynamiques, graphiques modifiables et classeurs Excel.",
  },
};

/** « III. Gestion de l'Action Sociale » n'a pas encore de contenu : sa carte est montrée, grisée, pour garder sa place dans la numérotation. */
const ACTION_SOCIALE: LienNav = {
  to: "/app/grh",
  icone: "volunteer_activism",
  libelle: "III. Gestion de l'Action Sociale",
  resume: "",
  acces: { module: "Carrières & Actes", fonction: "Accueil" },
  enfants: [],
  bientot: true,
};

/** Accueil du menu GRH : une carte par domaine, comme l'accueil général. Le sidebar ne garde que le domaine ouvert. */
export function GrhAccueilScreen() {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const acces = me.data?.acces;
  const grh = NAV.flatMap((section) => section.liens).find((lien) => lien.to === "/app/grh");
  // Le tableau de bord du personnel reste dans le menu, mais n'a plus sa carte sur l'accueil.
  const domaines = grh ? domainesDuMenu(grh, RESUMES).filter((domaine) => domaine.libelle !== "Tableau de bord") : [];
  const rang = domaines.findIndex((domaine) => domaine.libelle.startsWith("IV."));
  if (domaines.length && !domaines.some((domaine) => domaine.libelle === ACTION_SOCIALE.libelle)) domaines.splice(rang < 0 ? domaines.length : rang, 0, ACTION_SOCIALE);
  // Paramètres : sa carte ferme l'accueil GRH (grisée pour qui n'y est pas habilité), ce qui garde un nombre pair de cartes.
  const parametres = NAV.flatMap((section) => section.liens).find((lien) => lien.to === "/app/parametres");
  if (domaines.length && parametres) domaines.push({ ...parametres, enfants: (parametres.enfants ?? []).filter((enfant) => !enfant.end) });

  return (
    <AppChrome>
      <div className={PAGE}>
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {domaines.map((domaine, index) => (
            <CarteModule
              key={domaine.libelle}
              lien={domaine}
              accent={ACCENTS[index % ACCENTS.length]}
              autorise={!domaine.bientot && moduleAutorise(acces, domaine)}
              bientot={domaine.bientot}
              vers={destinationModule(acces, domaine)}
              acces={acces}
            />
          ))}
        </div>
      </div>
    </AppChrome>
  );
}
