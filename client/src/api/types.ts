export type CommunicationPublique = {
  id: number;
  source?: string;
  titre: string;
  texte: string;
  rubrique: string;
  rubrique_libelle: string;
  publie: boolean;
  publie_le: string | null;
};

export type Chiffre = {
  valeur: string;
  libelle: string;
  detail: string;
  icone: string;
};

export type Pilier = {
  code: string;
  titre: string;
  texte: string;
  points: string[];
  lien: string;
  indicateur: string;
};

export type AgentBrief = {
  matricule: string;
  nom: string;
  prenoms: string;
  nom_complet: string;
  initiales: string;
  corps: string;
  grade: string;
  echelon: string;
  indice: number;
  structure: string;
  situation: string;
  /** Pour un agent en activité : présence au poste, formation, congé ou absence en cours. */
  situation_detail?: string;
  categorie: string;
  photo_url: string;
  /** Fin de la position en cours (détachement, disponibilité…), quand un terme est fixé. */
  echeance?: string;
  echeance_jours?: number;
  echeance_proche?: boolean;
};

export type Acte = {
  id: number;
  reference: string;
  nature: string;
  titre: string;
  resume: string;
  domaine: string;
  statut: "valide" | "accorde" | "instruction" | "complement" | "rejete";
  statut_libelle: string;
  date_effet: string | null;
  date_enregistrement: string;
  signataire: string;
  agent: AgentBrief;
  structure: string;
  scan_url: string;
  signatures: { objet: string; signataire: string; date: string | null; signature_url: string }[];
};

export type Accueil = {
  exercice: number;
  marque: { sigle: string; ministere: string; devise: string };
  photo_ministre_url: string;
  ministre: { civilite: string; nom: string };
  titre: string;
  chapo: string;
  chiffres: Chiffre[];
  piliers: Pilier[];
  actes_recents: Acte[];
};

export type SessionUser = {
  matricule: string;
  nom: string;
  prenoms: string;
  nom_complet: string;
  fonction: string;
  signature_url: string;
  /** Éléments du numéro de courrier : hiérarchie de la structure de l'utilisateur et ses initiales. */
  reference_courrier?: { structures: string[]; initiales: string };
  /** Le DRH (ou l'administrateur) : seul à pouvoir annuler un reliquat de congé. */
  drh?: boolean;
  /** Accès à l'espace secrétariat : secrétaire rattachée à une structure, ou administrateur. */
  secretariat?: boolean;
  /** Encadre quelqu'un, ou tient un rôle qui vise les demandes : Mon espace lui ouvre « Mon équipe ». */
  encadrant?: boolean;
  /** Direction de l'utilisateur (en toutes lettres), affichée au-dessus du titre des pages ; vide s'il n'en a pas. */
  direction?: string;
  photo_url: string;
  administrateur?: boolean;
  mot_de_passe_a_changer?: boolean;
  adhesion_complete?: boolean;
  acces?: { modules: Record<string, string>; fonctions: Record<string, string> };
};

export type Ton = "primary" | "secondary" | "tertiary";

export type Kpi = {
  libelle: string;
  valeur: string;
  unite: string;
  icone: string;
  ton: Ton;
  badge: string;
  badge_ton: "positif" | "alerte" | "neutre";
  detail: string;
  tendance: string;
  jauge?: { pourcentage: number; gauche: string; droite: string };
  repartition?: string[];
  /** Déclinaison chiffrée sous la jauge (fonctionnaires, contractuels…). */
  ventilation?: { libelle: string; valeur: string }[];
};

export type ModuleActivite = {
  cle: string;
  libelle: string;
  valeur: string;
  detail: string;
  icone: string;
  lien: string;
};

export type LigneEffectif = { libelle: string; total: number; femmes: number; hommes: number };
export type LigneCompte = { libelle: string; total: number };

