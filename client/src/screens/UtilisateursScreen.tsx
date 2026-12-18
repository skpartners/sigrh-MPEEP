import { Chargement } from "../ui/Chargement";
import { correspond } from "../ui/recherche";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Fragment, useEffect, useMemo, useState, type CSSProperties } from "react";
import { ApiError, api } from "../api/client";
import type { AnnuaireUtilisateurs, CompteUtilisateur } from "../api/types";
import { CascadeStructures, rangerStructures } from "../ui/Entites";
import { Modale } from "../ui/Modale";
import { useAction } from "../ui/useAction";
import { useFeedback } from "../ui/Feedback";
import { Pagination, TAILLE_PAGE, usePagination } from "../ui/Pagination";
import { AppChrome } from "./AppChrome";
import { Icone } from "../ui/Icone";
import { Select } from "../ui/Select";

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1 space-y-6";
const CARTE = "rounded-xl bg-surface-container-lowest border border-hairline";
const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const PRIMAIRE = "inline-flex items-center gap-2 px-3 py-1.5 rounded bg-primary text-on-primary hover:bg-primary-container font-label-md text-label-md";

const VIDE = {
  matricule: "",
  nom: "",
  prenoms: "",
  courriel: "",
  fonction: "",
  pole: "",
  role: "Agent",
  structure: "",
  superieur: "",
  interimaire: "",
  mot_de_passe: "",
  confirmation: "",
  actif: true,
  acces_personnel: "structure",
  delegue_drh: false,
  interim_drh: false,
  personnaliser: false,
  habilitations: [] as string[],
  precisions: {} as Record<string, string>,
};

const NIVEAUX = ["refus", "lecture", "saisie", "validation"] as const;
const LIBELLE_DROIT: Record<string, string> = {
  refus: "Accès refusé",
  lecture: "Lecture",
  saisie: "Saisie",
  validation: "Validation",
};

function rangDroit(code: string): number {
  const index = NIVEAUX.indexOf(code as (typeof NIVEAUX)[number]);
  return index < 0 ? 0 : index;
}

function droitsDuRole(roles: AnnuaireUtilisateurs["roles"], role: string): string[] {
  return roles.find((item) => item.role === role)?.droits ?? [];
}

function precisionsDuRole(roles: AnnuaireUtilisateurs["roles"], role: string): Record<string, string> {
  return roles.find((item) => item.role === role)?.precisions ?? {};
}

type Poste = "agent" | "secretaire" | "gestionnaire" | "courrier" | "responsable";

/** Rôles sans responsabilité : ils relèvent du premier responsable de leur structure. */
const ROLE_SECRETAIRE = "Secrétaire";
/** Point focal RH d'une structure, qui exprime ses besoins en agents : une structure peut en avoir plusieurs. */
const ROLE_GESTIONNAIRE_RH = "Gestionnaire RH";
/** Service courrier : reçoit l'acte de congé signé, le date, le scanne et le remet à l'agent. */
const ROLE_COURRIER = "Courrier";

function posteDuCompte(role: string): Poste {
  if (role === "Agent") return "agent";
  if (role === ROLE_SECRETAIRE) return "secretaire";
  if (role === ROLE_GESTIONNAIRE_RH) return "gestionnaire";
  if (role === ROLE_COURRIER) return "courrier";
  return "responsable";
}

function roleDuPoste(poste: Poste, structure: AnnuaireUtilisateurs["structures"][number]): string {
  if (poste === "agent") return "Agent";
  if (poste === "secretaire") return ROLE_SECRETAIRE;
  if (poste === "gestionnaire") return ROLE_GESTIONNAIRE_RH;
  if (poste === "courrier") return ROLE_COURRIER;
  if (structure.niveau === "service") return "Chef de service";
  if (structure.niveau === "sous-direction") return "Sous directeur";
  if (structure.niveau === "direction-generale") return "Directeur général";
  if (structure.niveau === "ministere") return "Ministre";
  return "Directeur";
}

function responsableDe(comptes: CompteUtilisateur[], structure: string, sauf = ""): CompteUtilisateur | undefined {
  return comptes.find((compte) => compte.actif && compte.structure === structure && compte.role !== "Agent" && compte.role !== ROLE_SECRETAIRE && compte.role !== ROLE_GESTIONNAIRE_RH && compte.role !== ROLE_COURRIER && compte.matricule !== sauf);
}

function referentDe(comptes: CompteUtilisateur[], structure: string, sauf = ""): CompteUtilisateur | undefined {
  return responsableDe(comptes, structure, sauf)
    ?? comptes.find((compte) => compte.actif && compte.interimaire === structure && compte.matricule !== sauf);
}

function chefAttendu(
  poste: Poste,
  structure: AnnuaireUtilisateurs["structures"][number],
  comptes: CompteUtilisateur[],
  sauf = "",
): CompteUtilisateur | undefined {
  if (poste !== "responsable") return referentDe(comptes, structure.code, sauf);
  if (structure.parent) return referentDe(comptes, structure.parent, sauf);
  return undefined;
}

function message(error: unknown): string {
  return error instanceof ApiError ? error.message : "L'enregistrement n'a pas abouti.";
}

