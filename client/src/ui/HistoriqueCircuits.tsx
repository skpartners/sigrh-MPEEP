import { useState, type ReactNode } from "react";
import { FilVisas, type VisaFil } from "./FilVisas";
import { Icone } from "./Icone";
import { BOUTON_SECONDAIRE, Modale } from "./Modale";

export type EtapeParcours = { libelle: string; fait: boolean; refus?: boolean; par?: string; le?: string; detail?: string };

export type LigneHistorique = {
  cle: string;
  reference: string;
  nature: string;
  /** Agent concerné : colonne affichée seulement quand elle est renseignée sur au moins une ligne. */
  agent?: string;
  periode?: string;
  /** Issue : « Remis à l'agent », « Accordée », « Refusée »… */
  issue: string;
  refuse?: boolean;
  /** Date de fin du circuit (déjà formatée). */
  le?: string;
  parcours: EtapeParcours[];
  circuit: VisaFil[];
  /** Boutons propres à la ligne (aperçu de l'acte scanné…). */
  actions?: ReactNode;
};

function dateLisible(date?: string): string {
  if (!date) return "";
  const [annee, mois, jour] = date.slice(0, 10).split("-");
  return jour && mois && annee ? `${jour}/${mois}/${annee}` : date;
}

/** Le parcours simple : la liste des étapes, de la requête jusqu'à la fin. */
function Parcours({ etapes }: { etapes: EtapeParcours[] }) {
  return (
    <ol className="space-y-2" aria-label="Parcours">
      {etapes.map((etape, index) => (
        <li key={`${etape.libelle}-${index}`} className="flex flex-wrap items-center gap-2 font-body-sm text-body-sm">
          <Icone nom={etape.refus ? "cancel" : etape.fait ? "check_circle" : "radio_button_unchecked"} className={`text-lg ${etape.refus ? "text-error" : etape.fait ? "text-primary" : "text-on-surface-variant"}`} />
          <span className={etape.fait || etape.refus ? "font-semibold text-on-surface" : "text-on-surface-variant"}>{etape.libelle}</span>
          {etape.par || etape.le ? <span className="text-on-surface-variant">· {[etape.par, etape.le ? `le ${dateLisible(etape.le)}` : ""].filter(Boolean).join(", ")}</span> : null}
          {etape.detail ? <span className="basis-full pl-7 text-on-surface-variant italic">{etape.detail}</span> : null}
        </li>
      ))}
    </ol>
  );
}

/**
 * Historique des circuits terminés : une ligne par demande, avec deux boutons pour relire le parcours (liste simple)
 * ou le circuit (la frise des étapes avec les délais).
 */
export function HistoriqueCircuits({ titre, lignes, vide = "Aucun dossier traité pour le moment." }: { titre: string; lignes: LigneHistorique[]; vide?: string }) {
  const [vue, setVue] = useState<{ ligne: LigneHistorique; mode: "parcours" | "circuit" } | null>(null);
  const avecAgent = lignes.some((ligne) => ligne.agent);

  return (
    <section className="space-y-3" aria-labelledby={`historique-${titre}`}>
      <h2 id={`historique-${titre}`} className="flex items-center gap-2 rounded-lg bg-surface-container-high px-4 py-2.5 font-headline-sm text-headline-sm font-bold text-on-surface">
        <Icone nom="history" className="text-xl" />{titre} ({lignes.length})
      </h2>
      {lignes.length === 0 ? (
        <p className="font-body-sm text-body-sm text-on-surface-variant">{vide}</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-hairline bg-surface-container-lowest">
          <table className="w-full text-left font-body-sm text-body-sm">
            <thead className="bg-surface-container-low font-label-sm text-label-sm text-on-surface-variant">
              <tr>
                <th scope="col" className="px-4 py-2.5">Référence</th>
                {avecAgent ? <th scope="col" className="px-4 py-2.5">Agent</th> : null}
                <th scope="col" className="px-4 py-2.5">Demande</th>
                <th scope="col" className="px-4 py-2.5">Issue</th>
                <th scope="col" className="px-4 py-2.5">Terminé le</th>
                <th scope="col" className="px-4 py-2.5 text-right">Consulter</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {lignes.map((ligne) => (
                <tr key={ligne.cle}>
                  <td className="whitespace-nowrap px-4 py-3 font-code-num text-code-num text-on-surface">#{ligne.reference}</td>
                  {avecAgent ? <td className="px-4 py-3 text-on-surface">{ligne.agent}</td> : null}
                  <td className="px-4 py-3 text-on-surface">
                    {ligne.nature}
                    {ligne.periode ? <span className="block text-on-surface-variant">{ligne.periode}</span> : null}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`rounded px-2.5 py-1 font-label-sm text-label-sm font-bold ${ligne.refuse ? "bg-error-container text-on-error-container" : "bg-primary-fixed text-on-primary-fixed-variant"}`}>{ligne.issue}</span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-on-surface-variant">{ligne.le ? dateLisible(ligne.le) : "—"}</td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap justify-end gap-2">
                      <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setVue({ ligne, mode: "parcours" })}>
                        <Icone nom="format_list_bulleted" className="text-lg" />Parcours
                      </button>
                      <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setVue({ ligne, mode: "circuit" })}>
                        <Icone nom="account_tree" className="text-lg" />Circuit
                      </button>
                      {ligne.actions}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {vue ? (
        <Modale
          titre={vue.mode === "parcours" ? "Parcours" : "Circuit"}
          sousTitre={`${vue.ligne.nature} · #${vue.ligne.reference}${vue.ligne.agent ? ` · ${vue.ligne.agent}` : ""}`}
          icone={vue.mode === "parcours" ? "format_list_bulleted" : "account_tree"}
          taille="2xl"
          onClose={() => setVue(null)}
          pied={<button type="button" className={BOUTON_SECONDAIRE} onClick={() => setVue(null)}>Fermer</button>}
        >
          {vue.mode === "parcours" ? (
            <Parcours etapes={vue.ligne.parcours} />
          ) : (
            <FilVisas
              visas={vue.ligne.circuit.map((visa) => ({ ...visa, etat: /refus|sans suite/i.test(visa.avis) ? "refus" : vue.ligne.refuse ? undefined : "ok" }))}
              enCours={false}
              libelle={`Circuit de la demande ${vue.ligne.reference}`}
            />
          )}
        </Modale>
      ) : null}
    </section>
  );
}
