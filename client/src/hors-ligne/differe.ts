import { ApiError, ErreurReseau } from "../api/client";
import type { SessionUser } from "../api/types";
import { formulaireVersChamps } from "./coffre";
import { ErreurHorsLigneInterdite, autorise, type Capacite } from "./droits";
import { ajouterAction, lireActions, type CorpsAction } from "./outbox";
import { queryClient } from "./queryClient";
import { demanderSynchronisation } from "./synchro";

export const EVENEMENT_DIFFEREE = "sigrh:differee";

/**
 * La saisie n'a pas atteint le serveur : elle attend sur l'appareil. Levée comme une erreur pour qu'aucun écran n'annonce
 * un succès qui n'a pas encore eu lieu (une signature ou une validation ne vaut qu'à son envoi).
 */
export class ActionDifferee extends ApiError {
  differee = true;

  constructor() {
    super(0, "Enregistré hors ligne : l'action partira au retour de la connexion. Elle ne prend effet qu'à ce moment.");
  }
}

/** « conges/planification/valider-equipe/ » devient « Conges, planification, valider equipe ». */
function libelleDe(chemin: string): string {
  const mots = chemin.split("?")[0].replace(/^.*\/api\/v1\//, "").split("/").filter((partie) => partie && !/\d/.test(partie));
  const texte = mots.join(", ").replace(/-/g, " ");
  return texte.charAt(0).toUpperCase() + texte.slice(1);
}

/** Garde la saisie, chiffrée, avec la même clé d'idempotence que l'essai d'envoi, puis signale l'attente. */
export async function differer(chemin: string, methode: string, corps: BodyInit | null | undefined, id: string, saisieLe: string): Promise<never> {
  const fichiers = corps instanceof FormData && [...corps.values()].some((valeur) => valeur instanceof Blob);
  const requises: Capacite[] = fichiers ? ["saisie", "fichier"] : ["saisie"];
  const manquante = requises.find((code) => !autorise(code));
  if (manquante) throw new ErreurHorsLigneInterdite(manquante);
  const matricule = queryClient.getQueryData<SessionUser>(["me"])?.matricule;
  if (!matricule || (corps && typeof corps !== "string" && !(corps instanceof FormData))) throw new ErreurReseau();
  const enregistrable: CorpsAction | null = corps instanceof FormData
    ? { type: "formulaire", champs: await formulaireVersChamps(corps) }
    : corps ? { type: "json", json: corps as string } : null;
  // Un second clic sur le même bouton ne met pas deux fois la même saisie en file.
  const dejaEnFile = lireActions().some(
    (action) => action.matricule === matricule && action.route === chemin && action.methode === methode && action.statut === "en_attente"
      && enregistrable?.type !== "formulaire" && JSON.stringify(action.corps) === JSON.stringify(enregistrable),
  );
  if (!dejaEnFile) {
    await ajouterAction({ id, matricule, libelle: libelleDe(chemin), route: chemin, methode: methode as "POST", corps: enregistrable, saisieLe, statut: "en_attente", tentatives: 0 });
    demanderSynchronisation();
  }
  window.dispatchEvent(new CustomEvent(EVENEMENT_DIFFEREE));
  throw new ActionDifferee();
}
