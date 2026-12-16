import { QueryClient } from "@tanstack/react-query";

/**
 * Client de données unique de l'application. Créé ici (et non dans App.tsx) pour que le démarrage puisse recharger
 * les écrans gardés hors ligne avant le premier rendu, et que la synchronisation puisse relire la session.
 *
 * - `gcTime` long : un écran consulté reste en mémoire (et donc dans la copie hors ligne) aussi longtemps qu'elle, 7 jours.
 * - `offlineFirst` pour les lectures : sans réseau, la demande part quand même, et la copie gardée sur le poste répond.
 * - `networkMode: "always"` pour les mutations : hors ligne, une action échoue tout de suite avec un message clair
 *   (ou part dans la file d'attente quand elle le permet) au lieu de rester suspendue pendant des heures.
 */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: { networkMode: "offlineFirst", retry: false, refetchOnWindowFocus: false, gcTime: 7 * 24 * 3600 * 1000 },
    mutations: { networkMode: "always" },
  },
});
