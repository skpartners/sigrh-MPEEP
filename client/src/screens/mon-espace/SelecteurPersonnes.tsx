import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { Icone } from "../../ui/Icone";

export type Personne = { matricule: string; nom_complet: string; fonction: string; structure: string };
export type Service = { id: number; nom: string; niveau: string; responsables: Personne[] };
export type Perimetre = { de: Personne; collaborateurs: Personne[]; services: Service[] };
/** Ce que l'on peut choisir : `a` les collaborateurs et services à qui imputer, `responsable` qui suit ou exécute, `de` au nom de qui l'on impute. */
export type Usage = "a" | "responsable" | "de";

const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

/**
 * Le périmètre de celui qui impute : ses collaborateurs et ses services, rien de plus. `de` est le matricule de celui qui a décidé
 * l'imputation quand on la saisit pour son compte (la secrétaire pour son directeur) ; vide, c'est soi-même.
 */
export function usePerimetre(usage: Usage, de: string) {
  return useQuery({
    queryKey: ["dossiers-destinataires", usage, de],
    queryFn: () => api<Perimetre>(`/api/v1/dossiers/destinataires/?usage=${usage}&de=${encodeURIComponent(de)}`),
  });
}

/**
 * Choix d'une personne parmi celles que l'on peut désigner : le responsable du suivi ou de l'exécution, celui au nom de qui l'on
 * impute. `unique` n'en garde qu'une ; sinon la sélection s'allonge en pastilles que l'on retire d'un clic.
 */
export function SelecteurPersonnes({ libelle, valeur, onChange, unique = false, aide, usage = "responsable", de = "" }: {
  libelle: string;
  valeur: Personne[];
  onChange: (valeur: Personne[]) => void;
  unique?: boolean;
  aide?: string;
  usage?: Usage;
  de?: string;
}) {
  const [recherche, setRecherche] = useState("");
  const perimetre = usePerimetre(usage, de);
  const terme = recherche.trim().toLowerCase();
  const choisis = new Set(valeur.map((item) => item.matricule));
  const proposes = (perimetre.data?.collaborateurs ?? [])
    .filter((item) => !choisis.has(item.matricule))
    .filter((item) => !terme || [item.nom_complet, item.matricule, item.fonction, item.structure].some((texte) => texte.toLowerCase().includes(terme)));

  function ajouter(personne: Personne) {
    onChange(unique ? [personne] : [...valeur, personne]);
    setRecherche("");
  }

  return (
    <div className="space-y-2">
      <span className="block font-label-md text-label-md text-on-surface">{libelle}</span>
      {valeur.length > 0 ? (
        <ul className="flex flex-wrap gap-2" aria-label={libelle}>
          {valeur.map((personne) => (
            <li key={personne.matricule} className="inline-flex items-center gap-1 rounded-full bg-primary-fixed/50 py-1 pl-3 pr-1 font-label-md text-label-md text-on-surface">
              {personne.nom_complet}
              <button type="button" className="rounded-full p-0.5 text-on-surface-variant hover:bg-surface-container-high hover:text-error" aria-label={`Retirer ${personne.nom_complet}`} onClick={() => onChange(valeur.filter((item) => item.matricule !== personne.matricule))}>
                <Icone nom="close" className="text-base" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {unique && valeur.length > 0 ? null : (
        <>
          <input className={CHAMP} type="search" value={recherche} onChange={(event) => setRecherche(event.target.value)} placeholder="Nom ou matricule" aria-label={`Chercher : ${libelle}`} />
          <ul className="max-h-48 divide-y divide-hairline overflow-auto rounded-lg border border-hairline bg-surface-container-lowest">
            {perimetre.isPending ? <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">Chargement…</li> : null}
            {perimetre.isError ? <li className="p-3 font-body-sm text-body-sm text-error">La liste n'a pas pu être chargée.</li> : null}
            {perimetre.isSuccess && proposes.length === 0 ? (
              <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">
                {terme ? "Personne ne correspond." : usage === "de" ? "Vous imputez en votre propre nom." : "Personne d'autre dans vos collaborateurs et vos services."}
              </li>
            ) : null}
            {proposes.map((personne) => (
              <li key={personne.matricule}>
                <button type="button" className="flex w-full flex-col items-start px-3 py-2 text-left hover:bg-surface-container-low" onClick={() => ajouter(personne)}>
                  <span className="font-label-md text-label-md font-semibold text-on-surface">{personne.nom_complet} <span className="font-code-num text-on-surface-variant">{personne.matricule}</span></span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      {aide ? <p className="font-body-sm text-body-sm text-on-surface-variant">{aide}</p> : null}
    </div>
  );
}
