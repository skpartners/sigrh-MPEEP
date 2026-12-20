import { useMemo, useState } from "react";
import { Chargement as ChargementPanneau } from "../../../ui/Chargement";
import { Modale } from "../../../ui/Modale";
import { nombre } from "../../../ui/format";
import { AFFICHAGES_ORDONNES, AGREGATS_ORDONNES, libelleChamp, LIBELLES_AFFICHAGE, LIBELLES_AGREGAT, libelleValeur, textePeriode, type Periode, type Agregat, type Affichage, type ConfigTcd, type Cube, type SourceCatalogue } from "../moteur";
import { Select } from "../../../ui/Select";
import { CHAMP } from "./commun";

export function DialogueFiltre({ code, config, cube, source, onClose, onValider }: {
  code: string;
  config: ConfigTcd;
  cube: Cube | undefined;
  source: SourceCatalogue | undefined;
  onClose: () => void;
  onValider: (exclus: string[]) => void;
}) {
  const indice = cube?.champs.findIndex((champ) => champ.code === code) ?? -1;
  const comptes = useMemo(() => {
    const totaux = new Map<string, number>();
    if (!cube || indice < 0) return totaux;
    for (const groupe of cube.groupes) totaux.set(groupe.v[indice], (totaux.get(groupe.v[indice]) ?? 0) + groupe.n);
    return totaux;
  }, [cube, indice]);
  const modalites = useMemo(() => [...comptes.keys()].sort(new Intl.Collator("fr", { numeric: true }).compare), [comptes]);
  const choix = config.selections[code];
  const [exclus, setExclus] = useState<Set<string>>(() => new Set(
    choix?.inclus ? modalites.filter((valeur) => !choix.inclus?.includes(valeur)) : choix?.exclus ?? [],
  ));
  const [recherche, setRecherche] = useState("");
  const visibles = modalites.filter((valeur) => valeur.toLowerCase().includes(recherche.trim().toLowerCase()));
  const toutes = visibles.every((valeur) => !exclus.has(valeur));

  return (
    <Modale
      titre={`Filtrer : ${libelleChamp(code, source)}`}
      sousTitre="Décochez les éléments à masquer. Les totaux se recalculent sans eux."
      icone="filter_alt"
      taille="sm"
      onClose={onClose}
      onSubmit={() => onValider(modalites.filter((valeur) => exclus.has(valeur)))}
      libelleValider="Appliquer"
    >
      {!cube ? <ChargementPanneau libelle="Chargement des éléments…" /> : (
        <div className="space-y-3">
          <input className={`${CHAMP} w-full`} type="search" value={recherche} onChange={(event) => setRecherche(event.target.value)} placeholder="Rechercher un élément" aria-label="Rechercher un élément" />
          <label className="flex items-center gap-2 border-b border-hairline pb-2 font-label-md text-label-md text-on-surface">
            <input
              type="checkbox"
              className="size-4 accent-[var(--color-primary)]"
              checked={toutes}
              onChange={() => setExclus((courant) => {
                const suivant = new Set(courant);
                visibles.forEach((valeur) => (toutes ? suivant.add(valeur) : suivant.delete(valeur)));
                return suivant;
              })}
            />
            (Tout sélectionner)
          </label>
          <ul className="max-h-72 space-y-1 overflow-y-auto">
            {visibles.map((valeur) => (
              <li key={valeur}>
                <label className="flex items-center gap-2 rounded px-1 py-0.5 font-body-sm text-body-sm text-on-surface hover:bg-surface-container-low">
                  <input
                    type="checkbox"
                    className="size-4 accent-[var(--color-primary)]"
                    checked={!exclus.has(valeur)}
                    onChange={(event) => setExclus((courant) => {
                      const suivant = new Set(courant);
                      if (event.target.checked) suivant.delete(valeur);
                      else suivant.add(valeur);
                      return suivant;
                    })}
                  />
                  <span className="flex-1">{valeur}</span>
                  <span className="font-code-num text-code-num text-on-surface-variant">{nombre(comptes.get(valeur) ?? 0)}</span>
                </label>
              </li>
            ))}
          </ul>
          {exclus.size === modalites.length && modalites.length > 0 && (
            <p className="font-body-sm text-body-sm text-error">Tous les éléments sont masqués : le tableau sera vide.</p>
          )}
        </div>
      )}
    </Modale>
  );
}

