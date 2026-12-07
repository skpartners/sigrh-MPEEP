import { Chargement } from "../ui/Chargement";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api, telecharger, type ErreurLigne } from "../api/client";
import { dateCourte, nombre } from "../ui/format";
import { ouvreAuClic } from "../ui/clicLigne";
import { useFeedback } from "../ui/Feedback";
import { Icone } from "../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../ui/Modale";
import { SelectEmploi, useNomenclature } from "../ui/Nomenclature";
import { Pagination, usePagination } from "../ui/Pagination";
import { LIBELLE_ETAT, type CampagneBesoins, type EmploiBesoins, type FicheBesoins, type NoeudBesoins, type TotauxBesoins } from "./gpec/besoinsCommun";
import { Select } from "../ui/Select";

export type MesBesoins =
  | { responsable: false }
  | {
      responsable: true;
      exercices: number[];
      structures: { id: number; nom: string; niveau_libelle: string }[];
      campagne: CampagneBesoins | null;
      fiches: FicheBesoins[];
      arbre: NoeudBesoins[];
      emplois: EmploiBesoins[];
      totaux: TotauxBesoins;
    };

const CLE = ["besoins-responsable"];
const CARTE = "bg-surface-container-lowest rounded-xl border border-hairline p-6";
const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest text-on-surface font-body-sm text-body-sm focus:outline-none focus:ring-2 focus:ring-primary";
const LIBELLE = "block font-label-md text-label-md text-on-surface font-semibold mb-1";

/** Interroge l'espace du responsable : faux pour un agent qui ne dirige aucune structure. */
export function useMesBesoins(actif: boolean, exercice?: number) {
  return useQuery({
    queryKey: [...CLE, exercice ?? "courant"],
    queryFn: () => api<MesBesoins>(exercice ? `/api/v1/besoins/mes-fiches/?exercice=${exercice}` : "/api/v1/besoins/mes-fiches/"),
    enabled: actif,
    placeholderData: keepPreviousData,
  });
}

