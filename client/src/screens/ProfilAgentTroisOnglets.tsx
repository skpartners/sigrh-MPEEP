import { BesoinsResponsable, useMesBesoins } from "./BesoinsResponsable";
import { MobiliteAgent } from "./dotation/MobiliteAgent";
import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { SessionUser } from "../api/types";
import { ApiError, api, mediaUrl, telecharger } from "../api/client";
import { useFeedback } from "../ui/Feedback";
import { BandeauAttente } from "../hors-ligne/BandeauAttente";
import { modifierDossier } from "../hors-ligne/dossier";
import { Dossier } from "../api/types";
import { useSearchParams } from "react-router-dom";
import { DemandesActes, estPermission } from "./DemandesActes";
import { DemandesConges } from "./DemandesConges";
import { DocumentsAgent } from "./DocumentsAgent";
import { CollecteAgent, compteFormation } from "./formation/CollecteAgent";
import { demandeClose } from "./dossier-onglets/commun";
import { CLE_EVENEMENTS, EvenementsAgent, type Evenement } from "./dossier-onglets/EvenementsAgent";
import { MiseAJourProfil } from "./dossier-onglets/MiseAJourProfil";
import { FilVisas } from "../ui/FilVisas";
import { positionAffichee } from "../ui/situation";
import { Icone } from "../ui/Icone";
import { premiereErreur } from "../ui/validation";
import { EditeurPhoto, Portrait } from "../ui/PhotoProfil";
import { EnfantsACharge, GroupeEtatCivil, JustificatifMariage, ParcoursAcademique, PieceIdentite } from "./profil-agent/EtatCivil";
import { Bloc, type Brouillon, CARD, Champ, EXIGENCES, EditionContexte, Mention, ONGLETS, type OngletProfil, PAGE, acteValide, dateFr, documentsObligatoiresAbsents, informationsExigees, textePosition, valeurAdmin } from "./profil-agent/commun";

/** Onglets de demande : réservés au profil de la personne connectée. */
const ONGLETS_DEMANDES = new Set<OngletProfil>(["conges", "permissions", "demandes", "disposition"]);

const ETAPES_DISCIPLINE: [string, string][] = [
  ["instruction", "Instruction"],
  ["audience", "Audience"],
  ["decision", "Décision"],
];

const OPTIONS_SEXE: [string, string][] = [["H", "Homme"], ["F", "Femme"]];

const OPTIONS_STATUT: [string, string][] = [["", "Non renseigné"], ["celibataire", "Célibataire"], ["marie", "Marié(e)"], ["veuf", "Veuf / veuve"], ["divorce", "Divorcé(e)"]];

/** Rubriques de la situation administrative regroupées en cartes ; ce qui n'y figure pas va dans « Autres informations ». */
const GROUPES_ADMIN: { titre: string; icone: string; libelles: string[] }[] = [
  { titre: "Identification administrative", icone: "badge", libelles: ["Matricule", "Type d'agent", "Mode Recrutement", "Positions"] },
  { titre: "Affectation", icone: "account_tree", libelles: ["Structure", "Direction", "Sous-Direction", "Service", "Lieu de Travail"] },
  { titre: "Emploi, fonction et grade", icone: "work", libelles: ["Emploi", "Fonction", "Catégorie", "Grade"] },
  {
    titre: "Prises de service",
    icone: "event_available",
    libelles: [
      "Date de première prise de service (Fonction Publique)",
      "Date de prise de service dans le ministère",
      "Date de prise de service dans l'emploi",
      "Date de prise de service dans la fonction",
    ],
  },
];

