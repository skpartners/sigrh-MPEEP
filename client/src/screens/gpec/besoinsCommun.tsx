import { Fragment, useMemo, useState } from "react";
import { Icone } from "../../ui/Icone";
import { dateCourte, nombre, pluriel } from "../../ui/format";

export type CampagneBesoins = {
  exercice: number;
  ouverte: boolean;
  cloturee: boolean;
  limite_depassee: boolean;
  cadrage: string;
  ouverte_le: string | null;
  limite: string | null;
};

export type Effectifs = { fonctionnaires: number; total: number };

export type NoeudBesoins = {
  id: number;
  nom: string;
  niveau: string;
  niveau_libelle: string;
  responsable: string;
  a_un_responsable: boolean;
  repond: boolean;
  fiches: number;
  lignes: { reference: string; emploi: string; emploi_code: string; grade: string; motif: string; fonctionnaires: number; auteur: string; depose_le: string }[];
  propre: Effectifs;
  cumul: Effectifs;
  enfants: NoeudBesoins[];
};

export type FicheBesoins = {
  reference: string;
  entite: { id: number; nom: string };
  chemin: string[];
  emploi: { code: string; libelle: string };
  profil: string;
  grade: string;
  motif: string;
  fonctionnaires: number;
  volume: number;
  auteur: string;
  depose_le: string;
};

export type EmploiBesoins = { code: string; libelle: string; grade: string; fonctionnaires: number; total: number; structures: number };

export type TotauxBesoins = { structures: number; reponses: number; fonctionnaires: number; volume: number };

export const LIBELLE_ETAT = (campagne: CampagneBesoins | null): string => {
  if (!campagne) return "Aucun appel lancé";
  if (campagne.cloturee) return "Appel clos";
  if (campagne.limite_depassee) return "Date limite dépassée";
  return "Appel ouvert";
};

function Etat({ n }: { n: NoeudBesoins }) {
  if (!n.a_un_responsable) return <span className="text-on-surface-variant">Sans responsable</span>;
  return (
    <span className={`inline-flex px-2 py-0.5 rounded font-label-sm text-label-sm font-bold ${n.repond ? "bg-primary-fixed text-on-primary-fixed" : "bg-secondary-fixed text-on-secondary-fixed"}`}>
      {n.repond ? "A répondu" : "En attente"}
    </span>
  );
}

type LigneBesoin = NoeudBesoins["lignes"][number];

/** La modification d'un besoin depuis le tableau ; sa suppression se fait depuis la fenêtre de modification. */
export type ActionsBesoin = {
  modifier: (noeud: NoeudBesoins, ligne: LigneBesoin) => void;
};

const cleEmploi = (code: string, libelle: string) => code || libelle;

/** Pour chaque structure, les fonctionnaires demandés par emploi, sous-structures comprises. */
function cumulsParEmploi(arbre: NoeudBesoins[]): Map<number, Map<string, number>> {
  const cumuls = new Map<number, Map<string, number>>();
  const visiter = (n: NoeudBesoins): Map<string, number> => {
    const somme = new Map<string, number>();
    const ajouter = (cle: string, valeur: number) => somme.set(cle, (somme.get(cle) ?? 0) + valeur);
    n.lignes.forEach((l) => ajouter(cleEmploi(l.emploi_code, l.emploi), l.fonctionnaires));
    n.enfants.forEach((enfant) => visiter(enfant).forEach((valeur, cle) => ajouter(cle, valeur)));
    cumuls.set(n.id, somme);
    return somme;
  };
  arbre.forEach(visiter);
  return cumuls;
}

// Fonds opaques : la colonne des structures reste visible et masque ce qui défile dessous.
const FOND = "bg-surface-container-lowest";
const FOND_GROUPE = "bg-surface-container-low";
const STRUCTURE = "sticky left-0 z-10 pr-4 min-w-60";

/**
 * Les besoins croisés : une ligne par structure (direction › sous-direction › service), une colonne par emploi demandé.
 * Chaque niveau se termine par une ligne de total qui remonte celui de ses structures ; le total général donne le total par emploi.
 */