/** États lus en direct dans les registres, dans le périmètre de l'utilisateur. */
export type EtatsTableauDeBord = {
  perimetre: boolean;
  effectifs: {
    total: number;
    femmes: number;
    hommes: number;
    axes: { code: string; libelle: string; modalites: number; lignes: LigneEffectif[]; toutes: LigneEffectif[] }[];
  };
  dotations: {
    effectif: number;
    plafond: number;
    occupation: number;
    branches: { libelle: string; effectif: number; plafond: number; occupation: number }[];
    demandes: number;
    ouvertes: number;
    impact_ouvert: number;
    par_statut: LigneCompte[];
    par_nature: LigneCompte[];
  };
  absences: {
    absents: number;
    en_cours: LigneCompte[];
    a_decider: number;
    annee: { absences: number; jours: number; par_nature: (LigneCompte & { jours: number })[]; toutes_natures: (LigneCompte & { jours: number })[] };
    conges: { a_instruire: number; signes: number; acquis: number; consommes: number; reliquat: number; consommation: number };
  };
  formation: {
    sessions_ouvertes: number;
    sessions_en_cours: number;
    agents_en_cours: number;
    inscrits: number;
    presents: number;
    agents_formes: number;
    heures: number;
    par_type: LigneCompte[];
    prochaines: { libelle: string; debut: string | null; lieu: string; inscrits: number; places: number }[];
  };
};

export type Dashboard = {
  exercice: number;
  campagne: { libelle: string; cloture: string };
  modules: ModuleActivite[];
  kpis: Kpi[];
  etats: EtatsTableauDeBord;
  visas: {
    id: number;
    objet: string;
    echeance: string;
    visa_amont: string;
    categorie: string;
    urgent: boolean;
    agent: AgentBrief;
  }[];
};

export type EtapeParcours = {
  id: number;
  type: string;
  type_libelle: string;
  intitule: string;
  date_effet: string;
  reference_acte: string;
  detail: string;
  /** « position » : période de détachement, disponibilité… tenue depuis la situation administrative. */
  origine: "parcours" | "position";
  /** Acte joint : arrêté de nomination, de promotion ou de mutation, ou acte de position. */
  document_url: string;
  document_nom: string;
};

export type SuiviDisciplinaire = {
  reference: string;
  saisine: string;
  grief: string;
  description: string;
  degre: number;
  phase: string;
  phase_libelle: string;
  avis_libelle: string;
  decision: string;
  sanction: string;
  sanction_libelle: string;
  date_decision: string;
  executee_le: string;
};