export function ProfilAgentTroisOnglets({ agent }: { agent: Dossier }) {
  const mesBesoins = useMesBesoins(agent.modifiable !== false);
  const responsable = mesBesoins.data?.responsable === true;
  // Structures du gestionnaire qui n'ont pas encore exprimé de besoin, tant que l'appel est ouvert.
  const besoins = mesBesoins.data;
  const besoinsAttendus = besoins && besoins.responsable && besoins.campagne?.ouverte
    ? besoins.structures.filter((structure) => !besoins.fiches.some((fiche) => fiche.entite.id === structure.id)).length
    : 0;
  const [params] = useSearchParams();
  const demande = params.get("onglet") as OngletProfil | null;
  const [onglet, setOnglet] = useState<OngletProfil>(demande && ONGLETS.includes(demande) ? demande : "profil");
  // Un lien (notification de la barre du haut) peut changer d'onglet alors que le profil est déjà ouvert.
  useEffect(() => {
    if (demande && ONGLETS.includes(demande)) setOnglet(demande);
  }, [demande]);
  const [photoOuverte, setPhotoOuverte] = useState(false);
  const modifiable = agent.modifiable !== false;
  const mobilite = useQuery({ queryKey: ["mobilite"], queryFn: () => api<{ mes_mutations: { statut: string }[] }>("/api/v1/mobilite/"), enabled: modifiable });
  // Calendrier de congés ouvert chez l’agent : tant qu’il n’a pas déposé ses dates, la pastille de l’onglet reste affichée.
  const moi = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const campagneConges = useQuery({
    queryKey: ["planification-conges"],
    queryFn: () => api<{ formulaire: boolean; plans: { moi: boolean }[] }>("/api/v1/conges/planification/"),
    enabled: moi.data?.matricule === agent.matricule,
  });
  const campagneAttendue = Boolean(campagneConges.data?.formulaire && !campagneConges.data.plans.some((plan) => plan.moi));
  // « Événements » sont ceux de la personne connectée : ils n'ont pas de sens sur le dossier d'un autre agent.
  const estMoi = moi.data?.matricule === agent.matricule;
  // Le profil ne montre que mes propres demandes : celles de mes agents se suivent dans Mon espace › Mon équipe.
  useEffect(() => {
    if (moi.data && !estMoi && ONGLETS_DEMANDES.has(onglet)) setOnglet("profil");
  }, [moi.data, estMoi, onglet]);
  const evenements = useQuery({ queryKey: CLE_EVENEMENTS, queryFn: () => api<{ evenements: Evenement[] }>("/api/v1/evenements/"), enabled: estMoi });
  const evenementsNonLus = (evenements.data?.evenements ?? []).filter((item) => !item.vue).length;
  // Ce qui attend l'agent dans chaque onglet : un nombre en rouge, qui s'efface une fois l'onglet ouvert.
  const informationsAFournir = informationsExigees(agent);
  const compteurs: Partial<Record<OngletProfil, number>> = {
    // Mon profil : les informations que l'agent doit encore renseigner, et la pièce d'identité à verser.
    profil: informationsAFournir.absentes + (agent.etat_civil.piece_identite_url ? 0 : 1),
    documents: documentsObligatoiresAbsents(agent),
    // Congés, permissions et actes : le nombre de demandes que le circuit a validées (accordées, ou actes validés et délivrés).
    conges: (campagneAttendue ? 1 : 0) + agent.demandes.filter((item) => item.categorie === "conge" && demandeClose(item) && !/refus/i.test(item.etape) && !item.visas.some((visa) => visa.avis === "Refusée")).length,
    permissions: agent.demandes.filter((item) => estPermission(item) && acteValide(item)).length,
    demandes: agent.demandes.filter((item) => item.categorie === "acte" && !estPermission(item) && acteValide(item)).length,
    formation: compteFormation(agent),
    besoins: besoinsAttendus,
    evenements: evenementsNonLus,
    // Mutations : comme les congés et les actes, le nombre de demandes que le circuit a accordées.
    disposition: mobilite.data?.mes_mutations.filter((mutation) => mutation.statut === "accordee").length ?? 0,
  };
  const cleVus = `sigrh-onglets-vus-${agent.matricule}`;
  const [vus, setVus] = useState<Record<string, number>>(() => {
    try {
      return JSON.parse(localStorage.getItem(cleVus) ?? "{}") as Record<string, number>;
    } catch {
      return {};
    }
  });
  const client = useQueryClient();
  const feedback = useFeedback();
  const [edition, setEdition] = useState(false);
  const [brouillon, setBrouillon] = useState<Brouillon>({});
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  // Une exigence non respectée (renseignements, documents, besoins, formation) garde sa pastille tant qu'elle ne l'est pas, onglet ouvert ou non.
  // Les nombres d'information (demandes validées, mutations) s'effacent à l'ouverture et reviennent avec le nouveau nombre.
  const compteOuvert = compteurs[onglet] ?? 0;
  useEffect(() => {
    if (vus[onglet] === compteOuvert) return;
    const suivant = { ...vus, [onglet]: compteOuvert };
    setVus(suivant);
    try {
      localStorage.setItem(cleVus, JSON.stringify(suivant));
    } catch {
      /* stockage indisponible : l'indicateur reparaîtra à la prochaine visite */
    }
  }, [onglet, compteOuvert]); // eslint-disable-line react-hooks/exhaustive-deps

  function brouillonDe(a: Dossier): Brouillon {
    const e = a.etat_civil;
    return {
      nom: e.nom, prenoms: e.prenoms, nom_jeune_fille: e.nom_jeune_fille, sexe: e.sexe_code,
      date_naissance: e.date_naissance, lieu_naissance: e.lieu_naissance,
      statut_matrimonial: e.statut_matrimonial_code, date_mariage: e.date_mariage,
      adresse_residence: e.adresse_residence, ville: e.ville, telephone: e.telephone,
      telephone_secondaire: e.telephone_secondaire, courriel: e.courriel,
      contact_urgence_nom: e.contact_urgence_nom, contact_urgence_telephone: e.contact_urgence_telephone,
      conjoint_nom: a.famille.conjoint.nom, conjoint_prenoms: a.famille.conjoint.prenoms,
      conjoint_telephone: a.famille.conjoint.telephone, conjoint_courriel: a.famille.conjoint.courriel,
    };
  }

  function ouvrirEdition() {
    setBrouillon(brouillonDe(agent));
    setErreur("");
    setEdition(true);
  }

  const validation = agent.validation_profil === true;

  async function enregistrerProfil() {
    const fautif = premiereErreur(brouillon);
    if (fautif) {
      setErreur(fautif.message);
      document.getElementById(`profil-${fautif.champ}`)?.focus();
      return;
    }
    setErreur("");
    setEnCours(true);
    const corps = { ...brouillon };
    if (!(corps.sexe === "F" && corps.statut_matrimonial === "marie")) delete corps.nom_jeune_fille;
    try {
      await modifierDossier({
        feedback,
        client,
        matricule: agent.matricule,
        enCours: validation ? "Envoi pour validation…" : "Enregistrement de vos informations…",
        route: `/api/v1/agents/${encodeURIComponent(agent.matricule)}/profil/`,
        methode: "PATCH",
        corps,
        libelle: validation ? "Mise à jour du profil à valider" : "Mise à jour des informations personnelles",
        capacite: "dossier",
        succes: validation
          ? { title: "Modifications soumises", message: "Un agent RH les validera avant qu’elles figurent au dossier." }
          : { title: "Informations mises à jour", message: `Le dossier de ${agent.nom_complet} est à jour.` },
      });
      setEdition(false);
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "Les informations n’ont pas pu être enregistrées.");
    } finally {
      setEnCours(false);
    }
  }

  async function imprimerEtat() {
    await feedback.run(
      "Préparation de l’état de l’agent…",
      () => telecharger(`/api/v1/agents/${encodeURIComponent(agent.matricule)}/dossier/`, `etat-agent-${agent.matricule}.pdf`),
      { success: { title: "État de l’agent prêt", message: "Le PDF est téléchargé : vous pouvez l’imprimer." }, error: "L’état n’a pas pu être préparé." },
    );
  }

  const lignesAdmin = agent.situation_administrative ?? [];
  const ec = agent.etat_civil;


  return (
    <EditionContexte.Provider value={{ edition, brouillon, maj: (cle, valeur) => setBrouillon((b) => ({ ...b, [cle]: valeur })), exigees: informationsAFournir.exigees }}>
    <div className={PAGE}>
      <div className="motion-content flex flex-col w-full">
        <BandeauAttente matricule={agent.matricule} />
        <div className={`${CARD} mb-6`}>
          <div className="flex flex-col sm:flex-row sm:items-center gap-5">
            {modifiable && edition ? (
            <button
              type="button"
              onClick={() => setPhotoOuverte(true)}
              className="relative shrink-0 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
              aria-label={`Modifier la photo de profil de ${agent.nom_complet}`}
            >
              <Portrait agent={agent} className="w-24 h-24 rounded-full bg-primary-fixed text-on-primary-fixed font-headline-lg text-headline-lg" />
              <span className="absolute bottom-0 right-0 w-8 h-8 rounded-full bg-primary text-on-primary flex items-center justify-center ring-2 ring-surface-container-lowest" aria-hidden="true">
                <Icone nom="photo_camera" className="text-base" />
              </span>
            </button>
            ) : (
              <div className="shrink-0">
  <Portrait agent={agent} className="w-24 h-24 rounded-full bg-primary-fixed text-on-primary-fixed font-headline-lg text-headline-lg" />
              </div>
            )}
            <div className="min-w-0">
              <p className="font-label-sm text-on-surface-variant">Dossier individuel de l’agent</p>
              <h1 className="font-headline-lg text-headline-lg text-on-surface font-bold">{agent.nom_complet}</h1>
              <div className="flex flex-wrap gap-2 mt-2">
                <Mention libelle="Matricule" valeur={agent.matricule} classe="bg-primary-fixed text-on-primary-fixed" />
                <Mention libelle="Emploi" valeur={agent.situation_saisie?.emploi || "Non renseigné"} />
                <Mention libelle="Fonction" valeur={agent.situation_saisie?.fonction || "Non renseignée"} />
                <Mention libelle="Position" valeur={textePosition(agent)} classe={positionAffichee(agent).position === "En activité" ? "bg-surface-container-low text-on-surface-variant" : "bg-secondary-container text-on-secondary-container font-semibold"} />
              </div>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-hairline pt-4">
            <button type="button" onClick={() => void imprimerEtat()}
              className="bouton-action bouton-action--secondaire font-label-md text-label-md">
              <Icone nom="print" className="bouton-icone text-xl" />Imprimer l’état (PDF)
            </button>
            {modifiable ? (
              <>
              {edition ? (
                <>
                  <button type="button" onClick={() => void enregistrerProfil()} disabled={enCours}
                    className="bouton-action bouton-action--principal font-label-md text-label-md">
                    <Icone nom={enCours ? "progress_activity" : "save"} className={`bouton-icone text-xl ${enCours ? "motion-spin" : ""}`} />{enCours ? "Enregistrement…" : validation ? "Soumettre à validation" : "Enregistrer"}
                  </button>
                  <button type="button" onClick={() => { setEdition(false); setErreur(""); }} disabled={enCours}
                    className="bouton-action bouton-action--discret font-label-md text-label-md">
                    <Icone nom="close" className="bouton-icone text-xl" />Annuler
                  </button>
                </>
              ) : (
                <button type="button" onClick={ouvrirEdition}
                  className="bouton-action bouton-action--principal font-label-md text-label-md">
                  <Icone nom="edit" className="bouton-icone text-xl" />Mettre à jour mes informations
                </button>
              )}
              </>
            ) : null}
          </div>
          {erreur ? <p role="alert" className="mt-3 text-sm text-error">{erreur}</p> : null}
          <MiseAJourProfil agent={agent} className="mt-4" />
        </div>

        <div className="bg-surface-container-lowest rounded-xl border border-hairline mb-6 p-1 flex flex-wrap gap-1" role="tablist" aria-label="Sections du profil agent">
          {([
            ["profil", "person", "Mon profil"],
            ["documents", "folder_open", "Mes documents"],
            ...(estMoi ? [
              ["conges", "event_available", "Demande de congé"],
              ["permissions", "event_busy", "Demande de permission"],
              ["demandes", "description", "Demande d’actes"],
            ] : []),
            ["formation", "school", "Formation"],
            ...(responsable ? [["besoins", "post_add", "Besoins RH"]] : []),
            ...(estMoi && modifiable ? [["disposition", "swap_horiz", "Demande de mutation"]] : []),
            ...(estMoi ? [["evenements", "campaign", "Événements"]] : []),
          ] as [OngletProfil, string, string][]).map(([id, icone, libelle]) => (
            <button key={id} id={`profil-tab-${id}`} role="tab" aria-selected={onglet === id} aria-controls="profil-tab-panel"
              type="button" onClick={() => setOnglet(id)}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-3 font-label-md text-label-md transition-colors ${onglet === id ? "bg-primary text-on-primary font-semibold" : "text-on-surface-variant hover:bg-surface-container-low"}`}>
              <Icone nom={icone} className="text-lg" />{libelle}
              {id === "besoins" && (compteurs[id] ?? 0) > 0 ? (
                // Besoins RH : un simple point rouge, qui attire l'attention sans chiffre.
                <span className="relative flex h-3 w-3" role="img" aria-label="Expression des besoins non renseignée">
                  <span className="absolute inset-0 rounded-full bg-error motion-pulse-dot" />
                  <span className="relative h-3 w-3 rounded-full bg-error" />
                </span>
              ) : (EXIGENCES.has(id) || (id === "conges" && campagneAttendue) ? (compteurs[id] ?? 0) > 0 : id !== onglet && (compteurs[id] ?? 0) > (vus[id] ?? 0)) ? (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-error px-1.5 text-[11px] font-bold leading-none text-on-error shadow-sm" aria-label={id === "conges" && campagneAttendue ? "Campagne de congés en cours : dates à déposer" : id === "conges" || id === "permissions" || id === "demandes" || id === "disposition" ? `${compteurs[id]} validée${(compteurs[id] ?? 0) > 1 ? "s" : ""} par le circuit` : id === "documents" ? `${compteurs[id]} document${(compteurs[id] ?? 0) > 1 ? "s" : ""} obligatoire${(compteurs[id] ?? 0) > 1 ? "s" : ""} absent${(compteurs[id] ?? 0) > 1 ? "s" : ""}` : id === "evenements" ? `${compteurs[id]} publication${(compteurs[id] ?? 0) > 1 ? "s" : ""} non lue${(compteurs[id] ?? 0) > 1 ? "s" : ""}` : `${compteurs[id]} à traiter`}>
                  {(compteurs[id] ?? 0) > 99 ? "99+" : compteurs[id]}
                </span>
              ) : null}
            </button>
          ))}
        </div>

        <div id="profil-tab-panel" role="tabpanel" aria-labelledby={`profil-tab-${onglet}`} className="space-y-6">
          {onglet === "profil" && (
            <div className="space-y-6">
              <Bloc titre="État civil" icone="badge">
                <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                  <GroupeEtatCivil titre="Identification" icone="person">
                    <Champ label="Nom" value={ec.nom} nom="nom" />
                    <Champ label="Prénoms" value={ec.prenoms} nom="prenoms" />
                    <Champ label="Sexe" value={ec.sexe} nom="sexe" options={OPTIONS_SEXE} />
                    {(edition ? brouillon.sexe : ec.sexe_code) === "F" && (edition ? brouillon.statut_matrimonial : ec.statut_matrimonial_code) === "marie" ? (
                      <Champ label="Nom de jeune fille" value={ec.nom_jeune_fille} nom="nom_jeune_fille" />
                    ) : null}
                  </GroupeEtatCivil>
                  <GroupeEtatCivil titre="Naissance" icone="cake">
                    <Champ label="Date de naissance" value={dateFr(ec.date_naissance)} nom="date_naissance" type="date" />
                    <Champ label="Lieu de naissance" value={ec.lieu_naissance} nom="lieu_naissance" />
                  </GroupeEtatCivil>
                  <GroupeEtatCivil titre="Situation matrimoniale" icone="favorite">
                    <Champ label="Statut matrimonial" value={ec.statut_matrimonial} nom="statut_matrimonial" options={OPTIONS_STATUT} />
                    <Champ label="Date du mariage" value={dateFr(ec.date_mariage)} nom="date_mariage" type="date" />
                  </GroupeEtatCivil>
                  <GroupeEtatCivil titre={<>Pièce d’identité <span className="text-error">*</span></>} icone="id_card" grille={false}>
                    <PieceIdentite agent={agent} />
                  </GroupeEtatCivil>
                  <GroupeEtatCivil titre="Coordonnées" icone="call">
                    <Champ label="Adresse de résidence" value={ec.adresse_residence} nom="adresse_residence" />
                    <Champ label="Ville / commune" value={ec.ville} nom="ville" />
                    <Champ label="Téléphone principal" value={ec.telephone} nom="telephone" type="tel" />
                    <Champ label="Téléphone secondaire" value={ec.telephone_secondaire} nom="telephone_secondaire" type="tel" />
                    <Champ label="Adresse e-mail" value={ec.courriel} nom="courriel" type="email" />
                  </GroupeEtatCivil>
                  <GroupeEtatCivil titre="Personne à contacter en cas d’urgence" icone="emergency">
                    <Champ label="Nom et prénoms" value={ec.contact_urgence_nom} nom="contact_urgence_nom" />
                    <Champ label="Téléphone" value={ec.contact_urgence_telephone} nom="contact_urgence_telephone" type="tel" />
                  </GroupeEtatCivil>
                </div>
              </Bloc>

              <Bloc titre="Situation administrative" icone="account_tree">
                <div className="flex flex-wrap gap-3 mb-4">
                  <span className="px-3 py-2 rounded-lg bg-surface-container-low"><span className="text-on-surface-variant text-sm">Grade : </span><strong>{agent.grade || "Non renseigné"}</strong></span>
                  <span className="px-3 py-2 rounded-lg bg-surface-container-low"><span className="text-on-surface-variant text-sm">Catégorie : </span><strong>{agent.categorie || "Non renseignée"}</strong></span>
                  <span className="px-3 py-2 rounded-lg bg-surface-container-low"><span className="text-on-surface-variant text-sm">Structure : </span><strong>{[agent.situation_saisie?.direction, agent.situation_saisie?.sous_direction, agent.situation_saisie?.service].filter(Boolean).join(" › ") || agent.structure || "Non renseignée"}</strong></span>
                </div>
                <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                  {[
                    ...GROUPES_ADMIN.map((groupe) => ({ ...groupe, lignes: lignesAdmin.filter((ligne) => groupe.libelles.includes(ligne.libelle)) })),
                    { titre: "Autres informations", icone: "info", lignes: lignesAdmin.filter((ligne) => !GROUPES_ADMIN.some((groupe) => groupe.libelles.includes(ligne.libelle))) },
                  ].filter((groupe) => groupe.lignes.length > 0).map((groupe) => (
                    <GroupeEtatCivil key={groupe.titre} titre={groupe.titre} icone={groupe.icone}>
                      {groupe.lignes.map((ligne) => <Champ key={ligne.libelle} label={ligne.libelle} value={valeurAdmin(ligne.valeur)} />)}
                    </GroupeEtatCivil>
                  ))}
                  <GroupeEtatCivil titre="Identité du conjoint" icone="person">
                    <Champ label="Nom" value={agent.famille.conjoint.nom} nom="conjoint_nom" />
                    <Champ label="Prénoms" value={agent.famille.conjoint.prenoms} nom="conjoint_prenoms" />
                  </GroupeEtatCivil>
                  <GroupeEtatCivil titre="Contacts du conjoint" icone="call">
                    <Champ label="Téléphone" value={agent.famille.conjoint.telephone} nom="conjoint_telephone" type="tel" />
                    <Champ label="Adresse e-mail" value={agent.famille.conjoint.courriel} nom="conjoint_courriel" type="email" />
                  </GroupeEtatCivil>
                  <JustificatifMariage agent={agent} />
                  <div className="lg:col-span-2">
                    <GroupeEtatCivil titre={`Enfants (${agent.famille.enfants.length})`} icone="child_care" grille={false}>
                      <EnfantsACharge agent={agent} />
                    </GroupeEtatCivil>
                  </div>
                </div>
              </Bloc>

              <Bloc titre="Parcours fonction Publique" icone="timeline">
                {agent.parcours.length === 0 ? (
                  <p className="font-body-sm text-on-surface-variant">Aucun événement de carrière enregistré pour le moment.</p>
                ) : (
                  <ol className="space-y-3">
                    {agent.parcours.map((etape) => (
                      <li key={`${etape.origine}-${etape.id}`} className="border-l-2 border-primary pl-4">
                        <p className="flex flex-wrap items-center gap-2">
                          <span className="px-2 py-0.5 rounded bg-primary-fixed text-on-primary-fixed font-label-sm">{etape.type_libelle}</span>
                          <span className="font-label-sm text-on-surface-variant">{dateFr(etape.date_effet)}</span>
                        </p>
                        <p className="mt-1 font-body-md text-on-surface font-semibold">{etape.intitule}</p>
                        {etape.reference_acte ? <p className="font-body-sm text-on-surface-variant">{etape.reference_acte}</p> : null}
                        {etape.detail ? <p className="font-body-sm text-on-surface-variant">{etape.detail}</p> : null}
                        {etape.document_url ? (
                          <a href={mediaUrl(etape.document_url)} target="_blank" rel="noreferrer" className="mt-1 inline-flex items-center gap-1 font-label-sm text-primary underline">
                            <Icone nom="attach_file" className="text-sm" />Voir l’acte
                          </a>
                        ) : null}
                      </li>
                    ))}
                  </ol>
                )}
              </Bloc>

              <Bloc titre="Suivi disciplinaire" icone="gavel">
                {agent.discipline.length === 0 ? (
                  <p className="font-body-sm text-on-surface-variant">Aucune procédure disciplinaire.</p>
                ) : (
                  <ul className="space-y-4">
                    {agent.discipline.map((procedure) => (
                      <li key={procedure.reference} className="rounded-lg border border-hairline p-4">
                        <p className="flex flex-wrap items-center gap-2">
                          <span className="font-code-num font-bold text-primary">{procedure.reference}</span>
                          <span className="px-2 py-0.5 rounded bg-secondary-fixed text-on-secondary-fixed font-label-sm">{procedure.degre === 1 ? "1er" : `${procedure.degre}e`} degré</span>
                          <span className="font-label-sm text-on-surface-variant">Ouverte le {dateFr(procedure.saisine)}</span>
                        </p>
                        <p className="mt-2 font-body-md text-on-surface font-semibold">{procedure.grief}</p>
                        <p className="font-body-sm text-on-surface-variant whitespace-pre-wrap">{procedure.description}</p>
                        <div className="mt-3">
                          {(() => {
                            const rang = ETAPES_DISCIPLINE.findIndex(([c]) => c === procedure.phase);
                            const terminee = procedure.phase === "decision";
                            return (
                              <FilVisas
                                libelle="Étapes de la procédure"
                                enCours={!terminee}
                                ordreActuel={terminee ? null : rang + 1}
                                libelleActuel="En cours"
                                visas={ETAPES_DISCIPLINE.map(([, libelle], index) => ({
                                  ordre: index + 1, instance: libelle, titulaire: "", date: "",
                                  avis: index < rang || terminee ? "Terminée" : index === rang ? "En cours" : "À venir",
                                  etat: index < rang || terminee ? "ok" : "attente",
                                }))}
                              />
                            );
                          })()}
                        </div>
                        {procedure.decision ? (
                          <p className="mt-3 font-body-sm text-on-surface">
                            <strong>Décision du {dateFr(procedure.date_decision)} :</strong> {procedure.decision}
                            {procedure.sanction_libelle ? ` (${procedure.sanction_libelle})` : ""}
                            {procedure.executee_le ? ` · exécutée le ${dateFr(procedure.executee_le)}` : " · en attente d’exécution"}
                          </p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </Bloc>

              <Bloc titre="Parcours académique" icone="school">
                <ParcoursAcademique agent={agent} />
              </Bloc>

            </div>
          )}

          {onglet === "documents" && (
            <div className="space-y-4">
              <Bloc titre="Dossier personnel numérique" icone="folder_open">
                <DocumentsAgent agent={agent} edition={edition} />
              </Bloc>
            </div>
          )}

          {onglet === "conges" && estMoi && <DemandesConges agent={agent} />}

          {onglet === "permissions" && estMoi && <DemandesActes key="permissions" agent={agent} rubrique="permissions" />}

          {onglet === "demandes" && estMoi && <DemandesActes key="actes" agent={agent} rubrique="actes" />}

          {onglet === "formation" && <CollecteAgent agent={agent} />}

          {onglet === "besoins" && responsable && <BesoinsResponsable />}

          {onglet === "disposition" && estMoi && modifiable && <MobiliteAgent />}

          {onglet === "evenements" && estMoi && <EvenementsAgent selection={params.get("evenement")} />}
        </div>
      </div>
      {photoOuverte ? <EditeurPhoto agent={agent} onClose={() => setPhotoOuverte(false)} /> : null}
    </div>
    </EditionContexte.Provider>
  );
}
