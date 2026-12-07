import type { EntiteTutelle } from "../api/types";
import { Select } from "./Select";

export function rangerStructures(entites: EntiteTutelle[]): { item: EntiteTutelle; profondeur: number }[] {
  // Une structure dont le parent n'est pas dans la liste (liste filtrée, par programme par exemple) devient une racine :
  // sa branche reste ordonnée au lieu de se retrouver à plat.
  const codes = new Set(entites.map((item) => item.code));
  const parParent = new Map<string, EntiteTutelle[]>();
  for (const item of entites) {
    const cle = item.parent && codes.has(item.parent) ? item.parent : "";
    parParent.set(cle, [...(parParent.get(cle) ?? []), item]);
  }
  const resultat: { item: EntiteTutelle; profondeur: number }[] = [];
  const visiter = (parent: string, profondeur: number) => {
    for (const item of parParent.get(parent) ?? []) {
      resultat.push({ item, profondeur });
      visiter(item.code, profondeur + 1);
    }
  };
  visiter("", 0);
  const places = new Set(resultat.map((ligne) => ligne.item.code));
  for (const item of entites) {
    if (!places.has(item.code)) resultat.push({ item, profondeur: 0 });
  }
  return resultat;
}

function comparerNom(a: EntiteTutelle, b: EntiteTutelle): number {
  return a.nom.localeCompare(b.nom, "fr");
}

function directs(entites: EntiteTutelle[], parent: string): EntiteTutelle[] {
  if (!parent) {
    const codes = new Set(entites.map((item) => item.code));
    return entites.filter((item) => !item.parent || !codes.has(item.parent)).sort(comparerNom);
  }
  return entites.filter((item) => item.parent === parent).sort(comparerNom);
}

/** Les structures exclues disparaissent, leurs enfants remontent pour rester atteignables. */
function visibles(entites: EntiteTutelle[], parent: string, exclure: Set<string>): EntiteTutelle[] {
  const sortie: EntiteTutelle[] = [];
  for (const item of directs(entites, parent)) {
    if (exclure.has(item.code)) sortie.push(...visibles(entites, item.code, exclure));
    else sortie.push(item);
  }
  return sortie;
}

function cheminVers(entites: EntiteTutelle[], code: string): string[] {
  const parCode = new Map(entites.map((item) => [item.code, item]));
  const suite: string[] = [];
  const vus = new Set<string>();
  let courant = parCode.get(code);
  while (courant && !vus.has(courant.code)) {
    vus.add(courant.code);
    suite.unshift(courant.code);
    courant = courant.parent ? parCode.get(courant.parent) : undefined;
  }
  return suite;
}

function libelleNiveau(options: EntiteTutelle[]): string {
  const libelles = [...new Set(options.flatMap((item) => (item.niveau_libelle ? [item.niveau_libelle] : [])))];
  return libelles.length === 1 ? libelles[0] : "Structure";
}

/**
 * Une liste par niveau de l'organigramme. Le choix d'une structure ouvre le niveau qu'elle contient.
 * La valeur retenue est le dernier niveau choisi.
 */
export function CascadeStructures({
  entites,
  valeur,
  onChange,
  disabled,
  required,
  classeChamp,
  vide = "Choisir…",
  videSuite = "Rester ici",
  exclure = [],
  disposition = "grille",
}: {
  entites: EntiteTutelle[];
  valeur: string;
  onChange: (code: string) => void;
  disabled?: boolean;
  required?: boolean;
  classeChamp: string;
  vide?: string;
  videSuite?: string;
  exclure?: string[];
  disposition?: "grille" | "ligne";
}) {
  const interdits = new Set(exclure);
  const chemin = valeur ? cheminVers(entites, valeur) : [];
  const etages: { parent: string; options: EntiteTutelle[]; choix: string }[] = [];
  let parent = "";
  let reste = chemin;
  for (let index = 0; ; index += 1) {
    const options = visibles(entites, parent, interdits);
    if (options.length === 0) break;
    const choix = options.find((item) => reste.includes(item.code))?.code ?? "";
    etages.push({ parent: parent || `niveau-${index}`, options, choix });
    if (!choix) break;
    parent = choix;
    reste = reste.slice(reste.indexOf(choix) + 1);
  }
  if (etages.length === 0) {
    return (
      <label className="block space-y-1">
        <span className="font-label-sm text-label-sm text-on-surface-variant">Structure</span>
        <Select recherche className={classeChamp} disabled value="">
          <option value="">{vide}</option>
        </Select>
      </label>
    );
  }
  return (
    <div className={disposition === "ligne" ? "flex flex-wrap items-end gap-2" : "grid gap-3 sm:grid-cols-2"}>
      {etages.map((etage, index) => {
        const libelle = libelleNiveau(etage.options);
        return (
          <label key={etage.parent} className={disposition === "ligne" ? "flex min-w-52 flex-1 flex-col gap-1" : "block space-y-1"}>
            <span className="font-label-sm text-label-sm text-on-surface-variant">{libelle}</span>
            <Select
              recherche
              className={classeChamp}
              aria-label={libelle}
              required={required && index === 0}
              disabled={disabled}
              value={etage.choix}
              onChange={(event) => onChange(event.target.value || (index === 0 ? "" : etages[index - 1].choix))}
            >
              <option value="">{index === 0 ? vide : videSuite}</option>
              {etage.options.map((item) => <option key={item.code} value={item.code}>{item.nom}</option>)}
            </Select>
          </label>
        );
      })}
    </div>
  );
}
