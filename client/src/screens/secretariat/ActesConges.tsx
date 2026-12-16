import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, telecharger } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../../ui/Modale";
import { dateFr } from "../dossier-onglets/commun";

export type ActeConge = {
  reference: string;
  agent: { matricule: string; nom_complet: string; structure: string };
  nature: string;
  debut: string;
  fin: string;
  etape: string;
  etapes: { code: string; libelle: string; acteur: string; fait: boolean; par: string; le: string }[];
  prochaine: { code: string; libelle: string; action: string; acteur: string } | null;
  a_moi: boolean;
  avec_scan: boolean;
  document: boolean;
  termine: boolean;
};

const CLE = ["actes-conges"];

/**
 * Les actes de congé en circulation : l'acte original passe de main en main, et chaque remise est confirmée par celui qui
 * la reçoit. Le secrétariat RH rédige et dépose, la secrétaire du DRH ou du DAAF confirme la signature, le service courrier
 * date, scanne et remet à l'agent. Chacun ne voit un bouton que pour l'étape qui lui revient.
 */
export function ActesConges({ titre, courrier = false }: { titre: string; courrier?: boolean }) {
  const page = useQuery({
    queryKey: CLE,
    queryFn: () => api<{ actes: ActeConge[]; roles: string[] }>("/api/v1/conges/actes/"),
    refetchInterval: 60_000,
    retry: false,
  });
  const actes = page.data?.actes ?? [];
  const imprime = Boolean(page.data?.roles.includes("rh"));
  if (page.isError || (!courrier && actes.length === 0)) return null;

  return (
    <section className="space-y-3" aria-labelledby="titre-actes-conges">
      <h2 id="titre-actes-conges" className="font-headline-sm text-headline-sm text-on-surface">
        {titre} ({actes.filter((acte) => !acte.termine).length})
      </h2>
      {actes.length === 0 ? (
        <p className="rounded-xl border border-hairline bg-surface-container-lowest p-6 font-body-md text-body-md text-on-surface-variant">Aucun acte de congé en circulation.</p>
      ) : (
        actes.map((acte) => <CarteActe key={acte.reference} acte={acte} imprime={imprime} />)
      )}
    </section>
  );
}

function CarteActe({ acte, imprime }: { acte: ActeConge; imprime: boolean }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const champ = useRef<HTMLInputElement>(null);
  const confirmer = useMutation({
    mutationFn: (fichier?: File) => {
      const corps = new FormData();
      if (fichier) corps.set("fichier", fichier);
      return api<ActeConge>(`/api/v1/conges/actes/${encodeURIComponent(acte.reference)}/etape/`, { method: "POST", body: corps });
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: CLE });
      await client.invalidateQueries({ queryKey: ["secretariat"] });
    },
  });

  async function agir(fichier?: File) {
    try {
      await feedback.run("Enregistrement de l'étape…", () => confirmer.mutateAsync(fichier), {
        success: { title: "Étape confirmée", message: `${acte.agent.nom_complet} · ${acte.prochaine?.libelle ?? "acte"}.` },
        error: confirmer.error instanceof ApiError ? confirmer.error.message : "L'étape n'a pas pu être confirmée.",
      });
    } catch {
      /* le toast d'erreur est déjà affiché */
    }
    if (champ.current) champ.current.value = "";
  }

  return (
    <article className="rounded-xl border border-hairline bg-surface-container-lowest p-5 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-0.5">
          <h3 className="font-headline-sm text-headline-sm text-on-surface">{acte.nature}</h3>
          <p className="font-body-md text-body-md text-on-surface">
            {acte.agent.nom_complet} <span className="font-code-num text-code-num text-on-surface-variant">· {acte.agent.matricule}</span>
          </p>
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            #{acte.reference}
            {acte.debut ? ` · du ${dateFr(acte.debut)}${acte.fin ? ` au ${dateFr(acte.fin)}` : ""}` : ""}
            {acte.agent.structure ? ` · ${acte.agent.structure}` : ""}
          </p>
        </div>
        <span className={`rounded px-2.5 py-1 font-label-sm text-label-sm font-bold ${acte.termine ? "bg-primary-fixed text-on-primary-fixed-variant" : "bg-tertiary-fixed text-on-tertiary-fixed-variant"}`}>
          {acte.termine ? "Remis à l'agent" : acte.prochaine ? `Prochaine étape : ${acte.prochaine.acteur}` : acte.etape}
        </span>
      </div>

      <ol className="space-y-1.5" aria-label="Parcours de l'acte">
        {acte.etapes.map((etape) => {
          const enCours = acte.prochaine?.code === etape.code;
          return (
            <li key={etape.code} className="flex flex-wrap items-center gap-2 font-body-sm text-body-sm">
              <Icone
                nom={etape.fait ? "check_circle" : enCours ? "pending" : "radio_button_unchecked"}
                className={`text-lg ${etape.fait ? "text-primary" : enCours ? "text-attention" : "text-on-surface-variant"}`}
              />
              <span className={etape.fait || enCours ? "font-semibold text-on-surface" : "text-on-surface-variant"}>{etape.libelle}</span>
              <span className="text-on-surface-variant">
                · {etape.fait ? `${etape.par}, le ${dateFr(etape.le)}` : etape.acteur}
              </span>
            </li>
          );
        })}
      </ol>

      <div className="flex flex-wrap items-center gap-3 border-t border-hairline pt-3">
        {imprime && acte.prochaine?.code === "redige" ? (
          <Link to={`/app/secretariat/imprimer/${encodeURIComponent(acte.reference)}`} className={`${BOUTON_SECONDAIRE} inline-flex items-center gap-2`}>
            <Icone nom="print" className="text-lg" />Imprimer l'acte (PDF)
          </Link>
        ) : null}
        {acte.a_moi && acte.prochaine ? (
          acte.avec_scan ? (
            <>
              <input
                ref={champ}
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                className="sr-only"
                tabIndex={-1}
                aria-label={`Acte scanné de la demande ${acte.reference}`}
                onChange={(event) => { const fichier = event.target.files?.[0]; if (fichier) void agir(fichier); }}
              />
              <button type="button" className={BOUTON_PRIMAIRE} disabled={confirmer.isPending} onClick={() => champ.current?.click()}>
                <Icone nom="upload_file" className="text-lg" />{acte.prochaine.action}
              </button>
            </>
          ) : (
            <button type="button" className={BOUTON_PRIMAIRE} disabled={confirmer.isPending} onClick={() => void agir()}>
              <Icone nom="task_alt" className="text-lg" />{acte.prochaine.action}
            </button>
          )
        ) : null}
        {acte.document ? (
          <button
            type="button"
            className={BOUTON_SECONDAIRE}
            onClick={() => void telecharger(`/api/v1/conges/actes/${encodeURIComponent(acte.reference)}/fichier/`, `${acte.reference}-signe.pdf`)}
          >
            <Icone nom="download" className="text-lg" />Voir l'acte scanné
          </button>
        ) : null}
      </div>
    </article>
  );
}
