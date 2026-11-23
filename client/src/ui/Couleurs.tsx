import { useEffect, useSyncExternalStore } from "react";

/**
 * Drapeau de la Côte d'Ivoire. L'article 29 de la Constitution nomme les trois bandes
 * sans en fixer la nuance. L'Album des pavillons (SHOM, 2000) donne l'orange Pantone 151 C
 * et le vert Pantone 347 C, soit #FF8200, #FFFFFF et #009A44 à l'écran.
 * Le petit texte vert sur blanc prend #04532A, la même teinte abaissée pour rester lisible.
 */
export type Couleurs = { principale: string; accent: string };

export const ORANGE_MARQUE = "#FF8200";
export const BLANC_DRAPEAU = "#FFFFFF";
export const VERT_MARQUE = "#009A44";
export const VERT_ENCRE = "#04532A";
export const ORANGE_ENCRE = "#B95E00";
export const CREME = "#FAFAF5";

export const COULEURS_DEFAUT: Couleurs = { principale: ORANGE_MARQUE, accent: VERT_MARQUE };

/** Les trois bandes, dans l'ordre du guindant : orange, blanc, vert. */
export const COULEURS_NATIONALES = [ORANGE_MARQUE, BLANC_DRAPEAU, VERT_MARQUE] as const;

const CLE = "sigrh_couleurs";
const HEX = /^#[0-9a-f]{6}$/i;
const ENCRE_CLAIRE = "#FFFFFF";
const ENCRE_SOMBRE = "#1A1C19";
const ENCRE_ORANGE = "#5F2C00";

let courantes: Couleurs = COULEURS_DEFAUT;
const abonnes = new Set<() => void>();

export function couleurValide(valeur: string): boolean {
  return HEX.test(valeur);
}

function rgb(hex: string): [number, number, number] {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function luminance(hex: string): number {
  const [r, g, b] = rgb(hex).map((canal) => {
    const c = canal / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contraste(a: string, b: string): number {
  const [claire, sombre] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (claire + 0.05) / (sombre + 0.05);
}

/** Encre sur un fond. Le blanc ne tient pas sur l'orange vif : l'encre sombre est alors posée. */
export function encreSur(fond: string): string {
  const teinte = fond.toUpperCase();
  if (teinte === VERT_MARQUE && contraste(fond, ENCRE_CLAIRE) >= 3) return ENCRE_CLAIRE;
  return contraste(fond, ENCRE_CLAIRE) >= contraste(fond, ENCRE_SOMBRE) ? ENCRE_CLAIRE : ENCRE_SOMBRE;
}

/** Jetons de l'interface, les mêmes que la feuille de style : la pose au démarrage ne les réécrit pas autrement. */
export function paletteLisible(_couleurs: Couleurs): Record<string, string> {
  return {
    "--color-primary": ORANGE_MARQUE,
    "--color-on-primary": ENCRE_CLAIRE,
    "--color-primary-container": ORANGE_MARQUE,
    "--color-on-primary-container": ENCRE_CLAIRE,
    "--color-inverse-primary": "#FFB068",
    "--color-primary-fixed": "#FFE8D4",
    "--color-primary-fixed-dim": "#FFD7B0",
    "--color-on-primary-fixed": ENCRE_ORANGE,
    "--color-on-primary-fixed-variant": ENCRE_ORANGE,
    "--color-secondary": VERT_MARQUE,
    "--color-on-secondary": ENCRE_SOMBRE,
    "--color-secondary-container": "#C8E8D4",
    "--color-on-secondary-container": VERT_ENCRE,
    "--color-secondary-fixed": "#E5F6EC",
    "--color-secondary-fixed-dim": "#C8E8D4",
    "--color-on-secondary-fixed": VERT_ENCRE,
    "--color-on-secondary-fixed-variant": "#034024",
    "--color-tertiary": ORANGE_ENCRE,
    "--color-on-tertiary": ENCRE_CLAIRE,
    "--color-tertiary-container": "#FFE8D4",
    "--color-on-tertiary-container": ENCRE_ORANGE,
    "--color-tertiary-fixed": "#FFE8D4",
    "--color-tertiary-fixed-dim": "#FFD7B0",
    "--color-on-tertiary-fixed": ENCRE_ORANGE,
    "--color-on-tertiary-fixed-variant": ENCRE_ORANGE,
    "--color-surface": "#FFFFFF",
    "--color-surface-dim": "#E6E1D8",
    "--color-surface-bright": "#FFFFFF",
    "--color-surface-container-lowest": "#FFFFFF",
    "--color-surface-container-low": "#F4F1EC",
    "--color-surface-container": "#F3F1EC",
    "--color-surface-container-high": "#E8E8E3",
    "--color-surface-container-highest": "#E0DDD6",
    "--color-surface-variant": "#F4F1EC",
    "--color-surface-tint": ORANGE_MARQUE,
    "--color-background": CREME,
    "--color-on-surface": ENCRE_SOMBRE,
    "--color-on-surface-variant": "#574235",
    "--color-on-background": ENCRE_SOMBRE,
    "--color-outline": "#8B7263",
    "--color-outline-variant": "#DEC1AF",
    "--color-inverse-surface": "#1F1207",
    "--color-inverse-on-surface": "#F4EFE8",
    "--color-hairline": "#E4D5C8",
    "--color-attention": "#C96A00",
    "--color-succes": VERT_MARQUE,
    "--color-succes-container": "#E5F6EC",
    "--color-info": "#0B5CAD",
    "--color-info-container": "#D6E6F8",
    "--color-error": "#BA1A1A",
    "--color-on-error": ENCRE_CLAIRE,
    "--color-error-container": "#FFDAD6",
    "--color-on-error-container": "#93000A",
    "--on-brand-1": ENCRE_CLAIRE,
    "--on-brand-2": ENCRE_SOMBRE,
    "--brand-1": ORANGE_MARQUE,
    "--brand-2": VERT_MARQUE,
  };
}

export function appliquerCouleurs(_couleurs: Couleurs) {
  const racine = document.documentElement.style;
  for (const [nom, valeur] of Object.entries(paletteLisible(COULEURS_DEFAUT))) racine.setProperty(nom, valeur);
  if (COULEURS_DEFAUT.principale !== courantes.principale || COULEURS_DEFAUT.accent !== courantes.accent) {
    courantes = COULEURS_DEFAUT;
    abonnes.forEach((abonne) => abonne());
  }
}

/** Palette figée, posée avant le premier rendu. Les anciennes couleurs mémorisées ne sont plus relues. */
export function appliquerCouleursMemorisees() {
  appliquerCouleurs(COULEURS_DEFAUT);
}

export function couleursCourantes(): Couleurs {
  return courantes;
}

export function useCouleurs(): Couleurs {
  return useSyncExternalStore(
    (abonne) => {
      abonnes.add(abonne);
      return () => abonnes.delete(abonne);
    },
    () => courantes,
  );
}

/** Pose la palette figée et retire une ancienne couleur mémorisée dans le navigateur. */
export function CouleursApplication() {
  useEffect(() => {
    appliquerCouleurs(COULEURS_DEFAUT);
    try {
      window.localStorage.removeItem(CLE);
    } catch {
      // Stockage indisponible : la palette figée reste celle du premier rendu.
    }
  }, []);
  return null;
}

/** Séries des graphiques : orange et vert du drapeau, puis leurs tons de soutien. */
export function paletteGraphique(_couleurs: Couleurs): string[] {
  return [ORANGE_MARQUE, VERT_MARQUE, ORANGE_ENCRE, "#04532A", "#0B5CAD", "#C96A00", ENCRE_ORANGE];
}
