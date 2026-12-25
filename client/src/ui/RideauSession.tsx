import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, logout, getToken } from "../api/client";
import type { SessionUser } from "../api/types";
import { Icone } from "./Icone";
import { srcArmoiries } from "./Logo";
import { reducedMotion } from "./Motion";
import { jouerSonSession } from "./SonSession";

/** Durées alignées sur le bloc « Rideau de session » de app.css. */
const COUVRIR_MS = 560;
/** Temps laissé au message : l'accueil se lit, le départ est plus bref. */
const MAINTIEN_MS = { in: 2600, out: 1500 } as const;
const LEVER_MS = 640;
/** Filet : une page qui tarde ne doit pas laisser le rideau fermé. */
const ATTENTE_MAX_MS = 5000;

type Sens = "in" | "out";
type Rideau = { sens: Sens; phase: "cover" | "lift"; nom: string; x: string; y: string };
type Actions = {
  /** Suite d'une connexion : le rideau d'accueil couvre l'écran, puis s'ouvre sur le poste. */
  entrer: (chemin: string, options?: { nom?: string; origine?: Element | null }) => void;
  /** Ferme la session derrière le rideau, puis revient à la connexion. */
  sortir: () => Promise<void>;
};

const Contexte = createContext<Actions | null>(null);

/**
 * Connexion qui doit d'abord passer par le changement de mot de passe ou l'adhésion : le rideau d'accueil ne se joue
 * qu'une fois ce parcours terminé, à l'entrée dans l'application. La clé garde le prénom à saluer.
 */
const CLE_ACCUEIL_DIFFERE = "sigrh-rideau-accueil";
export function differerAccueil(nom: string) {
  sessionStorage.setItem(CLE_ACCUEIL_DIFFERE, nom || "\u0000");
}

export function useRideauSession() {
  const actions = useContext(Contexte);
  if (!actions) throw new Error("RideauSessionProvider manquant");
  return actions;
}

const attendre = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

/** La page d'arrivée est affichée : on a quitté (ou rejoint) la connexion, et plus rien ne charge. */
async function arrivee(versConnexion: boolean) {
  const limite = performance.now() + ATTENTE_MAX_MS;
  while (performance.now() < limite) {
    const surConnexion = window.location.pathname.endsWith("/connexion");
    if (surConnexion === versConnexion && document.querySelector("main") && !document.querySelector('[role="status"][aria-busy="true"]')) return;
    await attendre(60);
  }
}

/** Monté au-dessus des routes : le rideau reste en place pendant le changement de page. */
export function RideauSessionProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const client = useQueryClient();
  const [rideau, setRideau] = useState<Rideau | null>(null);
  const enCours = useRef(false);

  const jouer = useCallback(
    async (sens: Sens, chemin: string, nom = "", origine?: Element | null, avant?: () => Promise<void>) => {
      if (enCours.current) return;
      enCours.current = true;
      try {
        const boite = origine?.getBoundingClientRect();
        setRideau({
          sens,
          phase: "cover",
          nom,
          x: boite ? `${boite.left + boite.width / 2}px` : "50%",
          y: boite ? `${boite.top + boite.height / 2}px` : "50%",
        });
        jouerSonSession(sens);
        await attendre(reducedMotion() ? 200 : COUVRIR_MS);
        await avant?.();
        if (!window.location.pathname.endsWith(chemin)) navigate(chemin, { replace: sens === "out" });
        await Promise.all([arrivee(sens === "out"), attendre(MAINTIEN_MS[sens])]);
        setRideau((courant) => courant && { ...courant, phase: "lift" });
        await attendre(reducedMotion() ? 200 : LEVER_MS);
      } finally {
        setRideau(null);
        enCours.current = false;
      }
    },
    [navigate],
  );

  const actions = useMemo<Actions>(
    () => ({
      entrer: (chemin, options) => void jouer("in", chemin, options?.nom, options?.origine),
      sortir: () =>
        jouer("out", "/connexion", "", null, async () => {
          sessionStorage.removeItem(CLE_ACCUEIL_DIFFERE);
          if (getToken()) await logout().catch(() => undefined);
          // Plus rien de la session précédente : le prochain compte connecté repart d'un cache vide.
          client.clear();
        }),
    }),
    [jouer, client],
  );

  // Parcours d'entrée terminé : l'accueil se joue à l'arrivée dans l'application.
  const gardee = sessionStorage.getItem(CLE_ACCUEIL_DIFFERE) !== null && Boolean(getToken());
  const moi = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity, enabled: gardee });
  const parcoursFait = Boolean(moi.data) && moi.data?.adhesion_complete !== false && !moi.data?.mot_de_passe_a_changer;
  useEffect(() => {
    const garde = sessionStorage.getItem(CLE_ACCUEIL_DIFFERE);
    if (garde === null || !getToken() || !parcoursFait) return;
    if (!pathname.startsWith("/app") || pathname === "/app/adhesion") return;
    sessionStorage.removeItem(CLE_ACCUEIL_DIFFERE);
    void jouer("in", pathname, garde === "\u0000" ? "" : garde);
  }, [pathname, jouer, parcoursFait]);

  return (
    <Contexte.Provider value={actions}>
      {children}
      {rideau ? <VueRideau {...rideau} /> : null}
    </Contexte.Provider>
  );
}

function VueRideau({ sens, phase, nom, x, y }: Rideau) {
  const titre = sens === "out" ? "Vous êtes déconnecté" : nom ? `Bienvenue, ${nom}` : "Bienvenue";
  return (
    <div className="rideau" data-kind={sens} data-phase={phase} style={{ "--cx": x, "--cy": y } as CSSProperties} role="status">
      <div className="rideau__scene">
        <span className="rideau__badge" aria-hidden="true">
          <i />
          <i />
          <svg viewBox="0 0 120 120">
            <circle cx="60" cy="60" r="57" />
            <circle cx="60" cy="60" r="57" pathLength={1} />
          </svg>
          <span className="rideau__logo">
            <img src={srcArmoiries()} alt="" onError={(e) => (e.currentTarget.style.display = "none")} />
            <Icone nom={sens === "in" ? "lock_open" : "lock"} className="rideau__cadenas" />
          </span>
        </span>
        <strong>{titre}</strong>
        <p>{sens === "out" ? "Votre session a été fermée sur cet appareil." : "Connexion sécurisée établie."}</p>
      </div>
    </div>
  );
}

/** Grain d'encre du tampon de visa (Tampon.ts), posé une fois. */
export function GrainEncre() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true" focusable="false">
      <filter id="tampon-encre">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7" result="noise" />
        <feDisplacementMap in="SourceGraphic" in2="noise" scale="2.2" xChannelSelector="R" yChannelSelector="G" result="rough" />
        <feComponentTransfer in="noise" result="holes">
          <feFuncA type="discrete" tableValues="1 1 1 0.55 1 1 1 1" />
        </feComponentTransfer>
        <feComposite in="rough" in2="holes" operator="in" />
      </filter>
    </svg>
  );
}