export type Dossier = AgentBrief & {
  /** Droit de modifier le dossier ; absent quand le serveur ne le précise pas (le serveur reste juge). */
  modifiable?: boolean;
  /** Gestionnaire de la carrière de cet agent : seul à voir et révoquer les états remis. */
  gere_carriere?: boolean;
  /** Vrai quand l'agent saisit son propre espace : l'enregistrement part vers un agent RH. */
  validation_profil?: boolean;
  /** Nom du N+1 rattaché. Vide : aucune demande ne peut partir. */
  superieur_nom?: string;
  maj_profil?: {
    statut: "en_attente" | "refusee";
    depose_le: string;
    motif: string;
    peut_decider: boolean;
    champs: { champ: string; libelle: string; avant: string; apres: string }[];
  } | null;
  anciennete: string;
  prise_service: string;
  /** Direction en toutes lettres : la saisie peut n'en donner que le sigle. */
  direction_complete?: string;
  situation_administrative: { libelle: string; valeur: string }[];
  etat_civil: {
    nom: string;
    prenoms: string;
    nom_jeune_fille: string;
    sexe: string;
    sexe_code: string;
    date_naissance: string;
    lieu_naissance: string;
    statut_matrimonial: string;
    statut_matrimonial_code: string;
    date_mariage: string;
    type_piece_identite: string;
    type_piece_identite_libelle: string;
    numero_piece_identite: string;
    piece_identite_url: string;
    piece_identite_nom: string;
    adresse_residence: string;
    ville: string;
    telephone: string;
    telephone_secondaire: string;
    courriel: string;
    contact_urgence_nom: string;
    contact_urgence_telephone: string;
  };
  famille: {
    conjoint: { nom: string; prenoms: string; telephone: string; courriel: string };
    enfants: { id: number; nom: string; prenoms: string; sexe: string; date_naissance: string; lieu_naissance: string; acte_naissance: { id: number; intitule: string; fichier_url: string } | null }[];
  };
  parcours_academique: {
    diplomes: { id: number; niveau_etude: string; niveau_etude_code: string; libelle: string; domaine_formation: string; piece: { id: number; intitule: string; fichier_url: string } | null }[];
    /** Justificatifs de diplôme déjà au coffre, pas encore rattachés à une ligne. */
    pieces_libres: { id: number; intitule: string }[];
    niveau_etude: string;
    niveau_etude_code: string;
    libelle_diplome: string;
    domaine_formation: string;
  };
  parcours: EtapeParcours[];
  discipline: SuiviDisciplinaire[];
  situation_saisie: {
    direction: string;
    sous_direction: string;
    service: string;
    localisation: string;
    emploi: string;
    type_agent: string;
    mode_recrutement: string;
    categorie: string;
    grade: string;
    echelon: string;
    prise_service: string;
    prise_service_ministere: string;
    prise_service_emploi: string;
    fonction: string;
    prise_service_fonction: string;
    situation: string;
  };
  visite_medicale: string;
  affiliation_cgrae: string;
  conges: {
    acquis: number;
    consommes: number;
    reliquat: number;
    report: number;
    autorisations: number;
    autorisations_restantes: number;
    /** Jours dus, pris et restants par exercice ; le plus ancien se consomme en premier. */
    droits: { annee: number; dus: number; pris: number; restant: number; reliquat: boolean; remis_a_zero_le: string }[];
    /** Exercice dont relèvera le prochain congé annuel. */
    exercice: number | null;
  };
  types_conges: { code: string; libelle: string; enfants: { code: string; libelle: string }[] }[];
  types_absences: { code: string; libelle: string }[];
  types_formations: { code: string; libelle: string; publics: string[]; piece_requise: boolean; piece_libelle: string }[];
  sessions_formations: {
    code: string; libelle: string; type: string; type_libelle: string; cadre: string; objectif: string; lieu: string; formateur: string;
    date_debut: string | null; date_fin: string | null; heures: number; places: number; places_restantes: number; inscriptions_fin: string | null;
  }[];
  collecte_formation: {
    ouverte: boolean;
    date_limite: string;
    communique: string;
    repondu: boolean;
    ras: boolean;
    besoins: { id: number; intitule: string; priorite: string }[];
  } | null;
  types_actes: { code: string; libelle: string }[];
  presence: {
    mois: string;
    service: string;
    quorum: number;
    membres: { initiales: string; nom: string; vous: boolean; libelle: string; badge: string; ton: string }[];
    presents: number;
    conges: number;
    maladie: number;
  };
  actes: Acte[];
  date_naissance: string | null;
  coordonnees: { telephone: string; courriel: string; localisation: string; habilitation: string };
  projection: {
    prochain_echelon: number | null;
    date_prochain_echelon: string;
    progression: number;
    age_limite: number;
    date_radiation: string;
    service_restant: string;
  } | null;
  evaluations: {
    id: number;
    annee: number;
    note: number;
    mention: string;
    appreciation: string;
    evaluateur: string;
    fonction_evaluateur: string;
    statut: string;
    avis_drh: string;
    vise_le: string | null;
    notifiee_le: string | null;
    observation_agent: string;
    objectifs: { ordre: number; intitule: string; description: string; note: number; ponderation: number; taux_atteinte: number; mention: string }[];
    criteres: { libelle: string; note: number; commentaire: string }[];
  }[];
  absences: { id: number; nature: string; debut: string; fin: string; jours: number; statut: string; interim: string }[];
  prestations: {
    id: number;
    reference: string;
    nature: string;
    objet: string;
    montant: number;
    date_demande: string;
    statut: string;
    echeancier: string;
  }[];
  social: {
    cmu: string;
    ayants_droit: { initiales: string; nom: string; lien: string; detail: string; statut: string }[];
    enveloppe: {
      exercice: number;
      ligne: string;
      allouee: number;
      engagee: number;
      reliquat: number;
      taux_execution: number;
      session: number;
      session_date: string;
      demandes: number;
      contact: string;
    } | null;
    dispositifs: { code: string; ancre: string; valeur: string }[];
  };
  formations: {
    id: number;
    intitule: string;
    organisme: string;
    debut: string;
    fin: string;
    heures: number;
    statut: string;
    certification: string;
  }[];
  pieces: { id: number; intitule: string; categorie: string; date_depot: string; taille_ko: number; verifiee: boolean; fichier_url: string; date_expiration: string; diplome?: string }[];
  catalogue_documents: { code: string; libelle: string; types: { code: string; libelle: string; obligatoire: boolean; condition: string }[] }[];
  demandes: {
    reference: string;
    nature: string;
    icone: string;
    etape: string;
    responsable: string;
    echeance: string;
    depose_le: string;
    categorie: string;
    type_acte: string;
    motif: string;
    debut: string;
    fin: string;
    destinataire: string;
    justificatif_url: string;
    pieces?: { nom: string; url: string }[];
    /** Document final signé, versé par le secrétariat : l'intéressé peut le télécharger. */
    document_signe: boolean;
    signe_le: string;
    visas: {
      ordre: number;
      instance: string;
      titulaire: string;
      fonction: string;
      avis: string;
      commentaire: string;
      date: string | null;
      moment?: string | null;
      reference: string;
      signature_url: string;
    }[];
  }[];
  visas: {
    instance: string;
    titulaire: string;
    fonction: string;
    avis: string;
    commentaire: string;
    date: string | null;
    moment?: string | null;
    reference: string;
  }[];
};

