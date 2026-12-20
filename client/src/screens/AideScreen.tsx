import { useEffect } from "react";
import { AppChrome } from "./AppChrome";
import { BARRE, COMMUNS, RUBRIQUES } from "./aide/contenu";
import { Bandeau, CarteModule, Encart, GroupeMenu, PAGE, TONS } from "./aide/elements";

const LIEN_SOMMAIRE = "flex items-start gap-2 rounded px-2 py-1.5 font-body-sm text-body-sm text-on-surface hover:bg-primary-fixed hover:text-on-primary-fixed";

export function AideScreen() {
  useEffect(() => {
    function ouvrirAncre() {
      const id = decodeURIComponent(window.location.hash.replace(/^#/, ""));
      if (!id) return;
      const noeud = document.getElementById(id);
      if (!noeud) return;
      let courant: HTMLElement | null = noeud;
      while (courant) {
        if (courant instanceof HTMLDetailsElement) courant.open = true;
        courant = courant.parentElement;
      }
      noeud.scrollIntoView({ block: "start" });
    }
    ouvrirAncre();
    window.addEventListener("hashchange", ouvrirAncre);
    return () => window.removeEventListener("hashchange", ouvrirAncre);
  }, []);

  return (
    <AppChrome>
      <div className={PAGE}>
        <div className="grid grid-cols-1 xl:grid-cols-[16rem_minmax(0,1fr)] gap-8 items-start">
          <nav aria-label="Sommaire de l'aide" className="xl:sticky xl:top-[calc(var(--haut-entete)+1rem)] rounded-xl border border-hairline bg-surface-container-lowest overflow-hidden">
            <Bandeau />
            <div className="p-4">
              <p className="font-label-sm text-label-sm uppercase tracking-wider text-primary font-bold px-2">Sommaire</p>
              <ol className="mt-2 space-y-0.5">
                <li>
                  <a href="#communs" className="block rounded px-2 py-1.5 font-body-sm text-body-sm text-on-surface hover:bg-primary-fixed hover:text-on-primary-fixed">
                    Règles communes
                  </a>
                </li>
                <li>
                  <a href="#barre" className="block rounded px-2 py-1.5 font-body-sm text-body-sm text-on-surface hover:bg-primary-fixed hover:text-on-primary-fixed">
                    Barre du haut
                  </a>
                </li>
                {RUBRIQUES.map((rubrique, index) => (
                  <li key={rubrique.genre === "page" ? rubrique.module.id : rubrique.id}>
                    {rubrique.genre === "page" ? (
                      <a href={`#${rubrique.module.id}`} className={LIEN_SOMMAIRE}>
                        <span className="font-code-num text-code-num text-primary shrink-0">{String(index + 1).padStart(2, "0")}</span>
                        <span>{rubrique.module.titre}</span>
                      </a>
                    ) : (
                      <div>
                        <a href={`#${rubrique.id}`} className={LIEN_SOMMAIRE}>
                          <span className="font-code-num text-code-num text-primary shrink-0">{String(index + 1).padStart(2, "0")}</span>
                          <span>{rubrique.titre}</span>
                        </a>
                        <ol className="mt-0.5">
                          {rubrique.enfants.map((enfant) => (
                            <li key={enfant.id}>
                              <a href={`#${enfant.id}`} className="block rounded py-1 pl-9 pr-2 font-body-sm text-body-sm text-on-surface-variant hover:bg-secondary-fixed hover:text-on-secondary-fixed">
                                {enfant.titre}
                              </a>
                            </li>
                          ))}
                        </ol>
                      </div>
                    )}
                  </li>
                ))}
              </ol>
            </div>
          </nav>

          <div className="space-y-8 min-w-0" data-no-reveal>
            <header className="motion-rise rounded-xl overflow-hidden bg-primary text-on-primary">
              <Bandeau />
              <div className="p-6 sm:p-8">
                <h1 className="font-headline-lg text-headline-lg">Comment utiliser le SIGRH</h1>
                <p className="font-body-md text-body-md text-on-primary mt-3 max-w-3xl">
                  Chaque module dit ce qu'il fait, dans quel cas vous vous en servez, et quel circuit il suit. Le menu ouvre l'accueil du module. S'il a des sous-menus, ils s'affichent dans la barre latérale. Le menu que vous voyez dépend de votre habilitation.
                </p>
              </div>
            </header>

            <section id="communs" className="scroll-mt-[calc(var(--haut-entete)+1rem)] space-y-4" aria-labelledby="titre-communs">
              <h2 id="titre-communs" className="font-headline-sm text-headline-sm text-on-surface">Règles communes</h2>
              <div className="flex flex-col gap-4">
                {COMMUNS.map((bloc, index) => (
                  <Encart key={bloc.titre} ton={TONS_CARTES[index % TONS_CARTES.length]} titre={bloc.titre} lignes={bloc.lignes} />
                ))}
              </div>
            </section>

            <section id="barre" className="scroll-mt-[calc(var(--haut-entete)+1rem)] space-y-4" aria-labelledby="titre-barre">
              <h2 id="titre-barre" className="font-headline-sm text-headline-sm text-on-surface">Barre du haut</h2>
              <div className="flex flex-col gap-4">
                {BARRE.map((bloc, index) => (
                  <Encart key={bloc.titre} ton={TONS_CARTES[index % TONS_CARTES.length]} titre={bloc.titre} lignes={bloc.lignes} />
                ))}
              </div>
            </section>

            {RUBRIQUES.map((rubrique) => (
              rubrique.genre === "page" ? <CarteModule key={rubrique.module.id} module={rubrique.module} /> : <GroupeMenu key={rubrique.id} groupe={rubrique} />
            ))}
          </div>
        </div>
      </div>
    </AppChrome>
  );
}

const TONS_CARTES = [TONS.fait, TONS.fonctionnement, TONS.circuit];
