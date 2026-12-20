import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Icone } from "./Icone";

/**
 * Onglets et filtres trop nombreux pour la largeur  : ceux qui ne tiennent pas sont masqués et un bouton « … »
 * ouvre la liste des autres. L'onglet actif reste toujours visible. Le bouton est posé par-dessus la rangée (position fixe) : on ne
 * touche jamais aux enfants gérés par React, seulement à des attributs `data-*` que app.css exploite.
 */

const RESERVE = 48; // largeur réservée au bouton « … », en px
const ONGLET_TRONQUE_MIN = 90; // place minimale (px) pour qu'un onglet tronqué reste lisible

type Rangee = { liste: HTMLElement; caches: HTMLElement[]; rect: DOMRect };

function libelle(onglet: HTMLElement): string {
  const morceaux = [...onglet.childNodes].map((noeud) => (noeud.textContent ?? "").replace(/\s+/g, " ").trim()).filter(Boolean);
  return morceaux.join(" ") || onglet.getAttribute("aria-label") || "Onglet";
}

function mesurer(): Rangee[] {
  const rangees: Rangee[] = [];
  const listes = document.querySelectorAll<HTMLElement>("main [role=tablist]");
  listes.forEach((liste) => {
    liste.querySelectorAll(":scope > [data-onglet-cache]").forEach((onglet) => onglet.removeAttribute("data-onglet-cache"));
    liste.querySelectorAll<HTMLElement>(":scope > [data-onglet-tronque]").forEach((onglet) => {
      onglet.removeAttribute("data-onglet-tronque");
      onglet.style.removeProperty("--largeur-tronquee");
    });
    liste.removeAttribute("data-debordant");
    const style = getComputedStyle(liste);
    const horizontale = style.flexDirection.startsWith("row") && style.display.endsWith("flex");
    const defile = /auto|scroll/.test(style.overflowX);
    const eligible = horizontale && !defile && liste.getAttribute("aria-orientation") !== "vertical" && !liste.hasAttribute("data-onglets-complets");
    if (!eligible) {
      liste.removeAttribute("data-debordement");
      return;
    }
    liste.setAttribute("data-debordement", ""); // une seule ligne, sans retour ni défilement (voir app.css)
    const onglets = [...liste.children].filter((enfant): enfant is HTMLElement => enfant instanceof HTMLElement && enfant.getAttribute("role") === "tab");
    if (onglets.length < 2 || liste.scrollWidth <= liste.clientWidth + 1) return;

    const intervalle = parseFloat(style.columnGap) || 0;
    const marge = parseFloat(style.paddingLeft) || 0;
    const budget = liste.clientWidth - marge - RESERVE;
    const actif = onglets.find((onglet) => onglet.getAttribute("aria-selected") === "true") ?? onglets[0];
    const garde = new Set<HTMLElement>([actif]);
    let utilise = actif.offsetWidth;
    for (const onglet of onglets) {
      if (garde.has(onglet)) continue;
      const besoin = onglet.offsetWidth + intervalle;
      if (utilise + besoin > budget) break;
      garde.add(onglet);
      utilise += besoin;
    }
    const caches = onglets.filter((onglet) => !garde.has(onglet));
    if (caches.length === 0) return;
    liste.setAttribute("data-debordant", "");
    // La place qui reste après le dernier onglet entier : le suivant y entre tronqué (fondu sur son bord droit) plutôt que de la laisser vide.
    const reste = budget - utilise - intervalle;
    const tronque = reste >= ONGLET_TRONQUE_MIN ? caches[0] : null;
    if (tronque) {
      tronque.setAttribute("data-onglet-tronque", "");
      tronque.style.setProperty("--largeur-tronquee", `${Math.floor(reste)}px`);
    }
    caches.filter((onglet) => onglet !== tronque).forEach((onglet) => onglet.setAttribute("data-onglet-cache", ""));
    rangees.push({ liste, caches, rect: liste.getBoundingClientRect() });
  });
  return rangees;
}

