import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";

type Ligne = { id: number; le: string; lecteur: string; lecteur_nom: string; matricule: string; agent_nom: string; rubrique: string; prechargement: boolean; adresse: string };

/** Qui a lu le dossier de qui. Les 200 lignes les plus récentes, filtrables par matricule. */
export function JournalConsultations() {
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const journal = useQuery({
    queryKey: ["consultations", recherche],
    queryFn: () => api<{ lignes: Ligne[] }>(`/api/v1/parametres/consultations/?matricule=${encodeURIComponent(recherche)}`),
  });
  const lignes = journal.data?.lignes ?? [];
  return (
    <section className="motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6" aria-labelledby="titre-consultations">
      <h2 id="titre-consultations" className="font-headline-sm text-headline-sm text-on-surface">Journal des consultations</h2>
      <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
        Lectures de dossiers par une autre personne que leur titulaire. « Préchargé » : copie prise pour le hors ligne, sans affichage.
      </p>
      <form className="mt-4 flex flex-wrap gap-2" onSubmit={(event) => { event.preventDefault(); setRecherche(saisie.trim()); }}>
        <input
          className="h-10 min-w-56 rounded border border-outline-variant bg-surface-container-lowest px-3 font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
          aria-label="Matricule de l'agent ou du lecteur"
          placeholder="Matricule (agent ou lecteur)"
          value={saisie}
          onChange={(event) => setSaisie(event.target.value)}
        />
        <button type="submit" className="rounded-xl bg-primary px-4 py-2 font-label-md text-label-md font-semibold text-on-primary">Chercher</button>
      </form>
      {journal.isError ? <p role="alert" className="mt-3 text-error">Le journal n'a pas pu être lu.</p> : null}
      {journal.data && !lignes.length ? <p className="mt-3 text-on-surface-variant">Aucune consultation enregistrée.</p> : null}
      {lignes.length ? (
        <div className="mt-4 max-h-96 overflow-auto">
          <table className="w-full text-left font-body-sm text-body-sm">
            <thead className="sticky top-0 bg-surface-container-lowest text-on-surface-variant">
              <tr><th className="py-2 pr-3">Date</th><th className="py-2 pr-3">Lecteur</th><th className="py-2 pr-3">Dossier consulté</th><th className="py-2">Page</th></tr>
            </thead>
            <tbody>
              {lignes.map((ligne) => (
                <tr key={ligne.id} className="border-t border-hairline">
                  <td className="py-2 pr-3 whitespace-nowrap">{new Date(ligne.le).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" })}</td>
                  <td className="py-2 pr-3">{ligne.lecteur_nom || ligne.lecteur} <span className="text-on-surface-variant">{ligne.lecteur}</span></td>
                  <td className="py-2 pr-3">{ligne.agent_nom || ligne.matricule} <span className="text-on-surface-variant">{ligne.matricule}</span></td>
                  <td className="py-2">{ligne.rubrique.replaceAll("_", " ")}{ligne.prechargement ? " · préchargé" : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
