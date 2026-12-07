import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../../api/client";
import { dateCourte } from "../../ui/format";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";

type Fiche = { matricule: string; nom_complet: string; fonction: string; structure: string };
type Ligne = {
  id: number;
  membre: Fiche;
  responsable: Fiche;
  propose_par: Fiche;
  valideur: Fiche | null;
  ancien_superieur: string;
  statut: "en_attente" | "valide" | "refuse" | "annule";
  statut_libelle: string;
  d_autorite: boolean;
  motif: string;
  cree_le: string;
  decide_le: string | null;
};
type Reponse = {
  peut_ajouter: boolean;
  equipes: (Fiche & { moi: boolean })[];
  a_valider: Ligne[];
  en_attente: Ligne[];
  recents: Ligne[];
};
type Candidat = Fiche & { superieur: string; deja_dans_mon_equipe: boolean };

const CLE = ["rattachements"] as const;
const CARTE = "rounded-xl border border-hairline bg-surface-container-lowest p-6 space-y-4";
const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const ZONE = `${CHAMP} resize-y`;
const STATUT_STYLE = {
  en_attente: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
  valide: "bg-primary/10 text-primary",
  refuse: "bg-error-container text-on-error-container",
  annule: "bg-surface-container text-on-surface-variant",
} as const;

function Identite({ fiche }: { fiche: Fiche }) {
  return (
    <span className="min-w-0">
      <span className="block font-label-lg text-label-lg font-semibold text-on-surface">{fiche.nom_complet}</span>
      <span className="block font-body-sm text-body-sm text-on-surface-variant">{[fiche.fonction, fiche.structure].filter(Boolean).join(" · ") || fiche.matricule}</span>
    </span>
  );
}

/**
 * Mon équipe › Ma team : la composition de l'équipe suit la hiérarchie. Le responsable ajoute un collaborateur, son supérieur confirme ;
 * l'ajout de ce supérieur est confirmé par le sien, et ainsi de suite. Un supérieur peut aussi ajouter d'autorité dans l'équipe d'un collaborateur.
 */
