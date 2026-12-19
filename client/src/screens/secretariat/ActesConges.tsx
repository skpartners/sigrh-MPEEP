import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../../api/client";
import { ApercuAvantImpression } from "../../ui/ApercuAvantImpression";
import { useFeedback } from "../../ui/Feedback";
import type { VisaFil } from "../../ui/FilVisas";
import { HistoriqueCircuits } from "../../ui/HistoriqueCircuits";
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
  peut_reprendre: boolean;
  destinataires: { matricule: string; nom: string }[];
  avec_scan: boolean;
  document: boolean;
  termine: boolean;
  /** Le circuit complet de la demande : requête, visas, puis les étapes de l'acte. */
  circuit: VisaFil[];
};

export const CLE_ACTES = ["actes-conges"];
const CLE = CLE_ACTES;

export const chargerActes = () => api<{ actes: ActeConge[]; roles: string[] }>("/api/v1/conges/actes/");

/**
 * Les actes de congé en circulation : l'acte original passe de main en main, et chaque remise est confirmée par celui qui
 * la reçoit. Le secrétariat RH rédige et dépose, la secrétaire du DRH ou du DAAF confirme la signature, le service courrier
 * date, scanne et remet à l'agent. Chacun ne voit un bouton que pour l'étape qui lui revient.
 */
export function ActesConges({ titre, courrier = false }: { titre: string; courrier?: boolean }) {
  const page = useQuery({
    queryKey: CLE,
    queryFn: chargerActes,
    refetchInterval: 60_000,
    retry: false,
  });
  const actes = page.data?.actes ?? [];
  const imprime = Boolean(page.data?.roles.includes("rh"));
  // L'aperçu de l'acte (la feuille du modèle) est ouvert aux secrétaires du parcours ; le courrier n'a pas la liste du secrétariat.
  const apercu = Boolean(page.data?.roles.some((role) => role === "rh" || role === "signataire"));
  const encours = actes.filter((acte) => !acte.termine);
  if (page.isError || (!courrier && actes.length === 0)) return null;

  return (
    <section className="space-y-3" aria-labelledby="titre-actes-conges">
      <h2 id="titre-actes-conges" className="font-headline-sm text-headline-sm text-on-surface">
        {titre} ({encours.length})
      </h2>
      {encours.length === 0 ? (
        <p className="rounded-xl border border-hairline bg-surface-container-lowest p-6 font-body-md text-body-md text-on-surface-variant">Aucun acte (congé ou acte RH) en circulation.</p>
      ) : (
        encours.map((acte) => <CarteActe key={acte.reference} acte={acte} imprime={imprime} apercu={apercu} />)
      )}
      <HistoriqueActes actes={actes.filter((acte) => acte.termine)} />
    </section>
  );
}

/** Les actes remis à l'agent : un tableau, avec le parcours, le circuit et l'aperçu de l'acte scanné. */
export function HistoriqueActes({ actes }: { actes: ActeConge[] }) {
  const [scan, setScan] = useState<ActeConge | null>(null);
  if (actes.length === 0) return null;
  return (
    <>
      <HistoriqueCircuits
        titre="Historique des actes remis"
        lignes={actes.map((acte) => ({
          cle: acte.reference,
          reference: acte.reference,
          nature: acte.nature,
          agent: `${acte.agent.nom_complet} · ${acte.agent.matricule}`,
          periode: acte.debut ? `du ${dateFr(acte.debut)}${acte.fin ? ` au ${dateFr(acte.fin)}` : ""}` : undefined,
          issue: "Remis à l'agent",
          le: acte.etapes[acte.etapes.length - 1]?.le,
          parcours: acte.etapes.map((etape) => ({ libelle: etape.libelle, fait: etape.fait, par: etape.par, le: etape.le })),
          circuit: acte.circuit,
          actions: acte.document ? (
            <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setScan(acte)}>
              <Icone nom="print" className="text-lg" />Acte scanné
            </button>
          ) : undefined,
        }))}
      />
      {scan ? (
        <ApercuAvantImpression
          titre="Acte scanné"
          sousTitre={`${scan.agent.nom_complet} · ${scan.reference}`}
          chemin={`/api/v1/conges/actes/${encodeURIComponent(scan.reference)}/fichier/`}
          nom={`${scan.reference}-signe.pdf`}
          onClose={() => setScan(null)}
        />
      ) : null}
    </>
  );
}

