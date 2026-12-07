import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { SessionUser } from "../api/types";
import { Icone } from "../ui/Icone";
import { AppChrome } from "./AppChrome";
import { destinationModule, menuAutorise, moduleAutorise, NAV, sousMenus, type LienNav } from "./navigation";

/** Tuiles de sous-menus montrées sur une carte : au plus quatre ; au-delà, trois tuiles et une tuile « +N ». */
const TUILES_MAX = 4;

/** Les deux couleurs du drapeau, en alternance d'une carte à l'autre. */
export const ACCENTS = [
  { pastille: "bg-primary/15 text-primary", icone: "text-primary", contour: "hover:border-primary", anneau: "focus-visible:after:ring-primary" },
  { pastille: "bg-succes/15 text-succes", icone: "text-succes", contour: "hover:border-succes", anneau: "focus-visible:after:ring-succes" },
] as const;

export function HubScreen() {
  const rechercheId = useId();
  const champ = useRef<HTMLInputElement>(null);
  const [filtre, setFiltre] = useState("");
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const acces = me.data?.acces;
  const requete = filtre.trim().toLocaleLowerCase("fr");

  const liens = useMemo(
    () =>
      NAV.flatMap((section) => section.liens).filter((lien) => {
        if (lien.horsAccueil) return false;
        if (!requete) return true;
        const enfants = sousMenus(lien).map((enfant) => enfant.libelle).join(" ");
        return `${lien.libelle} ${lien.resume} ${enfants}`.toLocaleLowerCase("fr").includes(requete);
      }),
    [requete],
  );

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        champ.current?.focus();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const grilleRef = useRef<HTMLDivElement>(null);

  // Ajoute hub-card (opaque=0) avant le premier paint : pas de flash.
  useLayoutEffect(() => {
    const container = grilleRef.current;
    if (!container || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const cartes = Array.from(container.children) as HTMLElement[];
    cartes.forEach((el) => el.classList.add("hub-card"));
    return () => {
      cartes.forEach((el) => el.classList.remove("hub-card", "hub-card-in"));
    };
  }, [liens]);

  // IntersectionObserver bidirectionnel : entrée spring, sortie rapide.
  useEffect(() => {
    const container = grilleRef.current;
    if (!container || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const cartes = Array.from(container.children) as HTMLElement[];

    let entrants: HTMLElement[] = [];
    let frame = 0;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const { target, isIntersecting } of entries) {
          const el = target as HTMLElement;
          if (isIntersecting) {
            entrants.push(el);
          } else {
            // Sortie : retire hub-card-in → transition reverse (180ms ease-in)
            el.classList.remove("hub-card-in");
            el.style.removeProperty("--card-delay");
          }
        }
        // Regroupe les entrants en un seul frame pour calculer le stagger.
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(() => {
          entrants
            .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)
            .forEach((el, i) => {
              el.style.setProperty("--card-delay", `${Math.min(i * 65, 260)}ms`);
              el.classList.add("hub-card-in");
            });
          entrants = [];
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -4% 0px" },
    );

    cartes.forEach((el) => observer.observe(el));
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [liens]);

  let indexCarte = 0;

  return (
    <AppChrome>
      <div className="w-full px-4 sm:px-6 lg:px-8 pt-3 pb-1 mx-auto flex-1 flex flex-col gap-4">
        <section>
          {/* En-tête : le même cadre blanc que les pages des modules, avec la recherche à droite du titre. */}
          <div className="relative overflow-hidden rounded-2xl border border-hairline bg-white shadow-sm motion-rise">
            <div className="flex flex-wrap items-center justify-between gap-4 px-5 sm:px-6 py-4 court:py-2.5">
              <div className="flex min-w-0 items-center gap-4">
                <span className="flex h-11 w-11 court:h-9 court:w-9 shrink-0 items-center justify-center rounded-xl bg-primary/15 text-2xl court:text-xl text-primary" aria-hidden="true">
                  <Icone nom="apps" />
                </span>
                <h1 className="titre-entete font-headline-md text-headline-md sm:font-headline-lg sm:text-headline-lg font-bold leading-tight tracking-tight text-on-surface">
                  Menu principal
                </h1>
              </div>
              {/* Barre de recherche */}
              <div className="relative w-full sm:w-80">
                <label htmlFor={rechercheId} className="sr-only">Rechercher un module</label>
                <Icone nom="search" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-on-surface-variant text-xl pointer-events-none" />
                <input
                  ref={champ}
                  id={rechercheId}
                  className="w-full pl-10 pr-16 py-2 rounded-xl bg-surface-container-lowest text-on-surface placeholder:text-on-surface-variant font-body-md text-body-md border border-hairline shadow-sm focus:outline-none focus:ring-2 focus:ring-secondary-container/40 focus:border-secondary-container"
                  placeholder="Rechercher un module…"
                  type="search"
                  value={filtre}
                  onChange={(event) => setFiltre(event.target.value)}
                />
                <kbd className="absolute right-3 top-1/2 -translate-y-1/2 px-1.5 py-0.5 rounded border border-hairline bg-surface-container font-code-num text-label-sm text-on-surface-variant" aria-hidden="true">
                  Ctrl+K
                </kbd>
              </div>
            </div>
            <div className="bande-drapeau [--epaisseur-drapeau:3px]" aria-hidden="true" />
          </div>
        </section>

        {liens.length === 0 ? (
          <p className="font-body-md text-body-md text-on-surface-variant">
            Aucun module ne correspond à « {filtre.trim()} ».
          </p>
        ) : (
          <div ref={grilleRef} data-no-reveal className="flex flex-wrap gap-4">
            {liens.map((lien) => {
              const accent = ACCENTS[indexCarte % ACCENTS.length];
              indexCarte += 1;
              return (
                <CarteModule
                  key={lien.to}
                  lien={lien}
                  accent={accent}
                  autorise={!lien.bientot && Boolean(acces) && moduleAutorise(acces, lien)}
                  vers={destinationModule(acces, lien)}
                  bientot={lien.bientot}
                  acces={acces}
                  className="flex-1 min-w-full md:min-w-[calc((100%-1.25rem)/2)] xl:min-w-[calc((100%-2.5rem)/3)] max-w-full"
                />
              );
            })}
          </div>
        )}
      </div>
    </AppChrome>
  );
}

const TUILE = "flex h-full flex-col items-center gap-1 rounded-lg bg-surface-container-low px-1 py-2 text-center font-label-sm text-label-sm text-on-surface-variant";

/**
 * La carte d'un module : une pastille et le titre, une phrase, les premiers sous-menus en tuiles d'icônes, puis « Ouvrir ».
 * Toute la carte ouvre le module (le titre porte le lien, étendu sur la carte) ; chaque tuile ouvre directement sa page.
 */
export function CarteModule({
  lien,
  accent,
  autorise,
  vers,
  bientot,
  acces,
  className = "",
}: {
  lien: LienNav;
  accent: (typeof ACCENTS)[number];
  autorise: boolean;
  vers: string;
  bientot?: boolean;
  /** Les habilitations de l'agent : seules les rubriques qu'il peut ouvrir sont montrées. Sans elles, toutes le sont. */
  acces?: SessionUser["acces"];
  className?: string;
}) {
  // Une carte ouverte ne montre que ce que l'agent peut ouvrir ; une carte refusée montre tout ce que le module contient, grisé.
  const enfants = sousMenus(lien).filter((enfant) => !autorise || !acces || menuAutorise(acces, enfant.acces));
  const tuiles = enfants.length <= TUILES_MAX ? enfants : enfants.slice(0, TUILES_MAX - 1);
  const reste = enfants.length - tuiles.length;
  const detail = enfants.length > 0 ? `${enfants.length} sous-menu${enfants.length > 1 ? "s" : ""}` : "Accès direct";
  const phrase = lien.accroche ?? lien.resume;
  const titre = "block font-headline-sm text-headline-sm font-bold leading-snug text-on-surface";

  const classe = `group relative flex min-h-44 flex-col rounded-2xl border border-hairline bg-white p-4 shadow-sm transition-[border-color,transform] duration-200 ${
    autorise ? `${accent.contour} hover:z-10 hover:scale-[1.01] motion-reduce:hover:scale-100` : ""
  } ${className}`;

  return (
    <article aria-disabled={autorise ? undefined : true} title={autorise ? undefined : bientot ? "Bientôt disponible" : "Hors de votre habilitation"} className={classe}>
      <div className={`flex flex-1 flex-col gap-3 ${autorise ? "" : "opacity-60"}`}>
        <div className="flex items-center gap-3">
          <span
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-[1.375rem] ${accent.pastille} ${autorise ? "transition-transform duration-300 group-hover:-rotate-3 group-hover:scale-105" : ""}`}
            aria-hidden="true"
          >
            <Icone nom={lien.icone} />
          </span>
          <div className="min-w-0 flex-1">
            {autorise ? (
              <Link to={vers} className={`${titre} lien-etendu after:absolute after:inset-0 after:rounded-2xl focus-visible:outline-none focus-visible:after:ring-2 ${accent.anneau}`}>
                {lien.libelle}
              </Link>
            ) : (
              <span className={titre}>{lien.libelle}</span>
            )}
            <span className="block font-label-sm text-label-sm text-on-surface-variant">{detail}</span>
          </div>
        </div>

        {phrase ? <p className="line-clamp-3 font-body-sm text-body-sm leading-relaxed text-on-surface-variant">{phrase}</p> : null}

        {tuiles.length > 0 ? (
          <ul className="grid grid-cols-4 gap-2">
            {tuiles.map((enfant) => (
              <li key={enfant.to}>
                {autorise ? (
                  <Link to={enfant.to} title={enfant.libelle} className={`${TUILE} relative z-10 transition-colors hover:bg-surface-container hover:text-on-surface`}>
                    <Icone nom={enfant.icone} className={`text-xl ${accent.icone}`} />
                    <span className="line-clamp-2 break-words leading-tight">{enfant.libelle}</span>
                  </Link>
                ) : (
                  <span title={enfant.libelle} className={TUILE}>
                    <Icone nom={enfant.icone} className={`text-xl ${accent.icone}`} />
                    <span className="line-clamp-2 break-words leading-tight">{enfant.libelle}</span>
                  </span>
                )}
              </li>
            ))}
            {reste > 0 ? (
              <li>
                <span title={enfants.slice(tuiles.length).map((enfant) => enfant.libelle).join(", ")} className={TUILE}>
                  <Icone nom="more_horiz" className="text-xl" />
                  <span className="leading-tight">+{reste}</span>
                </span>
              </li>
            ) : null}
          </ul>
        ) : null}
      </div>

      {autorise ? (
        <div className="mt-4 flex items-center justify-between border-t border-hairline pt-2.5 font-label-md text-label-md text-on-surface-variant">
          <span>Ouvrir</span>
          <Icone nom="arrow_forward" className="text-base text-on-surface transition-transform duration-200 group-hover:translate-x-0.5" />
        </div>
      ) : (
        <div className="mt-4">
          <span className={`flex w-full items-center justify-between gap-2 rounded-xl border px-4 py-2.5 font-label-md text-label-md font-semibold ${bientot ? "border-hairline/40 bg-surface-container/50 text-on-surface-variant" : "border-error/40 bg-error-container text-error"}`}>
            <span>{bientot ? "Bientôt disponible" : "Hors de votre habilitation"}</span>
            <Icone nom={bientot ? "construction" : "lock"} className={`shrink-0 text-base ${bientot ? "opacity-50" : ""}`} />
          </span>
        </div>
      )}
    </article>
  );
}
