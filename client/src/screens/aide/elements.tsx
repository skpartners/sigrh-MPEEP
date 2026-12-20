import { Link } from "react-router-dom";
import { Icone } from "../../ui/Icone";
import { type ModuleAide, type Rubrique, VOLETS } from "./contenu";

export const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1";

type Ton = { fond: string; texte: string; puce: string };

export const TONS = {
  fait: { fond: "bg-primary-fixed", texte: "text-on-primary-fixed", puce: "bg-primary text-on-primary" },
  circuit: { fond: "bg-secondary-fixed", texte: "text-on-secondary-fixed", puce: "bg-secondary text-on-secondary" },
  obligations: { fond: "bg-error-container", texte: "text-on-error-container", puce: "bg-error text-on-error" },
  fonctionnement: { fond: "bg-tertiary-fixed", texte: "text-on-tertiary-fixed", puce: "bg-tertiary text-on-tertiary" },
  fonctions: { fond: "bg-primary-container", texte: "text-on-primary-container", puce: "bg-primary-fixed text-on-primary-fixed" },
  exports: { fond: "bg-inverse-surface", texte: "text-inverse-on-surface", puce: "bg-secondary-container text-on-secondary-container" },
  marche: { fond: "bg-primary-fixed-dim", texte: "text-on-primary-fixed", puce: "bg-primary text-on-primary" },
  cas: { fond: "bg-secondary-fixed-dim", texte: "text-on-secondary-fixed", puce: "bg-secondary text-on-secondary" },
} as const;

export function Bandeau() {
  return (
    <div className="h-1.5 flex" aria-hidden="true">
      <div className="w-1/3 bg-secondary-container" />
      <div className="w-1/3 bg-primary-fixed" />
      <div className="w-1/3 bg-primary" />
    </div>
  );
}

export function Encart({ ton, titre, lignes }: { ton: Ton; titre: string; lignes: string[] }) {
  return (
    <article className={`rounded-xl p-5 ${ton.fond} ${ton.texte}`}>
      <h3 className="font-label-lg text-label-lg font-bold">{titre}</h3>
      <ul className="mt-3 space-y-2 list-disc pl-5 font-body-sm text-body-sm marker:text-current">
        {lignes.map((ligne) => (
          <li key={ligne} className="pl-1">{ligne}</li>
        ))}
      </ul>
    </article>
  );
}

function Partie({ titre, icone, lignes, ton, ordonne = false }: { titre: string; icone: string; lignes: string[]; ton: Ton; ordonne?: boolean }) {
  const Liste = ordonne ? "ol" : "ul";
  return (
    <section className={`rounded-lg p-4 ${ton.fond} ${ton.texte}`}>
      <h3 className="flex items-center gap-2 font-label-lg text-label-lg font-bold">
        <span className={`w-8 h-8 rounded-md flex items-center justify-center shrink-0 ${ton.puce}`}>
          <Icone nom={icone} className="text-lg" />
        </span>
        {titre}
      </h3>
      <Liste className={`mt-3 space-y-2 ${ordonne ? "list-decimal pl-5" : "list-disc pl-5"} font-body-sm text-body-sm marker:text-current`}>
        {lignes.map((ligne) => (
          <li key={ligne} className="pl-1">{ligne}</li>
        ))}
      </Liste>
    </section>
  );
}

export function CarteModule({ module }: { module: ModuleAide }) {
  return (
    <article id={module.id} className="scroll-mt-[calc(var(--haut-entete)+1rem)] rounded-xl border border-hairline bg-surface-container-lowest overflow-hidden" aria-labelledby={`titre-${module.id}`}>
      <Bandeau />
      <div className="p-6">
        <Corps module={module} />
      </div>
    </article>
  );
}

