import { useQuery } from "@tanstack/react-query";
import { api, mediaUrl } from "../api/client";

/**
 * Logotype du ministère. Le ministère peut évoluer : le logotype se remplace dans Paramètres, et tout le monde (connexion,
 * barre du haut, exports Excel) le lit au même endroit. Sans logotype déposé, celui livré avec l'application s'affiche.
 */
const CLE = "sigrh.logotype";

export function logotypeParDefaut(): string {
  return `${import.meta.env.BASE_URL}logo-ministere.webp`;
}

function memorise(): string {
  try {
    return localStorage.getItem(CLE) ?? "";
  } catch {
    return "";
  }
}

/** Lu avant la connexion ; la dernière valeur connue est gardée pour éviter un clignotement et servir hors connexion. */
export async function lireLogotype(): Promise<string> {
  const reponse = await api<{ logotype_url: string }>("/api/v1/public/identite/");
  const url = reponse.logotype_url ?? "";
  try {
    if (url) localStorage.setItem(CLE, url);
    else localStorage.removeItem(CLE);
  } catch {
    /* stockage indisponible : sans conséquence */
  }
  return url;
}

export const CLE_LOGOTYPE = ["identite-publique"] as const;

export function useLogotype(): string {
  const identite = useQuery({
    queryKey: CLE_LOGOTYPE,
    queryFn: async () => ({ logotype_url: await lireLogotype() }),
    staleTime: 10 * 60 * 1000,
    retry: false,
    placeholderData: () => ({ logotype_url: memorise() }),
  });
  return mediaUrl(identite.data?.logotype_url) || logotypeParDefaut();
}

/** Adresse du logotype hors composant React (exports). */
export async function urlLogotype(): Promise<string> {
  try {
    return mediaUrl(await lireLogotype()) || logotypeParDefaut();
  } catch {
    return mediaUrl(memorise()) || logotypeParDefaut();
  }
}