export function CarteActe({ acte, imprime, apercu }: { acte: ActeConge; imprime: boolean; apercu: boolean }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const champ = useRef<HTMLInputElement>(null);
  const [destinataire, setDestinataire] = useState("");
  const [apercuScan, setApercuScan] = useState(false);
  const confirmer = useMutation({
    mutationFn: (fichier?: File) => {
      const corps = new FormData();
      if (fichier) corps.set("fichier", fichier);
      if (acte.prochaine?.code === "depose") corps.set("destinataire", destinataire);
      return api<ActeConge>(`/api/v1/conges/actes/${encodeURIComponent(acte.reference)}/etape/`, { method: "POST", body: corps });
    },
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: CLE });
      await client.invalidateQueries({ queryKey: ["secretariat"] });
    },
  });

  const reprendre = useMutation({
    mutationFn: () => api<ActeConge>(`/api/v1/conges/actes/${encodeURIComponent(acte.reference)}/reprise/`, { method: "POST" }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: CLE });
      await client.invalidateQueries({ queryKey: ["secretariat"] });
    },
  });

  async function reprise() {
    try {
      await feedback.run("Réouverture de l'étape…", () => reprendre.mutateAsync(), {
        success: { title: "Étape rouverte", message: `${acte.agent.nom_complet} · vous pouvez la refaire.` },
        error: "L'étape n'a pas pu être reprise.",
      });
    } catch {
      /* le toast d'erreur est déjà affiché */
    }
  }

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
        {apercu && !(imprime && acte.prochaine?.code === "redige") ? (
          <Link to={`/app/secretariat/imprimer/${encodeURIComponent(acte.reference)}`} className={`${BOUTON_SECONDAIRE} inline-flex items-center gap-2`}>
            <Icone nom="visibility" className="text-lg" />Aperçu de l'acte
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
            <>
              {acte.prochaine.code === "depose" ? (
                <select aria-label="Secrétaire chez qui l'acte est déposé" className="h-10 rounded border border-outline-variant bg-surface-container-lowest px-2 font-body-md text-body-md" value={destinataire} onChange={(event) => setDestinataire(event.target.value)}>
                  <option value="">Déposé chez quelle secrétaire ?</option>
                  {acte.destinataires.map((secretaire) => <option key={secretaire.matricule} value={secretaire.matricule}>{secretaire.nom}</option>)}
                </select>
              ) : null}
            <button type="button" className={BOUTON_PRIMAIRE} disabled={confirmer.isPending || (acte.prochaine.code === "depose" && !destinataire)} onClick={() => void agir()}>
              <Icone nom="task_alt" className="text-lg" />{acte.prochaine.action}
            </button>
            </>
          )
        ) : null}
        {acte.peut_reprendre ? (
          <button type="button" className={BOUTON_SECONDAIRE} disabled={reprendre.isPending} onClick={() => void reprise()}>
            <Icone nom="restart_alt" className="text-lg" />Reprendre l'étape précédente
          </button>
        ) : null}
        {acte.document ? (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setApercuScan(true)}>
            <Icone nom="print" className="text-lg" />Aperçu de l'acte scanné
          </button>
        ) : null}
      </div>
      {apercuScan ? (
        <ApercuAvantImpression
          titre={"Acte scanné"}
          sousTitre={` · `}
          chemin={`/api/v1/conges/actes//fichier/`}
          nom={`-signe.pdf`}
          onClose={() => setApercuScan(false)}
        />
      ) : null}
    </article>
  );
}
