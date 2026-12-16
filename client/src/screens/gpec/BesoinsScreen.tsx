import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { ApiError, api, telecharger, type ErreurLigne } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { PageGrh, PRIMAIRE, SECOND, Section } from "../grh/ui";
import { FormulaireBesoin } from "../BesoinsResponsable";
import { TableauBesoins, type CampagneBesoins, type EmploiBesoins, type FicheBesoins, type ActionsBesoin, type NoeudBesoins, type TotauxBesoins } from "./besoinsCommun";

type Centralisation = {
  campagne: CampagneBesoins | null;
  peut_lancer: boolean;
  totaux: TotauxBesoins;
  arbre: NoeudBesoins[];
  emplois: EmploiBesoins[];
  fiches: FicheBesoins[];
};

/** Expression des besoins : les fichiers Excel chargés alimentent directement la centralisation. */
export function BesoinsScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const requete = useQuery({ queryKey: ["besoins-centralisation"], queryFn: () => api<Centralisation>("/api/v1/besoins/") });
  const fichierRef = useRef<HTMLInputElement>(null);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState("");
  const [lignesErreur, setLignesErreur] = useState<ErreurLigne[]>([]);
  const [correction, setCorrection] = useState<{ noeud: NoeudBesoins; ligne: NoeudBesoins["lignes"][number] } | null>(null);
  const donnees = requete.data;

  async function retirerLigne(noeud: NoeudBesoins, ligne: NoeudBesoins["lignes"][number]) {
    if (!(await feedback.confirm(`Retirer le besoin « ${ligne.emploi} » de ${noeud.nom} ?`, { confirmLabel: "Supprimer" }))) return;
    await feedback.run("Suppression…", async () => {
      await api(`/api/v1/besoins/fiches/${ligne.reference}/`, { method: "DELETE" });
      await client.invalidateQueries({ queryKey: ["besoins-centralisation"] });
    }, { success: { title: "Besoin retiré" }, error: "La suppression n'a pas abouti." });
  }
  const actions: ActionsBesoin | undefined = donnees?.peut_lancer ? { modifier: (noeud, ligne) => setCorrection({ noeud, ligne }) } : undefined;

  /** Charge le classeur choisi : tout ou rien, les lignes à corriger sont listées. */
  async function charger(fichier: File) {
    setChargement(true);
    setErreur("");
    setLignesErreur([]);
    try {
      const corps = new FormData();
      corps.set("fichier", fichier);
      const reponse = await api<{ creees: number; corrigees: number }>("/api/v1/besoins/fichier/", { method: "POST", body: corps });
      feedback.toast("Besoins enregistrés", `${reponse.creees} créé${reponse.creees > 1 ? "s" : ""}, ${reponse.corrigees} corrigé${reponse.corrigees > 1 ? "s" : ""}.`, "success");
      await client.invalidateQueries({ queryKey: ["besoins-centralisation"] });
    } catch (cause) {
      if (cause instanceof ApiError) {
        setErreur(cause.message);
        setLignesErreur(cause.erreurs);
      } else {
        setErreur("Le fichier n'a pas pu être chargé.");
      }
    } finally {
      setChargement(false);
      if (fichierRef.current) fichierRef.current.value = "";
    }
  }

  return (
    <PageGrh
      rubrique="Recrutement"
      titre="Besoins en personnel exprimés par les structures"
      chargement={requete.isLoading}
      erreur={requete.isError ? "La centralisation n'a pas pu être chargée." : undefined}
    >
      {donnees ? (
        <>
          <Section titre="Centralisation des besoins" icone="account_tree">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
              {donnees.peut_lancer ? (
                <div className="flex flex-wrap items-center gap-2">
                  <input ref={fichierRef} type="file" accept=".xlsx" className="sr-only" aria-label="Classeur Excel des besoins" onChange={(e) => { const fichier = e.target.files?.[0]; if (fichier) void charger(fichier); }} />
                  <button type="button" className={PRIMAIRE} disabled={chargement} onClick={() => fichierRef.current?.click()}>
                    <Icone nom={chargement ? "progress_activity" : "upload_file"} className={`text-lg ${chargement ? "motion-spin" : ""}`} />Charger un fichier Excel
                  </button>
                  <button type="button" className={SECOND} onClick={() => void telecharger("/api/v1/besoins/modele/", "modele-expression-besoins.xlsx")}>
                    <Icone nom="download" className="text-lg" />Modèle Excel
                  </button>
                </div>
              ) : <span />}
              <button type="button" className={SECOND} onClick={() => void feedback.run("Préparation du plan…", () => telecharger("/api/v1/besoins/export/", "plan-besoins.pdf"), { success: { title: "Plan des besoins prêt" }, error: "L'export n'a pas abouti." })}>
                <Icone nom="picture_as_pdf" className="text-lg" />Exporter le plan
              </button>
            </div>
            {erreur ? <p role="alert" className="mb-3 text-sm text-error">{erreur}</p> : null}
            {lignesErreur.length > 0 ? (
              <ul className="mb-3 max-h-48 overflow-auto rounded-lg bg-error-container/50 px-3 py-2 space-y-1" aria-label="Lignes incorrectes">
                {lignesErreur.slice(0, 30).map((item) => (
                  <li key={`${item.ligne}-${item.message}`} className="font-body-sm text-body-sm text-on-error-container">{item.ligne ? `Ligne ${item.ligne} : ` : ""}{item.message}</li>
                ))}
                {lignesErreur.length > 30 ? <li className="font-body-sm text-body-sm text-on-error-container">et {lignesErreur.length - 30} autres lignes</li> : null}
              </ul>
            ) : null}
            <TableauBesoins arbre={donnees.arbre} emplois={donnees.emplois} actions={actions} />
          </Section>
        </>
      ) : null}
      {correction ? (
        <FormulaireBesoin
          structures={[{ id: correction.noeud.id, nom: correction.noeud.nom }]}
          invalider={["besoins-centralisation"]}
          onClose={() => setCorrection(null)}
          onRetirer={() => {
            setCorrection(null);
            void retirerLigne(correction.noeud, correction.ligne);
          }}
          fiche={{
            reference: correction.ligne.reference, entite: { id: correction.noeud.id, nom: correction.noeud.nom }, chemin: [],
            emploi: { code: correction.ligne.emploi_code, libelle: correction.ligne.emploi }, profil: correction.ligne.emploi, grade: correction.ligne.grade,
            motif: correction.ligne.motif, fonctionnaires: correction.ligne.fonctionnaires,
            volume: correction.ligne.fonctionnaires, auteur: correction.ligne.auteur, depose_le: correction.ligne.depose_le,
          }}
        />
      ) : null}
    </PageGrh>
  );
}