export type Carrieres = {
  titre: string;
  chapo: string;
  compteurs: { libelle: string; valeur: string; detail: string; icone: string; pourcentage: number }[];
  pyramide: { tranche: string; hommes: number; femmes: number }[];
  departs: { nombre: number; postes_direction: number; detail: string };
  mouvements: {
    id: number;
    poste: string;
    nature: string;
    statut: string;
    date_effet: string;
    agent: AgentBrief;
  }[];
  alertes: {
    id: number;
    poste: string;
    depart: string;
    vivier: number;
    vivier_cible: number;
    risque: "eleve" | "modere" | "faible";
    risque_libelle: string;
    titulaire: AgentBrief;
  }[];
  lignes: {
    id: number;
    emploi: string;
    structure: string;
    grade_echelon: string;
    anciennete: string;
    proposition: string;
    mode: string;
    note: string;
    avis: string;
    statut: string;
    agent: AgentBrief;
  }[];
};

export type RegistreAgent = AgentBrief & {
  anciennete: string;
  date_naissance: string | null;
  conges: { acquis: number; consommes: number; reliquat: number };
  radiation: { age_limite: number; date_radiation: string; service_restant: string } | null;
};

export type RegistreAbsence = {
  id: number;
  nature: string;
  debut: string;
  fin: string;
  jours: number;
  statut: string;
  interim: string;
  agent: AgentBrief;
};

export type CarrieresRegistres = {
  agents: RegistreAgent[];
  absences: RegistreAbsence[];
  actes: Acte[];
};

export type ElementCircuit = {
  id: number;
  code: string;
  libelle: string;
  parent: string;
  ordre: number;
  circuit_id: number | null;
  /** Actes seulement : désactivé = plus proposé aux agents ; avec un modèle de document, il se désactive au lieu de se retirer. */
  actif?: boolean;
  a_modele?: boolean;
  /** Actes seulement : sans circuit attribué, l'acte suit le circuit par défaut sans N+1 (actes RH sans période) ou avec N+1. */
  sans_n1?: boolean;
  /** Choix de l'administrateur : « avec » ou « sans » N+1 ; vide = automatique. */
  defaut_n1?: string;
  /** Congé annuel : ni retiré ni désactivé, il sert au décompte du reliquat. */
  indispensable?: boolean;
};

