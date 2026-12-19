import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { api } from "../api/client";
import { Icone } from "../ui/Icone";
import { MarqueSigrh } from "../ui/MarqueSigrh";

type Verification = {
  authentique: boolean;
  revoque?: boolean;
  revoque_le?: string;
  empreinte?: string;
  contenu_inchange?: boolean;
  detail?: string;
  reference?: string;
  edition?: string;
  agent?: string;
  dossier_actif?: boolean;
};

function jour(iso?: string): string {
  if (!iso) return "—";
  return new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

/** Page publique ouverte par le QR code d'un état de dossier : elle dit seulement si l'état est authentique. */
export function VerificationDossierScreen() {
  const { jeton = "" } = useParams();
  const requete = useQuery({
    queryKey: ["verification-dossier", jeton],
    queryFn: () => api<Verification>(`/api/v1/verification/dossier/${encodeURIComponent(jeton)}/`),
    retry: false,
  });
  const resultat = requete.data;
  const ok = resultat?.authentique === true;
  const revoque = resultat?.revoque === true;

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface px-4 py-10">
      <section className="w-full max-w-md rounded-xl border border-hairline bg-surface-container-lowest p-6 text-center shadow-sm">
        <div className="mb-4 flex justify-center">
          <MarqueSigrh />
        </div>
        {requete.isLoading ? (
          <p className="font-body-md text-body-md text-on-surface-variant">Vérification en cours…</p>
        ) : requete.isError ? (
          <p role="alert" className="font-body-md text-body-md text-error">Vérification impossible pour le moment. Réessayez plus tard.</p>
        ) : (
          <>
            <div className={`mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full ${ok ? "bg-primary text-on-primary" : "bg-error text-on-error"}`}>
              <Icone nom={ok ? "verified" : revoque ? "block" : "gpp_bad"} className="text-3xl" />
            </div>
            <h1 className="font-headline-md text-headline-md text-on-surface">{ok ? "État authentique" : revoque ? "État révoqué" : "État non reconnu"}</h1>
            {ok || revoque ? (
              <dl className="mt-4 space-y-2 text-left">
                {[
                  ["Référence", resultat?.reference],
                  ["Édité le", jour(resultat?.edition)],
                  ["Agent concerné", resultat?.agent || "—"],
                  ["Empreinte du contenu", resultat?.empreinte ? resultat.empreinte.replace(/(.{4})/g, "$1 ").trim() : "—"],
                  ...(revoque ? [["Révoqué le", jour(resultat?.revoque_le)]] : []),
                ].map(([libelle, valeur]) => (
                  <div key={libelle} className="flex justify-between gap-4 rounded-lg bg-surface-container-high/60 px-3 py-2">
                    <dt className="font-label-sm text-label-sm text-on-surface-variant">{libelle}</dt>
                    <dd className="font-label-md text-label-md font-semibold text-on-surface">{valeur}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="mt-3 font-body-md text-body-md text-on-surface-variant">{resultat?.detail}</p>
            )}
            {revoque ? <p role="alert" className="mt-3 font-body-md text-body-md text-error">{resultat?.detail}</p> : null}
            {ok && resultat?.contenu_inchange === false ? (
              <p className="mt-3 rounded-lg bg-surface-container-high/60 px-3 py-2 font-label-sm text-label-sm text-on-surface-variant">
                Le dossier de l'agent a évolué depuis l'édition de cet état. Le document reste authentique, mais il peut ne plus refléter la situation actuelle.
              </p>
            ) : null}
            <p className="mt-4 font-label-sm text-label-sm text-on-surface-variant">
              Cette vérification atteste que l'état a été délivré par le SIGRH à la date indiquée. Le dossier numérique fait foi.
            </p>
          </>
        )}
      </section>
    </main>
  );
}
