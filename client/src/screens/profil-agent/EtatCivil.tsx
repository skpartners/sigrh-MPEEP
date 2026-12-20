import { useContext, useState, type FormEvent, type ReactNode, type ChangeEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ApiError, mediaUrl } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { modifierDossier, type DemandeDossier } from "../../hors-ligne/dossier";
import { Dossier } from "../../api/types";
import { Icone } from "../../ui/Icone";
import { controleNom } from "../../ui/validation";
import { Select } from "../../ui/Select";
import { CHAMP_FORM, Champ, EditionContexte, OPTIONS_NIVEAU, TYPES_PIECE, ageDe, dateFr } from "./commun";

export function GroupeEtatCivil({ titre, icone, children, grille = true }: { titre: ReactNode; icone: string; children: ReactNode; grille?: boolean }) {
  return (
    <section className="rounded-xl border border-hairline bg-surface-container-low/50 p-5 transition-shadow duration-300 hover:shadow-[0_8px_24px_-12px_color-mix(in_oklab,var(--color-primary)_30%,transparent)]">
      <h3 className="mb-3 flex items-center gap-3 font-label-lg text-label-lg font-bold text-on-surface">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-fixed text-primary" aria-hidden="true">
          <Icone nom={icone} className="text-xl" />
        </span>
        {titre}
      </h3>
      {grille ? <dl className="grid grid-cols-1 gap-x-5 sm:grid-cols-2">{children}</dl> : children}
    </section>
  );
}

/** Le type de pièce est renseigné d’abord ; le document ne se charge qu’ensuite. */
export function PieceIdentite({ agent }: { agent: Dossier }) {
  const { edition } = useContext(EditionContexte);
  const modifiable = agent.modifiable !== false && edition;
  const client = useQueryClient();
  const feedback = useFeedback();
  const ec = agent.etat_civil;
  const [type, setType] = useState(ec.type_piece_identite);
  const [numero, setNumero] = useState(ec.numero_piece_identite);
  const [fichier, setFichier] = useState<File | null>(null);
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const lien = mediaUrl(ec.piece_identite_url);

  function choisir(event: ChangeEvent<HTMLInputElement>) {
    const choisi = event.target.files?.[0] ?? null;
    setErreur("");
    if (choisi && choisi.size > 5 * 1024 * 1024) {
      setErreur("Le document dépasse 5 Mo.");
      event.target.value = "";
      return;
    }
    setFichier(choisi);
  }

  async function enregistrer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErreur("");
    setEnCours(true);
    const corps = new FormData();
    corps.set("type_piece", type);
    corps.set("numero", numero);
    if (fichier) corps.set("fichier", fichier);
    try {
      await modifierDossier({
        feedback,
        client,
        matricule: agent.matricule,
        enCours: "Enregistrement de la pièce d’identité…",
        route: `/api/v1/agents/${encodeURIComponent(agent.matricule)}/piece-identite/`,
        corps,
        libelle: "Pièce d’identité",
        capacite: fichier ? ["dossier", "fichier"] : "dossier",
        succes: { title: "Pièce d’identité enregistrée", message: `Elle figure sur le dossier de ${agent.nom_complet}.` },
      });
      setFichier(null);
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La pièce d’identité n’a pas pu être enregistrée.");
    } finally {
      setEnCours(false);
    }
  }

  if (!modifiable) {
    return (
      <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-6">
        <Champ label="Type de pièce" value={ec.type_piece_identite_libelle} />
        <Champ label="Numéro de la pièce" value={ec.numero_piece_identite} />
        {lien ? <Champ label="Document" value={ec.piece_identite_nom || "Document chargé"} /> : (
          <p role="status" className="rounded-lg border border-error bg-error-container px-3 py-2 font-label-md text-label-md font-semibold text-on-error-container">Pièce d’identité obligatoire : non versée.</p>
        )}
      </dl>
    );
  }

  return (
    <form onSubmit={enregistrer} className="mt-3 space-y-4 max-w-3xl">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="type-piece-identite" className="block font-label-md text-on-surface mb-2">Type de pièce</label>
          <Select id="type-piece-identite" value={type} onChange={(e) => setType(e.target.value)} required className={CHAMP_FORM}>
            <option value="">Choisir le type de pièce…</option>
            {TYPES_PIECE.map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
          </Select>
        </div>
        <div>
          <label htmlFor="numero-piece-identite" className="block font-label-md text-on-surface mb-2">Numéro de la pièce</label>
          <input id="numero-piece-identite" value={numero} onChange={(e) => setNumero(e.target.value)} disabled={!type} required maxLength={40}
            placeholder={type ? "Numéro inscrit sur la pièce" : "Choisissez d’abord le type"} className={`${CHAMP_FORM} disabled:opacity-60`} />
        </div>
      </div>
      <div>
        <label htmlFor="document-piece-identite" className="block font-label-md text-on-surface mb-2">Document (PDF, PNG, JPG ou WEBP, 5 Mo maximum)</label>
        <input id="document-piece-identite" type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" onChange={choisir} disabled={!type || !numero.trim()}
          className="block w-full text-sm text-on-surface file:mr-4 file:rounded-lg file:border-0 file:bg-primary file:px-4 file:py-2 file:text-on-primary disabled:opacity-60" />
        {!type || !numero.trim() ? <p className="mt-1 text-sm text-on-surface-variant">Renseignez le type et le numéro pour charger le document.</p> : null}
        {lien ? (
          <p className="mt-2 text-sm text-on-surface-variant">
            Document actuel : <a href={lien} target="_blank" rel="noreferrer" className="text-primary underline">{ec.piece_identite_nom || "Voir le document"}</a>
            {ec.type_piece_identite_libelle ? ` · ${ec.type_piece_identite_libelle}` : ""}
          </p>
        ) : <p className="mt-2 text-sm text-on-surface-variant">Aucun document chargé.</p>}
      </div>
      {erreur ? <p role="alert" className="text-sm text-error">{erreur}</p> : null}
      <button type="submit" disabled={enCours || !type || !numero.trim() || (!fichier && !lien)}
        className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 font-label-md text-on-primary disabled:opacity-60">
        <Icone nom="upload_file" />{enCours ? "Enregistrement…" : "Enregistrer la pièce"}
      </button>
    </form>
  );
}

