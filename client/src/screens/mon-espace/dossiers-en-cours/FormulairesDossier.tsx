import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../../api/client";
import { Icone } from "../../../ui/Icone";
import { Modale } from "../../../ui/Modale";
import { CasesInstructions, ChoixImputation, EnTeteBordereau, type NatureDossier } from "../BordereauFiche";
import { SelecteurPersonnes, type Personne, type Service } from "../SelecteurPersonnes";
import { CHAMP, COURRIER_SEULEMENT, CaseClotureAuto, type Detail, ZONE, messageErreur, useCasesInstructions } from "./commun";

/**
 * Création d'un dossier sur le bordereau d'imputation. Courrier : le courrier reçu, ce qu'il faut en faire, et à qui il est imputé.
 * Tâche : pas de courrier (ni expéditeur, ni référence, ni date d'arrivée), seulement ce qu'il y a à faire, pour quand et à qui.
 * Le suivi (relance, responsables, clôture automatique) est le même ; il ne fait pas partie de la feuille et reste à part.
 */
export function EnregistrerDossier({ nature, onClose, onFait }: { nature: NatureDossier; onClose: () => void; onFait: (dossier: Detail) => void }) {
  const tache = nature === "tache";
  const colonnes = useCasesInstructions();
  const aujourdhui = new Date().toISOString().slice(0, 10);
  const [saisie, setSaisie] = useState({ objet: "", provenance: "", reference_courrier: "", date_courrier: "", recu_le: aujourdhui, traitement: "", delai: "", instruction: "", prochaine_relance: "" });
  const [suivi, setSuivi] = useState<Personne[]>([]);
  const [execution, setExecution] = useState<Personne[]>([]);
  const [personnes, setPersonnes] = useState<Personne[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [cochees, setCochees] = useState<string[]>([]);
  const [auNomDe, setAuNomDe] = useState<Personne[]>([]);
  const [fichier, setFichier] = useState<File | null>(null);
  const [cloture, setCloture] = useState(true);
  const [confidentiel, setConfidentiel] = useState(false);
  const [erreur, setErreur] = useState("");
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  // Le périmètre est celui de celui qui a décidé l'imputation : soi-même, ou le responsable au nom de qui l'on saisit.
  const de = auNomDe[0]?.matricule ?? "";
  const changerAuNomDe = (valeur: Personne[]) => {
    setAuNomDe(valeur);
    setPersonnes([]);
    setServices([]);
    setSuivi([]);
    setExecution([]);
    setErreur("");
  };

  const creer = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("nature", nature);
      for (const [cle, valeur] of Object.entries(saisie)) if (valeur && !(tache && COURRIER_SEULEMENT.includes(cle))) form.set(cle, valeur);
      if (suivi[0]) form.set("responsable_suivi", suivi[0].matricule);
      if (execution[0]) form.set("responsable_execution", execution[0].matricule);
      if (de) form.set("impute_par", de);
      for (const personne of personnes) form.append("impute_a", personne.matricule);
      for (const service of services) form.append("impute_services", String(service.id));
      for (const cle of cochees) form.append("instructions_cochees", cle);
      if (fichier) form.set("fichier", fichier);
      form.set("cloture_auto", cloture ? "true" : "false");
      return api<Detail>("/api/v1/dossiers/", { method: "POST", body: form });
    },
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, tache ? "La tâche n'a pas été confiée." : "Le dossier n'a pas été enregistré.")),
  });

  const valider = () => {
    if (!saisie.objet.trim()) return setErreur(tache ? "Indiquez l'objet de la tâche." : "Indiquez l'objet du dossier.");
    if (tache && personnes.length + services.length === 0 && !execution[0]) return setErreur("Choisissez à qui confier la tâche : cochez au moins un collaborateur ou un service.");
    creer.mutate();
  };

  return (
    <Modale
      titre={tache ? "Confier une tâche" : "Imputer un courrier"}
      sousTitre={tache ? "Une tâche à faire, sans courrier : ce qu'il y a à faire, pour quand et à qui vous la confiez." : "Le bordereau d'imputation : le courrier reçu, ce qu'il faut en faire, et à qui il est imputé."}
      icone={tache ? "assignment" : "mail"}
      taille="2xl"
      onClose={onClose}
      onSubmit={valider}
      libelleValider={tache ? "Confier la tâche" : "Enregistrer"}
      enCours={creer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-6">
        <article className="bordereau" aria-label={tache ? "Bordereau d'imputation d'une tâche" : "Bordereau d'imputation du courrier"}>
          <EnTeteBordereau nature={nature} confidentiel={confidentiel} onConfidentiel={setConfidentiel} />
          <table className="bd-id tableau-fixe">
            <tbody>
              {tache ? null : (
                <>
                  <tr>
                    <td colSpan={2}>
                      <label>
                        <span className="bd-etiquette">Expéditeur :</span>
                        <input type="text" maxLength={200} value={saisie.provenance} onChange={champ("provenance")} placeholder="Qui a adressé le courrier" />
                      </label>
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <label>
                        <span className="bd-etiquette">Référence : N°</span>
                        <input type="text" maxLength={80} value={saisie.reference_courrier} onChange={champ("reference_courrier")} placeholder="2026/0456/DGBF" />
                      </label>
                    </td>
                    <td>
                      <label>
                        <span className="bd-etiquette">Date d'arrivée :</span>
                        <input type="date" value={saisie.recu_le} onChange={champ("recu_le")} />
                      </label>
                    </td>
                  </tr>
                  <tr>
                    <td>
                      <label>
                        <span className="bd-etiquette">Date du courrier :</span>
                        <input type="date" value={saisie.date_courrier} onChange={champ("date_courrier")} />
                      </label>
                    </td>
                    <td>
                      <span className="bd-etiquette">Enregistrement :</span> <span className="bd-stylo">attribué à l'enregistrement</span>
                    </td>
                  </tr>
                </>
              )}
              <tr>
                <td colSpan={2}>
                  <label>
                    <span className="bd-etiquette">Objet :</span>
                    <input type="text" required maxLength={240} value={saisie.objet} onChange={champ("objet")} placeholder={tache ? "Par exemple : Mettre à jour le tableau des congés" : "Par exemple : Demande de communiqué sur la procédure disciplinaire"} />
                  </label>
                </td>
              </tr>
              {tache ? (
                <tr>
                  <td colSpan={2}>
                    <label>
                      <span className="bd-etiquette">Ce qu'il y a à faire :</span>
                      <textarea rows={3} maxLength={2000} value={saisie.traitement} onChange={champ("traitement")} placeholder="Décrivez la tâche attendue." />
                    </label>
                  </td>
                </tr>
              ) : null}
              <tr>
                <td>
                  <label>
                    <span className="bd-etiquette">Délai de traitement :</span>
                    <input type="date" value={saisie.delai} onChange={champ("delai")} />
                  </label>
                </td>
                <td>
                  <SelecteurPersonnes
                    libelle={tache ? "Demandé par (facultatif)" : "Imputation décidée par (facultatif)"}
                    valeur={auNomDe}
                    onChange={changerAuNomDe}
                    unique
                    usage="de"
                    aide={tache ? "Vous-même par défaut ; le responsable au nom de qui vous confiez la tâche." : "Vous-même par défaut ; le responsable au nom de qui vous saisissez l'imputation."}
                  />
                </td>
              </tr>
            </tbody>
          </table>

          <p className="bd-section">{tache ? "I. TÂCHE CONFIÉE À" : "I. IMPUTATION DU COURRIER / DRH"}</p>
          <ChoixImputation de={de} personnes={personnes} onPersonnes={setPersonnes} services={services} onServices={setServices} />

          <p className="bd-section">II. INSTRUCTIONS</p>
          <CasesInstructions colonnes={colonnes} cochees={cochees} onChange={setCochees} />

          <div className="bd-obs">
            <label>
              <span className="bd-etiquette">Observations :</span>
              <textarea rows={4} maxLength={2000} value={saisie.instruction} onChange={champ("instruction")} placeholder={tache ? "Précisions pour ceux qui reçoivent la tâche." : "Ce que l'on attend des personnes choisies."} />
            </label>
          </div>
        </article>

        {/* Hors bordereau : ce bloc ne figure pas sur la feuille, il règle le suivi du dossier (rappel, clôture, responsables). */}
        <section className="space-y-4 border-t-2 border-dashed border-outline-variant pt-5" aria-labelledby="titre-suivi">
          <div>
            <h3 id="titre-suivi" className="flex items-center gap-2 font-label-lg text-label-lg font-bold text-on-surface">
              <Icone nom="tune" className="text-lg" />Suivi {tache ? "de la tâche" : "du dossier"}
            </h3>
          </div>
          <div className="space-y-4 rounded-lg border border-hairline bg-surface-container-low p-4">
            {tache ? null : (
              <label className="block space-y-1 font-label-md text-label-md text-on-surface">
                Traitement à faire
                <textarea className={`${ZONE} h-20`} maxLength={2000} value={saisie.traitement} onChange={champ("traitement")} />
              </label>
            )}
            <label className="block space-y-1 font-label-md text-label-md text-on-surface">
              Prochaine relance (facultatif)
              <input className={CHAMP} type="date" value={saisie.prochaine_relance} onChange={champ("prochaine_relance")} />
            </label>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <SelecteurPersonnes
                libelle="Responsable du suivi"
                valeur={suivi}
                onChange={(choix) => {
                  // Par défaut, le responsable du suivi est aussi celui de l'exécution, tant qu'on n'a pas choisi quelqu'un d'autre.
                  if (!execution[0] || execution[0].matricule === suivi[0]?.matricule) setExecution(choix);
                  setSuivi(choix);
                }}
                unique
                de={de}
              />
              <SelecteurPersonnes
                libelle="Responsable de l'exécution"
                valeur={execution}
                onChange={setExecution}
                unique
                de={de}
                aide={tache ? "Sans personne cochée sur le bordereau, il reçoit la tâche." : "Sans imputation sur le bordereau, il reçoit le dossier."}
              />
            </div>
            <label className="block space-y-1 font-label-md text-label-md text-on-surface">
              {tache ? "Document joint (facultatif)" : "Pièce jointe (le courrier numérisé)"}
              <input className={`${CHAMP} py-1.5`} type="file" accept=".pdf,.doc,.docx,.odt,.png,.jpg,.jpeg,.webp" onChange={(event) => setFichier(event.target.files?.[0] ?? null)} />
            </label>
            <CaseClotureAuto valeur={cloture} onChange={setCloture} tache={tache} />
          </div>
        </section>
      </div>
    </Modale>
  );
}

