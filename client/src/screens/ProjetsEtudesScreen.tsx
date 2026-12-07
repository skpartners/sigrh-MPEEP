import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, api, telecharger } from "../api/client";
import { dateCourte } from "../ui/format";
import { Chargement } from "../ui/Chargement";
import { useFeedback } from "../ui/Feedback";
import { Icone } from "../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../ui/Modale";
import { AppChrome } from "./AppChrome";
import { ENTETE_PAGE, LISTE_FIXE } from "./grh/ui";

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1";
const CARTE = "rounded-xl border border-hairline bg-surface-container-lowest";
const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const ZONE = `${CHAMP} resize-y`;

type CodeLibelle = { code: string; libelle: string };
type Membre = { id: number; matricule: string; nom_complet: string; fonction: string; structure: string; role: string; compte: boolean };
type Organe = { id: number; nom: string; description: string; membres: Membre[] };
type Communication = { id: number; objet: string; message: string; auteur: string; cree_le: string; destinataires: string; organes: number[]; piece_nom: string };
type Resume = {
  id: number;
  intitule: string;
  nature: string;
  nature_libelle: string;
  statut: string;
  statut_libelle: string;
  echeance: string | null;
  organes: number;
  membres: number;
  derniere_communication: string;
  membre: boolean;
};
type Detail = Resume & { description: string; debut: string | null; cree_par: string; peut_gerer: boolean; organes_detail: Organe[]; communications: Communication[] };
type Liste = { peut_gerer: boolean; natures: CodeLibelle[]; statuts: CodeLibelle[]; projets: Resume[] };
type AgentTrouve = { matricule: string; nom_complet: string; fonction: string; structure: string; compte: boolean };

const TON_STATUT: Record<string, string> = {
  en_cours: "bg-primary/10 text-primary",
  suspendu: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
  termine: "bg-surface-container text-on-surface-variant",
};

const messageErreur = (cause: unknown, defaut: string) => (cause instanceof ApiError ? cause.message : defaut);

/**
 * Projets et études menés par la DRH. Un projet a des organes (comité technique, groupe de travail, secrétariat) dont les membres
 * s'associent par matricule ; les communications du projet leur parviennent par notification, à tous ou à certains organes.
 */
