import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Chargement } from "../../ui/Chargement";
import { Modale } from "../../ui/Modale";
import { ChoixResponsables, type ResponsableChoix } from "../communication/ChoixResponsables";

type Infos = {
  de: string;
  message: string;
  structure: { id: number; nom: string; effectif: number } | null;
  personnel_relaye: boolean;
  relayes: string[];
  candidats: ResponsableChoix[];
};

const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

/**
 * Le responsable à qui une communication a été confiée la fait suivre : à tout le personnel de sa structure,
 * ou à des responsables de sa structure, qui la relaieront à leur tour.
 */
export function RelayerCommunication({ id, intitule, onClose, onFait }: { id: number; intitule: string; onClose: () => void; onFait: () => void }) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const infos = useQuery({ queryKey: ["relais", id], queryFn: () => api<Infos>(`/api/v1/evenements/${id}/relais/`) });
  const [portee, setPortee] = useState<"personnel" | "responsables">("personnel");
  const [choisis, setChoisis] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [erreur, setErreur] = useState("");

  const relayer = useMutation({
    mutationFn: () => api<{ prevenus: number }>(`/api/v1/evenements/${id}/relayer/`, { method: "POST", body: JSON.stringify({ portee, responsables: choisis, message }) }),
    onSuccess: (reponse) => {
      void client.invalidateQueries({ queryKey: ["relais", id] });
      onFait();
      onClose();
      feedback.toast("Communication relayée", `${reponse.prevenus} personne${reponse.prevenus > 1 ? "s" : ""} prévenue${reponse.prevenus > 1 ? "s" : ""}.`);
    },
    onError: (cause) => setErreur(cause instanceof ApiError ? cause.message : "Le relais n'a pas abouti."),
  });

  const donnees = infos.data;
  const personnelPossible = donnees?.structure != null && !donnees.personnel_relaye;
  const pret = portee === "personnel" ? personnelPossible : choisis.length > 0;

  return (
    <Modale
      titre="Relayer la communication"
      sousTitre={intitule}
      icone="forward_to_inbox"
      taille="lg"
      onClose={onClose}
      onSubmit={() => (pret ? relayer.mutate() : setErreur(portee === "personnel" ? "Cette communication a déjà été diffusée au personnel de votre structure." : "Choisissez au moins un responsable."))}
      libelleValider="Relayer"
      enCours={relayer.isPending}
      erreur={erreur || undefined}
    >
      {infos.isPending ? <Chargement libelle="Chargement…" enLigne /> : null}
      {infos.isError ? <p className="font-body-md text-body-md text-error" role="alert">{infos.error instanceof ApiError ? infos.error.message : "Le relais n'est pas disponible."}</p> : null}
      {donnees ? (
        <div className="space-y-4">
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            Confiée par <strong className="text-on-surface">{donnees.de}</strong> : le document n'atteint les agents de votre structure qu'une fois relayé par vous, ou par un responsable que vous choisissez.
          </p>
          <fieldset className="space-y-2">
            <legend className="font-label-md text-label-md text-on-surface">Relayer à</legend>
            <label className={`flex items-start gap-2 rounded-lg border border-hairline p-3 ${personnelPossible ? "cursor-pointer" : "opacity-60"}`}>
              <input type="radio" name="portee" className="mt-1" checked={portee === "personnel"} disabled={!personnelPossible} onChange={() => { setPortee("personnel"); setErreur(""); }} />
              <span>
                <span className="block font-label-lg text-label-lg font-semibold text-on-surface">Tout le personnel de ma structure</span>
                <span className="block font-body-sm text-body-sm text-on-surface-variant">
                  {donnees.structure === null
                    ? "Votre compte n'est rattaché à aucune structure."
                    : donnees.personnel_relaye
                      ? `Déjà diffusée au personnel de ${donnees.structure.nom}.`
                      : `${donnees.structure.nom} · ${donnees.structure.effectif} agent${donnees.structure.effectif > 1 ? "s" : ""}`}
                </span>
              </span>
            </label>
            <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-hairline p-3">
              <input type="radio" name="portee" className="mt-1" checked={portee === "responsables"} onChange={() => { setPortee("responsables"); setErreur(""); }} />
              <span>
                <span className="block font-label-lg text-label-lg font-semibold text-on-surface">Des responsables de ma structure</span>
                <span className="block font-body-sm text-body-sm text-on-surface-variant">Ils relaieront à leur tour auprès du personnel qui leur est directement rattaché.</span>
              </span>
            </label>
          </fieldset>
          {portee === "responsables" ? (
            <ChoixResponsables libelle="Responsables destinataires" responsables={donnees.candidats} choisis={choisis} onChange={(valeur) => { setChoisis(valeur); setErreur(""); }} />
          ) : null}
          {donnees.relayes.length > 0 ? <p className="font-body-sm text-body-sm text-on-surface-variant">Déjà relayée à : {donnees.relayes.join(", ")}.</p> : null}
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Message (facultatif)
            <textarea className={`${CHAMP} h-24 py-2 resize-y`} maxLength={2000} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Par exemple : merci de transmettre la liste des admis avant le 20." />
          </label>
        </div>
      ) : null}
    </Modale>
  );
}