export function DialoguePeriode({ libelle, annees, initiale, onClose, onValider }: {
  libelle: string;
  annees: number[];
  initiale: Periode;
  onClose: () => void;
  onValider: (periode: Periode) => void;
}) {
  const [de, setDe] = useState(initiale.de);
  const [a, setA] = useState(initiale.a);
  const lire = (texte: string) => (texte ? Number(texte) : null);
  const choix = { de: de !== null && a !== null && de > a ? a : de, a: de !== null && a !== null && de > a ? de : a };
  return (
    <Modale
      titre={`Période : ${libelle}`}
      sousTitre="Seuls les enregistrements de ces années comptent : champ oui / non, totaux par agent et champs détaillés."
      icone="date_range"
      taille="sm"
      onClose={onClose}
      onSubmit={() => onValider(choix)}
      libelleValider="Appliquer"
    >
      {annees.length === 0 ? (
        <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun enregistrement daté dans cette source.</p>
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
            De
            <Select className={CHAMP} value={de ?? ""} onChange={(event) => setDe(lire(event.target.value))}>
              <option value="">Le début</option>
              {[...annees].sort((x, y) => x - y).map((annee) => <option key={annee} value={annee}>{annee}</option>)}
            </Select>
          </label>
          <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
            À
            <Select className={CHAMP} value={a ?? ""} onChange={(event) => setA(lire(event.target.value))}>
              <option value="">Aujourd'hui</option>
              {annees.map((annee) => <option key={annee} value={annee}>{annee}</option>)}
            </Select>
          </label>
        </div>
      )}
      <p className="mt-3 font-body-sm text-body-sm text-on-surface-variant">
        {textePeriode(choix) ? `Période retenue : ${textePeriode(choix)}.` : "Toutes les années sont retenues."}
      </p>
    </Modale>
  );
}

export function DialogueValeur({ indice, config, source, onClose, onValider }: {
  indice: number;
  config: ConfigTcd;
  source: SourceCatalogue | undefined;
  onClose: () => void;
  onValider: (valeur: ConfigTcd["valeurs"][number]) => void;
}) {
  const initiale = config.valeurs[indice];
  const [mesure, setMesure] = useState(initiale.mesure);
  const [agregat, setAgregat] = useState<Agregat>(initiale.agregat);
  const [affichage, setAffichage] = useState<Affichage>(initiale.affichage);
  const numerique = source?.mesures.find((item) => item.code === mesure)?.numerique ?? false;
  const calcul = numerique ? agregat : "nombre";
  return (
    <Modale
      titre="Paramètres des valeurs"
      sousTitre={libelleValeur({ mesure, agregat: calcul, affichage }, source)}
      icone="functions"
      taille="sm"
      onClose={onClose}
      onSubmit={() => onValider({ mesure, agregat: calcul, affichage })}
      libelleValider="Appliquer"
    >
      <div className="space-y-4">
        <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
          Mesure
          <Select className={CHAMP} value={mesure} onChange={(event) => setMesure(event.target.value)}>
            {(source?.mesures ?? []).map((item) => <option key={item.code} value={item.code}>{item.code === "nombre" ? "Nombre d'enregistrements" : item.libelle}</option>)}
          </Select>
        </label>
        <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
          Synthèse par
          <Select className={CHAMP} value={calcul} disabled={!numerique} onChange={(event) => setAgregat(event.target.value as Agregat)}>
            {AGREGATS_ORDONNES.filter((item) => numerique || item === "nombre").map((item) => (
              <option key={item} value={item}>{item === "nombre" && numerique ? "Nombre de valeurs renseignées" : LIBELLES_AGREGAT[item]}</option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
          Afficher les valeurs
          <Select className={CHAMP} value={affichage} onChange={(event) => setAffichage(event.target.value as Affichage)}>
            {AFFICHAGES_ORDONNES.map((item) => <option key={item} value={item}>{LIBELLES_AFFICHAGE[item]}</option>)}
          </Select>
        </label>
      </div>
    </Modale>
  );
}
