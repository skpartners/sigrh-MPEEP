import { Chargement } from "../ui/Chargement";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, telecharger } from "../api/client";
import { useFeedback } from "../ui/Feedback";
import { dateLongue, nombre } from "../ui/format";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../ui/Modale";
import { Pagination, usePagination } from "../ui/Pagination";
import { ActionsImport } from "./ImportAgents";
import { ChoixResponsables, type ResponsableChoix } from "./communication/ChoixResponsables";
import { AppChrome } from "./AppChrome";
import { CLE_COMMUNICATION } from "./CommunicationBouton";
import { Icone } from "../ui/Icone";
import { Select } from "../ui/Select";

type CodeLibelle = { code: string; libelle: string };
type Publication = {
  id: number;
  reference: string;
  nature: string;
  nature_libelle: string;
  urgence: string;
  intitule: string;
  corps: string;
  perimetre: string;
  perimetre_libelle: string;
  statut: string;
  statut_libelle: string;
  accuse: boolean;
  echeance: string | null;
  signataire: string;
  visa: string;
  etape_visa: string;
  taux: number;
  cible: number;
  emargements: number;
  lus: number;
  taux_lu: number;
  en_attente: number;
  publiee_le: string;
  piece_nom: string;
  publique: boolean;
  /** Communication personnalisée : à qui le document a été confié, qui l'a ouvert, qui l'a fait suivre. */
  relais: {
    responsables: { nom: string; fonction: string; structure: string; par: string; vu: boolean; relaye: boolean }[];
    diffusions: { structure: string; par: string }[];
  } | null;
};
type Tableau = {
  reference_suivante: string;
  indicateurs: {
    actives: number;
    notes: number;
    circulaires: number;
    communiques: number;
    decisions: number;
    flashs: number;
    evenements: number;
    ce_mois: number;
    taux_lecture: number;
    objectif: number;
    signes: number;
    lus: number;
    taux_lu: number;
    agents: number;
    en_attente: number;
    urgences: number;
    urgence_detail: string;
    echeance: string | null;
  };
  natures: CodeLibelle[];
  urgences: CodeLibelle[];
  perimetres: CodeLibelle[];
  /** Pour le périmètre « structure » : les programmes, et l'arborescence des structures sous eux. */
  programmes: { id: number; nom: string }[];
  structures: StructureCible[];
  peut_viser: boolean;
  publications: Publication[];
  visas: Publication[];
  brouillons: Publication[];
  consultation: { id: number; question: string; cloture: string; ouverte: boolean; participants: number; perimetre: string; options: { libelle: string; voix: number; part: number }[] } | null;
  sceau: { dernier: string; certificat: string };
};

type StructureCible = { id: number; nom: string; niveau: string; niveau_libelle: string; parent: number | null; programme: number };

const VIDE = {
  nature: "note", urgence: "urgent", perimetre: "tous", intitule: "", corps: "", accuse: true, echeance: "",
  // Périmètre « structure » : le programme, puis le chemin des structures choisies, de la plus large à la plus précise.
  programme: "", chemin: [] as number[], responsables: false,
  // Communication personnalisée : les responsables cochés, qui relaient, et le message qui accompagne le document.
  choisis: [] as string[], message_relais: "",
  // Document officiel public (décret, arrêté) : sans restriction, il touche tout le monde à la fois.
  publique: false,
};

/** Libellés de la liste des destinataires ; « tous » se lit « Tout le personnel ». */
const LIBELLE_PERIMETRE: Record<string, string> = {
  tous: "Tout le personnel du ministère",
  responsables: "Personnaliser : des responsables qui relaient",
  structure: "Une structure (programme, direction, sous-direction, service)",
};

/**
 * Les listes en cascade sous le programme : d'abord ses structures de tête (direction générale, direction centrale…),
 * puis, à chaque choix, les structures qu'elle contient. Une liste laissée sur « Tout … » vise la structure au-dessus.
 */
function niveauxCascade(structures: StructureCible[], programme: string, chemin: number[]) {
  if (!programme) return [];
  const idsProgramme = new Set(structures.filter((item) => String(item.programme) === programme).map((item) => item.id));
  const racines = structures.filter((item) => String(item.programme) === programme && (item.parent === null || !idsProgramme.has(item.parent)));
  const niveaux: { options: StructureCible[]; parent: StructureCible | null; valeur: number | null }[] = [];
  let options = racines;
  let parent: StructureCible | null = null;
  for (let rang = 0; options.length > 0; rang += 1) {
    const valeur = chemin[rang] ?? null;
    niveaux.push({ options, parent, valeur });
    if (valeur === null) break;
    parent = structures.find((item) => item.id === valeur) ?? null;
    options = structures.filter((item) => item.parent === valeur);
  }
  return niveaux;
}