export function RattachementsEquipe({ matricule }: { matricule: string }) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const donnees = useQuery({ queryKey: CLE, queryFn: () => api<Reponse>("/api/v1/equipe/rattachements/") });
  const [ajout, setAjout] = useState(false);
  const [refus, setRefus] = useState<Ligne | null>(null);

  const apres = () => {
    void client.invalidateQueries({ queryKey: CLE });
    void client.invalidateQueries({ queryKey: ["equipe"] });
    void client.invalidateQueries({ queryKey: ["notifications"] });
  };
  const decider = useMutation({
    mutationFn: ({ ligne, decision, motif }: { ligne: Ligne; decision: "valider" | "refuser"; motif?: string }) =>
      api(`/api/v1/equipe/rattachements/${ligne.id}/decision/`, { method: "POST", body: JSON.stringify({ decision, motif }) }),
    onSuccess: (_reponse, { decision, ligne }) => {
      apres();
      setRefus(null);
      feedback.toast(decision === "valider" ? "Ajout confirmé" : "Ajout refusé", `${ligne.membre.nom_complet} · équipe de ${ligne.responsable.nom_complet}.`);
    },
    onError: (erreur) => feedback.toast("Réponse impossible", erreur instanceof ApiError ? erreur.message : "La réponse n'a pas été enregistrée.", "error"),
  });
  const annuler = useMutation({
    mutationFn: (ligne: Ligne) => api(`/api/v1/equipe/rattachements/${ligne.id}/`, { method: "DELETE" }),
    onSuccess: () => {
      apres();
      feedback.toast("Demande annulée");
    },
    onError: (erreur) => feedback.toast("Annulation impossible", erreur instanceof ApiError ? erreur.message : undefined, "error"),
  });

  const reponse = donnees.data;
  if (!reponse) return null;
  const rien = !reponse.peut_ajouter && reponse.a_valider.length === 0 && reponse.en_attente.length === 0 && reponse.recents.length === 0;
  if (rien) return null;

  return (
    <section className={CARTE} aria-labelledby="titre-composition">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="titre-composition" className="flex items-center gap-2 font-headline-sm text-headline-sm font-bold text-on-surface">
            <Icone nom="group_add" className="text-xl text-primary" />Composition de l'équipe
          </h2>
          <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
            Vous pouvez ajouter un collaborateur à votre équipe ; l'ajout prend effet quand votre supérieur l'a confirmé. Ce que vos collaborateurs ajoutent à leur propre équipe vous attend ici.
          </p>
        </div>
        {reponse.peut_ajouter && (
          <button type="button" className={BOUTON_PRIMAIRE} onClick={() => setAjout(true)}>
            <Icone nom="person_add" className="text-lg" />Ajouter un collaborateur
          </button>
        )}
      </div>

      {reponse.a_valider.length > 0 && (
        <div className="space-y-2">
          <h3 className="font-label-lg text-label-lg font-bold text-on-surface">À confirmer ({reponse.a_valider.length})</h3>
          <ul className="divide-y divide-hairline rounded-lg border border-hairline">
            {reponse.a_valider.map((ligne) => (
              <li key={ligne.id} className="flex flex-wrap items-center justify-between gap-3 p-3">
                <div className="flex min-w-0 flex-wrap items-center gap-x-4 gap-y-1">
                  <Identite fiche={ligne.membre} />
                  <span className="font-body-sm text-body-sm text-on-surface-variant">
                    rejoindrait l'équipe de <strong className="text-on-surface">{ligne.responsable.nom_complet}</strong>
                    {ligne.ancien_superieur ? ` (aujourd'hui sous ${ligne.ancien_superieur})` : ""} · demandé le {dateCourte(ligne.cree_le)}
                  </span>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <button type="button" className={BOUTON_PRIMAIRE} disabled={decider.isPending} onClick={() => decider.mutate({ ligne, decision: "valider" })}>Confirmer</button>
                  <button type="button" className={BOUTON_SECONDAIRE} disabled={decider.isPending} onClick={() => setRefus(ligne)}>Refuser</button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {reponse.en_attente.length > 0 && (
        <div className="space-y-2">
          <h3 className="font-label-lg text-label-lg font-bold text-on-surface">En attente de confirmation ({reponse.en_attente.length})</h3>
          <ul className="divide-y divide-hairline rounded-lg border border-hairline">
            {reponse.en_attente.map((ligne) => (
              <li key={ligne.id} className="flex flex-wrap items-center justify-between gap-3 p-3">
                <div className="flex min-w-0 flex-wrap items-center gap-x-4 gap-y-1">
                  <Identite fiche={ligne.membre} />
                  <span className="font-body-sm text-body-sm text-on-surface-variant">
                    équipe de {ligne.responsable.nom_complet} · confirmation de {ligne.valideur?.nom_complet ?? "—"}
                  </span>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${STATUT_STYLE.en_attente}`}>{ligne.statut_libelle}</span>
                  {ligne.propose_par.matricule === matricule && (
                    <button type="button" className={BOUTON_SECONDAIRE} disabled={annuler.isPending} onClick={() => annuler.mutate(ligne)}>Annuler</button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {reponse.recents.length > 0 && (
        <details className="rounded-lg border border-hairline px-3 py-2">
          <summary className="cursor-pointer font-label-md text-label-md text-on-surface">Derniers ajouts ({reponse.recents.length})</summary>
          <ul className="mt-2 divide-y divide-hairline">
            {reponse.recents.map((ligne) => (
              <li key={ligne.id} className="flex flex-wrap items-center justify-between gap-2 py-2 font-body-sm text-body-sm">
                <span className="text-on-surface">
                  {ligne.membre.nom_complet} → équipe de {ligne.responsable.nom_complet}
                  {ligne.d_autorite ? " (d'autorité)" : ""}
                  {ligne.statut === "refuse" && ligne.motif ? ` · ${ligne.motif}` : ""}
                </span>
                <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${STATUT_STYLE[ligne.statut]}`}>{ligne.statut_libelle}</span>
              </li>
            ))}
          </ul>
        </details>
      )}

      {ajout && <AjouterModale equipes={reponse.equipes} onClose={() => setAjout(false)} onFait={apres} />}
      {refus && (
        <RefusModale
          ligne={refus}
          enCours={decider.isPending}
          onClose={() => setRefus(null)}
          onRefuser={(motif) => decider.mutate({ ligne: refus, decision: "refuser", motif })}
        />
      )}
    </section>
  );
}

function AjouterModale({ equipes, onClose, onFait }: { equipes: Reponse["equipes"]; onClose: () => void; onFait: () => void }) {
  const feedback = useFeedback();
  const [recherche, setRecherche] = useState("");
  const [choisi, setChoisi] = useState<Candidat | null>(null);
  const [equipe, setEquipe] = useState(equipes.find((item) => item.moi)?.matricule ?? "");
  const [erreur, setErreur] = useState("");
  const texte = recherche.trim();
  const candidats = useQuery({
    queryKey: ["rattachements-candidats", texte],
    queryFn: () => api<Candidat[]>(`/api/v1/equipe/rattachements/candidats/?q=${encodeURIComponent(texte)}`),
    enabled: texte.length >= 2,
  });
  const ajouter = useMutation({
    mutationFn: () => api<Ligne>("/api/v1/equipe/rattachements/", { method: "POST", body: JSON.stringify({ membre: choisi?.matricule, responsable: equipe }) }),
    onSuccess: (ligne) => {
      onFait();
      onClose();
      feedback.toast(
        ligne.statut === "valide" ? "Collaborateur ajouté" : "Ajout envoyé pour confirmation",
        ligne.statut === "valide" ? `${ligne.membre.nom_complet} relève de ${ligne.responsable.nom_complet}.` : `${ligne.valideur?.nom_complet ?? "Votre supérieur"} doit le confirmer.`,
      );
    },
    onError: (cause) => setErreur(cause instanceof ApiError ? cause.message : "L'ajout n'a pas abouti."),
  });
  const moi = equipes.find((item) => item.moi);
  const autres = equipes.filter((item) => !item.moi);

  return (
    <Modale
      titre="Ajouter un collaborateur"
      sousTitre="Cherchez l'agent par son nom ou son matricule. S'il rejoint votre équipe, votre supérieur confirmera l'ajout."
      icone="person_add"
      onClose={onClose}
      onSubmit={() => (choisi ? ajouter.mutate() : setErreur("Choisissez l'agent à ajouter."))}
      libelleValider="Ajouter"
      enCours={ajouter.isPending}
      erreur={erreur || undefined}
    >
      <div className="space-y-4">
        <label className="block space-y-1 font-label-md text-label-md text-on-surface">
          Agent
          <input className={CHAMP} type="search" value={recherche} placeholder="Nom, prénoms ou matricule" onChange={(event) => { setRecherche(event.target.value); setChoisi(null); setErreur(""); }} />
        </label>
        {texte.length >= 2 && (
          <ul className="max-h-56 divide-y divide-hairline overflow-auto rounded-lg border border-hairline" aria-label="Agents trouvés">
            {candidats.isPending ? <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">Recherche…</li> : null}
            {candidats.data?.length === 0 ? <li className="p-3 font-body-sm text-body-sm text-on-surface-variant">Aucun agent avec un compte ne correspond.</li> : null}
            {(candidats.data ?? []).map((candidat) => (
              <li key={candidat.matricule}>
                <label className={`flex cursor-pointer items-center gap-3 p-3 ${candidat.matricule === choisi?.matricule ? "bg-primary-fixed/60" : "hover:bg-surface-container-low"}`}>
                  <input type="radio" name="candidat" checked={candidat.matricule === choisi?.matricule} disabled={candidat.deja_dans_mon_equipe} onChange={() => { setChoisi(candidat); setErreur(""); }} />
                  <span className="min-w-0">
                    <Identite fiche={candidat} />
                    <span className="block font-body-sm text-body-sm text-on-surface-variant">
                      {candidat.deja_dans_mon_equipe ? "Fait déjà partie de votre équipe" : candidat.superieur ? `Aujourd'hui sous ${candidat.superieur}` : "Sans supérieur"}
                    </span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        )}
        {autres.length > 0 && (
          <label className="block space-y-1 font-label-md text-label-md text-on-surface">
            À l'équipe de
            <select className={CHAMP} value={equipe} onChange={(event) => setEquipe(event.target.value)}>
              {moi && <option value={moi.matricule}>Moi ({moi.nom_complet})</option>}
              {autres.map((item) => <option key={item.matricule} value={item.matricule}>{item.nom_complet} — d'autorité</option>)}
            </select>
            <span className="block font-body-sm text-body-sm font-normal text-on-surface-variant">Ajouter dans l'équipe d'un collaborateur est un ajout d'autorité : il prend effet tout de suite, le collaborateur en est informé.</span>
          </label>
        )}
      </div>
    </Modale>
  );
}

function RefusModale({ ligne, enCours, onClose, onRefuser }: { ligne: Ligne; enCours: boolean; onClose: () => void; onRefuser: (motif: string) => void }) {
  const [motif, setMotif] = useState("");
  const [erreur, setErreur] = useState("");
  return (
    <Modale
      titre="Refuser cet ajout"
      sousTitre={`${ligne.membre.nom_complet} ne rejoindra pas l'équipe de ${ligne.responsable.nom_complet}.`}
      ton="attention"
      icone="block"
      onClose={onClose}
      onSubmit={() => (motif.trim() ? onRefuser(motif.trim()) : setErreur("Indiquez le motif du refus."))}
      libelleValider="Refuser"
      enCours={enCours}
      erreur={erreur || undefined}
    >
      <label className="block space-y-1 font-label-md text-label-md text-on-surface">
        Motif
        <textarea className={ZONE} rows={3} value={motif} onChange={(event) => { setMotif(event.target.value); setErreur(""); }} placeholder="Par exemple : cet agent reste rattaché à son service d'origine." />
      </label>
    </Modale>
  );
}
