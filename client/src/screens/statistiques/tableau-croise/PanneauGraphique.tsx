import { useMemo, useState } from "react";
import { ChoixForme, Toile } from "../../../ui/Graphique";
import { paletteGraphique, useCouleurs } from "../../../ui/Couleurs";
import { Icone } from "../../../ui/Icone";
import { BOUTON_SECONDAIRE } from "../../../ui/Modale";
import { seriesGraphique, type ConfigTcd, type ResultatTcd, type SourceCatalogue } from "../moteur";
import { AgentsGraphique } from "../AgentsGraphique";
import { Select } from "../../../ui/Select";
import { CARTE, CHAMP, type FeuilleTcd, PALETTES } from "./commun";

export function PanneauGraphique({ feuille, resultat, source, modifier }: {
  feuille: FeuilleTcd;
  resultat: ResultatTcd;
  source: SourceCatalogue | undefined;
  modifier: (transformer: (config: ConfigTcd) => ConfigTcd | null) => void;
}) {
  const reglages = feuille.config.graphique;
  const { series, categories, cles, profondeur, forage } = useMemo(() => seriesGraphique(resultat, feuille.config, source), [resultat, feuille.config, source]);
  const circulaire = reglages.forme === "secteur" || reglages.forme === "anneau" || reglages.forme === "entonnoir";
  const regler = (partiel: Partial<ConfigTcd["graphique"]>) => modifier((courante) => ({ ...courante, graphique: { ...courante.graphique, ...partiel } }));
  // Hiérarchie des lignes : chaque champ de ligne est un niveau, du plus général au plus fin (ministère → … → service).
  const niveaux = feuille.config.lignes.map((code) => source?.champs.find((champ) => champ.code === code)?.libelle ?? code);
  const focus = forage ? reglages.focus.slice(0, profondeur - 1) : [];
  const niveauAffiche = forage ? Math.min(Math.max(reglages.niveau ?? focus.length, focus.length), profondeur - 1) : 0;
  const descendre = (libelle: string) => {
    if (!forage || niveauAffiche >= profondeur - 1) return;
    const rang = categories.indexOf(libelle);
    const cle = cles[rang];
    const ligne = resultat.lignes.find((item) => item.noeud.cle === cle);
    if (!ligne || !ligne.groupe) return;
    regler({ focus: ligne.noeud.chemin, niveau: ligne.noeud.chemin.length });
  };
  const remonter = (jusqua: number) => regler({ focus: focus.slice(0, jusqua), niveau: jusqua });
  // Éléments colorés : les catégories d'un secteur, sinon les séries ; leur couleur actuelle vient du choix, puis de la palette.
  const elements = (circulaire ? categories : series.map((serie) => serie.nom)).slice(0, 24);
  const theme = useCouleurs();
  const palette = paletteGraphique(theme);
  const couleurDe = (rang: number) => reglages.couleurs[rang] ?? palette[rang % palette.length];
  const [couleursOuvertes, setCouleursOuvertes] = useState(false);
  const [liste, setListe] = useState<string[] | null>(null);
  const cheminVisible = forage ? focus : [];
  const colorier = (rang: number, valeur: string) => {
    const base = elements.map((_, i) => couleurDe(i));
    base[rang] = valeur.toUpperCase();
    regler({ couleurs: base });
  };
  const bascule = (actif: boolean) => `inline-flex size-9 items-center justify-center rounded border ${actif ? "border-2 border-primary bg-primary/10 text-primary" : "border-outline-variant bg-surface-container-lowest text-on-surface-variant"} hover:bg-surface-container-low`;
  const titre = reglages.titre || feuille.nom;
  return (
    <section className={`${CARTE} p-4 sm:p-5`}>
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <label className="flex min-w-0 flex-1 flex-col gap-1 font-label-sm text-label-sm text-on-surface-variant">
          Titre du graphique croisé
          <input className={CHAMP} value={reglages.titre} maxLength={160} placeholder={feuille.nom} onChange={(event) => regler({ titre: event.target.value })} />
        </label>
        <div className="flex flex-wrap items-center gap-1">
          <ChoixForme forme={reglages.forme} onChange={(forme) => regler({ forme })} />
          {/* Bouton bien visible : libellé, aperçu des couleurs en cours, état ouvert/fermé. */}
          <button
            type="button"
            aria-expanded={couleursOuvertes}
            aria-controls="panneau-couleurs"
            title="Choisir les couleurs du graphique"
            className={`inline-flex h-9 items-center gap-2 rounded-lg border-2 px-3 font-label-md text-label-md font-semibold transition-colors ${couleursOuvertes ? "border-primary bg-primary text-on-primary" : "border-primary bg-primary/10 text-primary hover:bg-primary/20"}`}
            onClick={() => setCouleursOuvertes((ouvert) => !ouvert)}
          >
            <Icone nom="palette" className="text-lg" />
            Couleurs
            <span className="flex overflow-hidden rounded border border-white/60" aria-hidden="true">
              {[0, 1, 2].map((rang) => <span key={rang} className="h-4 w-3" style={{ backgroundColor: couleurDe(rang) }} />)}
            </span>
          </button>
          <button type="button" className={bascule(reglages.etiquettes)} aria-pressed={reglages.etiquettes} title="Étiquettes de données" aria-label="Étiquettes de données" onClick={() => regler({ etiquettes: !reglages.etiquettes })}>
            <Icone nom="label" />
          </button>
          <button type="button" className={bascule(reglages.legende)} aria-pressed={reglages.legende} title="Légende" aria-label="Légende" onClick={() => regler({ legende: !reglages.legende })}>
            <Icone nom="format_list_bulleted" />
          </button>
          <button type="button" className={bascule(reglages.inverser)} aria-pressed={reglages.inverser} title="Intervertir lignes et colonnes" aria-label="Intervertir lignes et colonnes" onClick={() => regler({ inverser: !reglages.inverser })}>
            <Icone nom="swap_horiz" />
          </button>
          <button type="button" className={BOUTON_SECONDAIRE} title="Noms des agents représentés par le graphique" onClick={() => setListe(cheminVisible)}>
            <Icone nom="group" className="text-lg" />Agents
          </button>
          <button type="button" className={bascule(false)} title="Masquer le graphique" aria-label="Masquer le graphique" onClick={() => regler({ visible: false })}>
            <Icone nom="visibility_off" />
          </button>
        </div>
      </div>

      {/* Profondeur : on descend dans la hiérarchie des lignes, un niveau à la fois, comme dans Power BI. */}
      {forage ? (
        <div className="mt-4 flex flex-wrap items-center gap-2 rounded-lg bg-surface-container-low px-3 py-2">
          <Icone nom="account_tree" className="text-lg text-primary" />
          <nav aria-label="Chemin du forage" className="flex flex-wrap items-center gap-1 font-label-md text-label-md">
            <button type="button" className={`rounded px-2 py-1 ${focus.length === 0 ? "bg-primary text-on-primary font-bold" : "text-primary hover:bg-surface-container"}`} onClick={() => remonter(0)}>
              {niveaux[0]}
            </button>
            {focus.map((morceau, rang) => (
              <span key={`${morceau}-${rang}`} className="flex items-center gap-1">
                <Icone nom="chevron_right" className="text-base text-on-surface-variant" />
                <button type="button" className={`rounded px-2 py-1 ${rang === focus.length - 1 ? "bg-primary text-on-primary font-bold" : "text-primary hover:bg-surface-container"}`} onClick={() => remonter(rang + 1)}>
                  {morceau}
                </button>
              </span>
            ))}
          </nav>
          <span className="ml-auto flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1.5 font-label-sm text-label-sm text-on-surface-variant">
              Niveau affiché
              <Select aria-label="Niveau de la hiérarchie" className="h-8 rounded border border-outline-variant bg-surface-container-lowest px-2 font-body-sm text-body-sm text-on-surface" value={String(niveauAffiche)} onChange={(event) => regler({ niveau: Number(event.target.value) })}>
                {niveaux.map((nom, rang) => <option key={nom + rang} value={rang} disabled={rang < focus.length}>{rang + 1}. {nom}</option>)}
              </Select>
            </label>
            <button type="button" className="inline-flex h-8 items-center gap-1 rounded border border-outline-variant px-2.5 font-label-sm text-label-sm text-on-surface hover:bg-surface-container disabled:opacity-40" disabled={focus.length === 0} onClick={() => remonter(focus.length - 1)}>
              <Icone nom="arrow_upward" className="text-base" />Remonter
            </button>
          </span>
          <p className="basis-full font-body-sm text-body-sm text-on-surface-variant">
            {niveauAffiche < profondeur - 1 ? "Cliquez sur une barre ou une part pour descendre au niveau suivant." : "Cliquez sur une barre ou une part pour voir les agents de cette partie."}
          </p>
        </div>
      ) : null}

      {/* Couleurs : une par série (ou par part), à choisir librement. */}
      {couleursOuvertes ? (
      <div id="panneau-couleurs" className="mt-3 rounded-lg border-2 border-primary/40 bg-primary/5 px-4 py-3">
        <p className="flex items-center gap-2 font-label-md text-label-md font-semibold text-on-surface">
          <Icone nom="palette" className="text-lg text-primary" />Couleurs du graphique
          {reglages.couleurs.length ? <span className="rounded-full bg-primary-fixed px-2 py-0.5 font-label-sm text-label-sm text-on-primary-fixed">personnalisées</span> : null}
        </p>
        <div className="mt-3 space-y-3">
          <ul className="flex flex-wrap gap-2">
            {elements.map((nom, rang) => (
              <li key={`${nom}-${rang}`}>
                <label className="flex items-center gap-2 rounded-lg border border-hairline bg-surface-container-lowest px-2 py-1.5 font-body-sm text-body-sm text-on-surface">
                  <input type="color" aria-label={`Couleur de ${nom}`} value={couleurDe(rang)} onChange={(event) => colorier(rang, event.target.value)} className="h-7 w-9 cursor-pointer rounded border-0 bg-transparent p-0" />
                  <span className="max-w-48 truncate">{nom}</span>
                </label>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-label-sm text-label-sm text-on-surface-variant">Jeux de couleurs</span>
            {PALETTES.map((jeu) => (
              <button key={jeu.nom} type="button" title={jeu.nom} aria-label={`Appliquer le jeu ${jeu.nom}`} className="flex overflow-hidden rounded border border-outline-variant hover:ring-2 hover:ring-primary" onClick={() => regler({ couleurs: jeu.couleurs })}>
                {jeu.couleurs.slice(0, 6).map((couleur) => <span key={couleur} className="h-6 w-4" style={{ backgroundColor: couleur }} />)}
              </button>
            ))}
            <button type="button" className="ml-auto inline-flex items-center gap-1 rounded px-2 py-1 font-label-sm text-label-sm text-primary hover:bg-surface-container disabled:opacity-40" disabled={reglages.couleurs.length === 0} onClick={() => regler({ couleurs: [] })}>
              <Icone nom="restart_alt" className="text-base" />Couleurs de l'application
            </button>
          </div>
        </div>
      </div>
      ) : null}

      <h3 className="mt-4 text-center font-label-md text-label-md text-on-surface">{titre}</h3>
      {circulaire && series.length > 1 && (
        <p className="mt-1 text-center font-body-sm text-body-sm text-on-surface-variant">Ce graphique montre la série « {series[series.length - 1]?.nom} ». Intervertissez lignes et colonnes pour changer de série.</p>
      )}
      <Toile
        forme={reglages.forme}
        series={series}
        etiquettes={reglages.etiquettes}
        legende={reglages.legende}
        hauteur={360}
        titre={titre}
        couleurs={reglages.couleurs}
        onSelection={(libelle) => {
          if (forage && niveauAffiche < profondeur - 1) {
            descendre(libelle);
            return;
          }
          const cle = cles[categories.indexOf(libelle)];
          const ligne = cle ? resultat.lignes.find((item) => item.noeud.cle === cle) : undefined;
          setListe(ligne?.noeud.chemin ?? cheminVisible);
        }}
      />
      {liste ? (
        <AgentsGraphique config={feuille.config} titre={titre} chemin={liste} axes={feuille.config.lignes} onClose={() => setListe(null)} />
      ) : null}
    </section>
  );
}
