import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Fragment, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, logout, mediaUrl } from "../api/client";
import type { SessionUser } from "../api/types";
import { EditeurConnexion } from "../ui/EditeurConnexion";
import { EditeurMotDePasse } from "../ui/EditeurMotDePasse";
import { EditeurSignature } from "../ui/EditeurSignature";
import { Portrait } from "../ui/PhotoProfil";
import { useFeedback } from "../ui/Feedback";
import { useHauteurFixe } from "../ui/HauteurFixe";
import { PageMotion } from "../ui/Motion";
import { useIntervalle } from "../ui/TempsReel";
import { CommunicationBouton } from "./CommunicationBouton";
import { MessagerieBouton } from "./Messagerie";
import { NotificationBell } from "./NotificationBell";
import { IndicateurConnexion } from "../hors-ligne/IndicateurConnexion";
import { PageIndisponible } from "../hors-ligne/PageIndisponible";
import { Icone } from "../ui/Icone";
import { SousMenuSurvol } from "../ui/SousMenuSurvol";
import { IndicateurTaches } from "../ui/IndicateurTaches";
import { destinationModule, lienActif, libellePage, menuAutorise, menuCourant, moduleAutorise, NAV, pageHorsHabilitation, repliHabilitation, ICONES_SOUS_RUBRIQUE, SOUS_RUBRIQUES_A_VENIR, sousMenus, type LienNav } from "./navigation";
import { MarqueSigrh } from "../ui/MarqueSigrh";

// Même palier que lg: de Tailwind (63,5 rem, voir @theme dans app.css) : il suit la taille de police du navigateur, et le zoom
// réduit déjà la largeur utile en px CSS.
const ECRAN_LARGE = "(width >= 63.5rem)";

function ecranLarge(): boolean {
  return window.matchMedia(ECRAN_LARGE).matches;
}

function initiales(user: SessionUser | undefined): string {
  if (!user) return "";
  return `${user.prenoms.charAt(0)}${user.nom.charAt(0)}`.toUpperCase();
}

const MOTS_VIDES = new Set(["de", "des", "du", "d", "et", "la", "le", "les", "l", "au", "aux", "en", "par", "pour", "sur", "a", "un", "une", "dans"]);