export function TableauBesoins({ arbre, emplois, actions }: { arbre: NoeudBesoins[]; emplois: EmploiBesoins[]; actions?: ActionsBesoin }) {
  const [ouverts, setOuverts] = useState<Set<number>>(new Set());
  const cumuls = useMemo(() => cumulsParEmploi(arbre), [arbre]);
  const colonnes = emplois.map((e) => ({ ...e, cle: cleEmploi(e.code, e.libelle) }));
  const basculer = (id: number) => setOuverts((actuel) => {
    const suivant = new Set(actuel);
    if (!suivant.delete(id)) suivant.add(id);
    return suivant;
  });
  const marge = (profondeur: number) => ({ paddingLeft: `${profondeur * 1.25}rem` });
  const valeur = (v: number, fort = false) => (v ? <span className={fort ? "font-bold" : "font-semibold"}>{nombre(v)}</span> : <span className="text-on-surface-variant/70">—</span>);

  function intitule(n: NoeudBesoins, groupe: boolean) {
    const ferme = !ouverts.has(n.id);
    return (
      <span className="inline-flex items-start gap-1.5">
        {groupe ? (
          <button type="button" aria-label={ferme ? `Déplier ${n.nom}` : `Replier ${n.nom}`} aria-expanded={!ferme} className="p-0.5 rounded text-on-surface-variant hover:text-primary" onClick={() => basculer(n.id)}>
            <Icone nom={ferme ? "chevron_right" : "expand_more"} className="text-lg" />
          </button>
        ) : <span className="w-6 shrink-0" />}
        <span>
          <span className={`block text-on-surface ${groupe ? "font-semibold" : ""}`}>{n.nom}</span>
          <span className="block text-on-surface-variant">{n.niveau_libelle}{n.responsable ? ` · ${n.responsable}` : ""}</span>
        </span>
      </span>
    );
  }

  /** Les besoins exprimés par la structure elle-même ; un nombre s'ouvre pour modifier le besoin. */
  function propres(n: NoeudBesoins) {
    return (
      <>
        {colonnes.map((c) => {
          const besoins = n.lignes.filter((l) => cleEmploi(l.emploi_code, l.emploi) === c.cle);
          const total = besoins.reduce((somme, l) => somme + l.fonctionnaires, 0);
          const detail = besoins.map((l) => [l.motif, [l.auteur, dateCourte(l.depose_le)].filter(Boolean).join(" · ")].filter(Boolean).join("\n")).join("\n\n");
          return (
            <td key={c.cle} className="py-2.5 px-3 text-right" title={detail || undefined}>
              {actions && besoins.length ? (
                <button type="button" aria-label={`Modifier le besoin ${c.libelle} de ${n.nom}`} className="px-1.5 py-0.5 rounded font-semibold text-primary underline decoration-dotted underline-offset-4 hover:bg-surface-container" onClick={() => actions.modifier(n, besoins[0])}>
                  {nombre(total)}
                </button>
              ) : valeur(total)}
            </td>
          );
        })}
        <td className="py-2.5 px-3 text-right">{valeur(n.propre.fonctionnaires, true)}</td>
      </>
    );
  }

  /** Les besoins de la structure et de ses sous-structures. */
  function cumul(n: NoeudBesoins) {
    const parEmploi = cumuls.get(n.id);
    return (
      <>
        {colonnes.map((c) => <td key={c.cle} className="py-2.5 px-3 text-right">{valeur(parEmploi?.get(c.cle) ?? 0, true)}</td>)}
        <td className="py-2.5 px-3 text-right">{valeur(n.cumul.fonctionnaires, true)}</td>
      </>
    );
  }

  function lignes(noeuds: NoeudBesoins[], profondeur: number) {
    return noeuds.map((n) => {
      if (n.enfants.length === 0) {
        return (
          <tr key={n.id} className="border-b border-hairline align-top">
            <td className={`${STRUCTURE} ${FOND} py-2.5`} style={marge(profondeur)}>{intitule(n, false)}</td>
            {propres(n)}
            <td className="py-2.5 pl-3"><Etat n={n} /></td>
          </tr>
        );
      }
      const ferme = !ouverts.has(n.id);
      return (
        <Fragment key={n.id}>
          <tr className={`border-b border-hairline align-top ${FOND_GROUPE}`}>
            <td className={`${STRUCTURE} ${FOND_GROUPE} py-2.5`} style={marge(profondeur)}>{intitule(n, true)}</td>
            {ferme ? cumul(n) : <td colSpan={colonnes.length + 1} />}
            <td className="py-2.5 pl-3">{ferme ? null : <Etat n={n} />}</td>
          </tr>
          {ferme ? null : (
            <>
              {n.propre.total > 0 ? (
                <tr className="border-b border-hairline align-top">
                  <td className={`${STRUCTURE} ${FOND} py-2.5 text-on-surface`} style={marge(profondeur + 1)}><span className="inline-flex gap-1.5"><span className="w-6 shrink-0" />Besoins propres de {n.nom}</span></td>
                  {propres(n)}
                  <td />
                </tr>
              ) : null}
              {lignes(n.enfants, profondeur + 1)}
              <tr className={`border-b border-hairline align-top font-bold text-on-surface ${FOND_GROUPE}`}>
                <td className={`${STRUCTURE} ${FOND_GROUPE} py-2.5`} style={marge(profondeur + 1)}><span className="inline-flex gap-1.5"><span className="w-6 shrink-0" />Total {n.nom}</span></td>
                {cumul(n)}
                <td />
              </tr>
            </>
          )}
        </Fragment>
      );
    });
  }

  const totalGeneral = arbre.reduce((somme, n) => somme + n.cumul.fonctionnaires, 0);

  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full text-left font-body-sm text-body-sm">
          <thead>
            <tr className="border-b border-hairline text-on-surface-variant font-label-sm align-bottom">
              <th className={`${STRUCTURE} ${FOND} py-2 font-medium`}>Structure</th>
              {colonnes.map((c) => (
                <th key={c.cle} className="py-2 px-3 font-medium text-right min-w-28 max-w-44">
                  <span className="block text-on-surface">{c.libelle}</span>
                  <span className="block font-normal">{[c.grade, pluriel(c.structures, "structure")].filter(Boolean).join(" · ")}</span>
                </th>
              ))}
              <th className="py-2 px-3 font-medium text-right">Total</th>
              <th className="py-2 pl-3 font-medium">Réponse</th>
            </tr>
          </thead>
          <tbody>
            {arbre.length === 0 ? <tr><td colSpan={colonnes.length + 3} className="py-6 text-on-surface-variant">Aucune structure à afficher.</td></tr> : lignes(arbre, 0)}
          </tbody>
          {arbre.length > 1 ? (
            <tfoot>
              <tr className="font-bold text-on-surface">
                <td className={`${STRUCTURE} ${FOND} py-3`}><span className="inline-flex gap-1.5"><span className="w-6 shrink-0" />Total général</span></td>
                {colonnes.map((c) => <td key={c.cle} className="py-3 px-3 text-right">{valeur(arbre.reduce((somme, n) => somme + (cumuls.get(n.id)?.get(c.cle) ?? 0), 0), true)}</td>)}
                <td className="py-3 px-3 text-right">{valeur(totalGeneral, true)}</td>
                <td />
              </tr>
            </tfoot>
          ) : null}
        </table>
      </div>
      <p className="mt-3 font-body-sm text-body-sm text-on-surface-variant">
        {colonnes.length === 0 ? "Aucun besoin exprimé pour le moment." : actions ? "Cliquez sur un nombre pour modifier ou supprimer le besoin ; survolez-le pour voir son motif." : "Survolez un nombre pour voir le motif du besoin."}
      </p>
    </>
  );
}

export function dateLimite(campagne: CampagneBesoins | null): string {
  return campagne?.limite ? dateCourte(campagne.limite) : "—";
}