/** Correction des informations d'un dossier après sa création : chaque changement est consigné au journal. */
export function ModifierDossier({ dossier, onClose, onFait }: { dossier: Detail; onClose: () => void; onFait: (dossier: Detail) => void }) {
  const tache = dossier.nature === "tache";
  const [saisie, setSaisie] = useState({
    objet: dossier.objet,
    provenance: dossier.provenance,
    reference_courrier: dossier.reference_courrier,
    date_courrier: dossier.date_courrier ?? "",
    recu_le: dossier.recu_le,
    traitement: dossier.traitement,
    delai: dossier.delai ?? "",
    prochaine_relance: dossier.prochaine_relance ?? "",
  });
  const [suivi, setSuivi] = useState<Personne[]>(dossier.responsable_suivi ? [dossier.responsable_suivi] : []);
  const [execution, setExecution] = useState<Personne[]>(dossier.responsable_execution ? [dossier.responsable_execution] : []);
  const [cloture, setCloture] = useState(dossier.cloture_auto);
  const [confidentiel, setConfidentiel] = useState(dossier.confidentiel);
  const [fichier, setFichier] = useState<File | null>(null);
  const [retirer, setRetirer] = useState(false);
  // Les responsables se choisissent dans le périmètre de celui qui a décidé l'imputation.
  const de = dossier.imputations[0]?.de?.matricule ?? "";
  const [erreur, setErreur] = useState("");
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => { setSaisie({ ...saisie, [cle]: event.target.value }); setErreur(""); };

  const enregistrer = useMutation({
    mutationFn: () => {
      // Tout part, y compris les champs vides : une clé vide efface le délai, la relance ou un responsable.
      const form = new FormData();
      for (const [cle, valeur] of Object.entries(saisie)) if (!(tache && COURRIER_SEULEMENT.includes(cle))) form.set(cle, valeur);
      form.set("responsable_suivi", suivi[0]?.matricule ?? "");
      form.set("responsable_execution", execution[0]?.matricule ?? "");
      form.set("cloture_auto", cloture ? "true" : "false");
      form.set("confidentiel", confidentiel ? "true" : "false");
      if (fichier) form.set("fichier", fichier);
      else if (retirer) form.set("retirer_piece", "true");
      return api<Detail>(`/api/v1/dossiers/${dossier.id}/`, { method: "PATCH", body: form });
    },
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, tache ? "La tâche n'a pas pu être modifiée." : "Le dossier n'a pas pu être modifié.")),
  });

  return (
    <Modale
      titre={tache ? "Modifier la tâche" : "Modifier le dossier"}
      sousTitre={`${dossier.reference} : chaque changement est consigné au journal ; les personnes nouvellement désignées sont prévenues.`}
      icone="edit"
      taille="2xl"
      onClose={onClose}
      onSubmit={() => (saisie.objet.trim() ? enregistrer.mutate() : setErreur(tache ? "L'objet de la tâche ne peut pas être vide." : "L'objet du dossier ne peut pas être vide."))}
      libelleValider="Enregistrer les modifications"
      enCours={enregistrer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Objet
          <input className={CHAMP} required maxLength={240} value={saisie.objet} onChange={champ("objet")} />
        </label>
        {tache ? null : (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <label className="block space-y-1 font-label-md text-label-md text-on-surface sm:col-span-2">
                Provenance du courrier
                <input className={CHAMP} maxLength={200} value={saisie.provenance} onChange={champ("provenance")} />
              </label>
              <label className="block space-y-1 font-label-md text-label-md text-on-surface">
                Reçu le
                <input className={CHAMP} type="date" required value={saisie.recu_le} onChange={champ("recu_le")} />
              </label>
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <label className="block space-y-1 font-label-md text-label-md text-on-surface sm:col-span-2">
                Référence du courrier
                <input className={CHAMP} maxLength={80} value={saisie.reference_courrier} onChange={champ("reference_courrier")} placeholder="2026/0456/DGBF" />
              </label>
              <label className="block space-y-1 font-label-md text-label-md text-on-surface">
                Date du courrier
                <input className={CHAMP} type="date" value={saisie.date_courrier} onChange={champ("date_courrier")} />
              </label>
            </div>
          </>
        )}
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          {tache ? "TAF" : "Traitement à faire"}
          <textarea className={`${ZONE} h-20`} maxLength={2000} value={saisie.traitement} onChange={champ("traitement")} />
        </label>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Délai de traitement
            <input className={CHAMP} type="date" value={saisie.delai} onChange={champ("delai")} />
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Prochaine relance
            <input className={CHAMP} type="date" value={saisie.prochaine_relance} onChange={champ("prochaine_relance")} />
            <span className="block font-body-sm text-body-sm font-normal text-on-surface-variant">À cette date, un rappel part automatiquement à ceux qui ont le dossier.</span>
          </label>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <SelecteurPersonnes
            libelle="Responsable du suivi"
            valeur={suivi}
            onChange={(choix) => {
              if (!execution[0] || execution[0].matricule === suivi[0]?.matricule) setExecution(choix);
              setSuivi(choix);
            }}
            unique
            de={de}
          />
          <SelecteurPersonnes libelle="Responsable de l'exécution" valeur={execution} onChange={setExecution} unique de={de} />
        </div>
        <div className="space-y-2">
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            {dossier.piece_nom ? `Remplacer la pièce jointe (${dossier.piece_nom})` : tache ? "Document joint (facultatif)" : "Pièce jointe (le courrier numérisé)"}
            <input className={`${CHAMP} py-1.5`} type="file" accept=".pdf,.doc,.docx,.odt,.png,.jpg,.jpeg,.webp" onChange={(event) => setFichier(event.target.files?.[0] ?? null)} />
          </label>
          {dossier.piece_nom && !fichier ? (
            <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
              <input type="checkbox" checked={retirer} onChange={(event) => setRetirer(event.target.checked)} />
              Retirer la pièce jointe actuelle
            </label>
          ) : null}
        </div>
        <CaseClotureAuto valeur={cloture} onChange={setCloture} tache={tache} />
        <label className="flex items-center gap-2 font-label-md text-label-md text-on-surface">
          <input type="checkbox" checked={confidentiel} onChange={(event) => setConfidentiel(event.target.checked)} />
          Confidentiel (mention portée sur le bordereau)
        </label>
      </div>
    </Modale>
  );
}
