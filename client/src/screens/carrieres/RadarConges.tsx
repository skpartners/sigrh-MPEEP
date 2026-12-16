import { Icone } from "../../ui/Icone";
import { Skeleton } from "../../ui/Motion";

export type Trimestre = { titre: string; departs: number; texte: string; etat: string; ton: string };

const MOIS_COURTS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"];

/** Radar annuel des congés : départs et périodes critiques par trimestre, taux de présence mois par mois. */
export function RadarConges({
  chargement, trimestres = [], mensuel = [], seuil,
}: {
  chargement: boolean;
  trimestres?: Trimestre[];
  mensuel?: number[];
  seuil?: number;
}) {
  return (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-12 p-5 bg-surface-container-lowest rounded-lg shadow-sm space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-2">
                <div>
                  <h2 className="font-headline-sm text-headline-sm text-on-surface">Radar annuel des congés & périodes critiques</h2>
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {chargement
                  ? [0, 1, 2, 3].map((index) => <Skeleton key={index} className="h-28 w-full" />)
                  : trimestres.map((trimestre) => (
                      <div key={trimestre.titre} className="p-3 rounded bg-surface-container-low flex flex-col justify-between space-y-2">
                        <div className="flex items-center justify-between gap-2">
                          <span className={`font-label-md text-label-md font-bold ${trimestre.ton === "attention" ? "text-secondary" : "text-on-surface"}`}>{trimestre.titre}</span>
                          <span className={`px-2 py-0.5 rounded font-code-num text-code-num font-semibold whitespace-nowrap ${trimestre.ton === "attention" ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-primary-fixed text-on-primary-fixed"}`}>
                            {trimestre.departs} agent{trimestre.departs > 1 ? "s" : ""}
                          </span>
                        </div>
                        <p className="font-body-sm text-body-sm text-on-surface-variant">{trimestre.texte}</p>
                        <div className={`flex items-center gap-2 pt-1 font-label-sm text-label-sm font-medium ${trimestre.ton === "attention" ? "text-secondary" : "text-primary"}`}>
                          <Icone nom={trimestre.ton === "attention" ? "warning" : "check_circle"} className="text-sm" />
                          <span>{trimestre.etat}</span>
                        </div>
                      </div>
                    ))}
              </div>
              <div className="p-4 rounded bg-surface-container-lowest shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-on-surface">
                  <span className="font-label-md text-label-md font-semibold">Taux de présence mensuel (%)</span>
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-label-sm text-label-sm">
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded-sm bg-primary/70" aria-hidden="true" />
                      Conforme
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded-sm bg-attention" aria-hidden="true" />
                      Proche du seuil{seuil != null ? ` (${seuil} % à ${seuil + 5} %)` : ""}
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded-sm bg-error" aria-hidden="true" />
                      Sous le seuil{seuil != null ? ` (< ${seuil} %)` : ""}
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded-sm bg-primary ring-2 ring-primary ring-offset-1" aria-hidden="true" />
                      Mois en cours
                    </span>
                  </div>
                </div>
                <div className="w-full h-36 flex items-end gap-1 sm:gap-2 pt-4 px-1 sm:px-2">
                  {(mensuel).map((taux, index) => {
                    // Trois niveaux, trois couleurs franches : le mois en cours se repère à son contour et à son libellé.
                    const niveau = seuil == null ? "ok" : taux < seuil ? "sous" : taux < seuil + 5 ? "proche" : "ok";
                    const couleur = niveau === "sous" ? "bg-error" : niveau === "proche" ? "bg-attention" : "bg-primary/70";
                    const texte = niveau === "sous" ? "text-error" : niveau === "proche" ? "text-attention" : "text-on-surface-variant";
                    const courant = index === new Date().getMonth();
                    return (
                      <div key={MOIS_COURTS[index]} className="flex-1 min-w-0 flex flex-col items-center gap-1 h-full justify-end">
                        <span className={`hidden sm:inline font-code-num text-code-num ${niveau === "ok" ? (courant ? "text-primary font-bold" : "text-on-surface-variant") : `${texte} font-bold`}`}>{taux}%</span>
                        <div
                          className={`w-full rounded-t transition-[filter] duration-200 hover:brightness-110 ${couleur} ${courant ? "ring-2 ring-primary ring-offset-1" : ""}`}
                          style={{ height: `${taux}%` }}
                          title={`${MOIS_COURTS[index]} : ${taux} %${niveau === "sous" ? " (sous le seuil)" : niveau === "proche" ? " (proche du seuil)" : ""}`}
                        />
                        <span className={`font-label-sm text-label-sm ${courant ? "text-primary font-bold underline underline-offset-2" : niveau === "ok" ? "text-on-surface-variant" : `${texte} font-bold`}`}>{MOIS_COURTS[index]}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
  );
}
