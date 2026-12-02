import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { SessionUser } from "../../api/types";
import { Chargement } from "../../ui/Chargement";
import { AppChrome } from "../AppChrome";
import { EquipeAgent } from "../dossier-onglets/EquipeAgent";
import { MutationsEquipe } from "../dotation/MobiliteAgent";
import { PAGE } from "../grh/ui";

/** Mon espace › Mon équipe › Ma team : présence des structures, collaborateurs, et mutations de l'équipe. */
export function MaTeamScreen() {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });

  return (
    <AppChrome>
      <div className={PAGE}>
        {me.data ? (
          <>
            <EquipeAgent matricule={me.data.matricule} />
            <MutationsEquipe />
          </>
        ) : (
          <Chargement libelle="Chargement de votre équipe…" />
        )}
      </div>
    </AppChrome>
  );
}
