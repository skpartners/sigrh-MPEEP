import { Icone } from "../../ui/Icone";

export type DelaisConges = {
  goulot: string;
  etapes: { etape: string; acteur: string; traitees: number; moyen: number | null; maximum: number | null; en_attente: number; attente_max: number | null }[];
};

const jours = (valeur: number | null) => (valeur === null ? "—" : `${String(valeur).replace(".", ",")} j`);

/** Temps passé à chaque étape du circuit des congés : l'étape où les demandes restent le plus longtemps est le goulot d'étranglement. */
export function DelaisCircuit({ delais }: { delais?: DelaisConges }) {
  if (!delais || delais.etapes.length === 0) return null;
  return (
    <section className="rounded-xl border border-hairline bg-surface-container-lowest p-5 space-y-3" aria-labelledby="titre-delais">
      <h2 id="titre-delais" className="flex items-center gap-2 font-headline-sm text-headline-sm text-on-surface">
        <Icone nom="timer" className="text-xl text-primary" />Délais de traitement par étape
      </h2>
      <div className="overflow-x-auto">
        <table className="w-full text-left font-body-sm text-body-sm">
          <thead className="text-on-surface-variant">
            <tr>
              <th className="py-2 pr-3 font-label-md text-label-md">Étape</th>
              <th className="py-2 pr-3 font-label-md text-label-md">Acteur</th>
              <th className="py-2 pr-3 font-label-md text-label-md">Traitées</th>
              <th className="py-2 pr-3 font-label-md text-label-md">Délai moyen</th>
              <th className="py-2 pr-3 font-label-md text-label-md">Plus long</th>
              <th className="py-2 font-label-md text-label-md">En attente</th>
            </tr>
          </thead>
          <tbody>
            {delais.etapes.map((ligne) => {
              const goulot = ligne.etape === delais.goulot;
              return (
                <tr key={ligne.etape} className={`border-t border-hairline ${goulot ? "bg-error-container/30" : ""}`}>
                  <td className="py-2 pr-3 font-semibold text-on-surface">
                    {ligne.etape}
                  </td>
                  <td className="py-2 pr-3 text-on-surface-variant">{ligne.acteur || "—"}</td>
                  <td className="py-2 pr-3 tabular-nums">{ligne.traitees}</td>
                  <td className="py-2 pr-3 tabular-nums">{jours(ligne.moyen)}</td>
                  <td className="py-2 pr-3 tabular-nums">{jours(ligne.maximum)}</td>
                  <td className="py-2 tabular-nums">{ligne.en_attente ? `${ligne.en_attente} · depuis ${ligne.attente_max} j au plus` : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
