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

/** Accueil de Mon espace : deux cartes, Profil agent et Mon équipe. Sans équipe, l'agent arrive sur son profil. */
export function MonEspaceScreen() {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const equipe = useMonEquipe();
  const acces = me.data?.acces;
  const espace = NAV.flatMap((section) => section.liens).find((lien) => lien.to === "/app/mon-espace");

  if (equipe.pret && !equipe.visible) return <Navigate to="/app/agents" replace />;

  const profil = espace?.enfants?.find((enfant) => enfant.to === "/app/agents");
  const cartes: LienNav[] = [
    ...(profil ? [{ to: profil.to, icone: profil.icone, libelle: profil.libelle, resume: "", acces: profil.acces }] : []),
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
              />
            ))}
          </div>
        )}
      </div>
    </AppChrome>
  );
}
