import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api, chargerMedia, telecharger } from "../../../api/client";
import { dateCourte } from "../../../ui/format";
import { Chargement } from "../../../ui/Chargement";
import { useFeedback } from "../../../ui/Feedback";
import { Icone } from "../../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../../ui/Modale";
import { LISTE_FIXE } from "../../grh/ui";
import { BordereauLecture, CasesInstructions, ChoixImputation, sansNumero } from "../BordereauFiche";
import { FilJournal, ParcoursEtapes } from "../ParcoursDossier";
import { SelecteurPersonnes, type Personne, type Service } from "../SelecteurPersonnes";
import { ModifierDossier } from "./FormulairesDossier";
import { type Action, BadgeNature, CARTE, CHAMP, type Detail, Info, MOTS, TON_STATUT, ZONE, delaiTexte, jours, messageErreur, useCasesInstructions } from "./commun";

/** Le bordereau d'imputation en PDF : le fichier est lu avec le jeton de l'utilisateur, puis affiché depuis une URL locale. */
function ApercuFiche({ id, reference, onClose }: { id: number; reference: string; onClose: () => void }) {
  const [etat, setEtat] = useState<{ statut: "chargement" } | { statut: "erreur"; message: string } | { statut: "pret"; url: string }>({ statut: "chargement" });
  const cadre = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    let annule = false;
    let local = "";
    chargerMedia(`/api/v1/dossiers/${id}/fiche/`)
      .then((blob) => {
        local = URL.createObjectURL(new Blob([blob], { type: "application/pdf" }));
        if (annule) URL.revokeObjectURL(local);
        else setEtat({ statut: "pret", url: local });
      })
      .catch((cause) => {
        if (!annule) setEtat({ statut: "erreur", message: messageErreur(cause, "Le bordereau n'a pas pu être chargé.") });
      });
    return () => {
      annule = true;
      if (local) URL.revokeObjectURL(local);
    };
  }, [id]);
  return (
    <Modale
      titre="Bordereau d'imputation"
      sousTitre={reference}
      icone="picture_as_pdf"
      taille="2xl"
      onClose={onClose}
      pied={
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Fermer</button>
          <button type="button" className={BOUTON_SECONDAIRE} disabled={etat.statut !== "pret"} onClick={() => cadre.current?.contentWindow?.print()}>
            <Icone nom="print" className="text-lg" />Imprimer
          </button>
          <button type="button" className={BOUTON_PRIMAIRE} onClick={() => void telecharger(`/api/v1/dossiers/${id}/fiche/`, `bordereau-${reference}.pdf`)}>
            <Icone nom="download" className="text-lg" />Télécharger
          </button>
        </>
      }
    >
      {etat.statut === "chargement" ? <Chargement libelle="Mise en page du bordereau…" /> : null}
      {etat.statut === "erreur" ? <p className="py-16 text-center font-body-md text-error" role="alert">{etat.message}</p> : null}
      {etat.statut === "pret" ? <iframe ref={cadre} src={etat.url} title={`Bordereau d'imputation ${reference}`} className="h-[70vh] w-full rounded-lg bg-surface-container-low" /> : null}
    </Modale>
  );
}

