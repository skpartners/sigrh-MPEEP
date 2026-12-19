import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, mediaUrl } from "../api/client";
import type { Accueil } from "../api/types";
import { useSlideNavigate } from "../ui/Motion";
import { PublicHeaderNav } from "./PublicHeaderNav";
import { TicketDsiModale } from "./TicketDsiModale";
import { useHauteurFixe } from "../ui/HauteurFixe";
import { Icone } from "../ui/Icone";
import { QrApplication } from "../ui/QrApplication";
import { srcArmoiries } from "../ui/Logo";
import { MarqueSigrh } from "../ui/MarqueSigrh";

export function HomeScreen() {
  const enteteRef = useRef<HTMLElement>(null);
  useHauteurFixe(enteteRef, "--haut-entete");
  const slideTo = useSlideNavigate();
  const [ticketOuvert, setTicketOuvert] = useState(false);
  const accueil = useQuery({
    queryKey: ["accueil"],
    queryFn: () => api<Accueil>("/api/v1/public/accueil/"),
  });
  const portrait = mediaUrl(accueil.data?.photo_ministre_url);
  const nomMinistre = [accueil.data?.ministre?.civilite, accueil.data?.ministre?.nom].filter(Boolean).join(" ");
  return (
    <>
    <img
      src={`${import.meta.env.BASE_URL}DGPE%20siege.jpg`}
      alt=""
      className="pointer-events-none fixed inset-0 z-0 h-dvh w-full object-cover object-center"
    />
    <div className="relative z-10">
    <header ref={enteteRef} className={"fixed top-0 w-full z-50 bg-surface/80 backdrop-blur-xl shadow-[0_1px_8px_rgba(0,0,0,0.04)]"}>
      <div className={"w-full bg-primary text-on-primary px-margin-desktop py-space-xs"}>
        <div className={"mx-auto flex items-center justify-between font-label-sm text-label-sm"}>
          <div className={"flex items-center gap-space-md"}>
            <span>
              RÉPUBLIQUE DE CÔTE D'IVOIRE
            </span>
            <span className={"opacity-40"}>
              |
            </span>
            <span className={"italic text-on-primary"}>
              Union - Discipline - Travail
            </span>
          </div>
        </div>
      </div>
      <div className={"h-16 mx-auto px-margin-desktop flex items-center justify-between gap-space-md"}>
        <MarqueSigrh />
        <PublicHeaderNav />
        <div className={"flex items-center gap-space-md"}>
          <div className={"w-8 h-8 rounded-full bg-primary flex items-center justify-center"}>
            <Icone nom="person" className="text-on-primary text-[1.125rem]" />
          </div>
        </div>
      </div>
    </header>
    <main className={"w-full pt-[calc(var(--haut-entete)+0.5rem)]"}>
      <div className={"flex flex-col w-full"}>
        {/* BANNIÈRE D'ACCUEIL RÉGALIENNE & PRESTIGIEUSE */}
        <section className={"relative overflow-hidden bg-primary text-on-primary"}>
          {/* Motif décoratif souverain inspiré des tissages ivoiriens */}
          <div className={"absolute inset-0 opacity-10 pointer-events-none"}>
            <svg className={"w-full h-full"} height={"100%"} width={"100%"} xmlns={"http://www.w3.org/2000/svg"}>
              <defs>
                <pattern height={"80"} id={"kente-pattern"} patternUnits={"userSpaceOnUse"} width={"80"}>
                  <path d={"M0 20 L20 0 L40 20 L20 40 Z M40 60 L60 40 L80 60 L60 80 Z"} fill={"none"} stroke={"currentColor"} strokeWidth={"1.5"}></path>
                  <path d={"M40 20 L60 0 L80 20 L60 40 Z M0 60 L20 40 L40 60 L20 80 Z"} fill={"none"} stroke={"currentColor"} strokeWidth={"1.5"}></path>
                  <circle cx={"20"} cy={"20"} fill={"currentColor"} r={"3"}></circle>
                  <circle cx={"60"} cy={"60"} fill={"currentColor"} r={"3"}></circle>
                </pattern>
              </defs>
              <rect fill={"url(#kente-pattern)"} height={"100%"} width={"100%"}></rect>
            </svg>
          </div>
          {/* Voile lumineux dégradé */}
          <div className={"relative mx-auto px-margin-desktop py-space-xl"}>
            <div className={"grid grid-cols-1 lg:grid-cols-12 gap-space-xl items-center"}>
              {/* Contenu textuel solennel */}
              <div className={"lg:col-span-8 min-w-0 space-y-space-md"}>
                {/* Badge souverain */}
                <div
                  className={"motion-hero inline-flex max-w-full flex-wrap items-center gap-space-sm bg-white px-space-md py-space-xs rounded-full"}
                  style={{ "--delay": "0ms" } as React.CSSProperties}
                >
                  <Icone nom="verified_user" className="text-[1rem] text-secondary shrink-0" />
                  <span className={"min-w-0 font-label-sm text-label-sm tracking-wider uppercase text-on-surface"}>
                    Accès réservé aux agents habilités du ministère · Connexion par matricule
                  </span>
                </div>
                <h1
                  className={"motion-hero font-headline-xl text-headline-xl tracking-tight text-on-primary max-w-4xl"}
                  style={{ "--delay": "80ms" } as React.CSSProperties}
                >

            Système Intégré de Gestion des Ressources Humaines du Portefeuille de l'État

                </h1>
                <p
                  className={"motion-hero font-body-lg text-body-lg text-on-primary max-w-3xl leading-relaxed"}
                  style={{ "--delay": "160ms" } as React.CSSProperties}
                >

            Un outil unique, au service des agents et des structures du ministère, pour suivre les carrières et les dossiers du personnel, les congés et les absences, le plan de formation, la recrutement et le courrier, avec les statistiques de pilotage.

                </p>
                {/* Groupe de CTAs */}
                <div
                  className={"motion-hero pt-space-sm flex flex-wrap items-center gap-space-md"}
                  style={{ "--delay": "240ms" } as React.CSSProperties}
                >
                  <button className={"flex max-w-full flex-wrap items-center justify-center gap-space-sm bg-[#007a3a] text-white px-space-lg py-space-sm rounded font-label-lg text-label-lg shadow-md hover:bg-[#04532a] transition-colors"} type="button" onClick={() => slideTo("/connexion", "forward")}>
                    <Icone nom="lock" className="text-[1.25rem]" />
                    <span>
                      Cliquer ici pour vous connecter
                    </span>
                  </button>
                </div>
              </div>
              {/* Visuel symbolique solennel : Armoiries & Sceau Étatique Numérique */}
              <div
                className={"motion-hero-img lg:col-span-4 flex flex-col items-center gap-4"}
                style={{ "--delay": "120ms" } as React.CSSProperties}
              >
                <div className={"relative w-full max-w-xs aspect-square overflow-hidden rounded-full bg-primary-container border border-primary-fixed/20 shadow-xl"}>
                  <img
                    alt={nomMinistre ? `Portrait de ${nomMinistre}` : portrait ? "Portrait de la ministre" : "Armoiries de la République de Côte d'Ivoire"}
                    className={portrait ? "absolute inset-0 h-full w-full object-cover" : "absolute inset-[12%] h-[76%] w-[76%] object-contain"}
                    src={portrait || srcArmoiries()}
                  />
                </div>
                <div className={"text-center"}>
                  <span className={"font-headline-sm text-headline-sm text-on-primary uppercase tracking-wide"}>
                    {nomMinistre || (portrait ? "La Ministre" : "MPEEP")}
                  </span>
                  <span className={"font-label-sm text-label-sm text-on-primary mt-2 mx-auto block max-w-[15rem] leading-snug"}>
                    Ministère du Portefeuille de l'État et des Entreprises Publiques
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>
        <div className={"bande-drapeau [--epaisseur-drapeau:10px]"} aria-hidden="true"></div>
        {/* MODALITÉS D'ACCÈS SÉCURISÉ & PROTOCOLE RÉGALIEN */}
        <section className={"w-full mx-auto px-margin-desktop py-space-xl"}>
          {/* QR code d'accès à l'application, pour l'ouvrir sur un téléphone ou une tablette */}
          <div className={"hidden md:flex bg-surface-container rounded-xl p-space-md items-center gap-space-md"}>
            <QrApplication />
            <div>
              <h4 className={"font-label-lg text-label-lg text-on-surface"}>
                Ouvrir le SIGRH sur mobile ou tablette
              </h4>
              <p className={"font-body-sm text-body-sm text-on-surface-variant"}>
                Scannez ce code avec l'appareil photo de votre téléphone ou de votre tablette : l'application s'ouvre dans le navigateur de l'appareil.
              </p>
            </div>
          </div>
          {/* Bannière support technique de la DSI */}
          <div className={"mt-space-lg bg-surface-container rounded-xl p-space-md flex flex-col sm:flex-row items-center justify-between gap-space-md"}>
            <div className={"flex items-center gap-space-md"}>
              <div className={"w-12 h-12 rounded-full bg-secondary flex items-center justify-center text-on-primary shrink-0"}>
                <Icone nom="support_agent" className="text-[1.5rem]" />
              </div>
              <div>
                <h4 className={"font-label-lg text-label-lg text-on-surface"}>
                  Assistance Technique DSI & Déploiement
                </h4>
                <p className={"font-body-sm text-body-sm text-on-surface-variant"}>
                  Une difficulté d'enrôlement ou de synchronisation d'un matricule ? Nos ingénieurs sont joignables du lundi au vendredi.
                </p>
              </div>
            </div>
            <div className={"flex items-center gap-space-sm shrink-0"}>
              <span className={"font-code-num text-code-num text-primary bg-surface-container-lowest px-3 py-1.5 rounded-lg border border-hairline font-semibold"}>
                
          Centre d'Appels : +225 20 21 00 00
        
              </span>
              <button className={"px-space-md py-1.5 bg-primary text-on-primary rounded font-label-sm text-label-sm hover:bg-primary-container transition-colors"} type="button" onClick={() => setTicketOuvert(true)}>
                Ouvrir un ticket
              </button>
            </div>
          </div>
        </section>
        {ticketOuvert ? <TicketDsiModale onClose={() => setTicketOuvert(false)} /> : null}
        {/* MICRO-INTERACTIONS JS NATIVES */}
      </div>
    </main>
    <footer className={"relative w-full bg-surface-container-low/70 mt-space-xl shadow-[0_1px_8px_rgba(0,0,0,0.04)]"}>
      <div className={"bande-drapeau"} aria-hidden="true"></div>
      <div className={"mx-auto px-margin-desktop py-space-xl"}>
        <div className={"grid grid-cols-1 md:grid-cols-4 gap-space-lg mb-space-lg"}>
          <div className={"space-y-space-sm"}>
            <div className={"flex items-center gap-space-sm"}>
              <Icone nom="account_balance" className="text-primary text-[1.5rem]" />
              <span className={"font-headline-sm text-headline-sm text-primary"}>
                MPEEP - SIGRH
              </span>
            </div>
            <p className={"font-body-sm text-body-sm text-on-surface-variant"}>
              Système Intégré de Gestion des Ressources Humaines du Ministère du Portefeuille de l'État et des Entreprises Publiques, au service de ses agents et de ses structures. République de Côte d'Ivoire.
            </p>
          </div>
          <div className={"space-y-space-xs"}>
            <span className={"font-label-lg text-label-lg text-on-surface"}>
              Gouvernance & Textes
            </span>
            <ul className={"space-y-space-xs font-body-sm text-body-sm text-on-surface-variant"}>
              <li>
                <a className={"hover:text-on-surface"} href={"#"} data-soon>
                  Loi portant organisation des Entreprises Publiques
                </a>
              </li>
              <li>
                <a className={"hover:text-on-surface"} href={"#"} data-soon>
                  Statut Général de la Fonction Publique
                </a>
              </li>
              <li>
                <a className={"hover:text-on-surface"} href={"#"} data-soon>
                  Recueil des Décrets d'Avancement 2025-2026
                </a>
              </li>
            </ul>
          </div>
          <div className={"space-y-space-xs"}>
            <span className={"font-label-lg text-label-lg text-on-surface"}>
              Sécurité Souveraine
            </span>
            <ul className={"space-y-space-xs font-body-sm text-body-sm text-on-surface-variant"}>
              <li>
                <Link className={"hover:text-on-surface"} to="/confidentialite">
                  Politique de Protection des Données Personnelles
                </Link>
              </li>
            </ul>
          </div>
          <div className={"space-y-space-xs"}>
            <span className={"font-label-lg text-label-lg text-on-surface"}>
              Centre d'Assistance
            </span>
            <div className={"font-body-sm text-body-sm text-on-surface-variant space-y-space-xs"}>
              <p>
                Support Technique DSI : +225 20 21 00 00
              </p>
              <p>
                Abidjan-Plateau, Immeuble SCIAM
              </p>
              <p>
                Lundi - Vendredi : 07h30 - 16h30 GMT
              </p>
            </div>
          </div>
        </div>
        <div className={"pt-space-md flex flex-col md:flex-row items-center justify-between gap-space-md font-label-sm text-label-sm text-on-surface-variant"}>
          <p>
            © 2026 Ministère du Portefeuille de l'État et des Entreprises Publiques. République de Côte d'Ivoire. Tous droits réservés.
          </p>
          <div className={"flex items-center gap-space-md"}>
            <span>
              Version 4.2.1-SEC
            </span>
            <span>
              Infrastructure Cloud Souverain National
            </span>
          </div>
        </div>
      </div>
    </footer>
    </div>
    </>
  );
}