export function OngletsDebordants() {
  const [rangees, setRangees] = useState<Rangee[]>([]);
  const [ouverte, setOuverte] = useState<number | null>(null);

  useEffect(() => {
    let image = 0;
    const planifier = () => {
      cancelAnimationFrame(image);
      image = requestAnimationFrame(() => setRangees(mesurer()));
    };
    // Défilement : seule la position du bouton change, pas la répartition des onglets.
    const repositionner = () => {
      cancelAnimationFrame(image);
      image = requestAnimationFrame(() => setRangees((actuelles) => actuelles.map((rangee) => ({ ...rangee, rect: rangee.liste.getBoundingClientRect() }))));
    };
    planifier();
    // Une image ou un bloc qui finit de charger décale la rangée sans toucher aux onglets : on suit sa position.
    const suivi = window.setInterval(() => {
      setRangees((actuelles) => {
        let change = false;
        const suivantes = actuelles.map((rangee) => {
          const rect = rangee.liste.getBoundingClientRect();
          if (Math.abs(rect.top - rangee.rect.top) < 0.5 && Math.abs(rect.left - rangee.rect.left) < 0.5 && Math.abs(rect.width - rangee.rect.width) < 0.5) return rangee;
          change = true;
          return { ...rangee, rect };
        });
        return change ? suivantes : actuelles;
      });
    }, 300);
    const observateur = new MutationObserver(planifier);
    observateur.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-selected"] });
    window.addEventListener("resize", planifier);
    document.addEventListener("scroll", repositionner, true);
    return () => {
      cancelAnimationFrame(image);
      window.clearInterval(suivi);
      observateur.disconnect();
      window.removeEventListener("resize", planifier);
      document.removeEventListener("scroll", repositionner, true);
    };
  }, []);

  useEffect(() => {
    if (ouverte === null) return;
    const echap = (event: KeyboardEvent) => { if (event.key === "Escape") setOuverte(null); };
    const dehors = (event: PointerEvent) => {
      if (!(event.target instanceof Element) || !event.target.closest("[data-onglets-plus]")) setOuverte(null);
    };
    document.addEventListener("keydown", echap);
    document.addEventListener("pointerdown", dehors);
    return () => {
      document.removeEventListener("keydown", echap);
      document.removeEventListener("pointerdown", dehors);
    };
  }, [ouverte]);

  if (rangees.length === 0) return null;
  const haut = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--haut-entete")) || 0;
  const bas = window.innerHeight - (parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--haut-pied")) || 0);

  return createPortal(
    <>
      {rangees.map((rangee, index) => {
        const { rect } = rangee;
        if (rect.width === 0 || rect.bottom < haut || rect.top > bas) return null; // la rangée défile hors de la zone visible
        const taille = Math.min(40, Math.max(32, rect.height - 6));
        const gauche = rect.right - taille - 4;
        const haute = rect.top + (rect.height - taille) / 2;
        return (
          <div key={index} data-onglets-plus>
            <button
              type="button"
              aria-haspopup="menu"
              aria-expanded={ouverte === index}
              aria-label={`Autres onglets (${rangee.caches.length})`}
              title="Autres onglets"
              onClick={() => setOuverte(ouverte === index ? null : index)}
              style={{ position: "fixed", left: gauche, top: haute, width: taille, height: taille, zIndex: 45 }}
              className="flex items-center justify-center rounded-full text-on-surface hover:bg-surface-container-high focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              <Icone nom="more_horiz" className="text-xl" />
            </button>
            {ouverte === index ? (
              <div
                role="menu"
                aria-label="Autres onglets"
                style={{ position: "fixed", right: Math.max(8, window.innerWidth - rect.right), top: haute + taille + 6, zIndex: 46 }}
                className="flex max-h-[60dvh] min-w-[12rem] max-w-[calc(100vw-1rem)] flex-col overflow-y-auto rounded-2xl border border-hairline/60 bg-white/95 p-1.5 shadow-xl backdrop-blur-2xl"
              >
                {rangee.caches.map((onglet, rang) => (
                  <button
                    key={rang}
                    type="button"
                    role="menuitem"
                    autoFocus={rang === 0}
                    onClick={() => {
                      onglet.click();
                      setOuverte(null);
                    }}
                    className="flex min-h-11 items-center gap-3 rounded-xl px-4 py-2 text-left font-label-md text-label-md text-on-surface hover:bg-surface-container-high"
                  >
                    {/* Même icône que l'onglet (copie de notre propre balisage SVG). */}
                    <span aria-hidden="true" className="flex text-lg text-on-surface-variant" dangerouslySetInnerHTML={{ __html: onglet.querySelector("svg.icone")?.outerHTML ?? "" }} />
                    {libelle(onglet)}
                  </button>
                ))}
              </div>
            ) : null}
          </div>
        );
      })}
    </>,
    document.body,
  );
}
