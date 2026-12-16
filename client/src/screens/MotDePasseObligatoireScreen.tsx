import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate, useNavigate } from "react-router-dom";
import { api, logout } from "../api/client";
import type { SessionUser } from "../api/types";
import { EditeurMotDePasse } from "../ui/EditeurMotDePasse";
import { MarqueSigrh } from "../ui/MarqueSigrh";

/** Mot de passe d'origine, trop faible ou donné par un administrateur : à changer avant d'entrer. */
export function MotDePasseObligatoireScreen() {
  const client = useQueryClient();
  const navigate = useNavigate();
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity, refetchOnMount: "always" });

  async function quitter() {
    await logout().catch(() => undefined);
    client.clear();
    navigate("/connexion", { replace: true });
  }

  if (me.isFetchedAfterMount && me.data && !me.data.mot_de_passe_a_changer) return <Navigate to="/app" replace />;
  return (
    <div className="flex min-h-dvh flex-col items-start bg-surface px-6 py-4">
      <MarqueSigrh />
      {me.data ? <EditeurMotDePasse user={me.data} obligatoire onClose={() => void quitter()} /> : null}
    </div>
  );
}
