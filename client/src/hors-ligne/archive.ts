import { chiffrer, coffreDisponible, dechiffrer, ecrire, lire, supprimer, CLE_LECTURE, type Enveloppe } from "./coffre";
import { CLE_DROITS, type Droits } from "./capacites";
import { garantieDeSession } from "./lecture";
import { queryClient } from "./queryClient";

/**
 * Copie chiffrée de chaque réponse lue et de chaque document reçu, rangée par adresse : une fiche ou une pièce consultée
 * (ou préchargée) reste disponible sans connexion. Elle partage le magasin et la clé de la lecture hors ligne : la
 * déconnexion, un jeton refusé ou le retrait du droit « Consulter » la détruisent avec le reste.
 */
const DUREE_MAX_MS = 7 * 24 * 3600 * 1000;
const TAILLE_MAX = 8 * 1024 * 1024;
/** Ce qui ne quitte pas la mémoire de la page : échanges privés, comptes, suivi de tâches. */
const EXCLUS = /\/api\/v1\/(messagerie|utilisateurs|taches|auth|health)\//;

type Copie = { le: number; reponse?: unknown; fichier?: { nom: string; type: string; base64: string } };

const permis = () => coffreDisponible() && Boolean(queryClient.getQueryData<Droits>(CLE_DROITS)?.capacites.includes("lecture"));

/** Une adresse de média peut être absolue, et son autorisation change d'une heure à l'autre : seul le chemin l'identifie. */
const cleDe = (adresse: string) => `copie:${adresse.replace(/^https?:\/\/[^/]+/, "").replace(/\?acces=[^&]*$/, "")}`;

async function ranger(adresse: string, copie: Copie): Promise<void> {
  if (!permis() || EXCLUS.test(adresse)) return;
  // Une déconnexion pendant l'écriture ne doit laisser aucune copie lisible derrière elle.
  const memeSession = garantieDeSession();
  if (!memeSession()) return;
  try {
    const enveloppe = await chiffrer(CLE_LECTURE, copie);
    if (!memeSession()) return;
    await ecrire("lecture", cleDe(adresse), enveloppe);
    if (!memeSession()) await supprimer("lecture", cleDe(adresse));
  } catch {
    /* espace plein ou coffre fermé : la page reste utilisable en ligne */
  }
}

async function relire(adresse: string): Promise<Copie | null> {
  if (!coffreDisponible()) return null;
  try {
    const enveloppe = await lire<Enveloppe>("lecture", cleDe(adresse));
    const copie = enveloppe ? await dechiffrer<Copie>(CLE_LECTURE, enveloppe) : null;
    return copie && Date.now() - copie.le < DUREE_MAX_MS ? copie : null;
  } catch {
    return null;
  }
}

export async function garderReponse(adresse: string, reponse: unknown): Promise<void> {
  if (JSON.stringify(reponse ?? null).length <= TAILLE_MAX) await ranger(adresse, { le: Date.now(), reponse });
}

export async function reponseGardee(adresse: string): Promise<{ reponse: unknown } | null> {
  const copie = await relire(adresse);
  return copie && "reponse" in copie ? { reponse: copie.reponse } : null;
}

export async function garderFichier(adresse: string, blob: Blob, nom: string): Promise<void> {
  if (blob.size > TAILLE_MAX || !permis()) return;
  const base64 = await new Promise<string>((resolve, reject) => {
    const lecteur = new FileReader();
    lecteur.onload = () => resolve(String(lecteur.result).split(",")[1] ?? "");
    lecteur.onerror = () => reject(lecteur.error);
    lecteur.readAsDataURL(blob);
  });
  await ranger(adresse, { le: Date.now(), fichier: { nom, type: blob.type, base64 } });
}

export async function fichierGarde(adresse: string): Promise<{ blob: Blob; nom: string } | null> {
  const fichier = (await relire(adresse))?.fichier;
  if (!fichier) return null;
  const octets = Uint8Array.from(atob(fichier.base64), (caractere) => caractere.charCodeAt(0));
  return { blob: new Blob([octets], { type: fichier.type }), nom: fichier.nom };
}

/** Vrai si une copie assez récente existe déjà : le préchargement ne la redemande pas. */
export async function dejaGarde(adresse: string, ageMaxMs: number): Promise<boolean> {
  const copie = await relire(adresse);
  return copie !== null && Date.now() - copie.le < ageMaxMs;
}