/** « Directeur des Ressources Humaines » → DRH. Un seul mot reste tel quel. */
function sigleFonction(fonction: string): string {
  const mots = fonction
    .split(/[\s'’]+/)
    .map((mot) => mot.trim())
    .filter((mot) => mot && !MOTS_VIDES.has(mot.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")));
  if (mots.length <= 1) return fonction;
  return mots.map((mot) => mot.normalize("NFD").replace(/\p{M}/gu, "").charAt(0).toUpperCase()).join("");
}

function BandeauSondage() {
  const sondage = useQuery({
    queryKey: ["sondage-courant"],
    queryFn: () => api<{ ouverte: boolean; ma_reponse: string; question: string } | null>("/api/v1/sondage/"),
  });
  if (!sondage.data?.ouverte || sondage.data.ma_reponse) return null;
  return (
    <Link to="/app/sondage" className="mx-4 mt-4 sm:mx-6 lg:mx-8 flex items-center gap-3 rounded-lg border border-primary/30 bg-primary-fixed/40 px-4 py-3 text-on-surface hover:bg-primary-fixed/70">
      <Icone nom="poll" className="text-primary" />
      <span>
        <span className="block font-label-md text-label-md font-bold">Sondage ouvert à l'ensemble des agents</span>
        <span className="block font-body-sm text-body-sm text-on-surface-variant">{sondage.data.question}</span>
      </span>
    </Link>
  );
}

/** `sansSidebar` : page qui occupe toute la largeur, sans menu latéral (le profil agent).
 *  `actions` : boutons affichés dans le bandeau de titre, à droite. */
export function AppChrome({ children, sansSidebar = false, actions }: { children: ReactNode; sansSidebar?: boolean; actions?: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [pointe, setPointe] = useState(false);
  const [epingle, setEpingle] = useState(false); // déplié au toucher : sans souris, il n'y a pas de survol pour révéler les libellés
  const [focusDedans, setFocusDedans] = useState(false);
  const [large, setLarge] = useState(ecranLarge);
  /** Sous-rubriques du menu en accordéon : celle de la page ouverte l'est par défaut ; un clic bascule les autres. */
  const [bascules, setBascules] = useState<Record<string, boolean>>({});
  const { pathname, hash } = useLocation();
  const feedback = useFeedback();
  const intervalle = useIntervalle(4_000);
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<SessionUser>("/api/v1/me/"),
    staleTime: Infinity,
    refetchInterval: intervalle,
    refetchIntervalInBackground: true,
  });
  const accesConnu = useRef<SessionUser["acces"] | undefined>(undefined);
  const enteteRef = useRef<HTMLElement>(null);
  const piedRef = useRef<HTMLElement>(null);
  useHauteurFixe(enteteRef, "--haut-entete");
  useHauteurFixe(piedRef, "--haut-pied");
  const courant = menuCourant(pathname, hash);
  const tousLesEnfants = courant ? sousMenus(courant) : [];
  // Menu à rubriques groupées (GRH) : le sidebar ne montre que le groupe de la page courante ;
  // sur l'accueil du menu, ce sont les cartes qui servent de navigation.
  const aGroupes = tousLesEnfants.some((enfant) => enfant.groupe);
  const groupeCourant = tousLesEnfants.find((enfant) => lienActif(enfant.to, enfant.end, pathname, hash))?.groupe;
  const enfants = aGroupes ? tousLesEnfants.filter((enfant) => !enfant.groupe || enfant.groupe === groupeCourant) : tousLesEnfants;
  const sousGroupeCourant = enfants.find((enfant) => lienActif(enfant.to, enfant.end, pathname, hash))?.sousGroupe;
  const sousGroupeOuvert = (nom: string) => bascules[nom] ?? nom === sousGroupeCourant;
  const repli = repliHabilitation(pathname, hash, me.data?.acces);
  const avecSidebar = enfants.length > 0 && !sansSidebar && !(aGroupes && !groupeCourant);
  const deplie = pointe || focusDedans || epingle;
  const reduit = avecSidebar && large && !deplie;

  useEffect(() => setEpingle(false), [pathname, hash]);
  useEffect(() => {
    if (!epingle) return;
    const dehors = (event: PointerEvent) => {
      if (!(event.target instanceof Element) || !event.target.closest("#app-sidebar")) setEpingle(false);
    };
    document.addEventListener("pointerdown", dehors);
    return () => document.removeEventListener("pointerdown", dehors);
  }, [epingle]);

  useEffect(() => {
    const media = window.matchMedia(ECRAN_LARGE);
    const suivre = () => setLarge(media.matches);
    media.addEventListener("change", suivre);
    return () => media.removeEventListener("change", suivre);
  }, []);

  function basculerMenu() {
    setMenuOpen((ouvert) => !ouvert);
  }

  // Le tiroir se referme à chaque navigation et à la touche Échap.
  useEffect(() => setMenuOpen(false), [pathname]);
  useEffect(() => {
    const avant = accesConnu.current;
    const apres = me.data?.acces;
    accesConnu.current = apres;
    if (!avant || !apres) return;
    if (!pageHorsHabilitation(pathname, hash, apres) || pageHorsHabilitation(pathname, hash, avant)) return;
    const libelle = libellePage(pathname, hash);
    feedback.toast(
      "Accès retiré",
      libelle ? `L'accès à « ${libelle} » vient de vous être retiré.` : "L'accès à cette page vient de vous être retiré.",
      "info",
    );
  }, [me.data?.acces, pathname, hash, feedback]);
  useEffect(() => {
    if (!menuOpen) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMenuOpen(false);
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  return (
    <div className="min-h-dvh bg-transparent font-body-md text-body-md text-on-surface antialiased">
      {/* Fond photo du siège — persiste sur toutes les pages applicatives */}
      <img
        src={`${import.meta.env.BASE_URL}DGPE%20siege.jpg`}
        alt=""
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10 h-dvh w-full object-cover object-center"
      />
      <a href="#contenu" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60] focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:font-label-md focus:text-on-primary">Aller au contenu</a>
      <header ref={enteteRef} className="fixed top-0 left-0 right-0 z-50 bg-white/80 backdrop-blur-2xl border-b border-hairline/60 shadow-[0_1px_20px_color-mix(in_oklab,var(--color-primary)_10%,transparent)] pt-[env(safe-area-inset-top)]">
        <div className="barre-app h-14 sm:h-16 court:h-14 px-2 sm:px-6 flex items-center justify-between gap-1 sm:gap-3">
          <div className="flex items-center gap-1 sm:gap-3 min-w-0 overflow-hidden">
            {avecSidebar && !large ? (
              <button
                type="button"
                className="p-2 -ml-1 rounded text-on-surface-variant hover:bg-surface-container-high"
                aria-label={menuOpen ? "Fermer le menu" : "Ouvrir le menu"}
                aria-expanded={menuOpen}
                aria-controls="app-sidebar"
                onClick={basculerMenu}
              >
                <Icone nom={menuOpen ? "menu_open" : "menu"} className="text-2xl" />
              </button>
            ) : null}
            <Link to="/app" title="SIGRH" aria-label="Menu principal" className="flex max-[22rem]:hidden items-center min-w-0 rounded">
              <MarqueSigrh compact sansNom={avecSidebar && !large} />
            </Link>
          </div>
          <div className="outils flex items-center gap-0.5 sm:gap-2 shrink-0" role="toolbar" aria-label="Outils de l'application">
            {menuAutorise(me.data?.acces, { module: "Statistiques & RBAC", fonction: "Communication" }) ? <CommunicationBouton /> : null}
            <IndicateurConnexion />
            <IndicateurTaches />
            <MessagerieBouton />
            <NotificationBell />
            <Link
              to="/app/aide"
              aria-label="Aide"
              aria-current={pathname === "/app/aide" ? "page" : undefined}
              title="Aide"
              className={`hidden sm:inline-flex items-center justify-center p-2 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary hover:bg-surface-container-high ${pathname === "/app/aide" ? "bg-surface-container-high text-on-surface" : "text-on-surface-variant hover:text-on-surface"}`}
            >
              <Icone nom="help" className="text-xl" />
            </Link>
            <span className="mx-1 hidden h-6 w-px bg-hairline sm:block" aria-hidden="true" />
            <ProfileMenu user={me.data} />
          </div>
        </div>
        {/* Filet du drapeau, fixe : le vert reste toujours visible. */}
        <div className="bande-drapeau absolute bottom-0 left-0 right-0 [--epaisseur-drapeau:3px]" aria-hidden="true" />
      </header>

      {avecSidebar && menuOpen ? (
        <div className="motion-overlay fixed inset-0 z-30 bg-inverse-surface/30 lg:hidden" aria-hidden="true" onClick={() => setMenuOpen(false)} />
      ) : null}
      {avecSidebar && courant ? (
        <aside
          id="app-sidebar"
          inert={!large && !menuOpen}
          onMouseEnter={() => setPointe(true)}
          onMouseLeave={() => setPointe(false)}
          onFocus={() => setFocusDedans(true)}
          onBlur={(event) => {
            if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setFocusDedans(false);
          }}
          className={`nav-cacao fixed left-0 top-0 h-full z-40 flex flex-col pt-[calc(var(--haut-entete)+1rem)] pb-[calc(var(--haut-pied)+1rem)] border-r overflow-x-hidden overflow-y-auto transition-[width,transform] duration-300 ease-out w-72 ${menuOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"} lg:translate-x-0 ${deplie ? "lg:w-72 lg:shadow-xl" : "lg:w-16 lg:shadow-none"}`}
        >
          <nav className={`flex-1 space-y-1 font-body-sm text-body-sm ${reduit ? "px-2" : "px-3"}`} aria-label={courant.libelle}>
            {large ? (
              <button
                type="button"
                aria-expanded={epingle}
                aria-controls="app-sidebar"
                aria-label={epingle ? "Replier le menu" : "Déplier le menu"}
                title={epingle ? "Replier le menu" : "Déplier le menu"}
                onClick={() => setEpingle((ouvert) => !ouvert)}
                className={`mb-1 flex items-center rounded text-on-primary hover:bg-white/15 [@media(hover:hover)]:hidden ${reduit ? "w-full justify-center px-2 py-2" : "w-full gap-3 px-3 py-2"}`}
              >
                <Icone nom={epingle ? "menu_open" : "menu"} className="text-lg shrink-0" />
                <span className={reduit ? "sr-only" : "font-label-md text-label-md font-semibold"}>{epingle ? "Replier" : "Déplier"}</span>
              </button>
            ) : null}
            <Link
              to="/app"
              title={reduit ? "Accueil" : undefined}
              className={`mb-2 flex items-center rounded text-on-primary hover:bg-white/15 ${reduit ? "justify-center px-2 py-2" : "gap-3 px-3 py-2"}`}
            >
              <Icone nom="home" className="text-lg shrink-0" />
              <span className={reduit ? "sr-only" : "font-label-md text-label-md font-semibold"}>Accueil</span>
            </Link>
            <p className={reduit ? "sr-only" : "px-3 pt-2 pb-2 font-label-sm text-label-sm text-on-primary uppercase tracking-wider font-bold"}>
              {courant.libelle}
            </p>
            {enfants.map((enfant, rang) => {
              // Un sous-groupe qui ne porte qu'une entrée n'a pas besoin d'accordéon : l'entrée s'affiche seule.
              const entreesDuGroupe = enfant.sousGroupe ? new Set(enfants.filter((autre) => autre.sousGroupe === enfant.sousGroupe).map((autre) => autre.sousRubrique ?? autre.to)).size : 0;
              const groupeSeul = entreesDuGroupe === 1;
              const intertitre = enfant.groupe && enfant.groupe !== enfants[rang - 1]?.groupe ? enfant.groupe : null;
              const autorise = menuAutorise(me.data?.acces, enfant.acces);
              const actif = autorise && lienActif(enfant.to, enfant.end, pathname, hash);
              const classe = `nav-lien relative flex items-center rounded-lg transition-all duration-200 ${reduit ? "justify-center px-2 py-2" : "gap-3 px-3 py-2"} ${!autorise ? "text-error cursor-not-allowed" : actif ? "bg-background text-primary font-semibold shadow-sm" : "text-on-primary hover:bg-white/15"}`;
              const contenu = (
                <>
                  {actif && !reduit && (
                    <span
                      className="nav-active-bar absolute left-0 top-1 bottom-1 w-0.5 bg-secondary rounded-r"
                      aria-hidden="true"
                    />
                  )}
                  <Icone nom={enfant.icone} className="text-lg shrink-0" />
                  <span className={reduit ? "sr-only" : "leading-snug"}>{enfant.libelle}</span>
                </>
              );
              const sousTitre = enfant.sousGroupe && !groupeSeul && (intertitre || enfant.sousGroupe !== enfants[rang - 1]?.sousGroupe) ? enfant.sousGroupe : null;
              const replie = Boolean(enfant.sousGroupe) && !groupeSeul && !reduit && !sousGroupeOuvert(enfant.sousGroupe as string);
              const avenir = sousTitre ? SOUS_RUBRIQUES_A_VENIR[sousTitre] ?? [] : [];
              const titre = intertitre || sousTitre ? (<>
                {intertitre ? (
                reduit
                  ? <hr key={`groupe-${enfant.to}`} className="my-2 border-white/15" aria-hidden="true" />
                  : <p key={`groupe-${enfant.to}`} className="px-3 pt-4 pb-1 font-label-sm text-label-sm text-on-primary uppercase tracking-wider font-bold">{intertitre}</p>
                ) : null}
                {!reduit ? avenir.map((nom) => (
                  <Fragment key={`avenir-${nom}`}>
                    <button
                      type="button"
                      aria-expanded={sousGroupeOuvert(nom)}
                      onClick={() => setBascules((actuel) => ({ ...actuel, [nom]: !sousGroupeOuvert(nom) }))}
                      className="flex w-full items-center justify-between rounded px-3 pt-3 pb-1 text-left font-label-sm text-label-sm text-on-primary/80 uppercase tracking-wide font-semibold hover:text-on-primary"
                    >
                      {nom}
                      <Icone nom="expand_more" className={`text-base transition-transform duration-300 ${sousGroupeOuvert(nom) ? "rotate-180" : ""}`} />
                    </button>
                    {sousGroupeOuvert(nom) ? <p className="px-3 py-1.5 font-label-sm text-label-sm text-on-primary/70">Bientôt disponible</p> : null}
                  </Fragment>
                )) : null}
                {sousTitre && !reduit ? (
                  <button
                    key={`sous-${enfant.to}`}
                    type="button"
                    aria-expanded={sousGroupeOuvert(sousTitre)}
                    onClick={() => setBascules((actuel) => ({ ...actuel, [sousTitre]: !sousGroupeOuvert(sousTitre) }))}
                    className="flex w-full items-center justify-between rounded px-3 pt-3 pb-1 text-left font-label-sm text-label-sm text-on-primary/80 uppercase tracking-wide font-semibold hover:text-on-primary"
                  >
                    {sousTitre}
                    <Icone nom="expand_more" className={`text-base transition-transform duration-300 ${sousGroupeOuvert(sousTitre) ? "rotate-180" : ""}`} />
                  </button>
                ) : null}
              </>) : null;
              if (replie) return titre ? <Fragment key={enfant.to}>{titre}</Fragment> : null;
              if (enfant.sousRubrique) {
                // Rubrique à plusieurs pages (Formation, Recrutement) : une seule ligne, les pages s'ouvrent au survol.
                const precedent = enfants[rang - 1];
                if (precedent?.sousRubrique === enfant.sousRubrique && precedent.sousGroupe === enfant.sousGroupe) return null;
                const membres: typeof enfants = [];
                for (let i = rang; i < enfants.length && enfants[i].sousRubrique === enfant.sousRubrique && enfants[i].sousGroupe === enfant.sousGroupe; i++) membres.push(enfants[i]);
                const elements = membres.map((membre) => ({
                  to: membre.to,
                  libelle: membre.libelle,
                  icone: membre.icone,
                  end: membre.end,
                  autorise: menuAutorise(me.data?.acces, membre.acces),
                  actif: lienActif(membre.to, membre.end, pathname, hash),
                }));
                const groupeAutorise = elements.some((element) => element.autorise);
                const groupeActif = elements.some((element) => element.autorise && element.actif);
                const classeGroupe = `nav-lien relative flex items-center rounded-lg transition-all duration-200 ${reduit ? "justify-center px-2 py-2" : "gap-3 px-3 py-2"} ${!groupeAutorise ? "text-error cursor-not-allowed" : groupeActif ? "bg-background text-primary font-semibold shadow-sm" : "text-on-primary hover:bg-white/15"}`;
                return (
                  <Fragment key={enfant.to}>
                    {titre}
                    {groupeAutorise ? (
                      <SousMenuSurvol
                      rang={rang}
                        titre={enfant.sousRubrique}
                        icone={ICONES_SOUS_RUBRIQUE[enfant.sousRubrique] ?? enfant.icone}
                        elements={elements}
                        reduit={reduit}
                        classeLigne={classeGroupe}
                        actif={groupeActif}
                      />
                    ) : (
                      <span title="Hors de votre habilitation" aria-disabled="true" className={classeGroupe}>
                        <Icone nom={ICONES_SOUS_RUBRIQUE[enfant.sousRubrique] ?? enfant.icone} className="text-lg shrink-0" />
                        <span className={reduit ? "sr-only" : "leading-snug"}>{enfant.sousRubrique}</span>
                      </span>
                    )}
                  </Fragment>
                );
              }
              if (!autorise) {
                return (
                  <Fragment key={enfant.to}>
                    {titre}
                    <span title="Hors de votre habilitation" aria-disabled="true" className={`${classe} nav-item-in`} style={{ "--i": rang } as CSSProperties}>
                      {contenu}
                    </span>
                  </Fragment>
                );
              }
              return (
                <Fragment key={enfant.to}>
                  {titre}
                  <Link to={enfant.to} title={reduit ? enfant.libelle : undefined} aria-current={actif ? "page" : undefined} className={`${classe} nav-item-in`} style={{ "--i": rang } as CSSProperties}>
                    {contenu}
                  </Link>
                </Fragment>
              );
            })}
          </nav>
        </aside>
      ) : null}

      <div className={`zone-defilement ${avecSidebar ? "lg:pl-16" : ""}`}>
        <main id="contenu" tabIndex={-1} className={`outline-none zone-app relative pt-[calc(var(--haut-entete)+0.25rem)] ${pathname === "/app" ? "pb-[calc(var(--haut-pied)+0.75rem)]" : "pb-[calc(var(--haut-pied)+4.5rem)]"} min-h-dvh flex flex-col justify-between ${pathname === "/app" ? "bg-transparent" : "bg-white/20 backdrop-blur-sm"}`}>
          <PageMotion className="flex-1 flex flex-col w-full max-w-[120rem] mx-auto" reveal={true}>
            <BandeauSondage />
            {pathname !== "/app" ? (
              <OngletsModules courant={courant} acces={me.data?.acces} />
            ) : null}
            {pathname !== "/app" ? <HeroBanniere courant={courant} user={me.data} pathname={pathname} hash={hash} actions={actions} /> : null}
            <PageIndisponible />
            {me.isPending ? null : repli ? <Navigate to={repli} replace /> : children}
          </PageMotion>
        </main>
      </div>
      <footer ref={piedRef} className="app-pied fixed tres-court:static bottom-0 inset-x-0 z-50 sm:bg-white/80 sm:backdrop-blur-2xl sm:border-t sm:border-hairline/60 sm:shadow-[0_-1px_16px_color-mix(in_oklab,var(--color-primary)_8%,transparent)] max-sm:px-3 max-sm:pt-1 sm:py-2.5 xl:py-4 court:py-2 sm:px-8">
        {/* Filet du drapeau, fixe (pied de page). */}
        <div className="bande-drapeau absolute top-0 left-0 right-0 [--epaisseur-drapeau:3px] max-sm:hidden" aria-hidden="true" />
        <BarreModulesMobile courant={courant} acces={me.data?.acces} pathname={pathname} />
        <div className="mx-auto hidden max-w-[120rem] flex-col items-center justify-between gap-1 sm:flex sm:flex-row sm:gap-4">
          <p className="font-label-sm text-label-sm text-on-surface-variant text-center sm:text-left sm:whitespace-nowrap">
            © {new Date().getFullYear()} République de Côte d'Ivoire
            <span className="mx-2 opacity-40" aria-hidden="true">·</span>
            <span className="tabular-nums">Version {__VERSION_APPLICATION__}</span>
          </p>
          <nav className="flex items-center justify-center sm:justify-end" aria-label="Informations légales et assistance">
            <ul className="flex items-center justify-center gap-x-1 sm:justify-end sm:whitespace-nowrap">
              {[
                ["/app/aide", "Aide", "Aide"],
                ["/conditions-generales", "Conditions d'utilisation", "Conditions"],
                ["/confidentialite", "Confidentialité", "Confidentialité"],
                ["/protection-des-donnees", "Protection des données", "Données"],
              ].map(([vers, libelle, court], rang) => (
                <li key={vers} className="flex items-center">
                  {rang > 0 ? <span className="text-hairline" aria-hidden="true">|</span> : null}
                  <Link to={vers} className={LIEN_PIED} aria-label={libelle}>
                    {/* Tablette : libellés courts, le pied tient sur une ligne ; le nom complet reste le nom accessible. */}
                    <span className="xl:hidden" aria-hidden="true">{court}</span>
                    <span className="max-xl:hidden" aria-hidden="true">{libelle}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </footer>
    </div>
  );
}

type PositionBarre = { gauche: number; largeur: number };
let dernierePositionBarre: PositionBarre | null = null;
const LIBELLE_COURT: Record<string, string> = { "Service courrier": "Courrier", "Mon espace": "Mon espace" };

/** Téléphone : les modules en barre du bas (icône et libellé court), à la place du pied de page. La pastille glisse d'un module à l'autre. */
function BarreModulesMobile({ courant, acces, pathname }: { courant: LienNav | null; acces: SessionUser["acces"]; pathname: string }) {
  const permis = NAV.flatMap((section) => section.liens).filter((lien) => !lien.horsAccueil && !lien.bientot && moduleAutorise(acces, lien));
  // Seuls les modules auxquels l'utilisateur a droit figurent dans la barre. Au-delà de cinq entrées (Accueil compris), les
  // derniers passent derrière « Plus », qui ouvre une feuille au-dessus de la barre.
  const ENTREES_MAX = 5;
  const trop = permis.length + 1 > ENTREES_MAX;
  const modules = trop ? permis.slice(0, ENTREES_MAX - 2) : permis;
  const autres = trop ? permis.slice(ENTREES_MAX - 2) : [];
  const dansAutres = pathname !== "/app" && autres.some((lien) => lien.to === courant?.to);
  const [plusOuvert, setPlusOuvert] = useState(false);
  useEffect(() => setPlusOuvert(false), [pathname]);
  const barre = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!plusOuvert) return;
    const echap = (event: KeyboardEvent) => { if (event.key === "Escape") setPlusOuvert(false); };
    const dehors = (event: PointerEvent) => { if (!barre.current?.contains(event.target as Node)) setPlusOuvert(false); };
    document.addEventListener("keydown", echap);
    document.addEventListener("pointerdown", dehors);
    return () => {
      document.removeEventListener("keydown", echap);
      document.removeEventListener("pointerdown", dehors);
    };
  }, [plusOuvert]);
  // Chaque écran remonte sa propre coquille : la position précédente est gardée hors du composant, pour que la pastille parte de
  // là où elle était et glisse jusqu'au nouveau module au lieu d'apparaître.
  const [centre, setCentre] = useState<PositionBarre | null>(dernierePositionBarre);
  const actifCle = pathname === "/app" ? "/app" : courant?.to ?? "";

  // Le centre de l'entrée active est mesuré sur la barre : juste à toute largeur, et après une rotation de l'écran.
  useLayoutEffect(() => {
    let image = 0;
    const mesurer = (animer: boolean) => {
      const actif = barre.current?.querySelector<HTMLElement>('[aria-current="page"]');
      const suivant = actif ? { gauche: actif.offsetLeft, largeur: actif.offsetWidth } : null;
      dernierePositionBarre = suivant;
      // Une image d'attente : la position d'avant est peinte, puis la nouvelle déclenche la transition.
      if (animer) image = requestAnimationFrame(() => setCentre(suivant));
      else setCentre(suivant);
    };
    mesurer(true);
    const surRedimension = () => mesurer(false);
    window.addEventListener("resize", surRedimension);
    return () => {
      cancelAnimationFrame(image);
      window.removeEventListener("resize", surRedimension);
    };
  }, [actifCle, modules.length, dansAutres]);

  const entree = "barre-entree relative z-10 flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-full px-1 py-1.5 font-label-sm text-[0.6875rem] leading-tight transition-colors duration-300";
  const icone = (actif: boolean) => `barre-icone flex h-7 w-10 items-center justify-center ${actif ? "barre-icone-active text-on-surface" : "text-on-surface-variant"}`;
  return (
    <nav ref={barre} aria-label="Modules" className="barre-flottante relative flex sm:hidden">
      {centre !== null ? (
        <span
          aria-hidden="true"
          className="barre-pastille pointer-events-none absolute left-0 inset-y-1 rounded-full bg-primary/20"
          style={{ width: centre.largeur, transform: `translateX(${centre.gauche}px)` }}
        />
      ) : null}
      <Link to="/app" aria-current={pathname === "/app" ? "page" : undefined} className={`${entree} ${pathname === "/app" ? "font-bold text-on-surface" : "text-on-surface-variant"}`}>
        <span className={icone(pathname === "/app")}><Icone nom="home" className="text-[1.375rem]" /></span>
        Accueil
      </Link>
      {modules.map((lien) => {
        const actif = pathname !== "/app" && courant?.to === lien.to;
        return (
          <Link key={lien.to} to={destinationModule(acces, lien)} aria-current={actif ? "page" : undefined} className={`${entree} ${actif ? "font-bold text-on-surface" : "text-on-surface-variant"}`}>
            <span className={icone(actif)}><Icone nom={lien.icone} className="text-[1.375rem]" /></span>
            <span className="max-w-full truncate">{LIBELLE_COURT[lien.libelle] ?? lien.libelle}</span>
          </Link>
        );
      })}
      {autres.length > 0 ? (
        <>
          <button
            type="button"
            aria-haspopup="menu"
            aria-expanded={plusOuvert}
            aria-current={dansAutres ? "page" : undefined}
            onClick={() => setPlusOuvert((ouvert) => !ouvert)}
            className={`${entree} ${dansAutres || plusOuvert ? "font-bold text-on-surface" : "text-on-surface-variant"}`}
          >
            <span className={icone(dansAutres)}><Icone nom="more_horiz" className="text-[1.375rem]" /></span>
            Plus
          </button>
          {plusOuvert ? (
            <div role="menu" aria-label="Autres modules" className="barre-plus flex flex-col absolute bottom-full right-0 z-20 mb-2 min-w-[13rem] rounded-3xl border border-hairline/60 bg-white/90 p-1.5 shadow-xl backdrop-blur-2xl">
              {autres.map((lien) => {
                const actif = courant?.to === lien.to;
                return (
                  <Link key={lien.to} role="menuitem" to={destinationModule(acces, lien)} aria-current={actif ? "page" : undefined} className={`flex items-center gap-3 rounded-full px-4 py-2.5 font-label-lg text-label-lg ${actif ? "bg-primary/20 font-bold text-on-surface" : "text-on-surface"}`}>
                    <Icone nom={lien.icone} className="text-[1.375rem]" />
                    {lien.libelle}
                  </Link>
                );
              })}
            </div>
          ) : null}
        </>
      ) : null}
    </nav>
  );
}

/** Barre d'onglets au-dessus de l'entête de page : passer d'un module à l'autre sans repasser par l'accueil. */
function OngletsModules({ courant, acces }: { courant: LienNav | null; acces: SessionUser["acces"] }) {
  const modules = NAV.flatMap((section) => section.liens).filter((lien) => !lien.horsAccueil && !lien.bientot && moduleAutorise(acces, lien));
  const piste = useRef<HTMLDivElement>(null);
  const [repere, setRepere] = useState<{ x: number; l: number } | null>(null);
  const cle = courant?.to ?? "";

  // La pastille glisse sous l'onglet actif ; mesurée sur la piste, donc juste même défilée.
  useLayoutEffect(() => {
    const mesurer = () => {
      const actif = piste.current?.querySelector<HTMLElement>('[aria-current="page"]');
      if (!actif) return setRepere(null);
      setRepere({ x: actif.offsetLeft, l: actif.offsetWidth });
      actif.scrollIntoView({ block: "nearest", inline: "center" });
    };
    mesurer();
    window.addEventListener("resize", mesurer);
    return () => window.removeEventListener("resize", mesurer);
  }, [cle, modules.length]);

  const onglet = "relative z-10 inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl px-3.5 py-2 max-lg:min-h-11 font-label-md text-label-md transition-colors duration-300";
  return (
    <nav aria-label="Modules" className="sticky top-[calc(var(--haut-entete)+0.5rem)] z-30 hidden px-4 sm:block sm:px-6 lg:px-8 mt-4">
      <div className="rounded-2xl border border-hairline bg-white p-1.5">
        <div ref={piste} className="relative flex gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {repere ? (
            <span
              aria-hidden="true"
              className="absolute inset-y-0 left-0 rounded-xl bg-primary shadow-md transition-[transform,width] duration-700 ease-[linear(0,0.027,0.096,0.192,0.303,0.42,0.535,0.643,0.74,0.825,0.895,0.952,0.997,1.029,1.052,1.065,1.072,1.073,1.071,1.065,1.058,1.049,1.041,1.032,1.025,1.018,1.012,1.007,1.003,1,0.997,0.996,0.995,0.995,0.995,0.995,1)] motion-reduce:transition-none"
              style={{ width: repere.l, transform: `translateX(${repere.x}px)` }}
            />
          ) : null}
          <Link to="/app" className={`${onglet} text-primary hover:bg-surface-container-low`}>
            <Icone nom="home" className="text-lg" />
            Accueil
          </Link>
          {modules.map((lien) => {
            const actif = courant?.to === lien.to;
            return (
              <Link
                key={lien.to}
                to={destinationModule(acces, lien)}
                aria-current={actif ? "page" : undefined}
                className={`${onglet} ${actif ? "font-semibold text-on-primary" : "text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface"}`}
              >
                <Icone nom={lien.icone} className="text-lg" />
                {lien.libelle}
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
}

const LIEN_PIED = "rounded px-1.5 py-0.5 sm:px-2 sm:py-1 font-label-sm text-label-sm font-semibold text-on-surface-variant transition-colors hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary";

const PAGES_FIXES: Record<string, { libelle: string; icone: string; resume: string }> = {
  "/app/aide": { libelle: "Aide & documentation", icone: "help", resume: "Guides d'utilisation et explications détaillées des modules du SIGRH." },
  "/app/sondage": { libelle: "Sondage", icone: "poll", resume: "Donnez votre avis sur les sujets ouverts à l'ensemble des agents." },
  "/app/tickets-dsi": { libelle: "Tickets DSI", icone: "support_agent", resume: "Les demandes d'assistance déposées depuis la page d'accueil." },
};

/**
 * Rubrique du module où l'on se trouve (« Ma team », « Suivi des congés »…), la plus précise quand plusieurs correspondent.
 * L'accueil du module (même adresse que le module) n'en est pas une : le bandeau garde alors le nom du module.
 */
function rubriqueActive(courant: LienNav | null, pathname: string, hash: string) {
  if (!courant) return null;
  const actives = sousMenus(courant).filter((enfant) => enfant.to !== courant.to && lienActif(enfant.to, enfant.end, pathname, hash));
  return actives.sort((a, b) => b.to.length - a.to.length)[0] ?? null;
}

function HeroBanniere({ courant, user, pathname, hash, actions }: { courant: LienNav | null; user: SessionUser | undefined; pathname: string; hash: string; actions?: ReactNode }) {
  const fixe = PAGES_FIXES[pathname];
  // Le bandeau porte le titre de la page choisie ; le nom du module reste sur l'onglet du haut.
  const rubrique = rubriqueActive(courant, pathname, hash);
  const libelle = rubrique?.libelle ?? courant?.libelle ?? fixe?.libelle;
  const icone = rubrique?.icone ?? courant?.icone ?? fixe?.icone ?? "apps";
  if (!libelle) return null;
  return (
    <div className="entete-page relative mx-3 sm:mx-6 lg:mx-8 mb-2 max-sm:mt-2 overflow-hidden rounded-b-2xl max-sm:rounded-2xl border border-t-0 max-sm:border-t border-hairline bg-white shadow-sm">
      <div className="px-3 sm:px-6 py-2.5 sm:py-4 court:py-2.5 flex flex-wrap items-center justify-between gap-2 sm:gap-4">
        <div className="flex items-center gap-3 sm:gap-4 min-w-0">
          <span className="w-9 h-9 sm:w-11 sm:h-11 court:w-9 court:h-9 rounded-xl flex items-center justify-center text-2xl court:text-xl bg-primary/15 text-primary shrink-0" aria-hidden="true">
            <Icone nom={icone} />
          </span>
          <div className="min-w-0">
            {/* La direction de l'utilisateur, seule, au-dessus du titre ; rien quand il n'en a pas (administrateur…). */}
            {user?.direction ? (
              <p className="max-sm:hidden font-label-sm text-label-sm text-on-surface-variant truncate">{user.direction}</p>
            ) : null}
            <h1 className="titre-entete font-headline-md text-headline-md max-sm:text-[1.125rem] sm:font-headline-lg sm:text-headline-lg text-on-surface font-bold tracking-tight leading-tight">
              {libelle}
            </h1>
          </div>
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div> : null}
      </div>
      <div className="bande-drapeau [--epaisseur-drapeau:3px]" aria-hidden="true" />
    </div>
  );
}

function ProfileMenu({ user }: { user: SessionUser | undefined }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [signatureOuverte, setSignatureOuverte] = useState(false);
  const [connexionOuverte, setConnexionOuverte] = useState(false);
  const [motDePasseOuvert, setMotDePasseOuvert] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const feedback = useFeedback();
  // Uniquement dans ce menu, et uniquement pour une secrétaire rattachée à une structure.
  const secretariat = Boolean(user?.secretariat) && !user?.administrateur && menuAutorise(user?.acces, { module: "Carrières & Actes", fonction: "Secrétariat" });
  // Le service courrier a son propre espace, ouvert par la rubrique « Courrier » de la matrice et par elle seule.
  const courrier = Boolean(user?.acces) && !user?.administrateur && menuAutorise(user?.acces, { module: "Carrières & Actes", fonction: "Courrier" });

  useEffect(() => {
    if (!open) return;
    function onPointer(event: MouseEvent) {
      if (!ref.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  async function onLogout() {
    setOpen(false);
    await feedback.run("Fermeture de la session…", logout).catch(() => undefined);
    // Plus rien de la session précédente : le prochain compte connecté repart d'un cache vide.
    client.clear();
    navigate("/connexion", { replace: true });
  }

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        className="flex items-center gap-2 pl-1 pr-2 py-1 rounded hover:bg-surface-container-high"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        {user ? (
          <Portrait
            agent={{
              matricule: user.matricule,
              nom_complet: user.nom_complet,
              initiales: initiales(user),
              photo_url: user.photo_url,
            }}
            className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container font-label-md text-label-md shrink-0 overflow-hidden"
          />
        ) : (
          <span
            className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-label-md text-label-md font-bold shrink-0"
            aria-hidden="true"
          >
            <Icone nom="person" className="text-lg" />
          </span>
        )}
        <span className="hidden md:flex min-w-0 max-w-[9rem] flex-col text-left lg:max-w-[14rem]">
          <span className="truncate font-label-md text-label-md text-on-surface font-semibold leading-tight">
            {user?.nom_complet ?? "Session"}
          </span>
          {user?.administrateur ? (
            <span className="inline-flex w-fit max-w-full items-center gap-1 truncate rounded bg-secondary-container px-1.5 font-label-sm text-label-sm font-semibold text-on-secondary-container">
              <Icone nom="admin_panel_settings" className="text-sm leading-none" />
              Mode administrateur
            </span>
          ) : (
            <span className="truncate font-label-sm text-label-sm text-on-surface-variant" title={user?.fonction || undefined}>{user?.fonction ? sigleFonction(user.fonction) : ""}</span>
          )}
        </span>
        <Icone nom="expand_more" className="text-lg text-on-surface-variant hidden sm:inline" />
      </button>
      {open ? (
        <div
          role="menu"
          className="menu-flottant motion-overlay-card absolute right-0 z-50 mt-2 w-72 max-w-[calc(100vw-1.5rem)] rounded-lg border p-2 shadow-xl"
        >
          {user ? (
            <div className="px-3 py-2 border-b border-hairline mb-1">
              <p className="font-label-lg text-label-lg text-on-surface">{user.nom_complet}</p>
              <p className="font-code-num text-code-num text-on-surface-variant">{user.matricule}</p>
            </div>
          ) : null}
          <button
            role="menuitem"
            type="button"
            className="w-full flex flex-col gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
            onClick={() => {
              setOpen(false);
              setSignatureOuverte(true);
            }}
          >
            <span className="flex items-center gap-2">
              <Icone nom="ink_pen" className="text-lg leading-none text-primary shrink-0" />
              Ma signature
            </span>
            {user?.signature_url ? (
              <span className="flex h-14 items-center justify-center rounded-md border border-hairline bg-white px-3">
                <img src={mediaUrl(user.signature_url)} alt="Signature enregistrée" className="max-h-10 max-w-full object-contain" />
              </span>
            ) : (
              <span className="font-body-sm text-body-sm text-on-surface-variant">Aucune signature enregistrée</span>
            )}
          </button>
          {secretariat ? (
            <Link
              role="menuitem"
              to="/app/secretariat"
              className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
              onClick={() => setOpen(false)}
            >
              <Icone nom="assignment_ind" className="text-lg leading-none text-primary shrink-0" />
              Secrétariat
            </Link>
          ) : null}
          {courrier ? (
            <Link
              role="menuitem"
              to="/app/courrier"
              className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
              onClick={() => setOpen(false)}
            >
              <Icone nom="mark_email_read" className="text-lg leading-none text-primary shrink-0" />
              Service courrier
            </Link>
          ) : null}
          <button
            role="menuitem"
            type="button"
            className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
            onClick={() => {
              setOpen(false);
              setMotDePasseOuvert(true);
            }}
          >
            <Icone nom="lock" className="text-lg leading-none text-primary shrink-0" />
            Ma connexion
            <span className="ml-auto font-body-sm text-body-sm text-on-surface-variant">Mot de passe</span>
          </button>
          {user?.administrateur ? (
            <Link
              role="menuitem"
              to="/app/parametres"
              className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
              onClick={() => setOpen(false)}
            >
              <Icone nom="tune" className="text-lg leading-none text-primary shrink-0" />
              Paramètres
            </Link>
          ) : null}
          {user?.administrateur ? (
            <Link
              role="menuitem"
              to="/app/tickets-dsi"
              className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
              onClick={() => setOpen(false)}
            >
              <Icone nom="support_agent" className="text-lg leading-none text-primary shrink-0" />
              Tickets DSI
            </Link>
          ) : null}
          {user?.administrateur ? (
            <button
              role="menuitem"
              type="button"
              className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high border-b border-hairline mb-1"
              onClick={() => {
                setOpen(false);
                setConnexionOuverte(true);
              }}
            >
              <Icone nom="admin_panel_settings" className="text-lg leading-none text-primary shrink-0" />
              Compte administrateur
            </button>
          ) : null}
          {/* Sur téléphone, Aide quitte la barre du haut et se retrouve ici. L'accueil est sur la page. */}
          <Link
            role="menuitem"
            to="/app/aide"
            className="sm:hidden w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-on-surface hover:bg-surface-container-high"
            onClick={() => setOpen(false)}
          >
            <Icone nom="help" className="text-lg" />
            Aide
          </Link>
          <div className="sm:hidden mt-1 border-t border-hairline px-3 pt-2 pb-1 font-label-sm text-label-sm text-on-surface-variant">
            <div className="flex flex-wrap gap-x-3 gap-y-1">
              <Link to="/conditions-generales" className="underline underline-offset-2" onClick={() => setOpen(false)}>Conditions</Link>
              <Link to="/confidentialite" className="underline underline-offset-2" onClick={() => setOpen(false)}>Confidentialité</Link>
              <Link to="/protection-des-donnees" className="underline underline-offset-2" onClick={() => setOpen(false)}>Données</Link>
            </div>
            <p className="mt-1 tabular-nums">© {new Date().getFullYear()} République de Côte d'Ivoire · Version {__VERSION_APPLICATION__}</p>
          </div>
          <button
            role="menuitem"
            type="button"
            className="w-full flex items-center gap-2 px-3 py-2 rounded text-left font-label-lg text-label-lg text-error hover:bg-error-container/50"
            onClick={onLogout}
          >
            <Icone nom="logout" className="text-lg" />
            Se déconnecter
          </button>
        </div>
      ) : null}
      {signatureOuverte ? <EditeurSignature user={user} onClose={() => setSignatureOuverte(false)} /> : null}
      {connexionOuverte ? <EditeurConnexion user={user} onClose={() => setConnexionOuverte(false)} /> : null}
      {motDePasseOuvert ? <EditeurMotDePasse user={user} onClose={() => setMotDePasseOuvert(false)} /> : null}
    </div>
  );
}
