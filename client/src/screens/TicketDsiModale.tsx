import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../api/client";
import { Icone } from "../ui/Icone";
import { BOUTON_PRIMAIRE, Modale } from "../ui/Modale";
import { Select } from "../ui/Select";

const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

/** Les natures de difficulté que la DSI distingue pour trier la file. Le serveur refuse tout autre code. */
const CATEGORIES = [
  { code: "connexion", libelle: "Connexion ou mot de passe" },
  { code: "enrolement", libelle: "Enrôlement ou synchronisation d'un matricule" },
  { code: "donnees", libelle: "Donnée erronée ou manquante" },
  { code: "autre", libelle: "Autre difficulté" },
];

const VIDE = { nom: "", matricule: "", courriel: "", telephone: "", categorie: "", objet: "", description: "", site_web: "" };

type Depot = { reference: string; statut_libelle: string };

/**
 * Le ticket d'assistance à la DSI, ouvert depuis la page d'accueil. Il se dépose sans connexion (celui qui n'arrive pas à se
 * connecter doit pouvoir le faire) : on demande donc de quoi le recontacter, et la fenêtre rend son numéro de suivi.
 */
export function TicketDsiModale({ onClose }: { onClose: () => void }) {
  const [saisie, setSaisie] = useState(VIDE);
  const depot = useMutation({
    mutationFn: () => api<Depot>("/api/v1/public/tickets/", { method: "POST", body: JSON.stringify(saisie) }),
  });
  const champ = (cle: keyof typeof VIDE) => (evenement: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: evenement.target.value });

  if (depot.isSuccess) {
    return (
      <Modale
        titre="Ticket transmis à la DSI"
        icone="check_circle"
        onClose={onClose}
        pied={<button type="button" className={BOUTON_PRIMAIRE} onClick={onClose}>Fermer</button>}
      >
        <div className="space-y-3 font-body-md text-body-md text-on-surface">
          {depot.data.reference ? (
            <p>
              Votre demande porte le numéro <strong className="font-code-num text-primary">{depot.data.reference}</strong>. Conservez-le si vous devez relancer la DSI.
            </p>
          ) : (
            <p>Votre demande a été transmise.</p>
          )}
          <p className="text-on-surface-variant">Un ingénieur vous répondra par le courriel ou le téléphone que vous avez indiqué, du lundi au vendredi.</p>
        </div>
      </Modale>
    );
  }

  const erreur = depot.error instanceof ApiError ? depot.error.message : depot.isError ? "Le ticket n'a pas pu être envoyé. Réessayez dans un instant." : undefined;
  return (
    <Modale
      titre="Ouvrir un ticket DSI"
      sousTitre="Décrivez la difficulté : un ingénieur de la DSI vous répond du lundi au vendredi."
      icone="support_agent"
      taille="lg"
      onClose={onClose}
      onSubmit={() => depot.mutate()}
      libelleValider="Envoyer le ticket"
      enCours={depot.isPending}
      erreur={erreur}
    >
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <label className="block space-y-1">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Nom et prénoms</span>
          <input className={CHAMP} required maxLength={160} value={saisie.nom} onChange={champ("nom")} autoComplete="name" />
        </label>
        <label className="block space-y-1">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Matricule (si vous en avez un)</span>
          <input className={CHAMP} maxLength={150} value={saisie.matricule} onChange={champ("matricule")} />
        </label>
        <label className="block space-y-1">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Courriel</span>
          <input type="email" className={CHAMP} maxLength={160} value={saisie.courriel} onChange={champ("courriel")} autoComplete="email" />
        </label>
        <label className="block space-y-1">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Téléphone</span>
          <input type="tel" className={CHAMP} maxLength={40} value={saisie.telephone} onChange={champ("telephone")} autoComplete="tel" />
        </label>
        <p className="sm:col-span-2 -mt-2 font-body-sm text-body-sm text-on-surface-variant">Un courriel ou un téléphone, au moins : c'est ainsi que la DSI vous répond.</p>
        <label className="block space-y-1 sm:col-span-2">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Nature de la difficulté</span>
          <Select className={CHAMP} required value={saisie.categorie} onChange={champ("categorie")}>
            <option value="" disabled>Choisir…</option>
            {CATEGORIES.map((categorie) => <option key={categorie.code} value={categorie.code}>{categorie.libelle}</option>)}
          </Select>
        </label>
        <label className="block space-y-1 sm:col-span-2">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Objet</span>
          <input className={CHAMP} required maxLength={160} value={saisie.objet} onChange={champ("objet")} placeholder="En une ligne" />
        </label>
        <label className="block space-y-1 sm:col-span-2">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Description</span>
          <textarea className={`${CHAMP} resize-y`} required rows={5} maxLength={3000} value={saisie.description} onChange={champ("description")} placeholder="Ce que vous avez essayé, le message d'erreur affiché, depuis quand." />
        </label>
        {/* Champ piège : invisible, une personne ne le remplit jamais. Il reste en dernier pour ne pas recevoir le focus d'ouverture. */}
        <div className="hidden" aria-hidden="true">
          <label>
            Ne pas remplir
            <input tabIndex={-1} autoComplete="off" value={saisie.site_web} onChange={champ("site_web")} />
          </label>
        </div>
      </div>
      <p className="mt-4 flex items-start gap-2 font-body-sm text-body-sm text-on-surface-variant">
        <Icone nom="lock" className="mt-0.5 text-base shrink-0" />
        <span>Ces informations ne servent qu'à traiter votre demande. Ne saisissez jamais votre mot de passe.</span>
      </p>
    </Modale>
  );
}
