import type { CSSProperties } from "react";
import { ActionsImport } from "./ImportAgents";

type Reglages = {
  peut_modifier: boolean;
  referentiel: { emplois_fonction_publique: number; emplois_ministere: number; grades: number };
};

const CARTE = "motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6";

/** Les emplois reconnus par la Fonction publique : le référentiel de base des dossiers, des besoins et de la dotation. */
export function CarteEmplois({ reglages }: { reglages: Reglages | undefined }) {
  const ref = reglages?.referentiel;
  return (
    <section className={CARTE} style={{ "--delay": "200ms" } as CSSProperties} aria-labelledby="titre-emplois">
      <h2 id="titre-emplois" className="font-headline-sm text-headline-sm text-on-surface">Emplois reconnus par la Fonction publique</h2>
      <dl className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-4 font-body-sm text-body-sm">
        <div className="rounded-lg bg-surface-container-low p-4"><dt className="text-on-surface-variant">Emplois reconnus par la Fonction publique</dt><dd className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{ref ? ref.emplois_fonction_publique.toLocaleString("fr-FR") : "—"}</dd></div>
        <div className="rounded-lg bg-surface-container-low p-4"><dt className="text-on-surface-variant">Emplois ajoutés par le ministère</dt><dd className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{ref ? ref.emplois_ministere.toLocaleString("fr-FR") : "—"}</dd></div>
        <div className="rounded-lg bg-surface-container-low p-4"><dt className="text-on-surface-variant">Grades</dt><dd className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{ref ? ref.grades.toLocaleString("fr-FR") : "—"}</dd></div>
      </dl>
      {reglages?.peut_modifier ? (
        <div className="mt-5">
          <ActionsImport
            modeleUrl="/api/v1/parametres/emplois/modele/"
            modeleNom="modele-emplois-fonction-publique.xlsx"
            importUrl="/api/v1/parametres/emplois/import/"
            titre="Charger les emplois reconnus"
            sousTitre="Une ligne crée un emploi, ou met à jour un emploi déjà nommé."
            aide="Le modèle a deux feuilles : Grades et Emplois. La famille se saisit par son code ou son libellé, le grade par son code (A4…). Les emplois chargés sont marqués « reconnus par la Fonction publique »."
            toastTitre="Emplois chargés"
            invalidations={[["parametres"], ["nomenclature"], ["structures"]]}
          />
        </div>
      ) : <p className="mt-5 font-body-sm text-body-sm text-on-surface-variant">Vous n'avez pas l'habilitation pour charger le référentiel.</p>}
    </section>
  );
}