export function DetailDossier({ id }: { id: number }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const dossier = useQuery({ queryKey: ["dossier", id], queryFn: () => api<Detail>(`/api/v1/dossiers/${id}/`) });
  const [action, setAction] = useState<Action | null>(null);

  const apres = (reponse: Detail) => {
    client.setQueryData(["dossier", id], reponse);
    void client.invalidateQueries({ queryKey: ["dossiers"] });
    void client.invalidateQueries({ queryKey: ["dossiers-compteur"] });
    setAction(null);
  };
  const prendre = useMutation({
    mutationFn: () => api<Detail>(`/api/v1/dossiers/${id}/statut/`, { method: "POST", body: JSON.stringify({ statut: "en_cours" }) }),
    onSuccess: (reponse) => {
      apres(reponse);
      feedback.toast("Dossier pris en charge");
    },
    onError: (cause) => feedback.toast("Action impossible", messageErreur(cause, "Le statut n'a pas changé."), "error"),
  });

  if (dossier.isPending) return <Chargement libelle="Chargement du dossier…" />;
  if (dossier.isError) return <p className="font-body-md text-body-md text-error" role="alert">{messageErreur(dossier.error, "Le dossier n'a pas pu être chargé.")}</p>;
  const donnees = dossier.data;
  const { droits } = donnees;
  const ouvert = donnees.statut !== "traite";
  const tache = donnees.nature === "tache";
  const mots = MOTS[donnees.nature];

  return (
    <div className="space-y-5">
      <section className={`${CARTE} space-y-4 p-5`}>
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-code-num text-label-sm text-on-surface-variant">{donnees.reference}</span>
            <BadgeNature nature={donnees.nature} libelle={donnees.nature_libelle} />
            {donnees.urgent && donnees.statut !== "traite" ? <span className="rounded bg-error-container px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-error-container">Urgent</span> : null}
            {donnees.confidentiel ? <span className="rounded bg-error-container px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-error-container">Confidentiel</span> : null}
            <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[donnees.statut]}`}>{donnees.statut_libelle}</span>
            {donnees.cycle > 1 ? <span className="rounded bg-surface-container px-2 py-0.5 font-label-sm text-label-sm text-on-surface-variant">Nouveau départ n° {donnees.cycle}</span> : null}
            {delaiTexte(donnees) ? <span className={`rounded px-2 py-0.5 font-label-sm text-label-sm font-bold ${donnees.en_retard ? "bg-error-container text-on-error-container" : "bg-surface-container text-on-surface-variant"}`}>{delaiTexte(donnees)}</span> : null}
          </div>
          <h2 className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{donnees.objet}</h2>
        </div>
        <ParcoursEtapes statut={donnees.statut} tache={tache} imputations={donnees.imputations.length} journal={donnees.journal} />
        <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
          <Info libelle={tache ? "TAF" : "Traitement à faire"} valeur={donnees.traitement || "—"} large />
          {tache ? (
            <Info libelle="Confiée le" valeur={dateCourte(donnees.recu_le)} />
          ) : (
            <>
              <Info libelle="Provenance" valeur={donnees.provenance || "Non précisée"} />
              <Info libelle="Reçu le" valeur={dateCourte(donnees.recu_le)} />
              <Info libelle="Référence du courrier" valeur={sansNumero(donnees.reference_courrier) ? `N° ${sansNumero(donnees.reference_courrier)}` : "—"} />
              <Info libelle="Date du courrier" valeur={dateCourte(donnees.date_courrier)} />
            </>
          )}
          <Info libelle="Délai" valeur={donnees.delai ? dateCourte(donnees.delai) : "—"} />
          <Info libelle={donnees.statut === "traite" ? "Traité en" : "Ouvert depuis"} valeur={jours(donnees.jours_ouvert)} />
          <Info libelle="Responsable du suivi" valeur={donnees.responsable_suivi?.nom_complet ?? "—"} />
          <Info libelle="Responsable de l'exécution" valeur={donnees.responsable_execution?.nom_complet ?? "—"} />
          <Info libelle={tache ? "Confiée par" : "Enregistré par"} valeur={donnees.enregistre_par?.nom_complet ?? "—"} />
          <Info libelle="Prochaine relance" valeur={donnees.prochaine_relance ? `${dateCourte(donnees.prochaine_relance)}, rappel automatique à cette date` : "—"} />
          <Info libelle="Clôture automatique" valeur={donnees.cloture_auto ? "Activée : traité dès que chacun a rendu sa part" : "Désactivée"} large />
        </dl>
        {donnees.piece_nom ? (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => void telecharger(`/api/v1/dossiers/${id}/piece/`, donnees.piece_nom)}>
            <Icone nom="download" className="text-lg" />{donnees.piece_nom}
          </button>
        ) : null}
        <div className="flex flex-wrap gap-2">
          {droits.changer_statut && donnees.statut === "en_attente" ? (
            <button type="button" className={BOUTON_PRIMAIRE} disabled={prendre.isPending} onClick={() => prendre.mutate()}>
              <Icone nom="play_arrow" className="text-lg" />Prendre en charge
            </button>
          ) : null}
          {droits.imputer ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("imputer")}><Icone nom="forward_to_inbox" className="text-lg" />{mots.verbe}</button> : null}
          {droits.avancer ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("note")}><Icone nom="edit_note" className="text-lg" />Noter l'avancement</button> : null}
          {droits.changer_statut && donnees.statut !== "traite_provisoire" ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("provisoire")}>Traité, suite attendue</button> : null}
          {droits.traiter_definitivement ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("definitif")}><Icone nom="task_alt" className="text-lg" />Traité définitivement</button> : null}
          {droits.relancer ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("relancer")}><Icone nom="notifications_active" className="text-lg" />Relancer</button> : null}
          {droits.rouvrir ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("rouvrir")}><Icone nom="restart_alt" className="text-lg" />Rouvrir (nouveau départ)</button> : null}
          {droits.modifier ? <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("modifier")}><Icone nom="edit" className="text-lg" />Modifier</button> : null}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12 lg:items-start">
        <div className="min-w-0 space-y-5 lg:col-span-8">
          <section className="space-y-2" aria-labelledby="titre-imputations">
            <h3 id="titre-imputations" className="font-headline-sm text-headline-sm text-on-surface">{tache ? "Tâche confiée à" : "Imputations"}</h3>
            {donnees.imputations.length === 0 ? <p className={`${CARTE} p-4 font-body-sm text-body-sm text-on-surface-variant`}>{tache ? "Cette tâche n'est confiée à personne." : "Ce dossier n'est imputé à personne."}</p> : null}
            <ol className="space-y-2">
              {donnees.imputations.map((item) => (
                <li key={item.id} className={`${CARTE} p-4 ${item.moi && !item.terminee_le && ouvert ? "border-primary/50" : ""}`}>
                  <p className="flex flex-wrap items-center gap-x-2 font-label-lg text-label-lg font-semibold text-on-surface">
                    <span>{item.de?.nom_complet ?? "—"}</span>
                    <Icone nom="arrow_forward" className="text-base text-on-surface-variant" />
                    <span>{item.a.nom_complet}{item.a_service ? <span className="font-normal text-on-surface-variant"> (service {item.a_service})</span> : null}</span>
                    <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm font-normal ${item.terminee_le ? "bg-primary/10 text-primary" : "bg-surface-container text-on-surface-variant"}`}>
                      {item.terminee_le ? `Part terminée en ${jours(item.jours)}` : `${jours(item.jours)} chez lui`}
                    </span>
                  </p>
                  {item.instructions_cochees.length > 0 ? (
                    <p className="mt-1 font-label-sm text-label-sm text-on-surface-variant">
                      Cases cochées : {item.instructions_cochees.map((cle) => donnees.fiche.instructions.flat().find((caseInstruction) => caseInstruction.cle === cle)?.libelle ?? cle).join(", ")}
                    </p>
                  ) : null}
                  {item.instruction ? <p className="mt-1 whitespace-pre-line font-body-md text-body-md text-on-surface">{item.instruction}</p> : null}
                  <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
                    {tache ? "Confiée" : "Imputé"} le {item.imputee_le}
                    {item.saisie_par ? ` · saisi par ${item.saisie_par.nom_complet}` : ""}
                    {item.vue_le ? ` · vu le ${item.vue_le}` : " · pas encore vu"}
                    {item.delai ? ` · délai ${dateCourte(item.delai)}` : ""}
                  </p>
                  {item.compte_rendu ? <p className="mt-1 whitespace-pre-line rounded bg-surface-container-low px-3 py-2 font-body-sm text-body-sm text-on-surface">{item.compte_rendu}</p> : null}
                  {item.moi && !item.terminee_le && ouvert ? (
                    <button type="button" className={`${BOUTON_PRIMAIRE} mt-3`} onClick={() => setAction({ terminer: item })}>
                      <Icone nom="check" className="text-lg" />J'ai terminé ma part
                    </button>
                  ) : null}
                </li>
              ))}
            </ol>
          </section>

          <section className="space-y-2" aria-labelledby="titre-bordereau">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 id="titre-bordereau" className="font-headline-sm text-headline-sm text-on-surface">Bordereau d'imputation</h3>
              <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAction("fiche")}><Icone nom="picture_as_pdf" className="text-lg" />Ouvrir le PDF</button>
            </div>
            <details className={`${CARTE} p-3`} open>
              <summary className="cursor-pointer font-label-md text-label-md text-on-surface-variant">La fiche, comme sur le papier</summary>
              <div className="mt-3 overflow-x-auto"><BordereauLecture dossier={donnees} /></div>
            </details>
          </section>
        </div>

        {/* Le journal reste en place pendant que la colonne de gauche défile. */}
        <div className={`${LISTE_FIXE} lg:col-span-4`}>
          <section className={`${CARTE} space-y-3 p-4`} aria-labelledby="titre-journal">
            <h3 id="titre-journal" className="font-headline-sm text-headline-sm text-on-surface">Historique</h3>
            <FilJournal journal={donnees.journal} />
          </section>
        </div>
      </div>

      {action === "fiche" ? <ApercuFiche id={id} reference={donnees.reference} onClose={() => setAction(null)} /> : null}
      {action === "imputer" ? <ImputerModale dossier={donnees} onClose={() => setAction(null)} onFait={(reponse) => { apres(reponse); feedback.toast(mots.action); }} /> : null}
      {action === "note" ? (
        <ActionTexte
          titre="Noter l'avancement"
          sousTitre="Chacun de ceux qui suivent le dossier le voit dans le journal."
          libelle="Où en est le dossier ?"
          requis
          url={`/api/v1/dossiers/${id}/avancement/`}
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "provisoire" ? (
        <ActionTexte
          titre="Traité, suite attendue"
          sousTitre="Le dossier est traité mais pas bouclé : indiquez la suite attendue."
          libelle="Suite attendue"
          requis
          url={`/api/v1/dossiers/${id}/statut/`}
          corps={{ statut: "traite_provisoire" }}
          libelleValider="Enregistrer"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "definitif" ? (
        <ActionTexte
          titre="Traité définitivement"
          sousTitre="Le dossier sort du suivi. S'il revient, il pourra être rouvert : ce sera un nouveau départ."
          libelle="Conclusion (facultatif)"
          url={`/api/v1/dossiers/${id}/statut/`}
          corps={{ statut: "traite" }}
          libelleValider="Clore le dossier"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "modifier" ? <ModifierDossier dossier={donnees} onClose={() => setAction(null)} onFait={(reponse) => { apres(reponse); feedback.toast(tache ? "Tâche modifiée" : "Dossier modifié"); }} /> : null}
      {action === "rouvrir" ? (
        <ActionTexte
          titre="Rouvrir le dossier"
          sousTitre="C'est un nouveau départ : le décompte repart de zéro."
          libelle="Motif de la réouverture (facultatif)"
          url={`/api/v1/dossiers/${id}/statut/`}
          corps={{ statut: "en_cours" }}
          libelleValider="Rouvrir"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
      {action === "relancer" ? (
        <ActionTexte
          titre="Relancer"
          sousTitre="Ceux à qui le dossier est imputé reçoivent une relance."
          libelle="Message (facultatif)"
          url={`/api/v1/dossiers/${id}/relancer/`}
          dateChamp={{ nom: "prochaine_relance", libelle: "Prochaine relance (facultatif)" }}
          libelleValider="Relancer"
          onClose={() => setAction(null)}
          onFait={(reponse) => { apres(reponse); feedback.toast("Relance envoyée"); }}
        />
      ) : null}
      {action && typeof action === "object" ? (
        <ActionTexte
          titre="J'ai terminé ma part"
          sousTitre="Votre temps de traitement s'arrête ; celui qui vous a imputé le dossier en est prévenu."
          libelle="Compte rendu (facultatif)"
          url={`/api/v1/dossiers/imputations/${action.terminer.id}/terminer/`}
          libelleValider="Rendre ma part"
          onClose={() => setAction(null)}
          onFait={apres}
        />
      ) : null}
    </div>
  );
}

/** Une action du dossier qui n'attend qu'un texte (et parfois une date) : note, statut, relance, part terminée. */
function ActionTexte({ titre, sousTitre, libelle, requis = false, url, corps = {}, dateChamp, libelleValider = "Enregistrer", onClose, onFait }: {
  titre: string;
  sousTitre: string;
  libelle: string;
  requis?: boolean;
  url: string;
  corps?: Record<string, string>;
  dateChamp?: { nom: string; libelle: string };
  libelleValider?: string;
  onClose: () => void;
  onFait: (dossier: Detail) => void;
}) {
  const [texte, setTexte] = useState("");
  const [date, setDate] = useState("");
  const [erreur, setErreur] = useState("");
  const envoyer = useMutation({
    mutationFn: () => api<Detail>(url, { method: "POST", body: JSON.stringify({ ...corps, texte, ...(dateChamp ? { [dateChamp.nom]: date } : {}) }) }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, "L'action n'a pas abouti.")),
  });
  return (
    <Modale
      titre={titre}
      sousTitre={sousTitre}
      icone="edit_note"
      onClose={onClose}
      onSubmit={() => (requis && !texte.trim() ? setErreur("Ce champ est obligatoire.") : envoyer.mutate())}
      libelleValider={libelleValider}
      enCours={envoyer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          {libelle}
          <textarea className={`${ZONE} h-28`} maxLength={2000} value={texte} onChange={(event) => { setTexte(event.target.value); setErreur(""); }} />
        </label>
        {dateChamp ? (
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            {dateChamp.libelle}
            <input className={CHAMP} type="date" value={date} onChange={(event) => setDate(event.target.value)} />
          </label>
        ) : null}
      </div>
    </Modale>
  );
}

function ImputerModale({ dossier, onClose, onFait }: { dossier: Detail; onClose: () => void; onFait: (dossier: Detail) => void }) {
  const colonnes = useCasesInstructions();
  const [personnes, setPersonnes] = useState<Personne[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [auNomDe, setAuNomDe] = useState<Personne[]>([]);
  const [cochees, setCochees] = useState<string[]>([]);
  const [instruction, setInstruction] = useState("");
  const [delai, setDelai] = useState("");
  const [erreur, setErreur] = useState("");
  const tache = dossier.nature === "tache";
  // Celui qui a enregistré le dossier peut saisir l'imputation au nom de celui qui l'a décidée : le choix se fait alors dans son périmètre.
  const peutSaisirPourAutrui = dossier.roles.includes("enregistre");
  const de = auNomDe[0]?.matricule ?? "";
  const changerAuNomDe = (valeur: Personne[]) => {
    setAuNomDe(valeur);
    setPersonnes([]);
    setServices([]);
    setErreur("");
  };
  const imputer = useMutation({
    mutationFn: () =>
      api<Detail>(`/api/v1/dossiers/${dossier.id}/imputer/`, {
        method: "POST",
        body: JSON.stringify({ a: personnes.map((item) => item.matricule), services: services.map((item) => item.id), instruction, instructions_cochees: cochees, delai, impute_par: de }),
      }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, tache ? "La tâche n'a pas pu être confiée." : "L'imputation n'a pas abouti.")),
  });
  return (
    <Modale
      titre={tache ? "Confier la tâche" : "Imputer le dossier"}
      sousTitre={dossier.objet}
      icone="forward_to_inbox"
      taille="2xl"
      onClose={onClose}
      onSubmit={() => (personnes.length + services.length ? imputer.mutate() : setErreur("Cochez au moins un collaborateur ou un service."))}
      libelleValider={MOTS[dossier.nature].verbe}
      enCours={imputer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        {peutSaisirPourAutrui ? (
          <SelecteurPersonnes libelle="Imputé au nom de (facultatif)" valeur={auNomDe} onChange={changerAuNomDe} unique usage="de" aide="Si vous saisissez l'imputation pour le compte de celui qui l'a décidée : vous choisissez alors parmi ses collaborateurs et ses services." />
        ) : null}
        <div className="bordereau">
          <p className="bd-section" style={{ marginTop: 0 }}>{tache ? "I. TÂCHE CONFIÉE À" : "I. IMPUTATION DU COURRIER / DRH"}</p>
          <ChoixImputation de={de} personnes={personnes} onPersonnes={setPersonnes} services={services} onServices={setServices} />
          <p className="bd-section">II. INSTRUCTIONS</p>
          <CasesInstructions colonnes={colonnes} cochees={cochees} onChange={setCochees} />
          <div className="bd-obs">
            <label>
              <span className="bd-etiquette">Observations :</span>
              <textarea rows={4} maxLength={2000} value={instruction} onChange={(event) => setInstruction(event.target.value)} placeholder="Ce que l'on attend des personnes choisies." />
            </label>
          </div>
        </div>
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Délai (facultatif)
          <input className={CHAMP} type="date" value={delai} onChange={(event) => setDelai(event.target.value)} />
        </label>
      </div>
    </Modale>
  );
}