export type CircuitConfigure = {
  id: number;
  nom: string;
  actif: boolean;
  etapes: { ordre: number; instance: string; fonction: string }[];
  attributions: { famille: "conge" | "absence" | "acte"; code: string; libelle: string }[];
};

export type ConfigurationCircuits = {
  circuits: CircuitConfigure[];
  elements: { conges: ElementCircuit[]; absences: ElementCircuit[]; actes: ElementCircuit[] };
  roles: { role: string; description: string }[];
  /** Parcours du congé annuel quand aucun circuit configuré ne lui est attribué (lecture seule). */
  circuit_conge_annuel: { ordre: number; instance: string; fonction: string }[] | null;
  /** Les deux circuits par défaut des actes demandés : avec N+1 (période) et sans N+1 (actes RH). */
  /** Libellés des actes pour une période : ils suivent le circuit par défaut avec N+1, comme les congés. */
  actes_avec_n1: string[];
  circuits_actes_defaut: { nom: string; sans_n1: boolean; etapes: { ordre: number; instance: string; fonction: string }[]; actes: string[] }[];
};

export type Circuits = {
  exercice: number;
  etapes: { ordre: number; titre: string; compteur: string; detail: string }[];
  parcours: { ordre: number; acteur: string; titre: string; texte: string; metas: { label: string; value: string }[] }[];
  demandes: {
    reference: string;
    nature: string;
    icone: string;
    etape: string;
    responsable: string;
    echeance: string;
    depose_le: string;
    categorie: string;
    agent: AgentBrief;
  }[];
  matrice: {
    colonnes: string[];
    fonctions: { id: number; libelle: string }[][];
    disponibles: string[][];
    roles: { id: number; role: string; description: string; icone: string; droits: string[]; precisions: Record<string, string> }[];
  };
};

export type ModulePageData = {
  titre: string;
  chapo: string;
  domaine: string;
  actes: Acte[];
};

export type NotificationItem = {
  id: number;
  categorie: "visa" | "demande" | "releve" | "dossier" | "systeme";
  titre: string;
  message: string;
  lien: string;
  urgente: boolean;
  lue: boolean;
  creee_le: string;
};

export type Notifications = { non_lues: number; notifications: NotificationItem[] };

export type Personne = {
  id: number;
  matricule: string;
  nom_complet: string;
  initiales: string;
  fonction: string;
};

export type PieceMessage = {
  id: number;
  nom: string;
  type: string;
  categorie: "image" | "audio" | "video" | "document";
  taille: number;
  /** Le fichier ne se garde que 48 h : passé ce délai il est supprimé. */
  expiree: boolean;
  expire_le: string;
  apercu: boolean;
};

export type MessageItem = {
  id: number;
  texte: string;
  envoye_le: string;
  auteur: Personne;
  de_moi: boolean;
  supprime?: boolean;
  pieces?: PieceMessage[];
  reponse_a?: { id: number; auteur: string; extrait: string } | null;
  /** Coches des messages envoyés : envoyé, reçu par chaque destinataire, lu par chacun. */
  statut?: "envoye" | "recu" | "lu";
  /** Côté client seulement : message optimiste en cours d'envoi. */
  envoi?: boolean;
};

export type ConversationItem = {
  id: number;
  titre: string;
  groupe: boolean;
  interlocuteurs: Personne[];
  dernier_message: { id: number; texte: string; envoye_le: string; de_moi: boolean; auteur: Personne } | null;
  en_ligne?: boolean;
  non_lus: number;
  mise_a_jour: string;
};

export type Conversations = { non_lus: number; conversations: ConversationItem[] };
export type Fil = { conversation: ConversationItem; messages: MessageItem[] };

