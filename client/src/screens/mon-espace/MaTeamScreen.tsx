import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { SessionUser } from "../../api/types";
import { Chargement } from "../../ui/Chargement";
import { AppChrome } from "../AppChrome";
import { RadarConges, type Trimestre } from "../carrieres/RadarConges";
import { SuiviConges, type ElementSuivi } from "../carrieres/SuiviConges";
import { EquipeAgent } from "../dossier-onglets/EquipeAgent";
import { MutationsEquipe } from "../dotation/MobiliteAgent";
import { PAGE } from "../grh/ui";
import { RattachementsEquipe } from "./RattachementsEquipe";

/** Mon espace › Mon équipe › Ma team : présence des structures, collaborateurs, suivi des congés et mutations de l'équipe. */
export function MaTeamScreen() {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });

  const conges = useQuery({ queryKey: ["equipe-suivi-conges"], queryFn: () => api<{ suivi: ElementSuivi[]; seuil: number; trimestres: Trimestre[]; mensuel: number[] }>("/api/v1/dashboard/equipe/conges/") });

  return (
    <AppChrome>
      <div className={PAGE}>
        {me.data ? (
          <>
            <RattachementsEquipe matricule={me.data.matricule} />
            <EquipeAgent matricule={me.data.matricule} />
            <RadarConges chargement={conges.isPending} trimestres={conges.data?.trimestres} mensuel={conges.data?.mensuel} seuil={conges.data?.seuil} />
            <SuiviConges
              equipe
              suivi={conges.data?.suivi ?? []}
              arbitrage={[]}
              enAttente={0}
              chargement={conges.isPending}
              erreur={conges.isError}
              onAction={() => undefined}
            />
            <MutationsEquipe />
          </>
        ) : (
          <Chargement libelle="Chargement de votre équipe…" />
        )}
      </div>
    </AppChrome>
  );
}