export function GroupeMenu({ groupe }: { groupe: Extract<Rubrique, { genre: "groupe" }> }) {
  return (
    <article id={groupe.id} className="scroll-mt-[calc(var(--haut-entete)+1rem)] rounded-xl border border-hairline bg-surface-container-lowest overflow-hidden" aria-labelledby={`titre-${groupe.id}`}>
      <Bandeau />
      <div className="p-6">
        <Entete id={groupe.id} icone={groupe.icone} titre={groupe.titre} resume={groupe.resume} chemin={groupe.chemin} />
        <div className="mt-6">
          <Partie titre="Cas d'usage" icone="forum" lignes={groupe.cas} ton={TONS.cas} />
        </div>
      </div>
      <div>
        {groupe.enfants.map((enfant) => (
          <details key={enfant.id} id={enfant.id} className="group scroll-mt-[calc(var(--haut-entete)+1rem)] border-t border-hairline">
            <summary className="flex cursor-pointer list-none items-center gap-3 px-6 py-4 font-label-lg text-label-lg text-on-surface hover:bg-secondary-fixed [&::-webkit-details-marker]:hidden">
              <span className="w-9 h-9 rounded-md bg-secondary text-on-secondary flex items-center justify-center shrink-0">
                <Icone nom={enfant.icone} className="text-lg" />
              </span>
              <span className="flex-1 min-w-0">
                <span className="block">{enfant.titre}</span>
                <span className="block font-body-sm text-body-sm font-normal text-on-surface-variant group-open:text-on-secondary-fixed">{enfant.resume}</span>
              </span>
              <Icone nom="expand_more" className="text-on-surface-variant transition-transform group-open:rotate-180" />
            </summary>
            <div className="px-6 pb-6 bg-surface-container-low/50">
              <Corps module={enfant} entete={false} />
            </div>
          </details>
        ))}
      </div>
    </article>
  );
}

function Entete({ id, icone, titre, resume, chemin }: { id: string; icone: string; titre: string; resume: string; chemin: string }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="flex items-start gap-3 min-w-0">
        <span className="w-11 h-11 rounded-lg bg-primary text-on-primary flex items-center justify-center shrink-0">
          <Icone nom={icone} />
        </span>
        <div className="min-w-0">
          <h2 id={`titre-${id}`} className="font-headline-sm text-headline-sm text-on-surface">{titre}</h2>
          <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">{resume}</p>
        </div>
      </div>
      <Link to={chemin} className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg bg-primary text-on-primary font-label-md text-label-md hover:bg-primary-container shrink-0">
        Ouvrir
        <Icone nom="arrow_forward" className="text-lg" />
      </Link>
    </div>
  );
}

function Corps({ module, entete = true }: { module: ModuleAide; entete?: boolean }) {
  const volets = VOLETS[module.id];
  return (
    <>
      {entete ? (
        <Entete id={module.id} icone={module.icone} titre={module.titre} resume={module.resume} chemin={module.chemin} />
      ) : (
        <div className="flex justify-end pt-2">
          <Link to={module.chemin} className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg bg-primary text-on-primary font-label-md text-label-md hover:bg-primary-container">
            Ouvrir
            <Icone nom="arrow_forward" className="text-lg" />
          </Link>
        </div>
      )}
      <div className="mt-6 flex flex-col gap-4">
        <Partie titre="Fait quoi ?" icone="info" lignes={module.fait} ton={TONS.fait} />
        <Partie titre="Cas d'usage" icone="forum" lignes={module.cas} ton={TONS.cas} />
        <Partie titre="Circuit de validation" icone="conversion_path" lignes={module.circuit} ton={TONS.circuit} ordonne />
        <Partie titre="Obligations" icone="gavel" lignes={module.obligations} ton={TONS.obligations} />
        <Partie titre="Fonctionnement" icone="account_tree" lignes={module.fonctionnement} ton={TONS.fonctionnement} />
        <Partie titre="Fonctionnalités" icone="checklist" lignes={module.fonctionnalites} ton={TONS.fonctions} />
        {module.exports?.length ? <Partie titre="Exports" icone="download" lignes={module.exports} ton={TONS.exports} /> : null}
        <Partie titre="Comment s'y prendre" icone="route" lignes={module.marche} ton={TONS.marche} ordonne />
      </div>
      {volets ? (
        <div className="mt-4 rounded-lg border border-hairline overflow-hidden bg-surface-container-lowest">
          <p className="px-4 py-3 font-label-lg text-label-lg text-on-surface bg-tertiary-fixed">Sous-menus</p>
          {volets.map((volet) => (
            <details key={volet.id} id={volet.id} className="group scroll-mt-[calc(var(--haut-entete)+1rem)] border-t border-hairline">
              <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 font-label-md text-label-md text-on-surface hover:bg-tertiary-fixed [&::-webkit-details-marker]:hidden">
                <Icone nom="subdirectory_arrow_right" className="text-tertiary" />
                <span className="flex-1">{volet.titre}</span>
                <Icone nom="expand_more" className="text-on-surface-variant transition-transform group-open:rotate-180" />
              </summary>
              <div className="px-4 pb-4 space-y-3">
                <p className="font-body-sm text-body-sm text-on-surface">{volet.texte}</p>
                <p className="rounded-lg bg-secondary-fixed-dim text-on-secondary-fixed p-3 font-body-sm text-body-sm">
                  <span className="font-bold">Cas. </span>{volet.cas}
                </p>
              </div>
            </details>
          ))}
        </div>
      ) : null}
    </>
  );
}
