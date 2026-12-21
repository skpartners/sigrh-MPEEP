import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";
import { Icone } from "./Icone";

export type ElementSousMenu = { to: string; libelle: string; icone: string; end?: boolean; actif: boolean; autorise: boolean };

const DELAI_FERMETURE = 180; // ms : laisse le temps de passer de la ligne à la fenêtre sans la voir se fermer
const LARGEUR_ETROITE = 640; // en dessous, pas de place à droite du menu : les éléments se déplient sous la ligne

/**
 * Une rubrique du menu latéral qui porte plusieurs pages (par exemple « Formation » ou « Recrutement ») : au survol de sa
 * ligne, une fenêtre s'ouvre à droite du menu avec les pages. Au clavier : Entrée, Espace ou flèche droite l'ouvrent, Échap
 * la ferme. Au toucher, un appui l'ouvre. Sur écran étroit, la liste se déplie sous la ligne.
 */
export function SousMenuSurvol({ titre, icone, elements, reduit, classeLigne, actif, rang = 0, onOuvert }: {
  /** Prévient le menu latéral qu'une fenêtre est ouverte (il reste déplié). */
  onOuvert?: (ouvert: boolean) => void;
  /** Rang dans le menu : échelonne l'apparition. */
  rang?: number;
  titre: string;
  icone: string;
  elements: ElementSousMenu[];
  reduit: boolean;
  /** Classes de la ligne (mêmes que les autres entrées du menu latéral). */
  classeLigne: string;
  /** L'une des pages du groupe est celle qui est ouverte. */
  actif: boolean;
}) {
  const { pathname, hash } = useLocation();
  const [ouvert, setOuvert] = useState(false);
  const [parClavier, setParClavier] = useState(false);
  const [position, setPosition] = useState({ left: 0, top: 0 });
  const [etroit, setEtroit] = useState(() => typeof window !== "undefined" && window.innerWidth < LARGEUR_ETROITE);
  const ligne = useRef<HTMLButtonElement>(null);
  const fenetre = useRef<HTMLDivElement>(null);
  const minuterie = useRef<number | undefined>(undefined);

  const mesurer = useCallback(() => {
    const bouton = ligne.current;
    if (!bouton) return;
    const rect = bouton.getBoundingClientRect();
    // À droite du menu latéral (qui peut s'élargir au survol), pas à droite de la ligne seule.
    const menu = bouton.closest("#app-sidebar");
    const bord = menu ? menu.getBoundingClientRect().right : rect.right;
    setPosition({ left: bord + 6, top: rect.top });
  }, []);

  const ouvrir = useCallback(() => {
    window.clearTimeout(minuterie.current);
    mesurer();
    setOuvert(true);
  }, [mesurer]);
  const fermerPlusTard = useCallback(() => {
    window.clearTimeout(minuterie.current);
    minuterie.current = window.setTimeout(() => setOuvert(false), DELAI_FERMETURE);
  }, []);

  useEffect(() => {
    const surveiller = () => setEtroit(window.innerWidth < LARGEUR_ETROITE);
    window.addEventListener("resize", surveiller);
    return () => window.removeEventListener("resize", surveiller);
  }, []);

  useEffect(() => () => window.clearTimeout(minuterie.current), []);
  useEffect(() => {
    onOuvert?.(ouvert);
    return () => onOuvert?.(false);
  }, [ouvert, onOuvert]);
  useEffect(() => setOuvert(false), [pathname, hash]);

  // Le menu latéral s'élargit au survol (300 ms) : on remesure la position une fois l'animation finie.
  useEffect(() => {
    if (!ouvert || etroit) return;
    const reprise = window.setTimeout(mesurer, 340);
    return () => window.clearTimeout(reprise);
  }, [ouvert, etroit, mesurer]);

  // La fenêtre reste dans l'écran, même près du bas.
  useLayoutEffect(() => {
    if (!ouvert || etroit || !fenetre.current) return;
    const haut = fenetre.current.offsetHeight;
    const maxi = window.innerHeight - haut - 8;
    if (position.top > maxi) setPosition((courante) => ({ ...courante, top: Math.max(8, maxi) }));
  }, [ouvert, etroit, position.top]);

  useEffect(() => {
    if (!ouvert) return;
    const echap = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOuvert(false);
      ligne.current?.focus();
    };
    const dehors = (event: PointerEvent) => {
      if (!(event.target instanceof Node)) return;
      if (ligne.current?.contains(event.target) || fenetre.current?.contains(event.target)) return;
      setOuvert(false);
    };
    document.addEventListener("keydown", echap);
    document.addEventListener("pointerdown", dehors);
    return () => {
      document.removeEventListener("keydown", echap);
      document.removeEventListener("pointerdown", dehors);
    };
  }, [ouvert]);

  const liste = elements.map((element, rang) => {
    const classe = `sous-menu-element flex min-h-10 items-center gap-3 rounded-lg px-3 py-2 text-left font-label-md text-label-md transition-all duration-200 ${
      !element.autorise ? "cursor-not-allowed text-error" : element.actif ? "bg-primary/10 font-semibold text-primary" : "text-on-surface hover:bg-primary/10 hover:text-primary"
    }`;
    const contenu = (
      <>
        <Icone nom={element.icone} className="sous-menu-icone shrink-0 text-lg" />
        <span className="leading-snug">{element.libelle}</span>
      </>
    );
    return element.autorise ? (
      <Link
        key={element.to}
        style={{ "--i": rang } as CSSProperties}
        to={element.to}
        role="menuitem"
        aria-current={element.actif ? "page" : undefined}
        autoFocus={parClavier && rang === 0}
        onClick={() => setOuvert(false)}
        className={classe}
      >
        {contenu}
      </Link>
    ) : (
      <span key={element.to} style={{ "--i": rang } as CSSProperties} role="menuitem" aria-disabled="true" title="Hors de votre habilitation" className={classe}>
        {contenu}
      </span>
    );
  });

  return (
    <div onMouseEnter={etroit ? undefined : ouvrir} onMouseLeave={etroit ? undefined : fermerPlusTard}>
      <button
        ref={ligne}
        type="button"
        aria-haspopup="menu"
        aria-expanded={ouvert}
        title={reduit ? titre : undefined}
        onClick={() => {
          setParClavier(false);
          if (ouvert) setOuvert(false);
          else ouvrir();
        }}
        onKeyDown={(event) => {
          if (event.key === "ArrowRight" || event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            setParClavier(true);
            ouvrir();
          }
        }}
        className={`${classeLigne} nav-item-in w-full text-left ${actif ? "" : ouvert ? "sous-menu-ouvert" : ""}`}
        style={{ "--i": rang } as CSSProperties}
      >
        <Icone nom={icone} className="shrink-0 text-lg" />
        <span className={reduit ? "sr-only" : "leading-snug"}>{titre}</span>
        {reduit ? null : <Icone nom={etroit ? "expand_more" : "chevron_right"} className={`ml-auto shrink-0 text-base transition-transform duration-300 ${ouvert ? (etroit ? "rotate-180" : "translate-x-1") : ""}`} />}
      </button>
      {ouvert && etroit && !reduit ? (
        <div role="menu" aria-label={titre} className="sous-menu-fenetre mt-1 ml-4 space-y-0.5 rounded-xl bg-white/95 p-1.5 shadow-lg">
          {liste}
        </div>
      ) : null}
      {ouvert && !etroit
        ? createPortal(
            <div
              ref={fenetre}
              role="menu"
              aria-label={titre}
              style={{ position: "fixed", left: position.left, top: position.top, zIndex: 60 }}
              onMouseEnter={ouvrir}
              onMouseLeave={fermerPlusTard}
              className="sous-menu-fenetre min-w-[16rem] max-w-[22rem] rounded-xl border-2 border-t-[5px] border-primary bg-white p-1.5 shadow-[0_20px_56px_rgba(70,25,0,0.45)]"
            >
              <span aria-hidden="true" className="absolute -left-[11px] top-3 size-3.5 rotate-45 border-b-2 border-l-2 border-primary bg-white" />
              <p className="px-3 pt-1.5 pb-1 font-label-sm text-label-sm font-bold uppercase tracking-wider text-on-surface-variant">{titre}</p>
              {liste}
            </div>,
            document.body,
          )
        : null}
    </div>
  );
}
