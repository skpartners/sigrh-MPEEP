import { useMemo, useState } from "react";

/** Un responsable proposé comme destinataire ou relais : fiche, structure et niveau de cette structure. */
export type ResponsableChoix = {
  matricule: string;
  nom_complet: string;
  fonction: string;
  structure: string;
  niveau: string;
  niveau_libelle: string;
  /** Renseigné quand il a déjà reçu la communication : on ne le choisit pas une seconde fois. */
  deja?: boolean;
};

const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

/**
 * Liste de responsables à cocher, avec recherche et sélection par niveau (« tous les directeurs généraux », « tous les directeurs »…).
 * Sert à l'émetteur d'une communication personnalisée comme au responsable qui la relaie.
 */
export function ChoixResponsables({ responsables, choisis, onChange, libelle }: { responsables: ResponsableChoix[]; choisis: string[]; onChange: (valeur: string[]) => void; libelle: string }) {
  const [recherche, setRecherche] = useState("");
  const selection = useMemo(() => new Set(choisis), [choisis]);
  const terme = recherche.trim().toLowerCase();
  const visibles = responsables.filter((item) => !terme || `${item.nom_complet} ${item.fonction} ${item.structure} ${item.matricule}`.toLowerCase().includes(terme));
  const niveaux = useMemo(() => {
    const parNiveau = new Map<string, { libelle: string; matricules: string[] }>();
    for (const item of responsables) {
      if (item.deja) continue;
      const cle = item.niveau || "autre";
      const groupe = parNiveau.get(cle) ?? { libelle: item.niveau_libelle || "Autres structures", matricules: [] };
      groupe.matricules.push(item.matricule);
      parNiveau.set(cle, groupe);
    }
    return [...parNiveau.entries()];
  }, [responsables]);

  function basculer(matricule: string) {
    onChange(selection.has(matricule) ? choisis.filter((valeur) => valeur !== matricule) : [...choisis, matricule]);
  }
  function ajouterNiveau(matricules: string[]) {
    onChange([...new Set([...choisis, ...matricules])]);
  }

  return (
    <fieldset className="space-y-3">
      <legend className="font-label-md text-label-md text-on-surface">{libelle}</legend>
      <div className="flex flex-wrap items-center gap-2">
        <input className={`${CHAMP} sm:max-w-xs`} type="search" value={recherche} placeholder="Chercher un responsable ou une structure" aria-label="Chercher un responsable" onChange={(event) => setRecherche(event.target.value)} />
        {niveaux.map(([code, groupe]) => (
          <button key={code} type="button" className="rounded-full bg-surface-container px-3 py-1 font-label-md text-label-md text-on-surface-variant hover:bg-surface-container-high" onClick={() => ajouterNiveau(groupe.matricules)}>
            + Tous : {groupe.libelle.toLowerCase()} ({groupe.matricules.length})
          </button>
        ))}
        {choisis.length > 0 ? (
          <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => onChange([])}>Tout décocher</button>
        ) : null}
      </div>
      <ul className="max-h-64 divide-y divide-hairline overflow-auto rounded-lg border border-hairline bg-surface-container-lowest" aria-label="Responsables">
        {visibles.length === 0 ? <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">Aucun responsable ne correspond.</li> : null}
        {visibles.map((item) => (
          <li key={item.matricule}>
            <label className={`flex items-start gap-3 p-3 ${item.deja ? "opacity-60" : "cursor-pointer hover:bg-surface-container-low"}`}>
              <input type="checkbox" className="mt-1" checked={selection.has(item.matricule)} disabled={item.deja} onChange={() => basculer(item.matricule)} />
              <span className="min-w-0">
                <span className="block font-label-lg text-label-lg font-semibold text-on-surface">{item.nom_complet}</span>
                <span className="block font-body-sm text-body-sm text-on-surface-variant">
                  {[item.fonction, item.structure].filter(Boolean).join(" · ")}
                  {item.deja ? " · a déjà reçu la communication" : ""}
                </span>
              </span>
            </label>
          </li>
        ))}
      </ul>
      <p className="font-body-sm text-body-sm text-on-surface-variant">
        {choisis.length === 0 ? "Aucun responsable choisi." : `${choisis.length} responsable${choisis.length > 1 ? "s" : ""} choisi${choisis.length > 1 ? "s" : ""}.`}
      </p>
    </fieldset>
  );
}
