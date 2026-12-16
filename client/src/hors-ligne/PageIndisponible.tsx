import { useSyncExternalStore } from "react";
import { Icone } from "../ui/Icone";
import { useEnLigne } from "./connexion";
import { queryClient } from "./queryClient";

/** Données de l'habillage, jamais gardées sur le poste : leur absence ne dit rien de la page affichée. */
const HORS_PAGE = new Set(["messagerie", "taches"]);

const abonner = (rappel: () => void) => queryClient.getQueryCache().subscribe(rappel);

/** La page affichée attend-elle des données qui n'ont jamais été chargées sur ce poste ? */
const manque = () =>
  queryClient.getQueryCache().getAll().some(
    (requete) =>
      requete.getObserversCount() > 0
      && requete.state.data === undefined
      && !HORS_PAGE.has(String(requete.queryKey[0]))
      && (requete.state.fetchStatus === "paused" || requete.state.status === "error"),
  );

/** Hors ligne, dit clairement qu'une page n'est pas disponible au lieu de la laisser attendre un réseau absent. */
export function PageIndisponible() {
  const connecte = useEnLigne();
  const incomplete = useSyncExternalStore(abonner, manque, manque);
  if (connecte || !incomplete) return null;
  return (
    <div className="mx-6 mt-4 flex items-start gap-3 rounded-lg bg-surface-container-lowest p-4 shadow-sm md:mx-8" role="status">
      <Icone nom="cloud_off" className="text-2xl text-secondary" />
      <div>
        <p className="font-label-lg text-label-lg font-bold text-on-surface">Page indisponible hors ligne, en tout ou partie</p>
        <p className="font-body-sm text-body-sm text-on-surface-variant">
          Ces informations n'ont pas été consultées sur ce poste avant la coupure. Elles s'afficheront au retour de la connexion.
        </p>
      </div>
    </div>
  );
}