export function ProjetsEtudesScreen() {
  const [params, setParams] = useSearchParams();
  const client = useQueryClient();
  const liste = useQuery({ queryKey: ["projets"], queryFn: () => api<Liste>("/api/v1/projets/") });
  const choisi = Number(params.get("projet")) || null;
  const [creation, setCreation] = useState(false);

  const donnees = liste.data;
  const selection = choisi ?? donnees?.projets[0]?.id ?? null;

  return (
    <AppChrome>
      <div className={PAGE}>
        <div className={`${ENTETE_PAGE} flex flex-wrap items-start justify-between gap-3`}>
          <div className="min-w-0">
            <p className="font-body-md text-body-md text-on-surface-variant">
              Les projets et les études de la direction des ressources humaines, leurs organes et leurs membres, et les communications du projet.
            </p>
          </div>
          {donnees?.peut_gerer ? (
            <button type="button" className={BOUTON_PRIMAIRE} onClick={() => setCreation(true)}>
              <Icone nom="add" className="text-lg" />Nouveau projet ou étude
            </button>
          ) : null}
        </div>

        {liste.isPending ? <Chargement libelle="Chargement des projets…" /> : null}
        {liste.isError ? <p className="font-body-md text-body-md text-error" role="alert">{messageErreur(liste.error, "Les projets n'ont pas pu être chargés.")}</p> : null}

        {donnees && donnees.projets.length === 0 ? (
          <section className={`${CARTE} max-w-3xl p-6 sm:p-8`}>
            <div className="flex items-start gap-4">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-primary-container text-on-primary-container">
                <Icone nom="assignment" className="text-2xl" />
              </span>
              <p className="font-body-md text-body-md text-on-surface-variant">
                {donnees.peut_gerer
                  ? "Aucun projet n'est encore enregistré. Créez-en un, puis ses organes (comité technique, groupe de travail…) et leurs membres."
                  : "Vous n'êtes membre d'aucun projet pour le moment."}
              </p>
            </div>
          </section>
        ) : null}

        {donnees && donnees.projets.length > 0 ? (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <nav aria-label="Projets et études" className={`${LISTE_FIXE} lg:col-span-4`}>
              {donnees.projets.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  aria-current={item.id === selection}
                  onClick={() => setParams({ projet: String(item.id) })}
                  className={`w-full rounded-xl border p-4 text-left transition-colors ${item.id === selection ? "border-primary bg-surface-container-lowest ring-1 ring-primary" :"border-hairline bg-surface-container-lowest hover:bg-surface-container-low"}`}
                >
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-surface-container px-2 py-0.5 font-label-sm text-label-sm text-on-surface-variant">{item.nature_libelle}</span>
                    <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[item.statut] ?? ""}`}>{item.statut_libelle}</span>
                    {item.membre ? <span className="rounded bg-primary px-2 py-0.5 font-label-sm text-label-sm font-bold text-on-primary">Vous en êtes membre</span> : null}
                  </span>
                  <span className="mt-1 block font-label-lg text-label-lg font-bold text-on-surface">{item.intitule}</span>
                  <span className="mt-0.5 block font-body-sm text-body-sm text-on-surface-variant">
                    {item.organes} organe{item.organes > 1 ? "s" : ""} · {item.membres} membre{item.membres > 1 ? "s" : ""}
                    {item.echeance ? ` · échéance ${dateCourte(item.echeance)}` : ""}
                  </span>
                </button>
              ))}
            </nav>
            <div className="min-w-0 lg:col-span-8">{selection ? <DetailProjet id={selection} natures={donnees.natures} statuts={donnees.statuts} /> : null}</div>
          </div>
        ) : null}

        {creation && donnees ? (
          <CreerProjet
            natures={donnees.natures}
            onClose={() => setCreation(false)}
            onFait={(projet) => {
              void client.invalidateQueries({ queryKey: ["projets"] });
              client.setQueryData(["projet", projet.id], projet);
              setParams({ projet: String(projet.id) });
              setCreation(false);
            }}
          />
        ) : null}
      </div>
    </AppChrome>
  );
}

function CreerProjet({ natures, onClose, onFait }: { natures: CodeLibelle[]; onClose: () => void; onFait: (projet: Detail) => void }) {
  const [saisie, setSaisie] = useState({ intitule: "", nature: "projet", description: "", debut: "", echeance: "" });
  const [erreur, setErreur] = useState("");
  const creer = useMutation({
    mutationFn: () => api<Detail>("/api/v1/projets/", { method: "POST", body: JSON.stringify(saisie) }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, "Le projet n'a pas été créé.")),
  });
  return (
    <Modale
      titre="Nouveau projet ou étude"
      sousTitre="Vous ajouterez ensuite ses organes et leurs membres."
      icone="assignment"
      onClose={onClose}
      onSubmit={() => (saisie.intitule.trim() ? creer.mutate() : setErreur("Indiquez l'intitulé."))}
      libelleValider="Créer"
      enCours={creer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Intitulé
          <input className={CHAMP} required maxLength={200} value={saisie.intitule} onChange={(event) => setSaisie({ ...saisie, intitule: event.target.value })} placeholder="Par exemple : Recensement des emplois" />
        </label>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Nature
            <select className={CHAMP} value={saisie.nature} onChange={(event) => setSaisie({ ...saisie, nature: event.target.value })}>
              {natures.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
            </select>
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Début
            <input className={CHAMP} type="date" value={saisie.debut} onChange={(event) => setSaisie({ ...saisie, debut: event.target.value })} />
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Échéance
            <input className={CHAMP} type="date" value={saisie.echeance} onChange={(event) => setSaisie({ ...saisie, echeance: event.target.value })} />
          </label>
        </div>
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Description
          <textarea className={`${ZONE} h-24`} maxLength={4000} value={saisie.description} onChange={(event) => setSaisie({ ...saisie, description: event.target.value })} />
        </label>
      </div>
    </Modale>
  );
}

function DetailProjet({ id, natures, statuts }: { id: number; natures: CodeLibelle[]; statuts: CodeLibelle[] }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const projet = useQuery({ queryKey: ["projet", id], queryFn: () => api<Detail>(`/api/v1/projets/${id}/`) });
  const [organeCree, setOrganeCree] = useState(false);
  const [ajoutA, setAjoutA] = useState<Organe | null>(null);
  const [modifie, setModifie] = useState(false);

  const mettreAJour = (reponse: Detail) => {
    client.setQueryData(["projet", id], reponse);
    void client.invalidateQueries({ queryKey: ["projets"] });
  };
  const changerStatut = useMutation({
    mutationFn: (statut: string) => api<Detail>(`/api/v1/projets/${id}/`, { method: "PATCH", body: JSON.stringify({ statut }) }),
    onSuccess: mettreAJour,
    onError: (cause) => feedback.toast("Modification impossible", messageErreur(cause, "Le statut n'a pas changé."), "error"),
  });
  const retirerOrgane = useMutation({
    mutationFn: (organe: Organe) => api<Detail>(`/api/v1/projets/organes/${organe.id}/`, { method: "DELETE" }),
    onSuccess: (reponse) => {
      mettreAJour(reponse);
      feedback.toast("Organe supprimé");
    },
    onError: (cause) => feedback.toast("Suppression impossible", messageErreur(cause, "L'organe n'a pas été supprimé."), "error"),
  });
  const retirerMembre = useMutation({
    mutationFn: (membre: Membre) => api<Detail>(`/api/v1/projets/membres/${membre.id}/`, { method: "DELETE" }),
    onSuccess: mettreAJour,
    onError: (cause) => feedback.toast("Retrait impossible", messageErreur(cause, "Le membre n'a pas été retiré."), "error"),
  });

  if (projet.isPending) return <Chargement libelle="Chargement du projet…" />;
  if (projet.isError) return <p className="font-body-md text-body-md text-error" role="alert">{messageErreur(projet.error, "Le projet n'a pas pu être chargé.")}</p>;
  const donnees = projet.data;
  const gerer = donnees.peut_gerer;

  return (
    <div className="space-y-6">
      <section className={`${CARTE} p-6`}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-surface-container px-2 py-0.5 font-label-sm text-label-sm text-on-surface-variant">{donnees.nature_libelle}</span>
              <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[donnees.statut] ?? ""}`}>{donnees.statut_libelle}</span>
            </div>
            <h2 className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{donnees.intitule}</h2>
            <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
              {donnees.debut ? `Du ${dateCourte(donnees.debut)} ` : ""}
              {donnees.echeance ? `jusqu'au ${dateCourte(donnees.echeance)} · ` : donnees.debut ? "· " : ""}
              {donnees.cree_par ? `créé par ${donnees.cree_par}` : ""}
            </p>
          </div>
          {gerer ? (
            <div className="flex flex-wrap items-center gap-2">
              <select className={`${CHAMP} w-auto`} aria-label="Statut du projet" value={donnees.statut} disabled={changerStatut.isPending} onChange={(event) => changerStatut.mutate(event.target.value)}>
                {statuts.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
              </select>
              <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setModifie(true)}>Modifier</button>
            </div>
          ) : null}
        </div>
        {donnees.description ? <p className="mt-4 whitespace-pre-line font-body-md text-body-md text-on-surface">{donnees.description}</p> : null}
      </section>

      <section className="space-y-3" aria-labelledby="titre-organes">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 id="titre-organes" className="font-headline-sm text-headline-sm text-on-surface">Organes du projet</h3>
          {gerer ? (
            <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setOrganeCree(true)}>
              <Icone nom="group_add" className="text-lg" />Nouvel organe
            </button>
          ) : null}
        </div>
        {donnees.organes_detail.length === 0 ? (
          <p className={`${CARTE} p-4 font-body-sm text-body-sm text-on-surface-variant`}>
            {gerer ? "Aucun organe pour le moment : créez le comité technique, le groupe de travail, le secrétariat…" : "Vous ne siégez dans aucun organe de ce projet."}
          </p>
        ) : null}
        {donnees.organes_detail.map((organe) => (
          <article key={organe.id} className={`${CARTE} overflow-hidden`}>
            <div className="flex flex-wrap items-center justify-between gap-2 bg-surface-container-low px-4 py-3">
              <div className="min-w-0">
                <h4 className="font-label-lg text-label-lg font-bold text-on-surface">{organe.nom} <span className="font-normal text-on-surface-variant">· {organe.membres.length} membre{organe.membres.length > 1 ? "s" : ""}</span></h4>
                {organe.description ? <p className="font-body-sm text-body-sm text-on-surface-variant">{organe.description}</p> : null}
              </div>
              {gerer ? (
                <div className="flex items-center gap-2">
                  <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setAjoutA(organe)}>
                    <Icone nom="person_add" className="text-lg" />Ajouter des membres
                  </button>
                  <button
                    type="button"
                    className="rounded p-2 text-on-surface-variant hover:bg-surface-container-high hover:text-error"
                    aria-label={`Supprimer l'organe ${organe.nom}`}
                    disabled={retirerOrgane.isPending}
                    onClick={() => { if (window.confirm(`Supprimer l'organe « ${organe.nom} » et retirer ses ${organe.membres.length} membre(s) ?`)) retirerOrgane.mutate(organe); }}
                  >
                    <Icone nom="delete" className="text-lg" />
                  </button>
                </div>
              ) : null}
            </div>
            {organe.membres.length === 0 ? (
              <p className="px-4 py-3 font-body-sm text-body-sm text-on-surface-variant">Aucun membre.</p>
            ) : (
              <ul className="divide-y divide-hairline">
                {organe.membres.map((membre) => (
                  <li key={membre.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5">
                    <span className="min-w-0">
                      <span className="block font-label-md text-label-md font-semibold text-on-surface">
                        {membre.nom_complet} <span className="font-code-num text-on-surface-variant">{membre.matricule}</span>
                      </span>
                      <span className="block font-body-sm text-body-sm text-on-surface-variant">
                        {[membre.role, membre.fonction, membre.structure].filter(Boolean).join(" · ")}
                        {membre.compte ? "" : " · sans compte : non prévenu en ligne"}
                      </span>
                    </span>
                    {gerer ? (
                      <button type="button" className="font-label-md text-label-md text-on-surface-variant hover:text-error hover:underline" disabled={retirerMembre.isPending} onClick={() => retirerMembre.mutate(membre)}>Retirer</button>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </article>
        ))}
      </section>

      <Communications projet={donnees} onChange={mettreAJour} />

      {organeCree ? <NouvelOrgane projet={donnees.id} onClose={() => setOrganeCree(false)} onFait={(reponse) => { mettreAJour(reponse); setOrganeCree(false); }} /> : null}
      {ajoutA ? <AjouterMembres organe={ajoutA} onClose={() => setAjoutA(null)} onFait={mettreAJour} /> : null}
      {modifie ? <ModifierProjet projet={donnees} natures={natures} onClose={() => setModifie(false)} onFait={(reponse) => { mettreAJour(reponse); setModifie(false); }} /> : null}
    </div>
  );
}

function ModifierProjet({ projet, natures, onClose, onFait }: { projet: Detail; natures: CodeLibelle[]; onClose: () => void; onFait: (projet: Detail) => void }) {
  const [saisie, setSaisie] = useState({ intitule: projet.intitule, nature: projet.nature, description: projet.description, debut: projet.debut ?? "", echeance: projet.echeance ?? "" });
  const [erreur, setErreur] = useState("");
  const enregistrer = useMutation({
    mutationFn: () => api<Detail>(`/api/v1/projets/${projet.id}/`, { method: "PATCH", body: JSON.stringify(saisie) }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, "La modification n'a pas été enregistrée.")),
  });
  return (
    <Modale titre="Modifier le projet" icone="edit" onClose={onClose} onSubmit={() => enregistrer.mutate()} libelleValider="Enregistrer" enCours={enregistrer.isPending} erreur={erreur || undefined}>
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Intitulé
          <input className={CHAMP} required maxLength={200} value={saisie.intitule} onChange={(event) => setSaisie({ ...saisie, intitule: event.target.value })} />
        </label>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Nature
            <select className={CHAMP} value={saisie.nature} onChange={(event) => setSaisie({ ...saisie, nature: event.target.value })}>
              {natures.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
            </select>
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Début
            <input className={CHAMP} type="date" value={saisie.debut} onChange={(event) => setSaisie({ ...saisie, debut: event.target.value })} />
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Échéance
            <input className={CHAMP} type="date" value={saisie.echeance} onChange={(event) => setSaisie({ ...saisie, echeance: event.target.value })} />
          </label>
        </div>
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Description
          <textarea className={`${ZONE} h-24`} maxLength={4000} value={saisie.description} onChange={(event) => setSaisie({ ...saisie, description: event.target.value })} />
        </label>
      </div>
    </Modale>
  );
}

function NouvelOrgane({ projet, onClose, onFait }: { projet: number; onClose: () => void; onFait: (projet: Detail) => void }) {
  const [nom, setNom] = useState("");
  const [description, setDescription] = useState("");
  const [erreur, setErreur] = useState("");
  const creer = useMutation({
    mutationFn: () => api<Detail>(`/api/v1/projets/${projet}/organes/`, { method: "POST", body: JSON.stringify({ nom, description }) }),
    onSuccess: onFait,
    onError: (cause) => setErreur(messageErreur(cause, "L'organe n'a pas été créé.")),
  });
  return (
    <Modale
      titre="Nouvel organe"
      sousTitre="Comité technique, groupe de travail, secrétariat technique…"
      icone="groups"
      onClose={onClose}
      onSubmit={() => (nom.trim() ? creer.mutate() : setErreur("Indiquez le nom de l'organe."))}
      libelleValider="Créer l'organe"
      enCours={creer.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Nom
          <input className={CHAMP} required maxLength={120} value={nom} onChange={(event) => setNom(event.target.value)} placeholder="Par exemple : Comité technique" />
        </label>
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Rôle de l'organe (facultatif)
          <input className={CHAMP} maxLength={240} value={description} onChange={(event) => setDescription(event.target.value)} />
        </label>
      </div>
    </Modale>
  );
}

/** Associer des agents à un organe : on les retrouve par nom ou matricule, ou l'on saisit directement leurs matricules. */
function AjouterMembres({ organe, onClose, onFait }: { organe: Organe; onClose: () => void; onFait: (projet: Detail) => void }) {
  const feedback = useFeedback();
  const [recherche, setRecherche] = useState("");
  const [saisis, setSaisis] = useState("");
  const [role, setRole] = useState("");
  const [erreur, setErreur] = useState("");
  const terme = recherche.trim();
  const trouves = useQuery({
    queryKey: ["projets-agents", terme],
    queryFn: () => api<AgentTrouve[]>(`/api/v1/projets/agents/?q=${encodeURIComponent(terme)}`),
    enabled: terme.length >= 2,
  });
  const dejaLa = new Set(organe.membres.map((membre) => membre.matricule));
  const ajouter = useMutation({
    mutationFn: (matricules: string[]) => api<Detail & { ajoutes: number; inconnus: string[]; deja: string[]; prevenus: number }>(`/api/v1/projets/organes/${organe.id}/membres/`, { method: "POST", body: JSON.stringify({ matricules, fonction: role }) }),
    onSuccess: (reponse) => {
      onFait(reponse);
      setSaisis("");
      setErreur(reponse.inconnus.length ? `Matricule inconnu : ${reponse.inconnus.join(", ")}.` : "");
      feedback.toast(
        reponse.ajoutes ? `${reponse.ajoutes} membre${reponse.ajoutes > 1 ? "s" : ""} ajouté${reponse.ajoutes > 1 ? "s" : ""}` : "Personne n'a été ajouté",
        reponse.prevenus ? `${reponse.prevenus} prévenu${reponse.prevenus > 1 ? "s" : ""} par notification.` : undefined,
      );
    },
    onError: (cause) => setErreur(messageErreur(cause, "L'ajout n'a pas abouti.")),
  });
  const matriculesSaisis = saisis.split(/[\s,;]+/).map((valeur) => valeur.trim()).filter(Boolean);

  return (
    <Modale
      titre={`Ajouter des membres · ${organe.nom}`}
      sousTitre="Par nom ou par matricule. Les membres qui ont un compte sont prévenus."
      icone="person_add"
      taille="lg"
      onClose={onClose}
      onSubmit={() => (matriculesSaisis.length ? ajouter.mutate(matriculesSaisis) : onClose())}
      libelleValider={matriculesSaisis.length ? `Ajouter ${matriculesSaisis.length} matricule${matriculesSaisis.length > 1 ? "s" : ""}` : "Fermer"}
      enCours={ajouter.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Rôle dans l'organe (facultatif)
          <input className={CHAMP} maxLength={120} value={role} onChange={(event) => setRole(event.target.value)} placeholder="Président, rapporteur, membre…" />
        </label>
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Chercher un agent
          <input className={CHAMP} type="search" value={recherche} onChange={(event) => setRecherche(event.target.value)} placeholder="Nom, prénoms ou matricule" />
        </label>
        {terme.length >= 2 ? (
          <ul className="max-h-56 divide-y divide-hairline overflow-auto rounded-lg border border-hairline" aria-label="Agents trouvés">
            {trouves.isPending ? <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">Recherche…</li> : null}
            {trouves.data?.length === 0 ? <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">Aucun agent ne correspond.</li> : null}
            {(trouves.data ?? []).map((agent) => (
              <li key={agent.matricule} className="flex items-center justify-between gap-3 p-3">
                <span className="min-w-0">
                  <span className="block font-label-md text-label-md font-semibold text-on-surface">{agent.nom_complet} <span className="font-code-num text-on-surface-variant">{agent.matricule}</span></span>
                  <span className="block font-body-sm text-body-sm text-on-surface-variant">{[agent.fonction, agent.structure].filter(Boolean).join(" · ")}{agent.compte ? "" : " · sans compte"}</span>
                </span>
                {dejaLa.has(agent.matricule) ? (
                  <span className="shrink-0 font-label-sm text-label-sm text-on-surface-variant">Déjà membre</span>
                ) : (
                  <button type="button" className={BOUTON_SECONDAIRE} disabled={ajouter.isPending} onClick={() => ajouter.mutate([agent.matricule])}>Ajouter</button>
                )}
              </li>
            ))}
          </ul>
        ) : null}
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Ou saisir des matricules
          <textarea className={`${ZONE} h-20`} value={saisis} onChange={(event) => setSaisis(event.target.value)} placeholder="Un ou plusieurs matricules, séparés par une virgule ou un retour à la ligne" />
        </label>
      </div>
    </Modale>
  );
}

function Communications({ projet, onChange }: { projet: Detail; onChange: (projet: Detail) => void }) {
  const feedback = useFeedback();
  const [objet, setObjet] = useState("");
  const [message, setMessage] = useState("");
  const [organes, setOrganes] = useState<number[]>([]);
  const [fichier, setFichier] = useState<File | null>(null);
  const [cle, setCle] = useState(0);
  const envoyer = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("objet", objet);
      form.set("message", message);
      for (const organe of organes) form.append("organes", String(organe));
      if (fichier) form.set("fichier", fichier);
      return api<Detail & { prevenus: number; sans_compte: number }>(`/api/v1/projets/${projet.id}/communications/`, { method: "POST", body: form });
    },
    onSuccess: (reponse) => {
      onChange(reponse);
      setObjet("");
      setMessage("");
      setOrganes([]);
      setFichier(null);
      setCle((valeur) => valeur + 1);
      feedback.toast(
        "Communication envoyée",
        `${reponse.prevenus} membre${reponse.prevenus > 1 ? "s" : ""} prévenu${reponse.prevenus > 1 ? "s" : ""}${reponse.sans_compte ? `, ${reponse.sans_compte} sans compte` : ""}.`,
      );
    },
    onError: (cause) => feedback.toast("Envoi impossible", messageErreur(cause, "La communication n'est pas partie."), "error"),
  });
  const basculer = (id: number) => setOrganes((actuels) => (actuels.includes(id) ? actuels.filter((valeur) => valeur !== id) : [...actuels, id]));

  return (
    <section className="space-y-3" aria-labelledby="titre-communications">
      <h3 id="titre-communications" className="font-headline-sm text-headline-sm text-on-surface">Communications du projet</h3>
      {projet.peut_gerer ? (
        <form
          className={`${CARTE} space-y-4 p-4`}
          onSubmit={(event) => {
            event.preventDefault();
            envoyer.mutate();
          }}
        >
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Objet
            <input className={CHAMP} required maxLength={200} value={objet} onChange={(event) => setObjet(event.target.value)} placeholder="Par exemple : Séance du comité technique le 12 décembre" />
          </label>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Message
            <textarea className={`${ZONE} h-24`} required value={message} onChange={(event) => setMessage(event.target.value)} />
          </label>
          <fieldset className="space-y-1">
            <legend className="font-label-md text-label-md text-on-surface">Destinataires</legend>
            <p className="font-body-sm text-body-sm text-on-surface-variant">{organes.length === 0 ? "Tous les membres du projet." : "Seulement les membres des organes cochés."}</p>
            <div className="flex flex-wrap gap-x-5 gap-y-1">
              {projet.organes_detail.map((organe) => (
                <label key={organe.id} className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
                  <input type="checkbox" checked={organes.includes(organe.id)} onChange={() => basculer(organe.id)} />
                  {organe.nom} ({organe.membres.length})
                </label>
              ))}
            </div>
          </fieldset>
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            Pièce jointe
            <input key={cle} className={`${CHAMP} py-1.5`} type="file" accept=".pdf,.doc,.docx,.odt,.png,.jpg,.jpeg,.webp" onChange={(event) => setFichier(event.target.files?.[0] ?? null)} />
          </label>
          <div className="flex justify-end">
            <button type="submit" className={BOUTON_PRIMAIRE} disabled={envoyer.isPending || !objet.trim() || !message.trim()}>
              <Icone nom="send" className="text-lg" />Envoyer aux membres
            </button>
          </div>
        </form>
      ) : null}
      {projet.communications.length === 0 ? (
        <p className={`${CARTE} p-4 font-body-sm text-body-sm text-on-surface-variant`}>Aucune communication pour le moment.</p>
      ) : (
        <ul className="space-y-3">
          {projet.communications.map((item) => (
            <li key={item.id} className={`${CARTE} p-4`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="font-label-lg text-label-lg font-bold text-on-surface">{item.objet}</h4>
                <span className="font-code-num text-label-sm text-on-surface-variant">{item.cree_le}</span>
              </div>
              <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">{item.auteur ? `${item.auteur} · ` : ""}à {item.destinataires}</p>
              <p className="mt-2 whitespace-pre-line font-body-md text-body-md text-on-surface">{item.message}</p>
              {item.piece_nom ? (
                <button type="button" className="mt-2 inline-flex items-center gap-1 font-label-md text-label-md text-primary hover:underline" onClick={() => void telecharger(`/api/v1/projets/communications/${item.id}/piece/`, item.piece_nom)}>
                  <Icone nom="attach_file" className="text-base" />{item.piece_nom}
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
