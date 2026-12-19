import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { ApiError, api, mediaUrl } from "../api/client";
import { COULEURS_DEFAUT, COULEURS_NATIONALES, type Couleurs } from "../ui/Couleurs";
import { useFeedback } from "../ui/Feedback";
import { BOUTON_DANGER, BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../ui/Modale";
import { AppChrome } from "./AppChrome";
import { CarteEffectif } from "./EffectifCarte";
import { CarteHorsLigne } from "./ParametresHorsLigne";
import { CarteEmplois } from "./ParametresReferentiel";
import { Icone } from "../ui/Icone";
import { Select } from "../ui/Select";
import type { Signataire } from "../ui/DocumentOfficiel";
import { JournalConsultations } from "./parametres/JournalConsultations";
import { CarteLogotype } from "./parametres/CarteLogotype";

type Parametres = {
  photo_url: string;
  referentiel: { emplois_fonction_publique: number; emplois_ministere: number; grades: number };
  effectif: { agents: number; donnees_factices: boolean };
  peut_modifier: boolean;
  civilite: string;
  nom: string;
  matricule: string;
  inactivite_minutes: number;
  inactivite_hors_ligne_minutes: number;
  delais: {
    visa_acte_jours: number;
    validation_hierarchie_jours: number;
    quorum_presence_pourcent?: number;
  };
  couleurs: Couleurs;
  signataire?: Signataire;
};

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1 space-y-6";
const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const CIVILITES = ["Madame", "Monsieur"];

export function ParametresScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const fichierRef = useRef<HTMLInputElement>(null);
  const page = useQuery({ queryKey: ["parametres"], queryFn: () => api<Parametres>("/api/v1/parametres/") });
  const [fichier, setFichier] = useState<File | null>(null);
  const [apercu, setApercu] = useState("");
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [civilite, setCivilite] = useState("");
  const [nom, setNom] = useState("");
  const [matricule, setMatricule] = useState("");
  const [erreurIdentite, setErreurIdentite] = useState("");
  const [inactivite, setInactivite] = useState("15");
  const [inactiviteHorsLigne, setInactiviteHorsLigne] = useState("5");
  const [delaiVisa, setDelaiVisa] = useState("2");
  const [delaiHierarchie, setDelaiHierarchie] = useState("3");
  const [quorum, setQuorum] = useState("65");
  const [erreurDelais, setErreurDelais] = useState("");
  const apercuRef = useRef("");

  useEffect(() => {
    apercuRef.current = apercu;
  }, [apercu]);

  useEffect(() => {
    return () => {
      if (apercuRef.current.startsWith("blob:")) URL.revokeObjectURL(apercuRef.current);
    };
  }, []);

  useEffect(() => {
    if (!page.data) return;
    setCivilite(page.data.civilite);
    setNom(page.data.nom);
    setMatricule(page.data.matricule ?? "");
    setInactivite(String(page.data.inactivite_minutes ?? 15));
    setInactiviteHorsLigne(String(page.data.inactivite_hors_ligne_minutes ?? 5));
    setDelaiVisa(String(page.data.delais?.visa_acte_jours ?? 2));
    setDelaiHierarchie(String(page.data.delais?.validation_hierarchie_jours ?? 3));
    setQuorum(String(page.data.delais?.quorum_presence_pourcent ?? 65));
  }, [page.data]);

  const data = page.data;
  const actuelle = mediaUrl(data?.photo_url);
  const visible = apercu || actuelle;

  function choisir(choisi: File | null) {
    setErreur("");
    if (!choisi) return;
    const type = choisi.type || (/\.png$/i.test(choisi.name) ? "image/png" : /\.jpe?g$/i.test(choisi.name) ? "image/jpeg" : /\.webp$/i.test(choisi.name) ? "image/webp" : "");
    if (!/^image\/(png|jpeg|webp)$/.test(type)) {
      setFichier(null);
      setApercu("");
      setErreur("Choisissez une image PNG, JPG ou WEBP.");
      return;
    }
    if (choisi.size > 5 * 1024 * 1024) {
      setFichier(null);
      setApercu("");
      setErreur("La photo dépasse 5 Mo.");
      return;
    }
    setFichier(choisi);
    setApercu((precedent) => {
      if (precedent.startsWith("blob:")) URL.revokeObjectURL(precedent);
      return URL.createObjectURL(choisi);
    });
  }

  async function enregistrerDelais() {
    const minutes = Number(inactivite);
    const visa = Number(delaiVisa);
    const hierarchie = Number(delaiHierarchie);
    const quorumPresence = Number(quorum);
    if (!Number.isInteger(minutes) || minutes < 1 || minutes > 240) {
      setErreurDelais("Indiquez une durée d'inactivité entre 1 et 240 minutes.");
      return;
    }
    const horsLigne = Number(inactiviteHorsLigne);
    if (!Number.isInteger(horsLigne) || horsLigne < 1 || horsLigne > minutes) {
      setErreurDelais("Hors connexion, le délai va de 1 minute au délai en ligne, pas plus.");
      return;
    }
    if (!Number.isInteger(visa) || visa < 1 || visa > 90 || !Number.isInteger(hierarchie) || hierarchie < 1 || hierarchie > 90) {
      setErreurDelais("Indiquez une durée de visa ou de validation entre 1 et 90 jours.");
      return;
    }
    if (!Number.isInteger(quorumPresence) || quorumPresence < 1 || quorumPresence > 100) {
      setErreurDelais("Indiquez un quorum de présence entre 1 et 100 %.");
      return;
    }
    setEnCours(true);
    setErreurDelais("");
    try {
      const reponse = await feedback.run(
        "Enregistrement des délais…",
        async () => {
          await api<Parametres>("/api/v1/parametres/inactivite/", {
            method: "POST",
            body: JSON.stringify({ minutes, minutes_hors_ligne: horsLigne }),
          });
          return api<Parametres>("/api/v1/parametres/delais/", {
            method: "POST",
            body: JSON.stringify({ visa_acte_jours: visa, validation_hierarchie_jours: hierarchie, quorum_presence_pourcent: quorumPresence }),
          });
        },
        {
          success: {
            title: "Délais enregistrés",
            message: `Inactivité : ${minutes} min. Visa d'un acte : ${visa} j. Validation hiérarchique : ${hierarchie} j. Quorum de présence : ${quorumPresence} %.`,
          },
        },
      );
      client.setQueryData(["parametres"], reponse);
    } catch (cause) {
      setErreurDelais(cause instanceof ApiError ? cause.message : "Les délais n'ont pas pu être enregistrés.");
    } finally {
      setEnCours(false);
    }
  }

  async function enregistrerIdentite() {
    const nomNettoye = nom.trim();
    const matriculeNettoye = matricule.trim();
    if (nomNettoye && !civilite) {
      setErreurIdentite("Choisissez la civilité.");
      return;
    }
    if (nomNettoye && !matriculeNettoye) {
      setErreurIdentite("Indiquez le matricule du ministre.");
      return;
    }
    setEnCours(true);
    setErreurIdentite("");
    try {
      const reponse = await feedback.run(
        "Enregistrement de l'identité…",
        () =>
          api<Parametres>("/api/v1/parametres/identite/", {
            method: "POST",
            body: JSON.stringify({ civilite, nom: nomNettoye, matricule: matriculeNettoye }),
          }),
        { success: { title: "Identité enregistrée", message: "Le compte du ministre est à jour dans la gestion des utilisateurs." } },
      );
      client.setQueryData(["parametres"], reponse);
      await client.invalidateQueries({ queryKey: ["accueil"] });
    } catch (cause) {
      setErreurIdentite(cause instanceof ApiError ? cause.message : "L'identité n'a pas pu être enregistrée.");
    } finally {
      setEnCours(false);
    }
  }

  async function enregistrer() {
    if (!fichier) return;
    setEnCours(true);
    setErreur("");
    const corps = new FormData();
    corps.append("fichier", fichier);
    try {
      const reponse = await feedback.run(
        "Enregistrement de la photo…",
        () => api<Parametres>("/api/v1/parametres/photo/", { method: "POST", body: corps }),
        { success: { title: "Photo enregistrée", message: "Le portrait de la ministre est publié sur le portail." } },
      );
      client.setQueryData(["parametres"], reponse);
      await client.invalidateQueries({ queryKey: ["accueil"] });
      setFichier(null);
      setApercu("");
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La photo n'a pas pu être enregistrée.");
    } finally {
      setEnCours(false);
    }
  }

  async function retirer() {
    setEnCours(true);
    setErreur("");
    try {
      const reponse = await feedback.run(
        "Retrait de la photo…",
        () => api<Parametres>("/api/v1/parametres/photo/retirer/", { method: "DELETE" }),
        { success: { title: "Photo retirée" } },
      );
      client.setQueryData(["parametres"], reponse);
      await client.invalidateQueries({ queryKey: ["accueil"] });
      setFichier(null);
      setApercu("");
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La photo n'a pas pu être retirée.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <AppChrome>
      <div className={PAGE}>
        {page.isError ? (
          <p className="font-body-md text-body-md text-error" role="alert">
            {page.error instanceof ApiError ? page.error.message : "Les paramètres n'ont pas pu être chargés."}
          </p>
        ) : null}

        <section className="motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6" style={{ "--delay": "80ms" } as CSSProperties} aria-labelledby="titre-ministre">
          <h2 id="titre-ministre" className="font-headline-sm text-headline-sm text-on-surface">La ministre</h2>

          <div className="mt-6 flex flex-col sm:flex-row sm:items-start gap-6">
            <div className="h-40 w-40 shrink-0 overflow-hidden rounded-full border border-hairline bg-surface-container">
              {visible ? (
                <img src={visible} alt="Portrait de la ministre" className="h-full w-full object-cover" />
              ) : (
                <span className="flex h-full w-full items-center justify-center text-on-surface-variant">
                  <Icone nom="person" className="text-5xl" />
                </span>
              )}
            </div>

            <div className="min-w-0 flex-1 space-y-4">
              {data && !data.peut_modifier ? (
                <p className="font-body-md text-body-md text-on-surface">
                  {data.civilite || data.nom
                    ? [data.civilite, data.nom].filter(Boolean).join(" ")
                    : "Aucune identité n'est encore enregistrée."}
                  {data.matricule ? ` Matricule ${data.matricule}.` : ""}
                  {" "}
                  {visible ? "Portrait en vigueur." : "Aucun portrait n'est encore déposé."}
                  {" "}
                  La modification est réservée aux comptes habilités à saisir ces paramètres.
                </p>
              ) : (
                <>
                  <form
                    className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[12rem_minmax(0,1fr)_12rem_auto] lg:items-end"
                    onSubmit={(event) => {
                      event.preventDefault();
                      void enregistrerIdentite();
                    }}
                  >
                    <label className="block space-y-1.5">
                      <span className="font-label-sm text-label-sm text-on-surface-variant">Civilité</span>
                      <Select
                        className={CHAMP}
                        value={civilite}
                        disabled={enCours || !data}
                        onChange={(event) => setCivilite(event.target.value)}
                      >
                        <option value="">Choisir</option>
                        {CIVILITES.map((option) => (
                          <option key={option} value={option}>{option}</option>
                        ))}
                      </Select>
                    </label>
                    <label className="block space-y-1.5">
                      <span className="font-label-sm text-label-sm text-on-surface-variant">Nom</span>
                      <input
                        className={CHAMP}
                        value={nom}
                        maxLength={160}
                        disabled={enCours || !data}
                        autoComplete="name"
                        onChange={(event) => setNom(event.target.value)}
                      />
                    </label>
                    <label className="block space-y-1.5">
                      <span className="font-label-sm text-label-sm text-on-surface-variant">Matricule</span>
                      <input
                        className={CHAMP}
                        value={matricule}
                        maxLength={150}
                        disabled={enCours || !data}
                        autoComplete="off"
                        onChange={(event) => setMatricule(event.target.value)}
                      />
                    </label>
                    <button type="submit" className={BOUTON_PRIMAIRE} disabled={enCours || !data}>
                      Enregistrer l'identité
                    </button>
                    <p className="sm:col-span-2 lg:col-span-4 font-body-sm text-body-sm text-on-surface-variant">
                      Ce matricule ouvre le compte du ministre dans la gestion des utilisateurs. Il se change ici, tant que le matricule définitif n'est pas connu.
                    </p>
                    {erreurIdentite ? (
                      <p className="sm:col-span-2 lg:col-span-4 font-body-sm text-body-sm text-error" role="alert">{erreurIdentite}</p>
                    ) : null}
                  </form>
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <button type="button" className={BOUTON_SECONDAIRE} disabled={enCours || !data} onClick={() => fichierRef.current?.click()}>
                        <Icone nom="upload" className="text-lg" />
                        Choisir une photo
                      </button>
                      <button type="button" className={BOUTON_PRIMAIRE} disabled={enCours || !fichier} onClick={() => void enregistrer()}>
                        Enregistrer la photo
                      </button>
                      {actuelle && !fichier ? (
                        <button type="button" className={BOUTON_DANGER} disabled={enCours} onClick={() => void retirer()}>
                          Retirer
                        </button>
                      ) : null}
                    </div>
                    <input
                      ref={fichierRef}
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      className="sr-only"
                      onChange={(event) => {
                        choisir(event.target.files?.[0] ?? null);
                        event.target.value = "";
                      }}
                    />
                    {fichier ? <p className="font-body-sm text-body-sm text-on-surface-variant">{fichier.name}</p> : null}
                    {erreur ? (
                      <p className="font-body-sm text-body-sm text-error" role="alert">{erreur}</p>
                    ) : null}
                  </div>
                </>
              )}
            </div>
          </div>
        </section>

        <CarteLogotype />

        <CarteEffectif reglages={data} />

        <CarteEmplois reglages={data} />

        <section className="motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6" style={{ "--delay": "160ms" } as CSSProperties} aria-labelledby="titre-delais">
          <h2 id="titre-delais" className="font-headline-sm text-headline-sm text-on-surface">Délais</h2>
          {data && !data.peut_modifier ? (
            <p className="mt-6 font-body-md text-body-md text-on-surface">
              Inactivité : {data.inactivite_minutes} minute{data.inactivite_minutes > 1 ? "s" : ""} ({data.inactivite_hors_ligne_minutes} hors connexion).
              Visa d'un acte : {data.delais?.visa_acte_jours ?? 2} jour{(data.delais?.visa_acte_jours ?? 2) > 1 ? "s" : ""}.
              Validation par la hiérarchie : {data.delais?.validation_hierarchie_jours ?? 3} jour{(data.delais?.validation_hierarchie_jours ?? 3) > 1 ? "s" : ""}.
              Quorum de présence : {data.delais?.quorum_presence_pourcent ?? 65} %.
              La modification est réservée aux comptes habilités à saisir ces paramètres.
            </p>
          ) : (
            <form
              className="mt-6 flex flex-wrap items-end gap-4"
              onSubmit={(event) => {
                event.preventDefault();
                void enregistrerDelais();
              }}
            >
              <label className="block space-y-1.5">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Inactivité avant déconnexion (minutes)</span>
                <input
                  className={`${CHAMP} w-28`}
                  type="number"
                  min={1}
                  max={240}
                  step={1}
                  inputMode="numeric"
                  value={inactivite}
                  disabled={enCours || !data}
                  onChange={(event) => setInactivite(event.target.value)}
                />
              </label>
              <label className="block space-y-1.5">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Inactivité hors connexion (minutes)</span>
                <input
                  className={`${CHAMP} w-28`}
                  type="number"
                  min={1}
                  max={240}
                  step={1}
                  inputMode="numeric"
                  value={inactiviteHorsLigne}
                  disabled={enCours || !data}
                  onChange={(event) => setInactiviteHorsLigne(event.target.value)}
                />
              </label>
              <label className="block space-y-1.5">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Visa d'un acte (jours)</span>
                <input
                  className={`${CHAMP} w-28`}
                  type="number"
                  min={1}
                  max={90}
                  step={1}
                  inputMode="numeric"
                  value={delaiVisa}
                  disabled={enCours || !data}
                  onChange={(event) => setDelaiVisa(event.target.value)}
                />
              </label>
              <label className="block space-y-1.5">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Validation par la hiérarchie (jours)</span>
                <input
                  className={`${CHAMP} w-28`}
                  type="number"
                  min={1}
                  max={90}
                  step={1}
                  inputMode="numeric"
                  value={delaiHierarchie}
                  disabled={enCours || !data}
                  onChange={(event) => setDelaiHierarchie(event.target.value)}
                />
              </label>
              <label className="block space-y-1.5">
                <span className="font-label-sm text-label-sm text-on-surface-variant">Quorum de présence par défaut (%)</span>
                <input
                  className={`${CHAMP} w-28`}
                  type="number"
                  min={1}
                  max={100}
                  step={1}
                  inputMode="numeric"
                  value={quorum}
                  disabled={enCours || !data}
                  onChange={(event) => setQuorum(event.target.value)}
                />
              </label>
              <button type="submit" className={BOUTON_PRIMAIRE} disabled={enCours || !data}>Enregistrer</button>
              <p className="basis-full font-body-sm text-body-sm text-on-surface-variant">
                Après connexion, la session se ferme sans clic, frappe ni défilement. Le visa d'un acte court dès la transmission au DRH. La hiérarchie est relancée au bout du délai (chef de service ou sous-direction). La page de connexion, elle, renvoie à l'accueil après 15 secondes.
              </p>
              {erreurDelais ? <p className="basis-full font-body-sm text-body-sm text-error" role="alert">{erreurDelais}</p> : null}
            </form>
          )}
        </section>

        <SectionSignataire peutModifier={Boolean(data?.peut_modifier)} pret={Boolean(data)} enregistre={data?.signataire?.matricule ?? ""} />

        <SectionCouleurs />

        {data?.peut_modifier ? <JournalConsultations /> : null}

        <CarteHorsLigne />
      </div>
    </AppChrome>
  );
}

const CHAMPS_COULEUR = [
  { cle: "principale", libelle: "Orange", aide: "Bande orange du drapeau, Pantone 151 C : boutons, liens et barre." },
  { cle: "accent", libelle: "Vert", aide: "Bande verte du drapeau, Pantone 347 C : repères, succès et graphiques." },
] as const;

function SectionCouleurs() {
  return (
    <section className="motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6" style={{ "--delay": "240ms" } as CSSProperties} aria-labelledby="titre-couleurs">
      <h2 id="titre-couleurs" className="font-headline-sm text-headline-sm text-on-surface">Couleurs de l'application</h2>
      <p className="mt-2 font-body-sm text-body-sm text-on-surface-variant">
        Orange, blanc et vert du drapeau de la Côte d'Ivoire. Elles sont en lecture seule et ne peuvent pas être modifiées.
      </p>

      <div className="mt-6 space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
          {CHAMPS_COULEUR.map((champ) => {
            const valeur = COULEURS_DEFAUT[champ.cle];
            return (
              <div key={champ.cle} className="space-y-1.5">
                <label htmlFor={`couleur-${champ.cle}`} className="font-label-sm text-label-sm text-on-surface-variant">{champ.libelle}</label>
                <div className="flex items-center gap-2">
                  <span className="h-10 w-12 shrink-0 rounded border border-outline-variant" style={{ backgroundColor: valeur }} aria-hidden="true" />
                  <input
                    id={`couleur-${champ.cle}`}
                    className={`${CHAMP} cursor-default bg-surface-container-low font-code-num uppercase`}
                    value={valeur}
                    readOnly
                    aria-readonly="true"
                  />
                </div>
                <p className="font-body-sm text-body-sm text-on-surface-variant">{champ.aide}</p>
              </div>
            );
          })}
        </div>

        <div className="overflow-hidden rounded-lg border border-hairline" aria-label="Aperçu des couleurs">
          <div className="flex flex-wrap items-center gap-3 bg-primary px-4 py-3 text-on-primary">
            <span className="font-label-md text-label-md font-bold">SIGRH · MPEEP</span>
            <span className="rounded-full bg-secondary-container px-2.5 py-0.5 font-label-sm text-label-sm text-on-secondary-container">Onglet actif</span>
          </div>
          <div className="flex flex-wrap items-center gap-3 bg-surface-container-lowest px-4 py-3">
            <span className={BOUTON_PRIMAIRE}>Bouton principal</span>
            <span className="font-label-md text-label-md text-primary underline">Lien</span>
            <span className="rounded bg-primary-fixed px-2 py-0.5 font-label-sm text-label-sm text-on-primary-fixed">Étiquette</span>
            <span className="ml-auto flex h-6 items-end gap-0.5" aria-hidden="true">
              {COULEURS_NATIONALES.map((teinte, index) => (
                <span key={teinte} className="w-2.5 rounded-sm border border-outline-variant" style={{ backgroundColor: teinte, height: `${40 + ((index * 37) % 60)}%` }} />
              ))}
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}

function SectionSignataire({ peutModifier, pret, enregistre }: { peutModifier: boolean; pret: boolean; enregistre: string }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [matricule, setMatricule] = useState("");
  const [erreur, setErreur] = useState("");
  const [enCours, setEnCours] = useState(false);
  const saisi = matricule.trim();
  const rattache = useQuery({
    queryKey: ["signataire", saisi],
    queryFn: () => api<Signataire>(`/api/v1/parametres/signataire/chercher/?matricule=${encodeURIComponent(saisi)}`),
    enabled: saisi.length > 0,
  });

  useEffect(() => {
    setMatricule(enregistre);
  }, [enregistre]);

  async function enregistrer() {
    setEnCours(true);
    setErreur("");
    try {
      const reponse = await feedback.run(
        "Enregistrement du signataire…",
        () => api<Parametres>("/api/v1/parametres/signataire/", { method: "POST", body: JSON.stringify({ matricule: saisi }) }),
        { success: { title: "Signataire enregistré", message: "Son nom figure désormais sur les documents finaux." } },
      );
      client.setQueryData(["parametres"], reponse);
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "Le signataire n'a pas pu être enregistré.");
    } finally {
      setEnCours(false);
    }
  }

  const agent = rattache.data;
  return (
    <section className="motion-rise rounded-xl border border-hairline bg-surface-container-lowest p-6" aria-labelledby="titre-signataire">
      <h2 id="titre-signataire" className="font-headline-sm text-headline-sm text-on-surface">Signataire des documents finaux</h2>
      <form
        className="mt-6 flex flex-wrap items-end gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          void enregistrer();
        }}
      >
        <label className="block space-y-1.5">
          <span className="font-label-sm text-label-sm text-on-surface-variant">Matricule du signataire</span>
          <input
            className={`${CHAMP} w-48 font-code-num uppercase`}
            value={matricule}
            maxLength={32}
            spellCheck={false}
            autoComplete="off"
            disabled={enCours || !pret || !peutModifier}
            onChange={(event) => setMatricule(event.target.value)}
          />
        </label>
        {peutModifier ? (
          <button type="submit" className={BOUTON_PRIMAIRE} disabled={enCours || !pret || matricule.trim() === enregistre || (saisi !== "" && !agent?.trouve)}>
            Enregistrer
          </button>
        ) : null}
        <p className="basis-full font-body-sm text-body-sm text-on-surface-variant" aria-live="polite">
          {saisi === ""
            ? "Indiquez le matricule de l'agent qui signe les certificats et attestations : son nom et son emploi sont repris automatiquement."
            : agent?.trouve
              ? `Rattaché à : ${agent.nom} ${agent.prenoms} — ${agent.titre || "emploi non renseigné"}`
              : rattache.isFetching ? "Recherche…" : "Aucun agent ne porte ce matricule."}
        </p>
        {erreur ? <p className="basis-full font-body-sm text-body-sm text-error" role="alert">{erreur}</p> : null}
      </form>
    </section>
  );
}