function ordrePerimetre(code: string): number {
  return ["tous", "responsables", "structure", "cadres", "drh"].indexOf(code) >>> 0;
}

function libelleNiveau(options: StructureCible[]): string {
  const niveaux = new Set(options.map((item) => item.niveau_libelle));
  return niveaux.size === 1 ? [...niveaux][0] : "Structure";
}

export function CommunicationScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const page = useQuery({ queryKey: ["communication"], queryFn: () => api<Tableau>("/api/v1/communication/") });
  const [compose, setCompose] = useState(false);
  const [fichier, setFichier] = useState<File | null>(null);
  const [saisie, setSaisie] = useState(VIDE);
  const [recherche, setRecherche] = useState("");
  const [nature, setNature] = useState("");
  const [perimetre, setPerimetre] = useState("");
  const [detail, setDetail] = useState<Publication | null>(null);
  const [sondage, setSondage] = useState(false);
  const [question, setQuestion] = useState("");
  const [cloture, setCloture] = useState("");
  const [choix, setChoix] = useState(["", ""]);
  const data = page.data;
  // Une structure destinataire se choisit au moins jusqu'au programme.
  const cibleIncomplete = (saisie.perimetre === "structure" && !saisie.programme) || (saisie.perimetre === "responsables" && saisie.choisis.length === 0);
  // Les responsables à cocher ne se chargent que lorsque la rédaction personnalisée est choisie.
  const responsablesPossibles = useQuery({
    queryKey: ["communication-responsables"],
    queryFn: () => api<{ responsables: ResponsableChoix[] }>("/api/v1/communication/responsables/"),
    enabled: compose && saisie.perimetre === "responsables",
  });

  const liste = useMemo(() => {
    const terme = recherche.trim().toLowerCase();
    return (data?.publications ?? []).filter((item) => {
      const texte = `${item.intitule} ${item.reference} ${item.corps} ${item.signataire}`.toLowerCase();
      if (terme && !texte.includes(terme)) return false;
      if (nature && item.nature !== nature) return false;
      if (perimetre && item.perimetre !== perimetre) return false;
      return true;
    });
  }, [data, recherche, nature, perimetre]);
  const pages = usePagination(liste, `${recherche}|${nature}|${perimetre}`, 3);

  function noterLecture(id: number) {
    void api("/api/v1/communication/lues/", { method: "POST", body: JSON.stringify({ ids: [id] }) }).then(() => {
      void client.invalidateQueries({ queryKey: ["communication"] });
      void client.invalidateQueries({ queryKey: CLE_COMMUNICATION });
    });
  }

  function envoyer(diffuser: boolean) {
    const form = new FormData();
    form.set("nature", saisie.nature);
    form.set("urgence", saisie.urgence);
    form.set("perimetre", saisie.perimetre);
    if (saisie.perimetre === "structure") {
      form.set("cible_pole", saisie.programme);
      if (saisie.chemin.length) form.set("cible_structure", String(saisie.chemin[saisie.chemin.length - 1]));
      form.set("responsables_seulement", saisie.responsables ? "true" : "false");
    }
    if (saisie.perimetre === "responsables") {
      for (const matricule of saisie.choisis) form.append("responsables", matricule);
      if (saisie.message_relais.trim()) form.set("message_relais", saisie.message_relais.trim());
    }
    if (saisie.publique && saisie.perimetre === "tous") form.set("publique", "true");
    form.set("intitule", saisie.intitule);
    form.set("corps", saisie.corps);
    form.set("accuse", saisie.accuse ? "true" : "false");
    form.set("diffuser", diffuser ? "true" : "false");
    if (saisie.echeance) form.set("echeance", saisie.echeance);
    if (fichier) form.set("fichier", fichier);
    return api<Publication>("/api/v1/communication/", { method: "POST", body: form });
  }

  const creer = useMutation({
    mutationFn: envoyer,
    onSuccess: (_reponse, diffuser) => {
      feedback.toast(diffuser ? "Publication transmise au visa du DRH" : "Brouillon enregistré");
      setSaisie({ ...VIDE, nature: data?.natures[0]?.code ?? "note" });
      setFichier(null);
      setCompose(false);
      void client.invalidateQueries({ queryKey: ["communication"] });
      void client.invalidateQueries({ queryKey: CLE_COMMUNICATION });
    },
  });
  const viser = useMutation({
    mutationFn: (id: number) => api(`/api/v1/communication/${id}/viser/`, { method: "POST" }),
    onSuccess: () => {
      feedback.toast("Publication visée et diffusée");
      void client.invalidateQueries({ queryKey: ["communication"] });
      void client.invalidateQueries({ queryKey: CLE_COMMUNICATION });
    },
  });
  const deposer = useMutation({
    mutationFn: (id: number) => api(`/api/v1/communication/${id}/soumettre/`, { method: "POST" }),
    onSuccess: () => {
      feedback.toast("Brouillon transmis au visa du DRH");
      void client.invalidateQueries({ queryKey: ["communication"] });
      void client.invalidateQueries({ queryKey: CLE_COMMUNICATION });
    },
  });
  const relancer = useMutation({
    mutationFn: (id: number) => api<{ detail: string }>(`/api/v1/communication/${id}/relancer/`, { method: "POST" }),
    onSuccess: (reponse) => feedback.toast("Relance préparée", reponse.detail),
  });
  const poserSondage = useMutation({
    mutationFn: () =>
      api("/api/v1/communication/consultation/", {
        method: "POST",
        body: JSON.stringify({ question, cloture, options: choix.map((item) => item.trim()).filter(Boolean) }),
      }),
    onSuccess: () => {
      feedback.toast("Sondage ouvert", "Il est proposé à l'ensemble des agents.");
      setSondage(false);
      setQuestion("");
      setCloture("");
      setChoix(["", ""]);
      void client.invalidateQueries({ queryKey: ["communication"] });
    },
  });

  const indicateurs = data?.indicateurs;
  const erreur = (erreurMutation: unknown) => (erreurMutation instanceof ApiError ? erreurMutation.message : "L'opération n'a pas abouti.");
  const rendrePublic = useMutation({
    mutationFn: (id: number) => api<Publication>(`/api/v1/communication/${id}/public/`, { method: "POST" }),
    onSuccess: (reponse) => {
      feedback.toast(reponse.publique ? "Communication affichée sur la page d'accueil" : "Communication retirée de la page d'accueil");
      void client.invalidateQueries({ queryKey: ["communication"] });
      void client.invalidateQueries({ queryKey: ["communications-publiques"] });
    },
  });

  return (
    <AppChrome>
      <div className="w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1 space-y-6">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 bg-surface-container-lowest p-6 rounded-lg border border-hairline motion-rise">
          <div className="space-y-1.5 min-w-0">
            <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">Pilotage central · Documents publics & communication</p>
            <h1 className="font-headline-lg text-headline-lg text-on-surface">Espace communication et publications officielles</h1>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <ActionsImport
              modeleUrl="/api/v1/communication/import/modele/"
              modeleNom="modele-communications.xlsx"
              importUrl="/api/v1/communication/import/"
              titre="Importer des communications"
              sousTitre="Une ligne crée une communication, ou met à jour un brouillon déjà identifié par son intitulé."
              aide="Le modèle reprend les champs du formulaire. Soumettre à oui transmet au visa du DRH ; non, ou vide, laisse le texte en brouillon."
              toastTitre="Communications enregistrées"
              invalidations={[["communication"], ["communication-compteur"]]}
            />
            <button type="button" className={BOUTON_PRIMAIRE} onClick={() => setCompose(true)}>
              <Icone nom="edit_note" className="text-lg" />
              Rédiger une communication
            </button>
          </div>
        </div>

        <p className="rounded-lg border border-hairline bg-surface-container-low px-4 py-3 font-body-sm text-body-sm text-on-surface-variant">
          Publications horodatées au titre du décret n° 2021-432. Certificat {data?.sceau.certificat ?? "CA-GOUV-CI-R01"}.
        </p>

        {page.isError && <p className="text-error">{erreur(page.error)}</p>}

        {indicateurs && (
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <Carte index={0} libelle="Publications actives" valeur={nombre(indicateurs.actives)} detail={`${indicateurs.notes} notes · ${indicateurs.circulaires} circulaires · ${indicateurs.evenements} événements · ${indicateurs.communiques + indicateurs.decisions + indicateurs.flashs} autres`} droite={`+${indicateurs.ce_mois} ce mois`} icone="library_books" />
            <Carte index={1} libelle="Taux de vues" valeur={`${nombre(indicateurs.taux_lecture, 1)} %`} detail={`Objectif ${indicateurs.objectif} % · ${nombre(indicateurs.taux_lu, 1)} % ont confirmé leur lecture`} droite={indicateurs.taux_lecture >= indicateurs.objectif ? "Atteint" : "Sous l'objectif"} icone="done_all" barre={indicateurs.taux_lecture} />
            <Carte index={2} libelle="Vues et lectures" valeur={`${nombre(indicateurs.signes)} vues`} detail={`${nombre(indicateurs.lus)} lues, sur ${nombre(indicateurs.agents)} destinataires visés`} droite={`${nombre(indicateurs.en_attente)} vues en attente`} icone="visibility" />
            <Carte index={3} libelle="Urgences actives" valeur={nombre(indicateurs.urgences)} detail={indicateurs.urgence_detail || "Aucune alerte en cours"} droite={indicateurs.echeance ? `Échéance ${dateLongue(indicateurs.echeance)}` : ""} icone="priority_high" accent />
          </div>
        )}

        <div className="flex flex-col lg:flex-row gap-3 p-4 rounded-lg bg-surface-container-lowest border border-hairline">
          <input className={`${CHAMP} flex-1`} value={recherche} onChange={(event) => setRecherche(event.target.value)} placeholder="Titre, référence ou signataire" aria-label="Rechercher une publication" />
          <Select className={CHAMP} value={nature} aria-label="Filtrer par nature" onChange={(event) => setNature(event.target.value)}>
            <option value="">Toutes les natures</option>
            {(data?.natures ?? []).map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
          </Select>
          <Select className={CHAMP} value={perimetre} aria-label="Filtrer par destinataires" onChange={(event) => setPerimetre(event.target.value)}>
            <option value="">Tous les destinataires</option>
            {(data?.perimetres ?? []).map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
          </Select>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => { setRecherche(""); setNature(""); setPerimetre(""); }}>Réinitialiser</button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 space-y-4">
            <h2 className="font-headline-sm text-headline-sm text-on-surface">{nombre(liste.length)} publication{liste.length > 1 ? "s" : ""} en vigueur</h2>
            {page.isLoading && <Chargement libelle="Chargement du registre…" />}
            {pages.visibles.map((item) => (
              <article key={item.id} className="motion-content relative overflow-hidden rounded-lg bg-surface-container-lowest border border-hairline p-5 pl-6">
                <span className={`absolute left-0 top-0 bottom-0 w-1.5 ${item.urgence === "urgent" ? "bg-secondary-container" : "bg-primary"}`} />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="px-2.5 py-0.5 rounded bg-primary-fixed text-on-primary-fixed font-label-sm text-label-sm font-bold uppercase">{item.nature_libelle} {item.reference}</span>
                  <span className="font-code-num text-code-num text-on-surface-variant">{item.publiee_le}</span>
                </div>
                <h3 className="mt-2 font-headline-sm text-headline-sm text-on-surface">{item.intitule}</h3>
                <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">{item.corps}</p>
                <p className="mt-3 font-body-sm text-body-sm text-on-surface-variant">
                  {item.signataire}{item.visa ? ` · ${item.visa}` : ""} · {item.perimetre_libelle}
                  {item.echeance ? ` · Échéance ${dateLongue(item.echeance)}` : ""}
                </p>
                {item.relais ? (
                  <div className="mt-3 rounded-lg border border-hairline bg-surface-container-low p-3">
                    <p className="font-label-md text-label-md font-bold text-on-surface">Confiée à {item.relais.responsables.length} responsable{item.relais.responsables.length > 1 ? "s" : ""}, qui relaient</p>
                    <ul className="mt-1 space-y-0.5 font-body-sm text-body-sm text-on-surface-variant">
                      {item.relais.responsables.map((responsable) => (
                        <li key={`${responsable.nom}-${responsable.structure}`}>
                          <span className="text-on-surface">{responsable.nom}</span>
                          {responsable.structure ? ` · ${responsable.structure}` : ""} ·{" "}
                          {responsable.relaye ? "a relayé" : responsable.vu ? "a ouvert, n'a pas encore relayé" : "pas encore ouvert"}
                          {responsable.par ? ` (confiée par ${responsable.par})` : ""}
                        </li>
                      ))}
                    </ul>
                    {item.relais.diffusions.length > 0 ? (
                      <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">
                        Diffusée au personnel de : {item.relais.diffusions.map((diffusion) => diffusion.structure).join(", ")}.
                      </p>
                    ) : null}
                  </div>
                ) : null}
                {item.accuse && (
                  <div className="mt-3">
                    <div className="flex justify-between font-label-sm text-label-sm">
                      <span>Vues</span>
                      <span className="font-code-num text-primary">{nombre(item.emargements)} / {nombre(item.cible)} ({nombre(item.taux)} %)</span>
                    </div>
                    <div className="mt-1 h-2 rounded-full bg-surface-container-high overflow-hidden">
                      <div className="h-2 bg-primary" style={{ width: `${Math.min(item.taux, 100)}%` }} />
                    </div>
                    <div className="mt-2 flex justify-between font-label-sm text-label-sm">
                      <span>Lues (lecture confirmée)</span>
                      <span className="font-code-num text-primary">{nombre(item.lus)} / {nombre(item.cible)} ({nombre(item.taux_lu)} %)</span>
                    </div>
                    <div className="mt-1 h-2 rounded-full bg-surface-container-high overflow-hidden">
                      <div className="h-2 bg-secondary" style={{ width: `${Math.min(item.taux_lu, 100)}%` }} />
                    </div>
                  </div>
                )}
                <div className="mt-3 flex flex-wrap gap-2">
                  <button type="button" className={BOUTON_PRIMAIRE} onClick={() => { noterLecture(item.id); setDetail(item); }}>Détails</button>
                  {data?.peut_viser && item.statut === "diffuse" ? (
                    <button type="button" className={BOUTON_SECONDAIRE} disabled={rendrePublic.isPending} onClick={() => rendrePublic.mutate(item.id)}>
                      {item.publique ? "Retirer de l'accueil" : "Rendre public"}
                    </button>
                  ) : null}
                  {item.publique ? <span className="inline-flex items-center px-2.5 py-1.5 font-label-sm text-label-sm font-bold text-primary">Sur la page d'accueil</span> : null}
                  <button type="button" className={BOUTON_SECONDAIRE} onClick={() => { noterLecture(item.id); void telecharger(`/api/v1/communication/${item.id}/pdf/`, `publication-${item.id}.pdf`); }}>Acte PDF</button>
                  {item.piece_nom ? (
                    <button type="button" className={BOUTON_SECONDAIRE} onClick={() => { noterLecture(item.id); void telecharger(`/api/v1/communication/${item.id}/piece/`, item.piece_nom); }}>
                      <Icone nom="attach_file" className="text-lg" />
                      {item.piece_nom}
                    </button>
                  ) : null}
                  {item.en_attente > 0 && (
                    <button type="button" className={BOUTON_SECONDAIRE} onClick={() => relancer.mutate(item.id)}>Relancer {nombre(item.en_attente)}</button>
                  )}
                </div>
              </article>
            ))}
            <Pagination page={pages.page} pages={pages.pages} total={pages.total} aller={pages.aller} libelle="publication" />
          </div>

          <div className="lg:col-span-4 space-y-5">
            {(data?.brouillons.length ?? 0) > 0 && (
              <section className="rounded-lg bg-surface-container-lowest border border-hairline p-5 space-y-3">
                <h2 className="font-headline-sm text-headline-sm text-on-surface">Brouillons ({data?.brouillons.length})</h2>
                {data?.brouillons.map((item) => (
                  <div key={item.id} className="rounded bg-surface-container-low p-3 space-y-2">
                    <p className="font-label-sm text-label-sm text-on-surface-variant font-bold uppercase">{item.reference}</p>
                    <p className="font-body-sm text-body-sm text-on-surface">{item.intitule}</p>
                    <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => deposer.mutate(item.id)}>Soumettre au visa du DRH</button>
                  </div>
                ))}
              </section>
            )}
            <section className="rounded-lg bg-surface-container-lowest border border-hairline p-5 space-y-3">
              <h2 className="font-headline-sm text-headline-sm text-on-surface">Visa du DRH ({data?.visas.length ?? 0})</h2>
              {(data?.visas ?? []).map((item) => (
                <div key={item.id} className="rounded bg-surface-container-low p-3 space-y-2">
                  <p className="font-label-sm text-label-sm text-secondary font-bold uppercase">{item.reference}</p>
                  <p className="font-body-sm text-body-sm text-on-surface">{item.intitule}</p>
                  <p className="font-label-sm text-label-sm text-on-surface-variant">{item.etape_visa || "Attente du visa du DRH"}</p>
                  {data?.peut_viser ? (
                    <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => viser.mutate(item.id)}>Viser et diffuser</button>
                  ) : (
                    <p className="font-label-sm text-label-sm text-on-surface-variant">La diffusion attend le visa du DRH.</p>
                  )}
                </div>
              ))}
              {(data?.visas.length ?? 0) === 0 && <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun projet en attente du DRH.</p>}
              <Link to="/app/circuits" className="block text-center font-label-md text-label-md text-primary hover:underline">Registre des circuits</Link>
            </section>

            <section className="rounded-lg bg-surface-container-lowest border border-hairline p-5 space-y-3">
              <h2 className="font-headline-sm text-headline-sm text-on-surface">Sondage</h2>
              {data?.consultation ? (
                <>
                  <p className="font-body-sm text-body-sm text-on-surface">{data.consultation.question}</p>
                  <p className="font-label-sm text-label-sm text-on-surface-variant">
                    {data.consultation.perimetre} · clôture {dateLongue(data.consultation.cloture)} · {nombre(data.consultation.participants)} réponse{data.consultation.participants > 1 ? "s" : ""}
                  </p>
                  {data.consultation.options.map((option) => (
                    <div key={option.libelle}>
                      <div className="flex justify-between font-label-sm text-label-sm">
                        <span>{option.libelle}</span>
                        <span className="font-code-num">{nombre(option.voix)} · {nombre(option.part, 1)} %</span>
                      </div>
                      <div className="mt-1 h-2 rounded-full bg-surface-container-high overflow-hidden">
                        <div className="h-2 bg-primary" style={{ width: `${option.part}%` }} />
                      </div>
                    </div>
                  ))}
                </>
              ) : (
                <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun sondage n'est ouvert.</p>
              )}
              <div className="flex flex-wrap gap-2">
                {data?.consultation ? (
                  <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => void telecharger("/api/v1/communication/consultation/export/", "sondage.pdf")}>Exporter le rapport</button>
                ) : null}
                <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setSondage(true)}>Nouveau sondage</button>
              </div>
            </section>

            <section className="rounded-lg bg-surface-container-low p-4 space-y-2">
              <h2 className="font-label-md text-label-md text-on-surface font-bold uppercase">Traçabilité</h2>
              <p className="font-body-sm text-body-sm text-on-surface-variant">Dernier horodatage : {data?.sceau.dernier || "—"}. Certificat {data?.sceau.certificat}.</p>
            </section>
          </div>
        </div>
      </div>

      {detail && (
        <Modale titre={detail.reference} sousTitre={detail.nature_libelle} icone="library_books" taille="lg" onClose={() => setDetail(null)} libelleValider="Fermer" onSubmit={() => setDetail(null)}>
          <h3 className="font-headline-sm text-headline-sm text-on-surface">{detail.intitule}</h3>
          <p className="mt-3 font-body-md text-body-md text-on-surface whitespace-pre-wrap">{detail.corps}</p>
          {detail.piece_nom ? (
            <button type="button" className={`${BOUTON_SECONDAIRE} mt-4`} onClick={() => void telecharger(`/api/v1/communication/${detail.id}/piece/`, detail.piece_nom)}>
              <Icone nom="attach_file" className="text-lg" />
              {detail.piece_nom}
            </button>
          ) : null}
        </Modale>
      )}
      {compose && data && (
        <Modale
          titre="Rédiger une communication"
          sousTitre="Elle reste invisible tant que le DRH ne l'a pas visée."
          icone="edit_note"
          taille="2xl"
          onClose={() => { if (!creer.isPending) setCompose(false); }}
          onSubmit={() => creer.mutate(true)}
          enCours={creer.isPending}
          erreur={creer.isError ? erreur(creer.error) : undefined}
          pied={(
            <>
              <button type="button" className={BOUTON_SECONDAIRE} disabled={creer.isPending} onClick={() => setCompose(false)}>Annuler</button>
              <button type="button" className={BOUTON_SECONDAIRE} disabled={creer.isPending || cibleIncomplete} onClick={() => creer.mutate(false)}>Enregistrer en brouillon</button>
              <button type="submit" className={BOUTON_PRIMAIRE} disabled={creer.isPending || cibleIncomplete}>Soumettre au visa du DRH</button>
            </>
          )}
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Champ libelle="Nature">
              <Select className={CHAMP} value={saisie.nature} onChange={(event) => setSaisie({ ...saisie, nature: event.target.value })}>
                {data.natures.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
              </Select>
            </Champ>
            <Champ libelle="Urgence">
              <Select className={CHAMP} value={saisie.urgence} onChange={(event) => setSaisie({ ...saisie, urgence: event.target.value })}>
                {data.urgences.map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
              </Select>
            </Champ>
            <Champ libelle="Référence">
              <input className={CHAMP} readOnly value={data.reference_suivante} />
            </Champ>
          </div>
          <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
            <label className="md:col-span-2 flex flex-col gap-1 font-label-md text-label-md text-on-surface">
              Intitulé
              <input className={CHAMP} required maxLength={240} value={saisie.intitule} onChange={(event) => setSaisie({ ...saisie, intitule: event.target.value })} />
            </label>
            <Champ libelle="Destinataires">
              <Select className={CHAMP} value={saisie.perimetre} onChange={(event) => setSaisie({ ...saisie, perimetre: event.target.value })}>
                {/* Tout le personnel, puis la cascade par structure, puis les groupes particuliers. */}
                {[...data.perimetres].sort((a, b) => ordrePerimetre(a.code) - ordrePerimetre(b.code)).map((item) => (
                  <option key={item.code} value={item.code}>{LIBELLE_PERIMETRE[item.code] ?? item.libelle}</option>
                ))}
              </Select>
            </Champ>
          </div>
          {saisie.perimetre === "responsables" ? (
            <div className="mt-4 space-y-4 rounded-lg border border-hairline bg-surface-container-low p-4">
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                Le document ne va qu'aux responsables que vous cochez, avec son message. Ils le font suivre à leur personnel depuis leur propre interface : la hiérarchie n'est pas sautée.
              </p>
              {responsablesPossibles.isPending ? <Chargement libelle="Chargement des responsables…" enLigne /> : null}
              {responsablesPossibles.isError ? <p className="font-body-sm text-body-sm text-error" role="alert">La liste des responsables n'a pas pu être chargée.</p> : null}
              {responsablesPossibles.data ? (
                <ChoixResponsables libelle="Responsables destinataires" responsables={responsablesPossibles.data.responsables} choisis={saisie.choisis} onChange={(choisis) => setSaisie({ ...saisie, choisis })} />
              ) : null}
              <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
                Message aux responsables
                <textarea
                  className={`${CHAMP} h-20 py-2`}
                  maxLength={2000}
                  value={saisie.message_relais}
                  placeholder="Par exemple : veuillez relayer à votre personnel ; vous avez trois semaines pour recenser les admis."
                  onChange={(event) => setSaisie({ ...saisie, message_relais: event.target.value })}
                />
              </label>
            </div>
          ) : null}
          {saisie.perimetre === "structure" ? (
            <fieldset className="mt-4 rounded-lg border border-hairline bg-surface-container-low p-4">
              <legend className="px-1 font-label-md text-label-md text-on-surface">Structure destinataire</legend>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Champ libelle="Programme">
                  <Select className={CHAMP} value={saisie.programme} required onChange={(event) => setSaisie({ ...saisie, programme: event.target.value, chemin: [] })}>
                    <option value="">Choisir le programme…</option>
                    {data.programmes.map((item) => <option key={item.id} value={item.id}>{item.nom}</option>)}
                  </Select>
                </Champ>
                {niveauxCascade(data.structures, saisie.programme, saisie.chemin).map((niveau, rang) => (
                  <Champ key={`${rang}-${niveau.parent?.id ?? "programme"}`} libelle={libelleNiveau(niveau.options)}>
                    <Select
                      className={CHAMP}
                      value={niveau.valeur ?? ""}
                      onChange={(event) => {
                        const choisi = event.target.value ? Number(event.target.value) : null;
                        setSaisie({ ...saisie, chemin: choisi === null ? saisie.chemin.slice(0, rang) : [...saisie.chemin.slice(0, rang), choisi] });
                      }}
                    >
                      <option value="">{niveau.parent ? `Tout « ${niveau.parent.nom} »` : "Tout le programme"}</option>
                      {niveau.options.map((item) => <option key={item.id} value={item.id}>{item.nom}</option>)}
                    </Select>
                  </Champ>
                ))}
              </div>
              <label className="mt-3 flex items-start gap-2 font-body-sm text-body-sm text-on-surface">
                <input type="checkbox" className="mt-0.5" checked={saisie.responsables} onChange={(event) => setSaisie({ ...saisie, responsables: event.target.checked })} />
                <span>
                  Responsables seulement
                  <span className="block text-on-surface-variant">Décochée : tous les agents de la structure choisie et de celles qu’elle contient. Cochée : seulement leurs responsables (directeurs, sous-directeurs, chefs de service, intérimaires compris).</span>
                </span>
              </label>
              {!saisie.programme ? <p className="mt-2 font-body-sm text-body-sm text-error">Choisissez au moins le programme.</p> : null}
            </fieldset>
          ) : null}
          <label className="mt-4 flex flex-col gap-1 font-label-md text-label-md text-on-surface">
            Corps du texte
            <textarea className={`${CHAMP} h-28 py-2`} required value={saisie.corps} onChange={(event) => setSaisie({ ...saisie, corps: event.target.value })} />
          </label>
          <label className="mt-4 flex flex-col gap-1 font-label-md text-label-md text-on-surface">
            Pièce jointe
            <input className={`${CHAMP} py-1.5`} type="file" accept=".pdf,.doc,.docx,.odt,.png,.jpg,.jpeg,.webp" onChange={(event) => setFichier(event.target.files?.[0] ?? null)} />
          </label>
          <div className="mt-4 flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
              <input type="checkbox" checked={saisie.accuse} onChange={(event) => setSaisie({ ...saisie, accuse: event.target.checked })} />
              Compter les vues et les lectures des destinataires
            </label>
            {saisie.perimetre === "tous" ? (
              <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
                <input type="checkbox" checked={saisie.publique} onChange={(event) => setSaisie({ ...saisie, publique: event.target.checked })} />
                Document officiel public, accessible à tous sans restriction
              </label>
            ) : null}
            <label className="flex items-center gap-2 font-label-sm text-label-sm text-on-surface-variant">
              Échéance
              <input className={CHAMP} type="date" value={saisie.echeance} onChange={(event) => setSaisie({ ...saisie, echeance: event.target.value })} />
            </label>
          </div>
        </Modale>
      )}
      {sondage && (
        <Modale
          titre="Nouveau sondage"
          sousTitre="Il est proposé à l'ensemble des agents, qui répondent depuis leur espace."
          icone="poll"
          onClose={() => setSondage(false)}
          onSubmit={() => poserSondage.mutate()}
          enCours={poserSondage.isPending}
          erreur={poserSondage.isError ? erreur(poserSondage.error) : undefined}
          libelleValider="Ouvrir le sondage"
        >
          <div className="space-y-4">
            <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
              Question
              <textarea className={`${CHAMP} h-24 py-2`} required maxLength={240} value={question} onChange={(event) => setQuestion(event.target.value)} />
            </label>
            <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
              Clôture
              <input className={CHAMP} type="date" required value={cloture} onChange={(event) => setCloture(event.target.value)} />
            </label>
            <fieldset className="space-y-2">
              <legend className="font-label-md text-label-md text-on-surface">Réponses proposées</legend>
              {choix.map((item, index) => (
                <div key={index} className="flex gap-2">
                  <input
                    className={CHAMP}
                    maxLength={160}
                    value={item}
                    placeholder={`Réponse ${index + 1}`}
                    onChange={(event) => setChoix(choix.map((valeur, position) => (position === index ? event.target.value : valeur)))}
                  />
                  {choix.length > 2 ? (
                    <button type="button" className={BOUTON_SECONDAIRE} onClick={() => setChoix(choix.filter((_, position) => position !== index))}>Retirer</button>
                  ) : null}
                </div>
              ))}
              {choix.length < 6 ? (
                <button type="button" className="font-label-md text-label-md text-primary hover:underline" onClick={() => setChoix([...choix, ""])}>Ajouter une réponse</button>
              ) : null}
            </fieldset>
          </div>
        </Modale>
      )}
    </AppChrome>
  );
}

const CHAMP = "h-10 w-full px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

function Champ({ libelle, children }: { libelle: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 font-label-md text-label-md text-on-surface">
      {libelle}
      {children}
    </label>
  );
}

function Carte({ libelle, valeur, detail, droite, icone, barre, accent = false, index = 0 }: { libelle: string; valeur: string; detail: string; droite: string; icone: string; barre?: number; accent?: boolean; index?: number }) {
  return (
    <article className="motion-card-appear p-5 rounded-lg bg-surface-container-lowest border border-hairline" style={{ "--delay": `${index * 70}ms` } as CSSProperties}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className={`font-label-sm text-label-sm uppercase tracking-wider font-semibold ${accent ? "text-secondary" : "text-on-surface-variant"}`}>{libelle}</p>
          <p className={`mt-2 font-headline-lg text-headline-lg ${accent ? "text-secondary" : "text-on-surface"}`}>{valeur}</p>
        </div>
        <Icone nom={icone} className="text-primary" />
      </div>
      {barre !== undefined && (
        <div className="mt-3 h-1.5 rounded-full bg-surface-container-high overflow-hidden">
          <div className="h-1.5 bg-primary" style={{ width: `${Math.min(barre, 100)}%` }} />
        </div>
      )}
      <p className="mt-3 flex justify-between gap-2 font-label-sm text-label-sm text-on-surface-variant">
        <span className="truncate">{detail}</span>
        <span className="shrink-0 text-primary font-semibold">{droite}</span>
      </p>
    </article>
  );
}
