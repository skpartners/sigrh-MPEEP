import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { api, getToken } from "../api/client";
import { useEnLigne } from "../hors-ligne/connexion";
import type { SessionUser } from "../api/types";

/**
 * Réserve une page aux comptes connectés. Tant qu'un compte n'a pas accepté les documents juridiques en vigueur
 * (CGU, confidentialité, protection des données), il est conduit au parcours d'adhésion.
 * `sansAdhesion` : la page du parcours lui-même.
 *
 * Une copie hors ligne peut encore dire que l'adhésion n'est pas faite alors que le serveur l'a enregistrée.
 * On la revérifie avant de renvoyer au parcours : sinon les deux pages se renvoient l'une l'autre et l'écran reste vide.
 */
export function RequireAuth({ children, sansAdhesion = false }: { children: ReactNode; sansAdhesion?: boolean }) {
  const connecte = Boolean(getToken());
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity, enabled: connecte });
  const [adhesionConfirmee, setAdhesionConfirmee] = useState(false);

  useEffect(() => {
    if (!connecte || sansAdhesion || adhesionConfirmee || me.data?.adhesion_complete !== false) return;
    let ignore = false;
    void me.refetch().finally(() => {
      if (!ignore) setAdhesionConfirmee(true);
    });
    return () => {
      ignore = true;
    };
  }, [connecte, sansAdhesion, adhesionConfirmee, me.data?.adhesion_complete, me.refetch]);

  if (!connecte) return <Navigate to="/connexion" replace />;
  // Le mot de passe passe avant l'adhésion : le serveur refuse tout le reste tant qu'il n'est pas changé.
  if (me.data?.mot_de_passe_a_changer) return <Navigate to="/mot-de-passe" replace />;
  if (sansAdhesion) return children;
  if (me.isPending || (me.data?.adhesion_complete === false && !adhesionConfirmee)) return <OuvertureEspace />;
  if (me.isError && !me.data) return <OuvertureEspace erreur onRetry={() => void me.refetch()} />;
  if (me.data?.adhesion_complete === false) return <Navigate to="/app/adhesion" replace />;
  return children;
}

function OuvertureEspace({ erreur = false, onRetry }: { erreur?: boolean; onRetry?: () => void }) {
  const connecte = useEnLigne();
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-4 bg-background px-6 text-center">
      <p className="font-body-md text-body-md text-on-surface-variant">
        {!connecte ? "Aucune connexion : votre espace s'ouvrira au retour du réseau." : erreur ? "La session n'a pas pu être ouverte." : "Ouverture de votre espace…"}
      </p>
      {erreur && onRetry ? (
        <button type="button" className="rounded-xl bg-primary px-5 py-3 font-label-md text-label-md font-semibold text-on-primary" onClick={onRetry}>
          Réessayer
        </button>
      ) : null}
    </div>
  );
}
