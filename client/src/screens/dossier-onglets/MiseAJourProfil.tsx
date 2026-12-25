import { tamponner } from "../../ui/Tampon";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError } from "../../api/client";
import type { Dossier } from "../../api/types";
import { modifierDossier } from "../../hors-ligne/dossier";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";

/**
 * Mise à jour du profil soumise par l'agent : son état (en attente, refusée) et, pour l'agent RH qui en a le droit,
 * « Valider » ou « Refuser ». Affichée sur le profil de l'agent (son suivi) et en tête de son dossier GRH,
 * où mène la notification « Profil à valider » : le profil d'un agent n'est ouvert qu'à lui-même et à l'administrateur.
 */
export function MiseAJourProfil({ agent, className = "" }: { agent: Dossier; className?: string }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [refusOuvert, setRefusOuvert] = useState(false);
  const [motifRefus, setMotifRefus] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState("");
  const maj = agent.maj_profil;

  async function decider(sens: "valider" | "refuser") {
    if (sens === "refuser" && !motifRefus.trim()) {
      setErreur("Précisez le motif du refus.");
      return;
    }
    setErreur("");
    setEnCours(true);
    try {
      await modifierDossier({
        feedback,
        client,
        matricule: agent.matricule,
        enCours: sens === "valider" ? "Validation du profil…" : "Envoi du refus…",
        route: `/api/v1/agents/${encodeURIComponent(agent.matricule)}/profil/decision/`,
        methode: "POST",
        corps: { sens, motif: motifRefus.trim() },
        libelle: sens === "valider" ? "Validation du profil" : "Refus du profil",
        capacite: "dossier",
        succes: sens === "valider"
          ? { title: "Profil validé", message: "Les informations figurent au dossier." }
          : { title: "Profil refusé", message: "L’agent est informé du motif." },
      });
      if (sens === "valider") tamponner("Validé");
      setRefusOuvert(false);
      setMotifRefus("");
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La décision n’a pas pu être enregistrée.");
    } finally {
      setEnCours(false);
    }
  }

  if (!maj) return null;
  return (
    <div role="status" className={`rounded-lg border p-4 ${maj.statut === "refusee" ? "border-error bg-error-container text-on-error-container" : "border-primary bg-primary-fixed text-on-primary-fixed"} ${className}`}>
      <p className="font-label-md font-bold">
        {maj.statut === "en_attente" ? "Mise à jour en attente de validation" : "Mise à jour refusée"}
      </p>
      <p className="mt-1 text-sm">
        {maj.statut === "en_attente"
          ? "Ces informations attendent la validation d’un agent RH. Le dossier affiche encore les valeurs actuelles."
          : `Motif du refus : ${maj.motif}`}
      </p>
      {maj.champs.length > 0 ? (
        <ul className="mt-3 space-y-1 text-sm">
          {maj.champs.map((ligne) => (
            <li key={ligne.champ}><strong>{ligne.libelle}</strong> : {ligne.avant} → {ligne.apres}</li>
          ))}
        </ul>
      ) : null}
      {maj.peut_decider ? (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <button type="button" onClick={() => void decider("valider")} disabled={enCours}
            className="bouton-action bouton-action--principal font-label-md text-label-md">
            <Icone nom="check" className="bouton-icone text-xl" />Valider
          </button>
          {refusOuvert ? (
            <>
              <label className="min-w-[16rem] flex-1 text-sm">
                Motif du refus
                <textarea value={motifRefus} onChange={(e) => setMotifRefus(e.target.value)} maxLength={600} rows={2}
                  className="mt-1 w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface" />
              </label>
              <button type="button" onClick={() => void decider("refuser")} disabled={enCours}
                className="bouton-action bouton-action--secondaire font-label-md text-label-md">
                Confirmer le refus
              </button>
            </>
          ) : (
            <button type="button" onClick={() => setRefusOuvert(true)} disabled={enCours}
              className="bouton-action bouton-action--secondaire font-label-md text-label-md">
              Refuser
            </button>
          )}
        </div>
      ) : null}
      {erreur ? <p role="alert" className="mt-3 text-sm text-error">{erreur}</p> : null}
    </div>
  );
}
