import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { Chargement } from "../../ui/Chargement";
import { Icone } from "../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../../ui/Modale";
import { ChoixExercice, FeuilleCertificat } from "../dossier-onglets/CertificatCessation";
import { CLE_ACTES, chargerActes } from "./ActesConges";
import { FeuilleActe, aModeleActe } from "../dossier-onglets/ModelesActes";
import { useModelesPublies } from "../../ui/ModeleRedige";
import { CLE_SECRETARIAT, type LigneSecretariat } from "./types";

const COMMANDES = [
  { nom: "bold", icone: "format_bold", titre: "Gras" },
  { nom: "italic", icone: "format_italic", titre: "Italique" },
  { nom: "underline", icone: "format_underlined", titre: "Souligné" },
  { nom: "justifyLeft", icone: "format_align_left", titre: "Aligner à gauche" },
  { nom: "justifyCenter", icone: "format_align_center", titre: "Centrer" },
  { nom: "justifyRight", icone: "format_align_right", titre: "Aligner à droite" },
  { nom: "undo", icone: "undo", titre: "Annuler" },
  { nom: "redo", icone: "redo", titre: "Rétablir" },
] as const;

/**
 * La feuille du modèle, modifiable à l'écran comme dans une page de conception : on corrige le texte directement sur la feuille,
 * la mise en forme se règle dans la barre, et ce qui est imprimé est ce qu'on voit. Les retouches restent sur cet appareil,
 * par demande, jusqu'à « Rétablir le modèle ».
 */
function FeuilleModifiable({ reference, version, lecture, children }: { reference: string; version: string; lecture: boolean; children: React.ReactNode }) {
  const cle = `sigrh-acte-retouche:${reference}:${version}`;
  const zone = useRef<HTMLDivElement>(null);
  const [retouchee, setRetouchee] = useState(() => window.localStorage.getItem(cle) !== null);
  const [rendu, setRendu] = useState(0);

  useEffect(() => {
    const enregistre = window.localStorage.getItem(cle);
    if (enregistre !== null && zone.current) zone.current.innerHTML = enregistre;
  }, [cle, rendu]);

  function enregistrer() {
    if (!zone.current) return;
    window.localStorage.setItem(cle, zone.current.innerHTML);
    setRetouchee(true);
  }
  function appliquer(commande: string) {
    zone.current?.focus();
    document.execCommand(commande);
    enregistrer();
  }
  function retablir() {
    window.localStorage.removeItem(cle);
    setRetouchee(false);
    setRendu((valeur) => valeur + 1);
  }

  return (
    <>
      {lecture ? (
        <p role="status" className="print:hidden mx-auto mb-3 max-w-[210mm] rounded-lg bg-secondary-fixed px-3 py-2 font-label-sm text-label-sm text-on-secondary-fixed-variant">
          Acte marqué rédigé et imprimé : feuille en lecture seule. Pour la corriger, reprenez l'étape depuis la carte du secrétariat.
        </p>
      ) : (
      <div className="print:hidden mx-auto mb-3 flex max-w-[210mm] flex-wrap items-center gap-1 rounded-lg border border-hairline bg-surface-container-lowest p-2" role="toolbar" aria-label="Mise en forme de l'acte">
        {COMMANDES.map((commande) => (
          <button key={commande.nom} type="button" title={commande.titre} aria-label={commande.titre} className="rounded p-1.5 text-on-surface hover:bg-surface-container-high" onMouseDown={(event) => event.preventDefault()} onClick={() => appliquer(commande.nom)}>
            <Icone nom={commande.icone} className="text-xl" />
          </button>
        ))}
        <span className="ml-2 font-body-sm text-body-sm text-on-surface-variant">Cliquez sur la feuille pour corriger le texte.</span>
        {retouchee ? (
          <button type="button" className="ml-auto inline-flex items-center gap-1.5 rounded px-2 py-1 font-label-md text-label-md text-primary hover:bg-surface-container-high" onClick={retablir}>
            <Icone nom="restart_alt" className="text-lg" />Rétablir le modèle
          </button>
        ) : null}
      </div>
      )}
      <div
        key={`${cle}:${rendu}`}
        ref={zone}
        contentEditable={!lecture}
        suppressContentEditableWarning
        spellCheck
        onInput={enregistrer}
        className={lecture ? "" : "outline-dashed outline-1 outline-outline-variant focus:outline-primary print:outline-none"}
      >
        {children}
      </div>
    </>
  );
}

