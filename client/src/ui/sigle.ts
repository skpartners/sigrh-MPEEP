const MOTS_VIDES = new Set(["de", "des", "du", "d", "et", "la", "le", "les", "l", "au", "aux", "en", "par", "pour", "sur", "a", "un", "une", "dans"]);

const sansAccent = (texte: string) => texte.normalize("NFD").replace(/\p{M}/gu, "");

/**
 * Sigle d'un nom de structure : « Direction de la Stratégie et de l'Expertise » → DSE.
 * Un nom d'un seul mot reste tel quel ; une précision entre parenthèses est gardée : « Direction des Affaires Juridiques (DGPE) » → DAJ (DGPE).
 */
export function sigle(libelle: string): string {
  const texte = libelle.trim();
  const precision = /^(.*?)\s*\(([^)]*)\)$/.exec(texte);
  if (precision?.[1]) return `${sigle(precision[1])} (${precision[2]})`;
  const mots = texte.split(/[\s'’]+/).filter((mot) => /\p{L}/u.test(mot) && !MOTS_VIDES.has(sansAccent(mot).toLowerCase()));
  if (mots.length <= 1) return texte;
  return mots.map((mot) => sansAccent(mot.replace(/^[^\p{L}\d]+/u, "")).charAt(0).toUpperCase()).join("");
}

/** Longueur au-delà de laquelle un nom est abrégé : « Cabinet » ou « DAAF » se lisent en entier. */
const LONGUEUR_COURTE = 14;

/** Le nom d'une structure tel qu'on l'écrit sur un graphique, où la place manque : abrégé en sigle quand il est long. */
export function nomCourt(libelle: string): string {
  return libelle.length <= LONGUEUR_COURTE ? libelle : sigle(libelle);
}
