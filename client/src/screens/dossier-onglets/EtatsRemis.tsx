import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { Modale } from "../../ui/Modale";

type EtatRemis = {
  id: string;
  reference: string;
  edite_le: string;
  edite_par: string;
  empreinte: string;
  revoque_le: string | null;
  motif: string;
};

function quand(iso: string): string {
  return new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** États (PDF) remis pour un agent : chacun porte un QR code ; le gestionnaire du dossier peut en révoquer un. */
export function EtatsRemis({ matricule, onClose }: { matricule: string; onClose: () => void }) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const cle = ["etats-remis", matricule];
  const requete = useQuery({ queryKey: cle, queryFn: () => api<EtatRemis[]>(`/api/v1/agents/${encodeURIComponent(matricule)}/etats/`) });
  const [enRevocation, setEnRevocation] = useState<string | null>(null);
  const [motif, setMotif] = useState("");

  async function revoquer(etat: EtatRemis) {
    await feedback.run(
      "Révocation…",
      async () => {
        await api(`/api/v1/agents/${encodeURIComponent(matricule)}/etats/${etat.id}/revoquer/`, { method: "POST", body: JSON.stringify({ motif }) });
        await client.invalidateQueries({ queryKey: cle });
        setEnRevocation(null);
        setMotif("");
      },
      { success: { title: "État révoqué" }, error: "La révocation n'a pas abouti" },
    );
  }

  return (
    <Modale titre="États remis" sousTitre={`Dossier ${matricule}`} icone="qr_code_2" large onClose={onClose} libelleAnnuler="Fermer" pied={<button type="button" onClick={onClose} className="rounded-lg border border-hairline px-4 py-2 font-label-md text-label-md">Fermer</button>}>
      <p className="mb-3 font-body-md text-body-md text-on-surface-variant">
        Chaque état imprimé est inscrit ici. Révoquer un état fait afficher « révoqué » à quiconque scanne son QR code.
      </p>
      {requete.isLoading ? <p className="font-body-md text-body-md text-on-surface-variant">Chargement…</p> : null}
      {requete.isError ? (
        <p role="alert" className="font-body-md text-body-md text-error">
          {requete.error instanceof ApiError && requete.error.status === 403 ? "Réservé au gestionnaire du dossier." : "Liste indisponible pour le moment."}
        </p>
      ) : null}
      {requete.data && requete.data.length === 0 ? <p className="font-body-md text-body-md text-on-surface-variant">Aucun état n'a encore été remis pour cet agent.</p> : null}
      <ul className="space-y-2">
        {requete.data?.map((etat) => (
          <li key={etat.id} className="rounded-lg border border-hairline bg-surface-container-lowest px-3 py-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="font-label-md text-label-md font-semibold text-on-surface">{etat.reference} · {quand(etat.edite_le)}</p>
                <p className="font-label-sm text-label-sm text-on-surface-variant">
                  Édité par {etat.edite_par || "—"} · empreinte {etat.empreinte.replace(/(.{4})/g, "$1 ").trim()}
                </p>
              </div>
              {etat.revoque_le ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-error/10 px-2 py-0.5 font-label-sm text-label-sm font-semibold text-error">
                  <Icone nom="block" className="text-sm" />
                  Révoqué le {new Date(etat.revoque_le).toLocaleDateString("fr-FR")}
                </span>
              ) : (
                <button type="button" onClick={() => { setEnRevocation(etat.id); setMotif(""); }} className="rounded-lg border border-error px-3 py-1 font-label-md text-label-md text-error">
                  Révoquer
                </button>
              )}
            </div>
            {etat.revoque_le && etat.motif ? <p className="mt-1 font-label-sm text-label-sm text-on-surface-variant">Motif : {etat.motif}</p> : null}
            {enRevocation === etat.id ? (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <input
                  value={motif}
                  onChange={(e) => setMotif(e.target.value)}
                  maxLength={240}
                  placeholder="Motif (facultatif)"
                  aria-label="Motif de la révocation"
                  className="min-w-0 flex-1 rounded-lg border border-hairline bg-surface px-3 py-1.5 font-body-md text-body-md"
                />
                <button type="button" onClick={() => void revoquer(etat)} className="rounded-lg bg-error px-3 py-1.5 font-label-md text-label-md text-on-error">Confirmer la révocation</button>
                <button type="button" onClick={() => setEnRevocation(null)} className="rounded-lg border border-hairline px-3 py-1.5 font-label-md text-label-md">Annuler</button>
              </div>
            ) : null}
          </li>
        ))}
      </ul>
    </Modale>
  );
}