/** Page d'impression d'un document validé : la feuille du modèle, prête pour « Imprimer » ou « Enregistrer en PDF ». */
export function ImpressionScreen() {
  const { reference = "" } = useParams();
  const modelesPublies = useModelesPublies();
  const [choix, setChoix] = useState<number | null>(null);
  const page = useQuery({ queryKey: CLE_SECRETARIAT, queryFn: () => api<{ demandes: LigneSecretariat[] }>("/api/v1/secretariat/") });
  // Une fois l'acte marqué rédigé et imprimé, la feuille ne se retouche plus : il faut d'abord reprendre l'étape.
  const actes = useQuery({ queryKey: CLE_ACTES, queryFn: chargerActes, retry: false });
  const acte = actes.data?.actes.find((item) => item.reference === reference);
  const lecture = Boolean(acte && acte.prochaine?.code !== "redige");
  const ligne = page.data?.demandes.find((item) => item.reference === reference);
  const document = ligne?.document ?? null;

  return (
    <div className="min-h-screen bg-surface-container print:bg-white">
      <div className="print:hidden sticky top-0 z-10 flex flex-wrap items-center gap-3 border-b border-hairline bg-surface-container-lowest px-4 py-3">
        <Link to="/app/secretariat" className={`${BOUTON_SECONDAIRE} inline-flex items-center gap-2`}>
          <Icone nom="arrow_back" className="text-lg" />Retour au secrétariat
        </Link>
        <button type="button" className={`${BOUTON_PRIMAIRE} inline-flex items-center gap-2`} disabled={!document || !ligne?.imprimable} onClick={() => window.print()}>
          <Icone nom="print" className="text-lg" />Imprimer / Enregistrer en PDF
        </button>
        {ligne?.categorie === "conge" && document?.conge?.annuel ? (
          <ChoixExercice debut={ligne.debut} auto={document.conge.exercice} exercices={document.conge.exercices} valeur={choix} onChange={setChoix} classe="h-9 rounded border border-outline-variant bg-surface-container-lowest px-2" />
        ) : null}
        {ligne ? <span className="font-body-sm text-body-sm text-on-surface-variant">{ligne.nature} · {ligne.agent.nom_complet}</span> : null}
        {ligne && !ligne.imprimable ? (
          <span role="status" className="rounded bg-secondary-fixed px-2.5 py-1 font-label-sm text-label-sm font-bold text-on-secondary-fixed-variant">
            Prévisualisation : impression possible quand toute la chaîne aura validé
          </span>
        ) : null}
      </div>

      <div className={`overflow-x-auto p-4 print:p-0 ${ligne?.imprimable ? "" : "print:hidden"}`}>
        {page.isPending ? <Chargement libelle="Chargement du document…" className="print:hidden" /> : null}
        {page.isSuccess && !document ? (
          <p className="p-6 font-body-md text-body-md text-on-surface-variant print:hidden">Aucun document à afficher pour cette demande (refusée ou introuvable).</p>
        ) : null}
        {ligne && document && ligne.categorie === "conge" && document.conge ? (
          <FeuilleModifiable lecture={lecture} reference={ligne.reference} version={String(choix ?? document.conge.exercice ?? "")}>
          <FeuilleCertificat
            impression
            entree={{
              agent: document.agent,
              type: document.conge.type,
              libelle: document.conge.libelle,
              debut: ligne.debut,
              fin: ligne.fin,
              jours: document.conge.jours,
              annuel: document.conge.annuel,
              rang: document.conge.rang,
              periodes: document.conge.periodes,
              exercice: choix ?? document.conge.exercice,
            }}
          />
          </FeuilleModifiable>
        ) : null}
        {ligne && document && ligne.categorie === "acte" && aModeleActe(ligne.type_acte, modelesPublies) ? (
          <FeuilleModifiable lecture={lecture} reference={ligne.reference} version={ligne.type_acte}>
            <FeuilleActe impression agent={document.agent} code={ligne.type_acte} debut={ligne.debut} fin={ligne.fin} />
          </FeuilleModifiable>
        ) : null}
        {ligne && document && ligne.categorie === "acte" && !aModeleActe(ligne.type_acte, modelesPublies) ? (
          <p className="p-6 font-body-md text-body-md text-on-surface-variant print:hidden">Aucun modèle de document n'est encore rattaché à cet acte.</p>
        ) : null}
      </div>
    </div>
  );
}
