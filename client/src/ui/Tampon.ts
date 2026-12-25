/**
 * Tampon de visa : à chaque validation formelle (visa, signature, décision, clôture), un tampon s'imprime à
 * l'encre au centre de l'écran, puis s'efface. Purement visuel : rien n'est enregistré. Désactivé si
 * l'utilisateur réduit les animations. Le filtre d'encre (`#tampon-encre`) est posé une fois par <GrainEncre />.
 */
export type TonTampon = "green" | "ink" | "red";

export function tamponner(libelle: string, detail?: string, ton: TonTampon = "green") {
  if (typeof document === "undefined") return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const calque = document.createElement("div");
  calque.className = "ux-stamp";
  calque.dataset.tone = ton;
  calque.setAttribute("aria-hidden", "true");
  const sceau = document.createElement("div");
  sceau.className = "ux-stamp__seal";
  const texte = document.createElement("strong");
  texte.textContent = libelle;
  sceau.appendChild(texte);
  const meta = document.createElement("span");
  meta.textContent = detail ?? new Date().toLocaleDateString("fr-FR");
  sceau.appendChild(meta);
  calque.appendChild(sceau);
  document.body.appendChild(calque);
  window.setTimeout(() => calque.remove(), 1900);
}

/** Exécute l'action, puis imprime le tampon si elle réussit (l'erreur suit son cours habituel). */
export async function avecTampon<T>(action: Promise<T>, libelle: string | ((resultat: T) => string), detail?: string): Promise<T> {
  const resultat = await action;
  tamponner(typeof libelle === "function" ? libelle(resultat) : libelle, detail);
  return resultat;
}