/** Liste des enfants, avec déclaration et retrait. */
export function EnfantsACharge({ agent }: { agent: Dossier }) {
  const { edition } = useContext(EditionContexte);
  const modifiable = agent.modifiable !== false && edition;
  const client = useQueryClient();
  const feedback = useFeedback();
  const vide = { nom: "", prenoms: "", sexe: "", date_naissance: "", lieu_naissance: "" };
  const [formulaire, setFormulaire] = useState(vide);
  const [acte, setActe] = useState<File | null>(null);
  const [cleActe, setCleActe] = useState(0);
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const base = `/api/v1/agents/${encodeURIComponent(agent.matricule)}/enfants/`;

  function maj(cle: keyof typeof vide, valeur: string) {
    setFormulaire((courant) => ({ ...courant, [cle]: valeur }));
  }

  async function appliquer(demande: DemandeDossier, titre: string) {
    setErreur("");
    setEnCours(true);
    try {
      await modifierDossier({
        feedback,
        client,
        matricule: agent.matricule,
        enCours: "Mise à jour des enfants…",
        succes: { title: titre, message: `Le dossier de ${agent.nom_complet} est à jour.` },
        ...demande,
      });
      return true;
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La modification n’a pas pu être enregistrée.");
      return false;
    } finally {
      setEnCours(false);
    }
  }

  async function ajouter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fautif = controleNom(formulaire.nom) ?? controleNom(formulaire.prenoms);
    if (fautif) {
      setErreur(fautif);
      return;
    }
    if (!acte) {
      setErreur("Joignez l’acte de naissance de l’enfant.");
      return;
    }
    const corps = new FormData();
    for (const [cle, valeur] of Object.entries(formulaire)) corps.set(cle, valeur);
    corps.set("fichier", acte);
    if (await appliquer({ route: base, corps, libelle: `Enfant déclaré : ${formulaire.prenoms} ${formulaire.nom}`.trim(), capacite: ["dossier", "fichier"] }, "Enfant ajouté")) {
      setFormulaire(vide);
      setActe(null);
      setCleActe((n) => n + 1);
    }
  }

  return (
    <div className="space-y-5">
      {agent.famille.enfants.length ? (
        <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {agent.famille.enfants.map((enfant) => (
            <li key={enfant.id} className="group relative flex flex-col gap-3 rounded-xl border border-hairline bg-surface-container-low/50 p-5 transition-[transform,box-shadow] duration-300 hover:-translate-y-0.5 hover:shadow-[0_10px_26px_-14px_color-mix(in_oklab,var(--color-primary)_40%,transparent)] motion-reduce:transition-none motion-reduce:hover:translate-y-0 !flex-row items-start">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-primary-fixed text-primary" aria-hidden="true">
                <Icone nom={enfant.sexe === "Fille" ? "girl" : "boy"} className="text-3xl" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="break-words font-label-lg text-label-lg font-bold text-on-surface">{enfant.nom} {enfant.prenoms}</p>
                <p className="font-body-sm text-body-sm text-on-surface-variant">
                  {enfant.sexe}
                  {enfant.date_naissance ? ` · né${enfant.sexe === "Fille" ? "e" : ""} le ${dateFr(enfant.date_naissance)}${ageDe(enfant.date_naissance)}` : ""}
                </p>
                <p className="font-body-sm text-body-sm text-on-surface-variant">{enfant.lieu_naissance || "Lieu de naissance non renseigné"}</p>
                {enfant.acte_naissance?.fichier_url ? (
                  <a href={mediaUrl(enfant.acte_naissance.fichier_url)} target="_blank" rel="noreferrer" className="mt-1 inline-flex items-center gap-1 font-body-sm text-body-sm text-primary underline">
                    <Icone nom="description" className="text-base" />Voir l’acte de naissance
                  </a>
                ) : <p className="mt-1 font-body-sm text-body-sm text-error">Acte de naissance non joint</p>}
              </div>
              {modifiable ? <button
                type="button"
                disabled={enCours}
                aria-label={`Retirer ${enfant.prenoms} ${enfant.nom}`}
                onClick={() => void appliquer({ route: `${base}${enfant.id}/`, methode: "DELETE", libelle: "Enfant retiré du dossier", capacite: "dossier" }, "Enfant retiré")}
                className="-mr-2 -mt-1 rounded-full p-1.5 text-on-surface-variant transition-colors hover:bg-error-container/60 hover:text-error disabled:opacity-60"
              >
                <Icone nom="delete" className="text-lg" />
              </button> : null}
            </li>
          ))}
        </ul>
      ) : <p className="font-body-sm text-on-surface-variant">Aucun enfant déclaré.</p>}

      {modifiable ? <form onSubmit={ajouter} className="space-y-4 rounded-xl border border-dashed border-outline-variant bg-surface-container-lowest/60 p-5">
        <h3 className="flex items-center gap-2 font-label-lg text-label-lg font-bold text-on-surface"><Icone nom="person_add" className="text-xl text-primary" />Ajouter un enfant</h3>
        <div className="grid grid-cols-1 sm:grid-cols-6 gap-4">
          <div className="sm:col-span-3">
            <label htmlFor="enfant-nom" className="block font-label-md text-on-surface mb-2">Nom</label>
            <input id="enfant-nom" value={formulaire.nom} onChange={(e) => maj("nom", e.target.value)} required maxLength={120} placeholder="Ex. : KOUASSI" className={CHAMP_FORM} />
          </div>
          <div className="sm:col-span-3">
            <label htmlFor="enfant-prenoms" className="block font-label-md text-on-surface mb-2">Prénoms</label>
            <input id="enfant-prenoms" value={formulaire.prenoms} onChange={(e) => maj("prenoms", e.target.value)} required maxLength={160} placeholder="Ex. : Kouadio Paul" className={CHAMP_FORM} />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="enfant-sexe" className="block font-label-md text-on-surface mb-2">Sexe</label>
            <Select id="enfant-sexe" value={formulaire.sexe} onChange={(e) => maj("sexe", e.target.value)} required className={CHAMP_FORM}>
              <option value="">Choisir…</option>
              <option value="H">Garçon</option>
              <option value="F">Fille</option>
            </Select>
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="enfant-naissance" className="block font-label-md text-on-surface mb-2">Date de naissance</label>
            <input id="enfant-naissance" type="date" max={new Date().toISOString().slice(0, 10)} value={formulaire.date_naissance} onChange={(e) => maj("date_naissance", e.target.value)} className={CHAMP_FORM} />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="enfant-lieu" className="block font-label-md text-on-surface mb-2">Lieu de naissance</label>
            <input id="enfant-lieu" value={formulaire.lieu_naissance} onChange={(e) => maj("lieu_naissance", e.target.value)} maxLength={160} placeholder="Ex. : Abidjan" className={CHAMP_FORM} />
          </div>
          <div className="sm:col-span-6">
            <label htmlFor="enfant-acte" className="block font-label-md text-on-surface mb-2">Acte de naissance (obligatoire)</label>
            <input key={cleActe} id="enfant-acte" type="file" required accept=".pdf,.png,.jpg,.jpeg,.webp"
              onChange={(e) => setActe(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-on-surface file:mr-4 file:rounded-lg file:border-0 file:bg-primary file:px-4 file:py-2 file:text-on-primary" />
          </div>
        </div>
        {erreur ? <p role="alert" className="text-sm text-error">{erreur}</p> : null}
        <button type="submit" disabled={enCours} className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 font-label-md text-on-primary disabled:opacity-60">
          <Icone nom="person_add" />{enCours ? "Enregistrement…" : "Ajouter l’enfant"}
        </button>
      </form> : null}
    </div>
  );
}

/** Parcours académique : autant de lignes que de diplômes, avec ajout et retrait. */
export function ParcoursAcademique({ agent }: { agent: Dossier }) {
  const { edition } = useContext(EditionContexte);
  const modifiable = agent.modifiable !== false && edition;
  const client = useQueryClient();
  const feedback = useFeedback();
  const vide = { niveau_etude: "", libelle: "", domaine_formation: "" };
  const [formulaire, setFormulaire] = useState(vide);
  const [fichier, setFichier] = useState<File | null>(null);
  const [pieceId, setPieceId] = useState("");
  const [cleFichier, setCleFichier] = useState(0);
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const base = `/api/v1/agents/${encodeURIComponent(agent.matricule)}/diplomes/`;
  const diplomes = agent.parcours_academique.diplomes ?? [];
  const piecesLibres = agent.parcours_academique.pieces_libres ?? [];

  /** Rattache un justificatif (fichier ou pièce déjà versée) à une ligne existante. */
  function joindre(id: number, fichierChoisi: File | null, piece: string) {
    const corps = new FormData();
    if (fichierChoisi) corps.set("fichier", fichierChoisi);
    if (piece) corps.set("piece_id", piece);
    return appliquer(
      { route: `${base}${id}/justificatif/`, corps, libelle: "Justificatif de diplôme", capacite: fichierChoisi ? "fichier" : "dossier" },
      "Justificatif rattaché",
    );
  }

  function maj(cle: keyof typeof vide, valeur: string) {
    setFormulaire((courant) => ({ ...courant, [cle]: valeur }));
  }

  async function appliquer(demande: DemandeDossier, titre: string) {
    setErreur("");
    setEnCours(true);
    try {
      await modifierDossier({
        feedback,
        client,
        matricule: agent.matricule,
        enCours: "Mise à jour du parcours académique…",
        succes: { title: titre, message: `Le dossier de ${agent.nom_complet} est à jour.` },
        ...demande,
      });
      return true;
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La modification n’a pas pu être enregistrée.");
      return false;
    } finally {
      setEnCours(false);
    }
  }

  async function ajouter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!fichier && !pieceId) {
      setErreur("Joignez le diplôme (fichier ou document déjà versé).");
      return;
    }
    const corps = new FormData();
    for (const [cle, valeur] of Object.entries(formulaire)) corps.set(cle, valeur);
    if (fichier) corps.set("fichier", fichier);
    else if (pieceId) corps.set("piece_id", pieceId);
    if (await appliquer({ route: base, corps, libelle: `Diplôme ajouté : ${formulaire.libelle || formulaire.niveau_etude || ""}`.trim(), capacite: fichier ? ["dossier", "fichier"] : "dossier" }, "Diplôme ajouté")) {
      setFormulaire(vide);
      setFichier(null);
      setPieceId("");
      setCleFichier((n) => n + 1);
    }
  }

  return (
    <div className="space-y-5">
      {diplomes.length ? (
        <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {diplomes.map((diplome) => (
            <li key={diplome.id} className="group relative flex flex-col gap-3 rounded-xl border border-hairline bg-surface-container-low/50 p-5 transition-[transform,box-shadow] duration-300 hover:-translate-y-0.5 hover:shadow-[0_10px_26px_-14px_color-mix(in_oklab,var(--color-primary)_40%,transparent)] motion-reduce:transition-none motion-reduce:hover:translate-y-0">
              <div className="flex items-start justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-primary-fixed px-3 py-1 font-label-sm text-label-sm font-bold text-on-primary-fixed">
                  <Icone nom="school" className="text-base" />{diplome.niveau_etude}
                </span>
                {modifiable ? <button
                  type="button"
                  disabled={enCours}
                  aria-label={`Retirer le diplôme ${diplome.libelle || diplome.niveau_etude}`}
                  onClick={() => void appliquer({ route: `${base}${diplome.id}/`, methode: "DELETE", libelle: `Diplôme retiré : ${diplome.libelle || diplome.niveau_etude}`, capacite: "dossier" }, "Diplôme retiré")}
                  className="-mr-2 -mt-1 rounded-full p-1.5 text-on-surface-variant transition-colors hover:bg-error-container/60 hover:text-error disabled:opacity-60"
                >
                  <Icone nom="delete" className="text-lg" />
                </button> : null}
              </div>
              <div>
                <p className="font-label-lg text-label-lg font-bold text-on-surface">{diplome.libelle || "Diplôme non précisé"}</p>
                <p className="font-body-sm text-body-sm text-on-surface-variant">{diplome.domaine_formation || "Domaine non renseigné"}</p>
              </div>
              <div className="mt-auto border-t border-hairline pt-3 font-body-sm text-body-sm">
                    {diplome.piece ? (
                      <span className="inline-flex flex-wrap items-center gap-2">
                        <a href={mediaUrl(diplome.piece.fichier_url)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-primary underline">
                          <Icone nom="description" className="text-base" />Voir le justificatif
                        </a>
                      </span>
                    ) : modifiable ? (
                      <span className="flex flex-col gap-1.5 min-w-48">
                        <label className="inline-flex w-fit cursor-pointer items-center gap-1 text-primary underline">
                          <Icone nom="upload_file" className="text-base" />Joindre un fichier
                          <input type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" className="sr-only" disabled={enCours}
                            onChange={(e) => { const choisi = e.target.files?.[0]; if (choisi) void joindre(diplome.id, choisi, ""); e.target.value = ""; }} />
                        </label>
                        {piecesLibres.length ? (
                          <Select aria-label={`Rattacher un document déjà versé au diplôme ${diplome.libelle || diplome.niveau_etude}`} value="" disabled={enCours}
                            onChange={(e) => { if (e.target.value) void joindre(diplome.id, null, e.target.value); }} className={`${CHAMP_FORM} py-1 text-sm`}>
                            <option value="">Ou choisir un document versé…</option>
                            {piecesLibres.map((piece) => <option key={piece.id} value={piece.id}>{piece.intitule}</option>)}
                          </Select>
                        ) : null}
                      </span>
                    ) : <span className="text-error">Diplôme non versé</span>}
              </div>
            </li>
          ))}
        </ul>
      ) : <p className="font-body-sm text-on-surface-variant">Aucun diplôme déclaré.</p>}

      {modifiable ? <form onSubmit={ajouter} className="space-y-4 rounded-xl border border-dashed border-outline-variant bg-surface-container-lowest/60 p-5">
        <h3 className="flex items-center gap-2 font-label-lg text-label-lg font-bold text-on-surface"><Icone nom="add_circle" className="text-xl text-primary" />Ajouter un diplôme</h3>
        <div className="grid grid-cols-1 sm:grid-cols-6 gap-4">
          <div className="sm:col-span-2">
            <label htmlFor="diplome-niveau" className="block font-label-md text-on-surface mb-2">Niveau d’étude</label>
            <Select id="diplome-niveau" value={formulaire.niveau_etude} onChange={(e) => maj("niveau_etude", e.target.value)} required className={CHAMP_FORM}>
              {OPTIONS_NIVEAU.map(([code, libelle]) => <option key={code} value={code}>{code ? libelle : "Choisir…"}</option>)}
            </Select>
          </div>
          <div className="sm:col-span-4">
            <label htmlFor="diplome-libelle" className="block font-label-md text-on-surface mb-2">Libellé du diplôme</label>
            <input id="diplome-libelle" value={formulaire.libelle} onChange={(e) => maj("libelle", e.target.value)} maxLength={240} placeholder="Ex. : Master en gestion des ressources humaines" className={CHAMP_FORM} />
          </div>
          <div className="sm:col-span-6">
            <label htmlFor="diplome-domaine" className="block font-label-md text-on-surface mb-2">Domaine de formation</label>
            <input id="diplome-domaine" value={formulaire.domaine_formation} onChange={(e) => maj("domaine_formation", e.target.value)} maxLength={160} placeholder="Ex. : Gestion, droit, informatique…" className={CHAMP_FORM} />
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-6 gap-4">
          <div className="sm:col-span-3">
            <label htmlFor="diplome-fichier" className="block font-label-md text-on-surface mb-2">Diplôme à joindre (obligatoire)</label>
            <input key={cleFichier} id="diplome-fichier" type="file" required={!pieceId} accept=".pdf,.png,.jpg,.jpeg,.webp" disabled={Boolean(pieceId)}
              onChange={(e) => setFichier(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-on-surface file:mr-4 file:rounded-lg file:border-0 file:bg-primary file:px-4 file:py-2 file:text-on-primary disabled:opacity-60" />
          </div>
          {piecesLibres.length ? (
            <div className="sm:col-span-3">
              <label htmlFor="diplome-piece" className="block font-label-md text-on-surface mb-2">Ou un document déjà versé</label>
              <Select id="diplome-piece" value={pieceId} onChange={(e) => setPieceId(e.target.value)} disabled={Boolean(fichier)} className={`${CHAMP_FORM} disabled:opacity-60`}>
                <option value="">Aucun</option>
                {piecesLibres.map((piece) => <option key={piece.id} value={piece.id}>{piece.intitule}</option>)}
              </Select>
            </div>
          ) : null}
        </div>
        {erreur ? <p role="alert" className="text-sm text-error">{erreur}</p> : null}
        <button type="submit" disabled={enCours} className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 font-label-md text-on-primary disabled:opacity-60">
          <Icone nom="add" />{enCours ? "Enregistrement…" : "Ajouter le diplôme"}
        </button>
      </form> : null}
    </div>
  );
}

/** Acte de mariage du dossier numérique : la pièce qui justifie la situation du conjoint, versée depuis Mes documents ou d'ici. */
export function JustificatifMariage({ agent }: { agent: Dossier }) {
  const { edition } = useContext(EditionContexte);
  const modifiable = agent.modifiable !== false && edition;
  const client = useQueryClient();
  const feedback = useFeedback();
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const actes = agent.pieces.filter((piece) => piece.categorie === "Actes d'état civil" && piece.intitule.startsWith("Acte de mariage"));

  async function verser(event: ChangeEvent<HTMLInputElement>) {
    const fichier = event.target.files?.[0];
    event.target.value = "";
    if (!fichier) return;
    const corps = new FormData();
    corps.set("rubrique", "etat_civil");
    corps.set("type_document", "acte_mariage");
    corps.set("fichier", fichier);
    setErreur("");
    setEnCours(true);
    try {
      await modifierDossier({
        feedback,
        client,
        matricule: agent.matricule,
        enCours: "Versement de l’acte de mariage…",
        route: `/api/v1/agents/${encodeURIComponent(agent.matricule)}/documents/`,
        corps,
        libelle: "Acte de mariage",
        capacite: "fichier",
        succes: { title: "Acte de mariage versé", message: "Il est classé dans Mes documents, rubrique Actes d’état civil." },
      });
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "L’acte de mariage n’a pas pu être versé.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <section className="space-y-2 rounded-xl border border-hairline bg-surface-container-low/50 p-5 lg:col-span-2">
      <h3 className="mb-1 flex items-center gap-3 font-label-lg text-label-lg font-bold text-on-surface">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary-fixed text-primary" aria-hidden="true">
          <Icone nom="description" className="text-xl" />
        </span>
        Acte de mariage
      </h3>
      {actes.length ? (
        <ul className="space-y-1">
          {actes.map((piece) => (
            <li key={piece.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 font-body-sm text-body-sm">
              {piece.fichier_url ? (
                <a href={mediaUrl(piece.fichier_url)} target="_blank" rel="noreferrer" className="text-primary underline">{piece.intitule}</a>
              ) : <span>{piece.intitule}</span>}
              <span className="text-on-surface-variant">versé le {dateFr(piece.date_depot)}</span>
              <span className={`px-2 py-0.5 rounded font-label-sm font-bold ${piece.verifiee ? "bg-primary/10 text-primary" : "bg-surface-container text-on-surface-variant"}`}>
                {piece.verifiee ? "Vérifié" : "En attente de vérification"}
              </span>
            </li>
          ))}
        </ul>
      ) : <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun acte de mariage versé dans Mes documents.</p>}
      {modifiable ? (
        <label className="inline-flex w-fit cursor-pointer items-center gap-1 font-body-sm text-body-sm text-primary underline">
          <Icone nom="upload_file" className="text-base" />{enCours ? "Versement…" : actes.length ? "Verser un autre acte" : "Verser l’acte de mariage"}
          <input type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" className="sr-only" disabled={enCours} onChange={(e) => void verser(e)} />
        </label>
      ) : null}
      {erreur ? <p role="alert" className="text-sm text-error">{erreur}</p> : null}
    </section>
  );
}