export function UtilisateursScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const { agir } = useAction();
  const annuaire = useQuery({ queryKey: ["utilisateurs"], queryFn: () => api<AnnuaireUtilisateurs>("/api/v1/utilisateurs/", { cache: "no-store" }) });
  const [recherche, setRecherche] = useState("");
  const [role, setRole] = useState("");
  const [structure, setStructure] = useState("");
  const [formulaire, setFormulaire] = useState<typeof VIDE | null>(null);
  const [edition, setEdition] = useState<string | null>(null);
  const [ecart, setEcart] = useState("");
  /** Rôle stocké qui ne suit pas le niveau de la structure : le formulaire propose le bon, et le dit. */
  const [correctionRole, setCorrectionRole] = useState("");
  const [motDePasseVisible, setMotDePasseVisible] = useState(false);
  const [montre, setMontre] = useState<string | null>(null);

  const data = annuaire.data;
  const visibles = useMemo(() => {
    return (data?.utilisateurs ?? []).filter((compte) => {
      const texte = `${compte.matricule} ${compte.nom_complet} ${compte.fonction} ${compte.courriel}`;
      return correspond(texte, recherche) && (!role || compte.role === role) && (!structure || compte.structure === structure);
    });
  }, [data, recherche, role, structure]);
  const arbre = useMemo(() => rangerStructures(data?.structures ?? []), [data?.structures]);
  const places = useMemo(() => {
    const parCode = new Map(arbre.map((ligne) => [ligne.item.code, ligne]));
    const chemin = new Map<string, string[]>();
    const suivre = (code: string, vus = new Set<string>()): string[] => {
      const connu = chemin.get(code);
      if (connu) return connu;
      const ligne = parCode.get(code);
      if (!ligne || vus.has(code)) return [];
      const parents = ligne.item.parent ? suivre(ligne.item.parent, new Set(vus).add(code)) : [];
      const noms = [...parents, ligne.item.nom];
      chemin.set(code, noms);
      return noms;
    };
    for (const ligne of arbre) suivre(ligne.item.code);
    return { parCode, chemin };
  }, [arbre]);
  const ordonnes = useMemo(() => {
    const position = new Map(arbre.map(({ item }, index) => [item.code, index]));
    return [...visibles].sort((a, b) => {
      const gauche = a.structure ? (position.get(a.structure) ?? 100000) : 200000;
      const droite = b.structure ? (position.get(b.structure) ?? 100000) : 200000;
      if (gauche !== droite) return gauche - droite;
      return a.nom_complet.localeCompare(b.nom_complet, "fr");
    });
  }, [visibles, arbre]);
  const pageComptes = usePagination(ordonnes, `${recherche}|${role}|${structure}`);
  const allerPage = pageComptes.aller;

  useEffect(() => {
    if (!montre) return;
    const index = ordonnes.findIndex((compte) => compte.matricule === montre);
    if (index < 0) return;
    allerPage(Math.floor(index / TAILLE_PAGE));
    setMontre(null);
  }, [montre, ordonnes, allerPage]);

  const enregistrer = useMutation({
    mutationFn: () => {
      if (!formulaire) return Promise.reject(new Error("Formulaire vide"));
      const corps = {
        matricule: formulaire.matricule.trim(),
        nom: formulaire.nom.trim(),
        prenoms: formulaire.prenoms.trim(),
        courriel: formulaire.courriel.trim(),
        fonction: formulaire.fonction.trim(),
        role: formulaire.role,
        structure: formulaire.structure,
        superieur: formulaire.superieur,
        interimaire: formulaire.interimaire,
        mot_de_passe: formulaire.mot_de_passe,
        confirmation: formulaire.confirmation,
        actif: formulaire.actif,
        acces_personnel: formulaire.acces_personnel,
        delegue_drh: formulaire.delegue_drh,
        interim_drh: formulaire.interim_drh,
        personnaliser: formulaire.personnaliser,
        habilitations: formulaire.habilitations,
        precisions: formulaire.precisions,
      };
      if (edition) {
        return api<CompteUtilisateur>(`/api/v1/utilisateurs/${encodeURIComponent(edition)}/`, { method: "PATCH", body: JSON.stringify(corps) });
      }
      return api<CompteUtilisateur>("/api/v1/utilisateurs/", { method: "POST", body: JSON.stringify(corps) });
    },
    onSuccess: (compte) => {
      client.setQueryData<AnnuaireUtilisateurs>(["utilisateurs"], (actuel) => {
        if (!actuel) return actuel;
        const reste = actuel.utilisateurs.filter((item) => item.matricule !== compte.matricule);
        return { ...actuel, utilisateurs: [...reste, compte] };
      });
      const creation = edition === null;
      void client.invalidateQueries({ queryKey: ["utilisateurs"] });
      feedback.toast(creation ? "Compte créé" : "Compte mis à jour");
      if (compte.delegations_retirees?.length) feedback.toast(`Délégation retirée à ${compte.delegations_retirees.join(", ")} : plus sous l'intérimaire du DRH.`);
      setFormulaire(null);
      setEdition(null);
      setMotDePasseVisible(false);
      if (creation) {
        const texte = `${compte.matricule} ${compte.nom_complet} ${compte.fonction} ${compte.courriel}`;
        const cacheParFiltre = !correspond(texte, recherche)
          || (role && compte.role !== role)
          || (structure && compte.structure !== structure);
        if (cacheParFiltre) {
          setRecherche("");
          setRole("");
          setStructure("");
        }
        setMontre(compte.matricule);
      }
      void client.refetchQueries({ queryKey: ["utilisateurs"] });
    },
    // Même en cas d'erreur, on relit l'annuaire : le serveur a pu enregistrer avant de répondre.
    onSettled: () => client.invalidateQueries({ queryKey: ["utilisateurs"] }),
  });

  function supprimer(compte: CompteUtilisateur) {
    void agir({
      confirmation: `Supprimer le compte de ${compte.nom_complet} (${compte.matricule}) ?`,
      confirmLabel: "Supprimer",
      attente: "Suppression du compte…",
      route: `/api/v1/utilisateurs/${encodeURIComponent(compte.matricule)}/`,
      methode: "DELETE",
      succes: "Compte supprimé",
    });
  }

  function ouvrirCreation() {
    setEdition(null);
    setFormulaire({ ...VIDE, habilitations: droitsDuRole(data?.roles ?? [], "Agent") });
    setEcart("");
    setCorrectionRole("");
    setMotDePasseVisible(false);
    enregistrer.reset();
  }

  function ouvrirEdition(compte: CompteUtilisateur) {
    setMotDePasseVisible(false);
    setEdition(compte.matricule);
    const structure = data?.structures.find((item) => item.code === compte.structure);
    const posteCompte = posteDuCompte(compte.role);
    const chef = structure ? chefAttendu(posteCompte, structure, data?.utilisateurs ?? [], compte.matricule) : undefined;
    // Un premier responsable porte le rôle de sa structure : si le rôle enregistré s'en écarte, le serveur refuserait l'enregistrement.
    const roleAttendu = structure && posteCompte === "responsable" ? roleDuPoste(posteCompte, structure) : compte.role;
    const corrige = roleAttendu !== compte.role;
    setFormulaire({
      matricule: compte.matricule,
      nom: compte.nom,
      prenoms: compte.prenoms,
      courriel: compte.courriel,
      fonction: compte.fonction,
      pole: compte.pole || structure?.pole || "",
      role: roleAttendu,
      structure: compte.structure,
      superieur: structure ? (chef?.matricule ?? "") : "",
      interimaire: compte.interimaire,
      mot_de_passe: "",
      confirmation: "",
      actif: compte.actif,
      acces_personnel: compte.acces_personnel,
      delegue_drh: compte.delegue_drh,
      interim_drh: compte.interim_drh,
      personnaliser: corrige ? false : compte.personnalisees,
      habilitations: corrige ? droitsDuRole(data?.roles ?? [], roleAttendu) : compte.habilitations,
      precisions: corrige ? {} : compte.precisions ?? {},
    });
    setCorrectionRole(corrige
      ? `Le rôle « ${compte.role} » ne correspond pas au niveau de cette structure. Le formulaire propose « ${roleAttendu} », avec les habilitations de ce rôle : enregistrez pour corriger le compte.`
      : "");
    setEcart("");
    enregistrer.reset();
  }

  if (annuaire.isLoading) {
    return <AppChrome><div className={PAGE}><Chargement libelle="Chargement des comptes…" /></div></AppChrome>;
  }
  if (!data) {
    return <AppChrome><p className={`${PAGE} text-error`}>Les comptes n'ont pas pu être chargés.</p></AppChrome>;
  }

  const courant = data;
  const actifs = courant.utilisateurs.filter((compte) => compte.actif).length;
  const moi = courant.utilisateurs.find((compte) => compte.moi)?.matricule ?? "";
  const peutAttribuer = Boolean(formulaire && (courant.administrateur || formulaire.superieur === moi));
  const structureChoisie = courant.structures.find((item) => item.code === formulaire?.structure);
  const poste = posteDuCompte(formulaire?.role ?? "Agent");
  const chef = structureChoisie && formulaire ? chefAttendu(poste, structureChoisie, courant.utilisateurs, edition ?? "") : undefined;
  const responsableDejaNomme = structureChoisie
    ? responsableDe(courant.utilisateurs, structureChoisie.code, edition ?? "")
    : undefined;
  const alerteOuverte = edition ? courant.utilisateurs.find((compte) => compte.matricule === edition)?.alerte ?? "" : "";

  function retenir(structure: AnnuaireUtilisateurs["structures"][number], posteChoisi: Poste) {
    if (!formulaire) return;
    const role = roleDuPoste(posteChoisi, structure);
    setCorrectionRole("");
    setFormulaire({
      ...formulaire,
      pole: structure.pole,
      structure: structure.code,
      role,
      superieur: chefAttendu(posteChoisi, structure, courant.utilisateurs, edition ?? "")?.matricule ?? "",
      personnaliser: false,
      habilitations: droitsDuRole(courant.roles, role),
      precisions: {},
    });
  }

  return (
    <AppChrome>
      <div className={PAGE}>
        {courant.drh_vacant ? (
          <p role="status" className="rounded-lg bg-attention-container px-4 py-3 font-body-md text-body-md text-on-surface">
            Aucun DRH n'est nommé et aucun intérimaire n'est désigné : le visa RH des congés et la signature de l'acte n'ont personne. Cochez « Tient l'intérim du DRH » sur le compte du directeur concerné.
          </p>
        ) : null}
        <section className={`${CARTE} p-6 motion-rise`} style={{ "--delay": "0ms" } as CSSProperties}>
          <p className="flex flex-wrap items-center gap-2 font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wide">
            <span>Administration</span>
            <Icone nom="chevron_right" className="text-xs" />
            <span className="font-bold text-primary">Gestion des utilisateurs</span>
          </p>
          <div className="mt-3 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="max-w-3xl font-body-md text-body-md text-on-surface-variant">
                {actifs} compte{actifs > 1 ? "s" : ""} actif{actifs > 1 ? "s" : ""} sur {data.utilisateurs.length}. Sans habilitations particulières, les droits du rôle s'appliquent.
                {courant.administrateur ? " Votre compte d'administrateur est à part : tous les droits, sans structure ni supérieur. Il se modifie depuis le menu de profil." : ""}
              </p>
            </div>
            <button type="button" className={PRIMAIRE} onClick={ouvrirCreation}>
              <Icone nom="person_add" className="text-lg" />
              Créer un compte
            </button>
          </div>
        </section>

        <section className={`${CARTE} overflow-hidden motion-rise`} style={{ "--delay": "80ms" } as CSSProperties}>
          <div className="grid gap-3 p-4 md:grid-cols-3">
            <input className={CHAMP} value={recherche} placeholder="Matricule ou nom…" aria-label="Rechercher un compte" onChange={(event) => setRecherche(event.target.value)} />
            <Select className={CHAMP} value={role} aria-label="Filtrer par rôle" onChange={(event) => setRole(event.target.value)}>
              <option value="">Tous les rôles</option>
              {data.roles.map((item) => <option key={item.role} value={item.role}>{item.role}</option>)}
            </Select>
            <div className="md:col-span-3">
              <CascadeStructures
                entites={data.structures}
                valeur={structure}
                disposition="ligne"
                classeChamp={CHAMP}
                vide="Toutes les structures"
                onChange={setStructure}
              />
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[57.5rem] text-left">
              <thead className="bg-surface-container-low font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">
                <tr>
                  <th className="px-4 py-3">Matricule</th>
                  <th className="px-4 py-3" data-min="">Nom</th>
                  <th className="px-4 py-3">Structure</th>
                  <th className="px-4 py-3">Supérieur</th>
                  <th className="px-4 py-3">Rôle</th>
                  <th className="px-4 py-3" data-min="">Statut</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {ordonnes.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center font-body-sm text-body-sm text-on-surface-variant">Aucun compte ne correspond à ces filtres.</td>
                  </tr>
                ) : pageComptes.visibles.map((compte, index, page) => {
                  const code = compte.structure || "";
                  const precedent = index > 0 ? (page[index - 1].structure || "") : null;
                  const entete = code !== precedent;
                  const place = places.parCode.get(code);
                  const chemin = places.chemin.get(code) ?? [];
                  const profondeur = place?.profondeur ?? 0;
                  const libelle = chemin.at(-1) || compte.structure_nom || "Sans structure";
                  const parents = chemin.slice(0, -1).join(" › ");
                  const effectif = ordonnes.filter((item) => (item.structure || "") === code).length;
                  return (
                    <Fragment key={compte.matricule}>
                      {entete ? (
                        <tr className={`border-t border-hairline ${profondeur === 0 ? "bg-primary-fixed text-on-primary-fixed" : "bg-surface-container-low text-on-surface"}`}>
                          <th colSpan={7} scope="colgroup" className="py-2 pr-4 text-left font-label-md text-label-md" style={{ paddingLeft: `${16 + profondeur * 20}px` }}>
                            <span className="font-bold">{libelle}</span>
                            {place?.item.niveau_libelle ? <span className="ml-2 font-normal opacity-80">{place.item.niveau_libelle}</span> : null}
                            <span className="ml-2 font-normal opacity-80">{effectif} compte{effectif > 1 ? "s" : ""}</span>
                            {parents ? <span className="mt-0.5 block font-normal opacity-80">{parents}</span> : null}
                          </th>
                        </tr>
                      ) : null}
                      <tr
                        className="cursor-pointer border-t border-hairline hover:bg-surface-container-low/70"
                        title={`Modifier ${compte.nom_complet}`}
                        onClick={() => ouvrirEdition(compte)}
                      >
                        <td className="px-4 py-3 font-code-num text-code-num text-on-surface">{compte.matricule}</td>
                        <td className="px-4 py-3">
                          <p className="font-body-md text-body-md text-on-surface">{compte.nom_complet}</p>
                          {compte.courriel ? <p className="font-body-sm text-body-sm text-on-surface-variant">{compte.courriel}</p> : null}
                        </td>
                        <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface">{compte.structure_nom || "—"}</td>
                        <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface">
                          <p>{compte.superieur_nom || "—"}</p>
                          {compte.alerte ? <p className="mt-1 font-label-sm text-label-sm text-error">{compte.alerte}</p> : null}
                          {compte.interim ? <p className="mt-1 font-label-sm text-label-sm text-on-surface-variant">{compte.interim}</p> : null}
                        </td>
                        <td className="px-4 py-3 font-body-sm text-body-sm text-on-surface">
                          <p>{compte.role}</p>
                          {compte.interimaire_texte ? <p className="mt-1 font-label-sm text-label-sm text-primary">{compte.interimaire_texte}</p> : null}
                          <p className="font-label-sm text-label-sm text-on-surface-variant">{compte.acces_personnel === "tous" ? "Tout le personnel" : "Sa structure uniquement"}</p>
                          {compte.personnalisees ? <p className="font-label-sm text-label-sm text-primary">Habilitations personnelles</p> : null}
                        </td>
                        <td className="px-4 py-3">
                          <span className={`inline-flex rounded px-2 py-0.5 font-label-sm text-label-sm ${compte.actif ? "bg-primary-fixed text-on-primary-fixed" : "bg-surface-container-high text-on-surface-variant"}`}>
                            {compte.actif ? "Actif" : "Suspendu"}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button type="button" className="cursor-pointer font-label-md text-label-md text-primary hover:underline" onClick={(event) => { event.stopPropagation(); ouvrirEdition(compte); }}>
                            Modifier
                          </button>
                          {compte.moi ? null : (
                            <button type="button" className="ml-3 cursor-pointer font-label-md text-label-md text-error hover:underline" onClick={(event) => { event.stopPropagation(); supprimer(compte); }}>
                              Supprimer
                            </button>
                          )}
                        </td>
                      </tr>
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination page={pageComptes.page} pages={pageComptes.pages} total={pageComptes.total} aller={pageComptes.aller} libelle="compte" />
        </section>
      </div>

      {formulaire ? (
        <Modale
          titre={edition ? "Modifier le compte" : "Créer un compte"}
          sousTitre={edition ? formulaire.matricule : "Le matricule sert d'identifiant de connexion."}
          icone="manage_accounts"
          taille="lg"
          onClose={() => { if (!enregistrer.isPending) { setFormulaire(null); setEdition(null); setMotDePasseVisible(false); } }}
          onSubmit={() => {
            if (!formulaire.structure) {
              setEcart("Choisissez une structure du ministère.");
              return;
            }
            if (formulaire.interimaire) {
              const deja = courant.utilisateurs.find((compte) => compte.actif && compte.interimaire === formulaire.interimaire && compte.matricule !== (edition ?? ""));
              if (deja) {
                setEcart(`${deja.nom_complet} est déjà l'intérimaire de ce poste.`);
                return;
              }
            }
            if ((chef?.matricule ?? "") !== formulaire.superieur) {
              setEcart("Le supérieur doit suivre la hiérarchie de la structure.");
              return;
            }
            if ((formulaire.mot_de_passe || formulaire.confirmation) && formulaire.mot_de_passe !== formulaire.confirmation) {
              setEcart("La confirmation du mot de passe ne correspond pas.");
              return;
            }
            setEcart("");
            enregistrer.mutate();
          }}
          enCours={enregistrer.isPending}
          erreur={ecart || (enregistrer.isError ? message(enregistrer.error) : undefined)}
          libelleValider={edition ? "Enregistrer" : "Créer le compte"}
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Matricule</span>
              <input className={CHAMP} value={formulaire.matricule} disabled={Boolean(edition)} onChange={(event) => setFormulaire({ ...formulaire, matricule: event.target.value })} />
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Courriel</span>
              <input type="email" className={CHAMP} value={formulaire.courriel} onChange={(event) => setFormulaire({ ...formulaire, courriel: event.target.value })} />
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Nom</span>
              <input className={CHAMP} value={formulaire.nom} onChange={(event) => setFormulaire({ ...formulaire, nom: event.target.value })} />
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Prénoms</span>
              <input className={CHAMP} value={formulaire.prenoms} onChange={(event) => setFormulaire({ ...formulaire, prenoms: event.target.value })} />
            </label>
            {edition ? (
              <label className="block space-y-1 sm:col-span-2">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Fonction</span>
                <input className={CHAMP} value={formulaire.fonction} onChange={(event) => setFormulaire({ ...formulaire, fonction: event.target.value })} />
              </label>
            ) : null}
            {correctionRole ? <p className="sm:col-span-2 font-body-sm text-body-sm text-on-surface-variant">{correctionRole}</p> : null}
            {alerteOuverte && !correctionRole ? <p className="sm:col-span-2 font-body-sm text-body-sm text-error">{alerteOuverte}</p> : null}
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Programme</span>
              <Select className={CHAMP} value={formulaire.pole} disabled aria-label="Programme de la structure">
                <option value="">Déduit de la structure</option>
                {data.structures.reduce<{ code: string; libelle: string }[]>((poles, item) => (
                  poles.some((pole) => pole.code === item.pole) ? poles : [...poles, { code: item.pole, libelle: item.pole_libelle }]
                ), []).map((pole) => <option key={pole.code} value={pole.code}>{pole.libelle}</option>)}
              </Select>
              <span className="block font-body-sm text-body-sm text-on-surface-variant">Il suit la structure choisie dans l'organigramme du ministère.</span>
            </label>
            <div className="sm:col-span-2 space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Structure</span>
              <CascadeStructures
                entites={data.structures}
                valeur={formulaire.structure}
                required
                classeChamp={CHAMP}
                onChange={(code) => {
                  const item = data.structures.find((structure) => structure.code === code);
                  if (!item) {
                    setFormulaire({ ...formulaire, pole: "", structure: "", superieur: "" });
                    return;
                  }
                  const occupee = Boolean(responsableDe(data.utilisateurs, item.code, edition ?? ""));
                  retenir(item, occupee ? "agent" : "responsable");
                }}
              />
            </div>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Rôle dans la structure</span>
              <Select
                className={CHAMP}
                disabled={!structureChoisie}
                value={structureChoisie ? poste : ""}
                onChange={(event) => {
                  if (structureChoisie) retenir(structureChoisie, event.target.value === "responsable" ? "responsable" : event.target.value === "secretaire" ? "secretaire" : event.target.value === "gestionnaire" ? "gestionnaire" : event.target.value === "courrier" ? "courrier" : "agent");
                }}
              >
                <option value="" disabled>Choisir une structure…</option>
                <option value="responsable" disabled={Boolean(responsableDejaNomme)}>Premier responsable</option>
                <option value="agent">Agent</option>
                {data.roles.some((item) => item.role === ROLE_SECRETAIRE) ? <option value="secretaire">Secrétaire</option> : null}
                {data.roles.some((item) => item.role === ROLE_GESTIONNAIRE_RH) ? <option value="gestionnaire">Gestionnaire RH (point focal)</option> : null}
                {data.roles.some((item) => item.role === ROLE_COURRIER) ? <option value="courrier">Service courrier</option> : null}
              </Select>
              {structureChoisie ? (
                <span className="block font-body-sm text-body-sm text-on-surface-variant">
                  Habilitations du rôle « {formulaire.role} ».
                  {responsableDejaNomme && poste !== "responsable" ? ` ${responsableDejaNomme.nom_complet} est déjà le premier responsable.` : ""}
                </span>
              ) : null}
            </label>
            {structureChoisie && poste === "responsable" && structureChoisie.parent && structureChoisie.niveau !== "direction-generale" && !chef && formulaire.interimaire !== structureChoisie.parent ? (
              <p className="sm:col-span-2 font-body-sm text-body-sm text-on-surface-variant">En l'absence de désignation du premier responsable de {structureChoisie.parent_nom || "la structure de rattachement"}, ce compte assure les fonctions de ce poste dans la limite des compétences de {structureChoisie.nom}, jusqu'à cette désignation. Une note de service le constate.</p>
            ) : null}
            {structureChoisie && chef ? (
              <label className="block space-y-1 sm:col-span-2">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Supérieur hiérarchique</span>
                <Select className={CHAMP} required disabled value={chef.matricule}>
                  <option value={chef.matricule}>{chef.nom_complet} — {chef.role}</option>
                </Select>
                <span className="block font-body-sm text-body-sm text-on-surface-variant">
                  {chef.interimaire === (poste !== "responsable" ? structureChoisie.code : structureChoisie.parent)
                    ? "Intérimaire qui assure pleinement les fonctions de ce poste."
                    : poste !== "responsable"
                      ? "Premier responsable de la structure choisie."
                    : chef.role === "Ministre"
                      ? "Le ministre, au sommet de la chaîne hiérarchique."
                      : `Premier responsable de ${structureChoisie.parent_nom || "la structure de rattachement"}.`}
                </span>
              </label>
            ) : null}
            {structureChoisie && poste === "responsable" && structureChoisie.niveau === "direction-generale" && !chef ? (
              <p className="sm:col-span-2 font-body-sm text-body-sm text-on-surface-variant">Le supérieur hiérarchique est le ministre. Ce poste n'est pas encore désigné.</p>
            ) : null}
            {structureChoisie && poste === "responsable" && !structureChoisie.parent ? (
              <p className="sm:col-span-2 font-body-sm text-body-sm text-on-surface-variant">
                {structureChoisie.niveau === "ministere"
                  ? "Le ministre est au sommet de la chaîne hiérarchique."
                  : "Le premier responsable de cette structure n'a pas de supérieur hiérarchique."}
              </p>
            ) : null}
            <div className="sm:col-span-2 space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Intérimaire</span>
              <CascadeStructures
                entites={data.structures}
                valeur={formulaire.interimaire}
                classeChamp={CHAMP}
                vide="Aucun"
                exclure={poste === "responsable" && formulaire.structure ? [formulaire.structure] : []}
                onChange={(code) => setFormulaire({ ...formulaire, interimaire: code })}
              />
              {formulaire.interimaire ? (
                <span className="block font-body-sm text-body-sm text-on-surface-variant">
                  {(() => {
                    const occupe = responsableDe(courant.utilisateurs, formulaire.interimaire, edition ?? "");
                    const deja = courant.utilisateurs.find((compte) => compte.actif && compte.interimaire === formulaire.interimaire && compte.matricule !== (edition ?? ""));
                    if (deja) return `${deja.nom_complet} est déjà l'intérimaire de ce poste.`;
                    if (occupe) return `Intérimaire de ${occupe.nom_complet}. Ce compte assure pleinement ses fonctions en son absence.`;
                    return "Ce poste n'est pas désigné. Ce compte en assure pleinement les fonctions jusqu'à la nomination du titulaire.";
                  })()}
                </span>
              ) : (
                <span className="block font-body-sm text-body-sm text-on-surface-variant">Nommer ce compte pour assurer pleinement les fonctions d'un poste, en l'absence du titulaire ou si le poste n'est pas désigné.</span>
              )}
            </div>
            <div className="sm:col-span-2 space-y-1">
              <label className="font-label-sm text-label-sm text-on-surface-variant" htmlFor="acces-personnel">Données du personnel</label>
              <select
                id="acces-personnel"
                className={CHAMP}
                value={formulaire.acces_personnel}
                onChange={(event) => setFormulaire({ ...formulaire, acces_personnel: event.target.value })}
              >
                <option value="structure">Sa structure uniquement</option>
                <option value="tous">Tout le personnel du ministère</option>
              </select>
              <span className="block font-body-sm text-body-sm text-on-surface-variant">
                {formulaire.acces_personnel === "tous"
                  ? "Ce compte consulte les dossiers de tous les agents, quelle que soit leur structure."
                  : "Ce compte ne voit que les agents rattachés à sa structure (et aux structures qu'elle contient) et les personnes qu'il encadre."}
              </span>
            </div>
            {/* Un seul compte tient chacun de ces deux rôles : tant qu'un autre l'a, la case n'est pas proposée ; il faut d'abord la décocher chez lui. */}
            {formulaire.role === "Secrétaire" || courant.utilisateurs.some((compte) => compte.interim_drh && compte.matricule !== (edition ?? "")) ? null : (
            <label className="sm:col-span-2 flex items-start gap-2 font-body-sm text-body-sm text-on-surface">
              <input
                type="checkbox"
                className="mt-1 accent-primary"
                checked={formulaire.interim_drh}
                onChange={(event) => setFormulaire({ ...formulaire, interim_drh: event.target.checked })}
              />
              <span>
                <span className="font-label-md text-label-md">Tient l'intérim du DRH</span>
                <span className="block text-on-surface-variant">En l'absence de DRH nommé, ce compte tient le rôle du DRH : il signe l'acte de congé, et ses secrétaires reçoivent l'acte. À ne pas confondre avec le champ « Intérimaire » du compte, qui désigne qui le remplace quand lui-même est absent (congé, maladie…). Sans effet dès qu'un DRH est nommé.</span>
              </span>
            </label>
            )}
            {/* La délégation à un sous-directeur ne vaut que sous l'intérimaire du DRH : elle n'est proposée qu'à ceux qui relèvent de lui. */}
            {formulaire.role === "Secrétaire" || !courant.utilisateurs.some((compte) => compte.interim_drh && compte.matricule === formulaire.superieur) || courant.utilisateurs.some((compte) => compte.delegue_drh && compte.matricule !== (edition ?? "")) ? null : (
            <label className="sm:col-span-2 flex items-start gap-2 font-body-sm text-body-sm text-on-surface">
              <input
                type="checkbox"
                className="mt-1 accent-primary"
                checked={formulaire.delegue_drh}
                onChange={(event) => setFormulaire({ ...formulaire, delegue_drh: event.target.checked })}
              />
              <span>
                <span className="font-label-md text-label-md">Tient le rôle de la DRH par délégation</span>
                <span className="block text-on-surface-variant">Sans DRH nommé, ce compte donne le visa RH des congés, par délégation de l'intérimaire du DRH, sous qui il est placé. Sans effet dès qu'un DRH est nommé.</span>
              </span>
            </label>
            )}
            <fieldset className="sm:col-span-2 space-y-3">
              <legend className="font-label-md text-label-md text-on-surface">Habilitations</legend>
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                Seul le supérieur hiérarchique peut écarter ce compte du rôle par défaut. Les données qu'il peut manipuler restent celles des personnes sous la supervision de ce chef.
              </p>
              {peutAttribuer ? (
                <label className="flex items-start gap-2 font-body-sm text-body-sm text-on-surface">
                  <input
                    type="checkbox"
                    className="mt-1 accent-primary"
                    checked={formulaire.personnaliser}
                    onChange={(event) => setFormulaire({
                      ...formulaire,
                      personnaliser: event.target.checked,
                      habilitations: droitsDuRole(data.roles, formulaire.role).map((droit, index) => formulaire.habilitations[index] ?? droit),
                      precisions: event.target.checked ? precisionsDuRole(data.roles, formulaire.role) : {},
                    })}
                  />
                  <span>Donner des habilitations particulières, pour agir à votre place. Sinon, les droits du rôle s'appliquent.</span>
                </label>
              ) : null}
              <ul className="divide-y divide-hairline overflow-hidden rounded-lg border border-hairline">
                {data.modules.map((module, index) => {
                  const defaut = droitsDuRole(data.roles, formulaire.role)[index] ?? "refus";
                  const valeur = formulaire.habilitations[index] ?? defaut;
                  const plafond = Math.max(rangDroit(defaut), rangDroit(data.mes_droits[index] ?? "refus"));
                  const precisionsRole = precisionsDuRole(data.roles, formulaire.role);
                  return (
                    <li key={module.libelle} className="bg-surface-container-lowest px-3 py-2">
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <span className="font-body-sm text-body-sm font-bold text-on-surface">{module.libelle}</span>
                        {formulaire.personnaliser && peutAttribuer ? (
                          <Select
                            className={`${CHAMP} sm:max-w-56`}
                            aria-label={`Habilitation pour ${module.libelle}`}
                            value={valeur}
                            onChange={(event) => {
                              const suite = droitsDuRole(data.roles, formulaire.role).map((droit, position) => formulaire.habilitations[position] ?? droit);
                              suite[index] = event.target.value;
                              setFormulaire({ ...formulaire, habilitations: suite });
                            }}
                          >
                            {NIVEAUX.filter((code) => rangDroit(code) <= plafond || code === valeur).map((code) => (
                              <option key={code} value={code}>{LIBELLE_DROIT[code]}</option>
                            ))}
                          </Select>
                        ) : (
                          <span className="font-label-sm text-label-sm text-on-surface-variant">{LIBELLE_DROIT[formulaire.personnaliser ? valeur : defaut] ?? defaut} · {formulaire.personnaliser ? "fixé par le supérieur" : "droit du rôle"}</span>
                        )}
                      </div>
                      {module.fonctions.length > 0 ? (
                        <ul className="mt-2 space-y-1 border-t border-hairline pt-2">
                          {module.fonctions.map((fonction) => {
                            const cle = String(fonction.id);
                            const duRole = precisionsRole[cle] ?? defaut;
                            const duResponsable = data.mes_precisions[cle] ?? data.mes_droits[index] ?? "refus";
                            const toit = Math.max(rangDroit(duRole), rangDroit(duResponsable));
                            const choisi = formulaire.precisions[cle] ?? "";
                            return (
                              <li key={fonction.id} className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
                                <span className="pl-3 font-body-sm text-body-sm text-on-surface-variant">{fonction.libelle}</span>
                                {formulaire.personnaliser && peutAttribuer ? (
                                  <Select
                                    className={`${CHAMP} sm:max-w-72`}
                                    aria-label={`Habilitation de ${fonction.libelle}`}
                                    value={choisi}
                                    onChange={(event) => setFormulaire({
                                      ...formulaire,
                                      precisions: { ...formulaire.precisions, [cle]: event.target.value },
                                    })}
                                  >
                                    <option value="">Même droit que le module ({LIBELLE_DROIT[valeur] ?? valeur})</option>
                                    {NIVEAUX.filter((code) => rangDroit(code) <= toit || code === choisi).map((code) => (
                                      <option key={code} value={code}>{LIBELLE_DROIT[code]}</option>
                                    ))}
                                  </Select>
                                ) : (
                                  <span className="font-label-sm text-label-sm text-on-surface-variant">
                                    {LIBELLE_DROIT[formulaire.personnaliser ? (choisi || valeur) : duRole] ?? duRole}
                                    {formulaire.personnaliser ? (choisi ? " · précision du supérieur" : "") : precisionsRole[cle] ? " · précision du rôle" : ""}
                                  </span>
                                )}
                              </li>
                            );
                          })}
                        </ul>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </fieldset>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">{edition ? "Nouveau mot de passe" : "Mot de passe"}</span>
              <span className="relative block">
                <input type={motDePasseVisible ? "text" : "password"} autoComplete="new-password" className={`${CHAMP} pr-10`} required={!edition} value={formulaire.mot_de_passe} placeholder={edition ? "Laisser vide pour le conserver" : ""} onChange={(event) => { setEcart(""); setFormulaire({ ...formulaire, mot_de_passe: event.target.value }); }} />
                <button type="button" className="absolute top-1/2 right-3 -translate-y-1/2 rounded text-on-surface-variant hover:text-on-surface" aria-label={motDePasseVisible ? "Masquer le mot de passe" : "Afficher le mot de passe"} aria-pressed={motDePasseVisible} onClick={() => setMotDePasseVisible((visible) => !visible)}>
                  <Icone nom={motDePasseVisible ? "visibility_off" : "visibility"} className="text-[1.125rem]" />
                </button>
              </span>
            </label>
            <label className="block space-y-1">
              <span className="font-label-sm text-label-sm text-on-surface-variant">Confirmation du mot de passe</span>
              <span className="relative block">
                <input type={motDePasseVisible ? "text" : "password"} autoComplete="new-password" className={`${CHAMP} pr-10`} required={!edition || Boolean(formulaire.mot_de_passe)} value={formulaire.confirmation} placeholder={edition ? "Laisser vide pour le conserver" : ""} onChange={(event) => { setEcart(""); setFormulaire({ ...formulaire, confirmation: event.target.value }); }} />
                <button type="button" className="absolute top-1/2 right-3 -translate-y-1/2 rounded text-on-surface-variant hover:text-on-surface" aria-label={motDePasseVisible ? "Masquer le mot de passe" : "Afficher le mot de passe"} aria-pressed={motDePasseVisible} onClick={() => setMotDePasseVisible((visible) => !visible)}>
                  <Icone nom={motDePasseVisible ? "visibility_off" : "visibility"} className="text-[1.125rem]" />
                </button>
              </span>
            </label>
            {edition ? (
              <label className="flex items-center gap-2 sm:col-span-2 font-body-md text-body-md text-on-surface">
                <input type="checkbox" checked={formulaire.actif} onChange={(event) => setFormulaire({ ...formulaire, actif: event.target.checked })} />
                Compte actif
              </label>
            ) : null}
          </div>
        </Modale>
      ) : null}
    </AppChrome>
  );
}