export type OptionCode = { code: string; libelle: string };
export type EntiteTutelle = {
  code: string;
  nom: string;
  pole: string;
  pole_libelle: string;
  niveau?: string;
  niveau_libelle?: string;
  parent?: string;
  parent_nom?: string;
  /** Quorum propre à la structure ; null : hérité de la structure qui la contient, puis du quorum par défaut. */
  quorum_presence_pourcent?: number | null;
  quorum_effectif?: number;
  quorum_herite?: boolean;
  /** Réponse d'une modification : ce que le renommage a fait aux libellés de rattachement des agents. */
  renommage?: {
    agents: number;
    /** Libellé conservé : l'ancien nom est aussi celui d'une autre structure et rien ne tranche. */
    agents_laisses: number;
    /** Réécrits, mais le nouveau nom est aussi celui d'une autre structure et rien ne tranche entre elles. */
    agents_a_verifier: number;
  };
};

export type BranchePlafond = {
  code: string;
  libelle: string;
  entites: string;
  icone: string;
  effectif: number;
  plafond: number;
  besoins: number;
  vacants: number;
  taux: number;
  note: string;
};

export type DemandeDotation = {
  reference: string;
  entite: string;
  entite_code: string;
  direction: string;
  poste: string;
  nature: string;
  nature_libelle: string;
  impact: number;
  impact_libelle: string;
  statut: string;
  statut_libelle: string;
  visa: string;
  detail: string;
  recu_le: string;
  notifiee: boolean;
};

export type AlertePoste = {
  id: number;
  entite: string;
  entite_code: string;
  intitule: string;
  detail: string;
  postes: number;
  jours: number;
  piste: string;
  traitee: boolean;
};

export type Passerelle = {
  id: number;
  cedant: string;
  recepteur: string;
  profil: string;
  effectif: number;
  statut: string;
  statut_libelle: string;
  note: string;
};

export type JournalEffectif = { reference: string; titre: string; auteur: string; cree_le: string };

export type Dotation = {
  annee: number;
  intitule: string;
  fondement: string;
  effectif: number;
  plafond: number;
  vacants: number;
  taux_occupation: number;
  campagnes_ouvertes: number;
  repartition: { nature: string; libelle: string; total: number }[];
  branches: BranchePlafond[];
  alertes: AlertePoste[];
  demandes: DemandeDotation[];
  passerelles: Passerelle[];
  journal: JournalEffectif[];
  entites: EntiteTutelle[];
  postes: { libelle: string; structures: string[] }[];
  natures: OptionCode[];
  statuts: OptionCode[];
};

export type CompteUtilisateur = {
  matricule: string;
  nom: string;
  prenoms: string;
  nom_complet: string;
  courriel: string;
  fonction: string;
  role: string;
  structure: string;
  structure_nom: string;
  pole: string;
  pole_libelle: string;
  superieur: string;
  superieur_nom: string;
  alerte: string;
  interim: string;
  interimaire: string;
  interimaire_nom: string;
  interimaire_texte: string;
  actif: boolean;
  moi: boolean;
  personnalisees: boolean;
  acces_personnel: "tous" | "structure";
  delegue_drh: boolean;
  interim_drh: boolean;
  delegations_retirees?: string[];
  habilitations: string[];
  precisions: Record<string, string>;
};

export type AnnuaireUtilisateurs = {
  drh_vacant?: boolean;
  utilisateurs: CompteUtilisateur[];
  modules: { libelle: string; fonctions: { id: number; libelle: string }[] }[];
  mes_droits: string[];
  mes_precisions: Record<string, string>;
  roles: { role: string; description: string; superieurs: string[]; droits: string[]; precisions: Record<string, string> }[];
  structures: EntiteTutelle[];
  administrateur?: boolean;
};

export type AdhesionEtat = {
  complet: boolean;
  documents: { code: string; libelle: string; version: string; route: string; acceptee: boolean; acceptee_le: string | null }[];
};
