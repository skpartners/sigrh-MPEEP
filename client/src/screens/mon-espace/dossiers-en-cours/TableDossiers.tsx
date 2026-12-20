import { Link } from "react-router-dom";
import { dateCourte } from "../../../ui/format";
import { Icone } from "../../../ui/Icone";
import { BadgeNature, type Ligne, TON_STATUT, delaiTexte, jours } from "./commun";

/**
 * La table des dossiers : une ligne par dossier, la ligne entière ouvre le détail. L'objet est un vrai lien (clavier, clic du
 * milieu, nouvel onglet) ; le clic ailleurs sur la ligne fait la même chose. Un liseré rouge marque les dossiers en retard.
 */
export function TableDossiers({ lignes, traites, tachesSeules, onOuvrir }: { lignes: Ligne[]; traites: boolean; tachesSeules: boolean; onOuvrir: (id: number) => void }) {
  const entete = "whitespace-nowrap px-4 py-2.5 text-left font-label-sm text-label-sm font-semibold text-on-surface-variant";
  return (
    <div className="overflow-x-auto border-t border-hairline">
      <table className="w-full min-w-[60rem] border-collapse">
        <thead className="bg-surface-container-low">
          <tr>
            <th scope="col" className={entete}>Référence</th>
            <th scope="col" className={entete}>Objet</th>
            <th scope="col" className={entete}>{tachesSeules ? "Confiée à" : "Imputé à"}</th>
            <th scope="col" className={entete}>Statut</th>
            <th scope="col" className={entete}>Délai</th>
            <th scope="col" className={entete}>{traites ? "Traité en" : "Ouvert depuis"}</th>
            <th scope="col" className="w-10 px-2"><span className="sr-only">Ouvrir</span></th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((item) => {
            const retard = item.en_retard && item.statut !== "traite";
            const detail = item.nature === "tache" ? item.traitement : item.provenance;
            const autres = item.imputes.length - 2;
            return (
              <tr
                key={item.id}
                onClick={(event) => {
                  // Le lien de l'objet navigue déjà : ne pas ouvrir deux fois.
                  if (!(event.target as HTMLElement).closest("a")) onOuvrir(item.id);
                }}
                className="group cursor-pointer border-t border-hairline transition-colors hover:bg-surface-container-low"
              >
                <td className={`whitespace-nowrap px-4 py-3 align-top ${retard ? "shadow-[inset_3px_0_0_var(--color-error)]" : ""}`}>
                  <span className="block font-code-num text-label-sm text-on-surface-variant">{item.reference}</span>
                  <span className="mt-1 flex flex-wrap gap-1">
                    <BadgeNature nature={item.nature} libelle={item.nature_libelle} />
                    {item.urgent && item.statut !== "traite" ? <span className="rounded bg-error-container px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-error-container">Urgent</span> : null}
                  </span>
                </td>
                <td className="max-w-[26rem] px-4 py-3 align-top">
                  <Link
                    to={`?dossier=${item.id}`}
                    className="block font-label-lg text-label-lg font-bold text-on-surface group-hover:text-primary focus-visible:underline focus-visible:outline-none"
                  >
                    {item.objet}
                  </Link>
                  {detail ? <span className="mt-0.5 line-clamp-1 block font-body-sm text-body-sm text-on-surface-variant">{detail}</span> : null}
                </td>
                <td className="px-4 py-3 align-top">
                  {item.imputes.length === 0 ? (
                    <span className="font-body-sm text-body-sm italic text-on-surface-variant">{item.nature === "tache" ? "Pas encore confiée" : "Pas encore imputé"}</span>
                  ) : (
                    <ul className="space-y-0.5 font-body-sm text-body-sm text-on-surface">
                      {item.imputes.slice(0, 2).map((imputee) => (
                        <li key={imputee.nom_complet} className="flex items-center gap-1">
                          {imputee.terminee ? <Icone nom="check" className="shrink-0 text-base text-succes" /> : null}
                          <span className={imputee.terminee ? "text-on-surface-variant" : ""}>{imputee.nom_complet}</span>
                        </li>
                      ))}
                      {autres > 0 ? <li className="text-on-surface-variant">+ {autres} autre{autres > 1 ? "s" : ""}</li> : null}
                    </ul>
                  )}
                </td>
                <td className="px-4 py-3 align-top">
                  <span className={`inline-block rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[item.statut]}`}>{item.statut_libelle}</span>
                  {item.a_relancer ? <span className="mt-1 block font-label-sm text-label-sm font-bold text-on-tertiary-fixed-variant">À relancer</span> : null}
                </td>
                <td className="whitespace-nowrap px-4 py-3 align-top font-body-sm text-body-sm">
                  {delaiTexte(item) ? <span className={`block font-bold ${item.en_retard ? "text-error" : "text-on-surface"}`}>{delaiTexte(item)}</span> : null}
                  <span className="block text-on-surface-variant">{item.delai ? dateCourte(item.delai) : delaiTexte(item) ? "" : "—"}</span>
                </td>
                <td className="whitespace-nowrap px-4 py-3 align-top font-body-sm text-body-sm text-on-surface">{jours(item.jours_ouvert)}</td>
                <td className="px-2 py-3 align-middle text-on-surface-variant">
                  <Icone nom="chevron_right" className="text-xl transition-transform group-hover:translate-x-0.5 group-hover:text-primary max-lg:hidden" />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