/** Expression par fichier : le gestionnaire télécharge le modèle, le renseigne, puis le verse ici. */
function VersementFichier({ actif }: { actif: boolean }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [fichier, setFichier] = useState<File | null>(null);
  const [cle, setCle] = useState(0);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState("");
  const [lignes, setLignes] = useState<ErreurLigne[]>([]);

  async function verser() {
    if (!fichier) return;
    setEnCours(true);
    setErreur("");
    setLignes([]);
    try {
      const corps = new FormData();
      corps.set("fichier", fichier);
      const reponse = await api<{ creees: number; corrigees: number }>("/api/v1/besoins/fichier/", { method: "POST", body: corps });
      feedback.toast("Besoins enregistrés", `${reponse.creees} créé${reponse.creees > 1 ? "s" : ""}, ${reponse.corrigees} corrigé${reponse.corrigees > 1 ? "s" : ""}.`, "success");
      setFichier(null);
      setCle((n) => n + 1);
      await client.invalidateQueries({ queryKey: CLE });
    } catch (cause) {
      if (cause instanceof ApiError) {
        setErreur(cause.message);
        setLignes(cause.erreurs);
      } else {
        setErreur("Le fichier n'a pas pu être versé.");
      }
    } finally {
      setEnCours(false);
    }
  }

  return (
    <section className={CARTE} aria-labelledby="titre-fichier-besoins">
      <h3 id="titre-fichier-besoins" className="flex items-center gap-2 font-headline-sm text-headline-sm text-on-surface font-bold">
        <Icone nom="upload_file" className="text-primary text-xl" />Exprimer mes besoins par fichier
      </h3>
      <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
        Renseignez le modèle reçu à l'ouverture de l'appel (ou téléchargez-le ici), puis versez-le : vos besoins sont enregistrés d'un coup.
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button type="button" className="inline-flex items-center gap-2 rounded-lg border border-outline-variant px-4 py-2.5 font-label-md text-label-md text-on-surface hover:bg-surface-container-low"
          onClick={() => void telecharger("/api/v1/besoins/modele/", "modele-expression-besoins.xlsx")}>
          <Icone nom="download" className="text-lg" />Télécharger le modèle
        </button>
        <input key={cle} type="file" accept=".xlsx" disabled={!actif || enCours} aria-label="Classeur renseigné"
          onChange={(e) => { setFichier(e.target.files?.[0] ?? null); setErreur(""); setLignes([]); }}
          className="block text-sm text-on-surface file:mr-4 file:rounded-lg file:border-0 file:bg-primary-fixed file:px-4 file:py-2 file:text-on-primary-fixed disabled:opacity-60" />
        <button type="button" disabled={!actif || !fichier || enCours} onClick={() => void verser()}
          className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 font-label-md text-label-md text-on-primary disabled:opacity-50">
          <Icone nom={enCours ? "progress_activity" : "cloud_upload"} className={`text-lg ${enCours ? "motion-spin" : ""}`} />Verser le fichier renseigné
        </button>
      </div>
      {!actif ? <p className="mt-2 font-body-sm text-body-sm text-on-surface-variant">Le versement est possible tant que l'appel est ouvert.</p> : null}
      {erreur ? <p role="alert" className="mt-3 text-sm text-error">{erreur}</p> : null}
      {lignes.length > 0 ? (
        <ul className="mt-2 max-h-48 overflow-auto rounded-lg bg-error-container/50 px-3 py-2 space-y-1" aria-label="Lignes incorrectes">
          {lignes.slice(0, 30).map((item) => (
            <li key={`${item.ligne}-${item.message}`} className="font-body-sm text-body-sm text-on-error-container">{item.ligne ? `Ligne ${item.ligne} : ` : ""}{item.message}</li>
          ))}
          {lignes.length > 30 ? <li className="font-body-sm text-body-sm text-on-error-container">et {lignes.length - 30} autres lignes</li> : null}
        </ul>
      ) : null}
    </section>
  );
}

/** Onglet du profil d'un gestionnaire RH : il répond à l'appel et suit la remontée de ses structures. */
export function BesoinsResponsable() {
  const client = useQueryClient();
  const feedback = useFeedback();
  // Par défaut l'exercice en cours ; les exercices passés se consultent depuis le sélecteur, en lecture seule.
  const [exercice, setExercice] = useState<number | undefined>(undefined);
  const requete = useMesBesoins(true, exercice);
  const [edition, setEdition] = useState<FicheBesoins | "nouvelle" | null>(null);
  const donnees = requete.data;
  const fiches = donnees && donnees.responsable ? donnees.fiches : [];
  const page = usePagination(fiches, String(fiches.length));

  if (requete.isLoading) return <Chargement libelle="Chargement…" />;
  if (!donnees || !donnees.responsable) return <p className={`${CARTE} text-on-surface-variant`}>Cet espace est réservé aux gestionnaires RH.</p>;

  const campagne = donnees.campagne;
  const exercices = donnees.exercices;
  const passe = Boolean(exercice && campagne && exercice !== exercices[0]);
  const saisissable = Boolean(campagne && campagne.ouverte) && !passe;
  // Chaque gestionnaire exprime depuis son espace : on lui signale seulement ce qui n'est pas encore renseigné.
  const sansExpression = saisissable ? donnees.structures.filter((structure) => !fiches.some((fiche) => fiche.entite.id === structure.id)) : [];

  async function retirer(f: FicheBesoins) {
    if (!(await feedback.confirm(`Retirer le besoin « ${f.profil} » ?`, { confirmLabel: "Supprimer" }))) return;
    await feedback.run("Suppression…", async () => {
      await api(`/api/v1/besoins/fiches/${f.reference}/`, { method: "DELETE" });
      await client.invalidateQueries({ queryKey: CLE });
    }, { success: { title: "Besoin retiré" }, error: "La suppression n'a pas abouti." });
  }

  return (
    <div className="space-y-6">
      <section className={CARTE}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex flex-wrap items-center gap-2 font-headline-sm text-headline-sm text-on-surface font-bold">
              Besoins RH{campagne ? ` ${campagne.exercice}` : ""}
              {sansExpression.length > 0 ? <span className="rounded-full bg-error px-2.5 py-0.5 font-label-sm text-label-sm font-bold text-on-error">Non renseignée</span> : null}
            </h2>
            {exercices.length > 1 ? (
              <label className="mt-2 inline-flex items-center gap-2 font-label-md text-label-md text-on-surface">
                Exercice
                <Select className="h-9 rounded border border-outline-variant bg-surface-container-lowest px-2 font-body-sm text-body-sm" value={exercice ?? exercices[0]}
                  onChange={(e) => setExercice(Number(e.target.value) === exercices[0] ? undefined : Number(e.target.value))}>
                  {exercices.map((annee) => <option key={annee} value={annee}>{annee}{annee === exercices[0] ? " (dernier)" : ""}</option>)}
                </Select>
                {passe ? <span className="font-body-sm text-body-sm text-on-surface-variant">Consultation seule</span> : null}
              </label>
            ) : null}
            <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
              {LIBELLE_ETAT(campagne)}{campagne?.limite ? ` · réponse avant le ${dateCourte(campagne.limite)}` : ""}
            </p>
            {campagne?.cadrage ? <p className="mt-2 font-body-md text-body-md text-on-surface">{campagne.cadrage}</p> : null}
          </div>
        </div>
      </section>

      {passe ? null : <VersementFichier actif={saisissable} />}

      <section className={CARTE}>
        <h3 className="font-headline-sm text-headline-sm text-on-surface font-bold mb-4">Mes besoins</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-body-sm text-body-sm">
            <thead>
              <tr className="border-b border-hairline text-on-surface-variant font-label-sm">
                <th className="py-2 pr-4 font-medium">Structure</th>
                <th className="py-2 pr-4 font-medium">Emploi demandé</th>
                <th className="py-2 pr-4 font-medium text-right">Fonctionnaires</th>
                <th className="py-2 pr-4 font-medium">Date</th>
                <th className="py-2 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {fiches.length === 0 ? (
                <tr><td colSpan={5} className="py-6 text-on-surface-variant">{campagne ? "Vous n'avez pas encore exprimé de besoin." : "Aucun appel n'a été lancé."}</td></tr>
              ) : page.visibles.map((f) => (
                <tr key={f.reference} title={saisissable ? `Modifier ${f.profil}` : undefined} onClick={saisissable ? ouvreAuClic(() => setEdition(f)) : undefined} className={`border-b border-hairline text-on-surface align-top ${saisissable ? "cursor-pointer hover:bg-surface-container-low/70" : ""}`}>
                  <td className="py-3 pr-4">{f.entite.nom}</td>
                  <td className="py-3 pr-4"><span className="block font-semibold">{f.emploi.libelle}{f.grade ? ` · ${f.grade}` : ""}</span>{f.motif ? <span className="block text-on-surface-variant">{f.motif}</span> : null}</td>
                  <td className="py-3 pr-4 text-right">{nombre(f.fonctionnaires)}</td>
                  <td className="py-3 pr-4 whitespace-nowrap">{dateCourte(f.depose_le)}</td>
                  <td className="py-3 text-right whitespace-nowrap">
                    <button type="button" disabled={!saisissable} aria-label={`Modifier ${f.profil}`} className="p-1.5 rounded text-on-surface-variant hover:text-primary hover:bg-surface-container disabled:opacity-40" onClick={() => setEdition(f)}><Icone nom="edit" className="text-lg" /></button>
                    <button type="button" disabled={!saisissable} aria-label={`Supprimer ${f.profil}`} className="p-1.5 rounded text-on-surface-variant hover:text-primary hover:bg-surface-container disabled:opacity-40" onClick={() => void retirer(f)}><Icone nom="delete" className="text-lg" /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pagination page={page.page} pages={page.pages} total={page.total} aller={page.aller} libelle="besoin" />
      </section>


      {edition ? <FormulaireBesoin structures={donnees.structures} fiche={edition === "nouvelle" ? null : edition} onClose={() => setEdition(null)} /> : null}
    </div>
  );
}

const BOUTON_SUPPRIMER = BOUTON_SECONDAIRE.replace("text-on-surface ", "text-error ");

/** Saisie ou modification d'un besoin ; avec onRetirer, la fenêtre propose aussi de supprimer le besoin modifié. */
export function FormulaireBesoin({ structures, fiche, onClose, onRetirer, invalider = CLE }: { structures: { id: number; nom: string }[]; fiche: FicheBesoins | null; onClose: () => void; onRetirer?: () => void; invalider?: string[] }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const nomenclature = useNomenclature();
  const [saisie, setSaisie] = useState({
    structure: String(fiche?.entite.id ?? structures[0]?.id ?? ""),
    emploi: fiche?.emploi.code ?? "",
    grade: fiche?.grade ?? "",
    fonctionnaires: String(fiche?.fonctionnaires ?? 1),
    motif: fiche?.motif ?? "",
  });
  const envoi = useMutation({
    mutationFn: () => api(fiche ? `/api/v1/besoins/fiches/${fiche.reference}/` : "/api/v1/besoins/fiches/", {
      method: fiche ? "PATCH" : "POST",
      body: JSON.stringify({ ...saisie, structure: Number(saisie.structure), fonctionnaires: Number(saisie.fonctionnaires) }),
    }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: invalider });
      feedback.toast(fiche ? "Besoin mis à jour" : "Besoin enregistré");
      onClose();
    },
  });
  const emplois = nomenclature.data?.emplois ?? [];
  const emploiChoisi = emplois.find((e) => e.code === saisie.emploi);
  return (
    <Modale
      titre={fiche ? "Modifier le besoin" : "Exprimer un besoin"}
      sousTitre={fiche ? `${fiche.entite.nom} · fonctionnaires dont la structure a besoin.` : "Fonctionnaires dont la structure a besoin."}
      icone="post_add"
      taille="lg"
      onClose={onClose}
      onSubmit={() => envoi.mutate()}
      enCours={envoi.isPending}
      erreur={envoi.error instanceof ApiError ? envoi.error.message : envoi.error ? "Le besoin n'a pas été enregistré." : undefined}
      pied={fiche && onRetirer ? (
        <>
          <button type="button" className={`${BOUTON_SUPPRIMER} mr-auto`} onClick={onRetirer} disabled={envoi.isPending}><Icone nom="delete" className="text-lg" />Supprimer le besoin</button>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose} disabled={envoi.isPending}>Annuler</button>
          <button type="submit" className={BOUTON_PRIMAIRE} disabled={envoi.isPending}>
            {envoi.isPending ? <Icone nom="progress_activity" className="text-lg motion-spin" /> : null}
            {envoi.isPending ? "Enregistrement…" : "Enregistrer"}
          </button>
        </>
      ) : undefined}
    >
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {structures.length > 1 && !fiche ? (
          <label className="block md:col-span-2">
            <span className={LIBELLE}>Structure <span className="text-error">*</span></span>
            <Select className={CHAMP} required value={saisie.structure} onChange={(e) => setSaisie({ ...saisie, structure: e.target.value })}>
              {structures.map((s) => <option key={s.id} value={s.id}>{s.nom}</option>)}
            </Select>
          </label>
        ) : null}
        <label className="block">
          <span className={LIBELLE}>Emploi demandé <span className="text-error">*</span></span>
          <SelectEmploi className={CHAMP} required valeur={emploiChoisi?.libelle ?? ""} emplois={emplois} onChange={(libelle, grade) => setSaisie({ ...saisie, emploi: emplois.find((e) => e.libelle === libelle)?.code ?? "", grade: grade || saisie.grade })} />
        </label>
        <label className="block">
          <span className={LIBELLE}>Grade de l'emploi</span>
          <input className={`${CHAMP} bg-surface-container-low`} readOnly value={emploiChoisi?.grade ?? saisie.grade} aria-label="Grade de l'emploi" />
        </label>
        <label className="block md:col-span-2"><span className={LIBELLE}>Fonctionnaires <span className="text-error">*</span></span><input className={CHAMP} type="number" min={1} max={500} required value={saisie.fonctionnaires} onChange={(e) => setSaisie({ ...saisie, fonctionnaires: e.target.value })} /></label>
        <label className="block md:col-span-2"><span className={LIBELLE}>Motif</span><input className={CHAMP} maxLength={240} value={saisie.motif} onChange={(e) => setSaisie({ ...saisie, motif: e.target.value })} placeholder="Départs en retraite, nouvelle mission…" /></label>
      </div>
    </Modale>
  );
}
