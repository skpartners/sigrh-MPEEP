export const ENTETE_CLE = "Idempotency-Key";
export const ENTETE_SAISIE = "X-Saisi-Le";
/** Posé seulement au rejeu depuis la file : le serveur vérifie alors le droit du rôle à agir hors ligne. */
export const ENTETE_DIFFERE = "X-Hors-Ligne";

/** Les en-têtes qui rendent une action rejouable : sa clé d'idempotence et l'instant de sa saisie. */
export function entetesRejeu(id: string, saisieLe: string, differe = false): Record<string, string> {
  return { [ENTETE_CLE]: id, [ENTETE_SAISIE]: saisieLe, ...(differe ? { [ENTETE_DIFFERE]: "1" } : {}) };
}

/** Ouverture de session, comptes, habilitations et réglages : jamais différés. La même liste existe côté serveur. */
const INTERDITES = ["auth/", "adhesion/", "utilisateurs/", "circuits/", "parametres/", "structures/", "hors-ligne/", "taches/", "public/", "me/"];

/** Une saisie peut-elle attendre le retour du réseau ? Un aperçu, un import ou un export ont besoin de la réponse du serveur. */
export function estDifferable(chemin: string): boolean {
  const route = chemin.split("?")[0].replace(/^.*\/api\/v1\//, "");
  return !INTERDITES.some((prefixe) => route.startsWith(prefixe)) && !/(apercu|previsualis|verifier|import|export)/.test(route);
}
