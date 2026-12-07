import { useQuery } from "@tanstack/react-query";
import { Navigate } from "react-router-dom";
import { api } from "../../api/client";
import type { SessionUser } from "../../api/types";
import { Chargement } from "../../ui/Chargement";
import { AppChrome } from "../AppChrome";
import type { Catalogue } from "../DemandesActes";
import { ACCENTS, CarteModule } from "../HubScreen";
import { destinationModule, domainesDuMenu, menuAutorise, moduleAutorise, MON_EQUIPE, NAV, type LienNav } from "../navigation";
import { PAGE } from "../grh/ui";

const RESUMES: Record<string, { icone: string; resume: string }> = {
  [MON_EQUIPE]: {
    icone: "groups",
    resume: "Le tableau de bord, les demandes des agents de l'équipe qui attendent un visa, et Ma team.",
  },
};

const TABLEAU_DE_BORD = { module: "Statistiques & RBAC", fonction: "Tableau de bord" };

/**
 * Qui voit « Mon équipe » : celui qui encadre quelqu'un ou tient un rôle de visa (`encadrant`, servi par /me/),
 * celui qui a accès au tableau de bord, et celui qui a des demandes à viser.
 */
export function useMonEquipe(): { pret: boolean; visible: boolean } {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const acquis = Boolean(me.data && (me.data.encadrant || menuAutorise(me.data.acces, TABLEAU_DE_BORD)));
  // La file des visas n'est interrogée que pour ceux qui ne sont ni encadrants ni au tableau de bord.
  const catalogue = useQuery({
    queryKey: ["demandes-actes"],
    queryFn: () => api<Catalogue>("/api/v1/demandes-actes/"),
    enabled: Boolean(me.data) && !acquis,
  });
  if (!me.data) return { pret: false, visible: false };
  if (acquis) return { pret: true, visible: true };
  if (catalogue.isPending) return { pret: false, visible: false };
  return { pret: true, visible: (catalogue.data?.a_traiter.length ?? 0) > 0 };
}

/** Accueil de Mon espace : Profil agent, Dossiers en cours et Mon équipe. Sans équipe ni dossier, l'agent arrive sur son profil. */
export function MonEspaceScreen() {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const equipe = useMonEquipe();
  const acces = me.data?.acces;
  const espace = NAV.flatMap((section) => section.liens).find((lien) => lien.to === "/app/mon-espace");

  // Sans équipe ni dossier à traiter, l'agent arrive directement sur son profil.
  const dossiers = useQuery({ queryKey: ["dossiers-compteur"], queryFn: () => api<{ ouverts: number; a_traiter: number; en_retard: number }>("/api/v1/dossiers/compteur/") });
  if (equipe.pret && !equipe.visible && !dossiers.isPending && !dossiers.data?.ouverts) return <Navigate to="/app/agents" replace />;

  const profil = espace?.enfants?.find((enfant) => enfant.to === "/app/agents");
  const boussole = espace?.enfants?.find((enfant) => enfant.to === "/app/mon-espace/dossiers");
  const cartes: LienNav[] = [
    ...(profil ? [{ to: profil.to, icone: profil.icone, libelle: profil.libelle, resume: "", acces: profil.acces }] : []),
    ...(boussole
      ? [{
          to: boussole.to,
          icone: boussole.icone,
          libelle: boussole.libelle,
          resume: dossiers.data?.ouverts
            ? `${dossiers.data.ouverts} dossier${dossiers.data.ouverts > 1 ? "s" : ""} en cours, dont ${dossiers.data.a_traiter} à traiter par vous${dossiers.data.en_retard ? ` et ${dossiers.data.en_retard} en retard` : ""}.`
            : "Le courrier reçu, imputé et suivi : à qui il est confié, où il en est, depuis combien de temps.",
          acces: boussole.acces,
        }]
      : []),
    ...(espace ? domainesDuMenu(espace, RESUMES) : []),
  ];

  return (
    <AppChrome>
      <div className={PAGE}>
        {!equipe.pret ? (
          <Chargement libelle="Chargement de votre espace…" />
        ) : (
          <div className="grid gap-5 sm:grid-cols-2">
            {cartes.map((carte, index) => (
              <CarteModule
                key={carte.libelle}
                lien={carte}
                accent={ACCENTS[index % ACCENTS.length]}
                autorise={Boolean(acces) && moduleAutorise(acces, carte)}
                vers={destinationModule(acces, carte)}
                acces={acces}
              />
            ))}
          </div>
        )}
      </div>
    </AppChrome>
  );
}
