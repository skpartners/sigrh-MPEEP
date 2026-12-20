import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icone } from "../../../ui/Icone";
import { BOUTON_SECONDAIRE } from "../../../ui/Modale";
import { configVide, type ConfigTcd, type ResultatTcd } from "../moteur";

export const CARTE = "rounded-xl bg-surface-container-lowest border border-hairline shadow-sm";

export const CHAMP = "h-9 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-sm text-body-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

export type FeuilleTcd = {
  cle: string;
  id: number | null;
  nom: string;
  config: ConfigTcd;
  mien: boolean;
  auteur: string;
  modifiee: boolean;
};

export type Requete = Pick<ConfigTcd, "source" | "croisements" | "periodes">;

type Modele = { titre: string; detail: string; config: Partial<ConfigTcd> };

const MODELES: Modele[] = [
  { titre: "Effectif par type d'agent et par sexe", detail: "Dossiers agents", config: { source: "agents", lignes: ["corps"], colonnes: ["sexe"] } },
  {
    titre: "Pyramide des âges",
    detail: "Tranches d'âge, femmes et hommes",
    config: { source: "agents", lignes: ["tranche_age"], colonnes: ["sexe"], graphique: { ...configVide().graphique, forme: "empilee-horizontale" } },
  },
  {
    titre: "Âge moyen par catégorie",
    detail: "Moyenne et âge le plus élevé",
    config: {
      source: "agents",
      lignes: ["categorie"],
      valeurs: [{ mesure: "age", agregat: "moyenne", affichage: "valeur" }, { mesure: "age", agregat: "max", affichage: "valeur" }],
    },
  },
  {
    titre: "Jours d'absence par nature et par année",
    detail: "Absences",
    config: { source: "absences", lignes: ["nature"], colonnes: ["annee"], valeurs: [{ mesure: "jours", agregat: "somme", affichage: "valeur" }] },
  },
  {
    titre: "Actes par domaine et par statut",
    detail: "Part de chaque statut dans le domaine",
    config: {
      source: "actes",
      lignes: ["domaine"],
      colonnes: ["statut"],
      valeurs: [{ mesure: "nombre", agregat: "nombre", affichage: "pct_ligne" }],
      graphique: { ...configVide().graphique, forme: "pourcentage" },
    },
  },
];

export function resumeSelection(code: string, config: ConfigTcd, resultat: ResultatTcd): string {
  const choix = config.selections[code];
  const toutes = resultat.modalites[code] ?? [];
  if (!choix) return "(Tous)";
  const retenues = toutes.filter((valeur) => (choix.inclus ? choix.inclus.includes(valeur) : !(choix.exclus ?? []).includes(valeur)));
  if (retenues.length === toutes.length) return "(Tous)";
  if (retenues.length === 0) return "(Aucun)";
  if (retenues.length <= 2) return retenues.join(", ");
  return `${retenues.length} sur ${toutes.length}`;
}

export function Chargement() {
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Calcul du tableau">
      {Array.from({ length: 6 }, (_, indice) => <div key={indice} className="h-8 animate-pulse rounded bg-surface-container-low" />)}
    </div>
  );
}

export function Modeles({ onChoisir }: { onChoisir: (modele: Modele) => void }) {
  return (
    <div className="mb-5 rounded-lg border border-dashed border-outline-variant p-4">
      <p className="font-label-md text-label-md text-on-surface">Composez le tableau</p>
      <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
        Faites glisser des champs vers les zones Lignes, Colonnes et Filtres, et des mesures vers Valeurs. Ou partez d'un modèle :
      </p>
      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 2xl:grid-cols-3">
        {MODELES.map((modele) => (
          <button key={modele.titre} type="button" className="rounded-lg border border-hairline bg-surface-container-low/60 px-3 py-2 text-left hover:border-primary hover:bg-primary/5" onClick={() => onChoisir(modele)}>
            <span className="block font-label-md text-label-md text-on-surface">{modele.titre}</span>
            <span className="block font-body-sm text-body-sm text-on-surface-variant">{modele.detail}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function Case({ libelle, coche, onChange }: { libelle: string; coche: boolean; onChange: (valeur: boolean) => void }) {
  return (
    <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
      <input type="checkbox" className="size-4 accent-[var(--color-primary)]" checked={coche} onChange={(event) => onChange(event.target.checked)} />
      {libelle}
    </label>
  );
}

export function Deroulant({ libelle, icone, children }: { libelle: string; icone: string; children: ReactNode }) {
  const [ouvert, setOuvert] = useState(false);
  const boite = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ouvert) return;
    const dehors = (event: PointerEvent) => {
      if (!boite.current?.contains(event.target as Node)) setOuvert(false);
    };
    const clavier = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOuvert(false);
    };
    document.addEventListener("pointerdown", dehors);
    document.addEventListener("keydown", clavier);
    return () => {
      document.removeEventListener("pointerdown", dehors);
      document.removeEventListener("keydown", clavier);
    };
  }, [ouvert]);
  return (
    <div className="relative" ref={boite}>
      <button type="button" className={BOUTON_SECONDAIRE} aria-expanded={ouvert} aria-haspopup="dialog" onClick={() => setOuvert((valeur) => !valeur)}>
        <Icone nom={icone} className="text-lg" />
        {libelle}
        <Icone nom={ouvert ? "expand_less" : "expand_more"} />
      </button>
      {ouvert && (
        <div role="dialog" aria-label={libelle} className="menu-flottant absolute left-0 top-full z-50 mt-1 rounded-lg border p-1 shadow-lg">
          {children}
        </div>
      )}
    </div>
  );
}

/** Jeux de couleurs prêts à l'emploi, tous distinguables d'un coup d'œil (et par les daltoniens pour le premier). */
export const PALETTES = [
  { nom: "Marque", couleurs: ["#FF8200", "#009A44", "#B95E00", "#04532A"] },
  { nom: "Contrastée", couleurs: ["#2563EB", "#F59E0B", "#16A34A", "#DC2626", "#9333EA", "#0891B2", "#DB2777", "#65A30D"] },
  { nom: "Sobre", couleurs: ["#0F766E", "#B45309", "#1D4ED8", "#9F1239", "#4D7C0F", "#6D28D9", "#0369A1", "#A16207"] },
  { nom: "Pastel", couleurs: ["#93C5FD", "#FCD34D", "#86EFAC", "#FCA5A5", "#C4B5FD", "#67E8F9", "#F9A8D4", "#BEF264"] },
  { nom: "Tons chauds", couleurs: ["#7F1D1D", "#B91C1C", "#EA580C", "#F59E0B", "#FACC15", "#A16207", "#78350F", "#FB923C"] },
];
