import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { ApiError, api } from "../../api/client";
import type { Entree } from "../dossier-onglets/ModelesActes";
import { FeuilleRedigee, aModeleDOrigine, departModele } from "../dossier-onglets/ModelesActes";
import { MISE_EN_PAGE_COURANTE, type AgentDocument } from "../../ui/DocumentOfficiel";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";
import { Select } from "../../ui/Select";
import type { ChampModele, ContenuModele } from "../../ui/ModeleRedige";

const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";
const OUTIL = "inline-flex h-8 min-w-8 items-center justify-center gap-1 rounded px-2 font-label-md text-label-md text-on-surface hover:bg-surface-container-high";

type Etat = {
  code: string;
  champs: ChampModele[];
  brouillon: ContenuModele | null;
  publie: ContenuModele | null;
  version: number;
  publie_le: string;
  brouillon_non_publie: boolean;
};

/** Agent fictif de l'aperçu : le modèle se relit sans toucher au dossier d'une vraie personne. */
const AGENT_EXEMPLE: AgentDocument = {
  matricule: "340188P",
  nom: "KOUASSI",
  prenoms: "Jean-Baptiste",
  grade: "ADMINISTRATEUR DES SERVICES FINANCIERS",
  structure: "Direction des Affaires Administratives et Financières",
  prise_service: "2019-03-12",
  direction_complete: "Direction des Affaires Administratives et Financières",
  etat_civil: { sexe_code: "M", statut_matrimonial: "Marié", nom_jeune_fille: "" },
  situation_saisie: { emploi: "Administrateur des Services Financiers", direction: "Direction des Affaires Administratives et Financières", prise_service_ministere: "2019-03-12" },
};
const SIGNATAIRE_EXEMPLE = { matricule: "435402J", trouve: true, nom: "DIARRA", prenoms: "Hamidou", titre: "Directeur des Affaires Administratives et Financières", fonction: "Directeur", direction: "Direction des Affaires Administratives et Financières" };

function vierge(libelle: string): ContenuModele {
  return { titre: libelle.toUpperCase(), taille_titre: 1.333, avec_numero: true, titre_ampliations: "AMPLIATIONS", ampliations: ["CHRONO", "Dossier"], corps: "<p>Rédigez ici le texte du document.</p>" };
}

/** Rangement des champs dans le panneau, du plus proche de l'agent au plus général. */
const GROUPES: { titre: string; codes: string[] }[] = [
  { titre: "L'agent", codes: ["civilite", "nom", "matricule", "emploi", "direction", "en_service_a", "a_la_direction", "depuis", "present", "interesse"] },
  { titre: "La demande", codes: ["debut", "fin", "duree_mois"] },
  { titre: "Le congé et la cessation de service", codes: ["conge", "jours", "jours_lettres", "semaines", "exercice", "tranche", "du", "dernier_jour", "cessation", "heure_cessation", "reprise", "heure_reprise", "a_cesse", "l_interesse"] },
  { titre: "Le signataire", codes: ["signataire", "fonction_signataire"] },
];

function champsUtilises(corps: string): string[] {
  return [...corps.matchAll(/\{\{\s*([a-zA-Z0-9_.]+)\s*\}\}/g)].map((trouve) => trouve[1]);
}

function date(iso: string): string {
  return iso ? new Date(iso).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" }) : "";
}

/**
 * Rédaction du modèle de document d'un acte : texte riche avec champs automatiques, réglages, aperçu, puis publication.
 * Le brouillon est libre ; seule la version publiée sert aux demandes de l'acte.
 */
export function EditeurModele({ code, libelle, onFermer }: { code: string; libelle: string; onFermer: () => void }) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const zone = useRef<HTMLDivElement>(null);
  const [onglet, setOnglet] = useState<"redaction" | "apercu">("redaction");
  const [contenu, setContenu] = useState<ContenuModele | null>(null);
  const [modifie, setModifie] = useState(false);
  const [chargement, setChargement] = useState(0);
  const etat = useQuery({ queryKey: ["circuits-modele", code], queryFn: () => api<Etat>(`/api/v1/circuits/modeles/${code}/`), staleTime: 0, gcTime: 0 });

  // Le texte part du brouillon, à défaut de la version publiée, à défaut de la rédaction d'origine du système.
  useEffect(() => {
    if (!etat.data) return;
    setContenu(etat.data.brouillon ?? etat.data.publie ?? departModele(code) ?? vierge(libelle));
    setModifie(!etat.data.brouillon && !etat.data.publie);
    setChargement((n) => n + 1);
  }, [etat.data, code, libelle]);

  // Le texte de la zone de rédaction n'est écrit qu'au chargement : ensuite, la zone est la seule à le modifier (le curseur ne saute pas).
  useEffect(() => {
    if (zone.current && contenu) zone.current.innerHTML = contenu.corps;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chargement, onglet]);
  useEffect(() => {
    document.execCommand("defaultParagraphSeparator", false, "p");
  }, []);

  function changer(partie: Partial<ContenuModele>) {
    setContenu((courant) => (courant ? { ...courant, ...partie } : courant));
    setModifie(true);
  }

  function commande(nom: string, valeur?: string) {
    zone.current?.focus();
    document.execCommand(nom, false, valeur);
    if (zone.current) changer({ corps: zone.current.innerHTML });
  }

  function inserer(codeChamp: string) {
    if (!codeChamp || onglet !== "redaction") return;
    zone.current?.focus();
    document.execCommand("insertText", false, `{{${codeChamp}}}`);
    if (zone.current) changer({ corps: zone.current.innerHTML });
  }

  const rafraichir = async () => {
    await client.invalidateQueries({ queryKey: ["circuits-modele", code] });
    await client.invalidateQueries({ queryKey: ["modeles-publies"] });
  };

  const enregistrement = useMutation({
    mutationFn: () => api<Etat>(`/api/v1/circuits/modeles/${code}/`, { method: "PUT", body: JSON.stringify(contenu) }),
    onSuccess: async () => {
      setModifie(false);
      await rafraichir();
      feedback.toast("Brouillon enregistré");
    },
  });
  const publication = useMutation({
    mutationFn: async () => {
      await api(`/api/v1/circuits/modeles/${code}/`, { method: "PUT", body: JSON.stringify(contenu) });
      return api<Etat>(`/api/v1/circuits/modeles/${code}/publier/`, { method: "POST", body: "{}" });
    },
    onSuccess: async (publie) => {
      setModifie(false);
      await rafraichir();
      feedback.toast("Modèle publié", `Version ${publie.version} : elle sert désormais aux demandes de cet acte.`);
    },
  });
  const retour = useMutation({
    mutationFn: () => api<Etat>(`/api/v1/circuits/modeles/${code}/revenir/`, { method: "POST", body: "{}" }),
    onSuccess: async () => {
      await rafraichir();
    },
  });

  async function publier() {
    const confirme = await feedback.confirm(`Publier ce modèle pour « ${libelle} » ?`, {
      message: "Dès la publication, les aperçus des agents et les documents imprimés par le secrétariat utilisent ce texte, à la place de l'ancien.",
      confirmLabel: "Publier",
    });
    if (confirme) publication.mutate();
  }

  async function revenir() {
    const confirme = await feedback.confirm("Abandonner les modifications non publiées ?", {
      message: etat.data?.publie ? "Le texte revient à la version publiée." : "Le texte revient au modèle d'origine du système.",
      confirmLabel: "Abandonner",
    });
    if (confirme) retour.mutate();
  }

  const connus = new Set((etat.data?.champs ?? []).map((champ) => champ.code));
  const utilises = new Set(contenu ? champsUtilises(contenu.corps) : []);
  const inconnus = [...utilises].filter((cle) => !connus.has(cle));
  const accoladesIncompletes = contenu ? (contenu.corps.match(/\{\{/g)?.length ?? 0) !== champsUtilises(contenu.corps).length || (contenu.corps.match(/\}\}/g)?.length ?? 0) !== champsUtilises(contenu.corps).length : false;
  const bloque = inconnus.length > 0 || accoladesIncompletes;
  const erreurs = [enregistrement.error, publication.error, retour.error].find(Boolean);
  const erreur = erreurs instanceof ApiError ? erreurs.message : erreurs ? "L'opération n'a pas abouti." : undefined;
  const occupe = enregistrement.isPending || publication.isPending || retour.isPending;
  const donnees = etat.data;
  const statut = !donnees
    ? ""
    : donnees.publie
      ? `Version ${donnees.version} publiée le ${date(donnees.publie_le)}${modifie || donnees.brouillon_non_publie ? " · modifications non publiées" : ""}`
      : `Aucune version publiée : ${aModeleDOrigine(code) ? "le modèle d'origine du système s'applique" : "cet acte n'a pas encore de modèle"}${modifie || donnees.brouillon ? " · brouillon non publié" : ""}`;

  const certificat = code.startsWith("certificat-cessation-");
  const entree: Entree = certificat
    ? { agent: AGENT_EXEMPLE, debut: code.endsWith("maternite") ? "2026-02-25" : "2026-10-26", fin: code.endsWith("maternite") ? "2026-08-12" : "2026-11-25", signataire: SIGNATAIRE_EXEMPLE, conge: { jours: 30, exercice: 2025, rang: 0, periodes: code.endsWith("tranche") ? 2 : 1, libelle: "Congé de maladie" } }
    : { agent: AGENT_EXEMPLE, debut: "2026-10-05", fin: "2027-01-04", signataire: SIGNATAIRE_EXEMPLE };

  return (
    <Modale
      titre={`Modèle de document · ${libelle}`}
      sousTitre={statut}
      icone="edit_note"
      taille="3xl"
      onClose={onFermer}
      erreur={erreur}
      pied={
        <>
          <button type="button" className={`${BOUTON_SECONDAIRE} mr-auto`} onClick={() => void revenir()} disabled={occupe || (!modifie && !donnees?.brouillon_non_publie)}>
            Abandonner les modifications
          </button>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onFermer} disabled={occupe}>Fermer</button>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => enregistrement.mutate()} disabled={occupe || !contenu || !modifie || bloque}>Enregistrer le brouillon</button>
          <button type="button" className={BOUTON_PRIMAIRE} onClick={() => void publier()} disabled={occupe || !contenu || bloque || (!modifie && !donnees?.brouillon_non_publie && !!donnees?.publie)}>{bloque ? "Publier : champs à corriger" : "Publier"}</button>
        </>
      }
    >
      {!contenu || !donnees ? (
        <p className="py-10 text-center font-body-md text-body-md text-on-surface-variant">Chargement du modèle…</p>
      ) : (
        <div className="space-y-4">
          <div role="tablist" className="flex gap-2 border-b border-hairline">
            {(["redaction", "apercu"] as const).map((item) => (
              <button key={item} type="button" role="tab" aria-selected={onglet === item} onClick={() => setOnglet(item)}
                className={`-mb-px border-b-2 px-4 py-2 font-label-lg text-label-lg ${onglet === item ? "border-primary text-primary" : "border-transparent text-on-surface-variant hover:text-on-surface"}`}>
                {item === "redaction" ? "Rédaction et réglages" : "Aperçu"}
              </button>
            ))}
          </div>

          <div className={onglet === "redaction" ? "space-y-4" : "hidden"}>
            <div className="grid gap-4 sm:grid-cols-[1fr_12rem]">
              <label className="block space-y-1.5">
                <span className="font-label-md text-label-md font-semibold text-on-surface">Titre du document</span>
                <input className={CHAMP} value={contenu.titre} maxLength={160} onChange={(e) => changer({ titre: e.target.value })} />
              </label>
              <label className="block space-y-1.5">
                <span className="font-label-md text-label-md font-semibold text-on-surface">Taille du titre</span>
                <Select className={CHAMP} value={String(contenu.taille_titre)} onChange={(e) => changer({ taille_titre: Number(e.target.value) })}>
                  <option value="1.333">Moyenne (16 pt)</option>
                  <option value="1.667">Grande (20 pt)</option>
                  <option value="1">Petite (12 pt)</option>
                </Select>
              </label>
            </div>

            {bloque ? (
              <p role="alert" className="flex items-start gap-2 rounded-lg border border-error bg-error-container p-3 font-body-sm text-body-sm font-medium text-on-error-container">
                <Icone nom="error" className="mt-0.5 text-lg text-error" />
                <span>
                  {inconnus.length > 0 ? <>Champ inconnu à corriger avant de publier : {inconnus.map((cle) => `{{${cle}}}`).join(", ")}. Choisissez les champs dans la liste de droite. </> : null}
                  {accoladesIncompletes ? "Un champ a des accolades incomplètes, ou une mise en forme le coupe en deux." : null}
                </span>
              </p>
            ) : null}
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-1 rounded-lg bg-surface-container-low p-1.5" role="toolbar" aria-label="Mise en forme">
                <button type="button" className={OUTIL} title="Gras" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("bold")}><Icone nom="format_bold" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Italique" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("italic")}><Icone nom="format_italic" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Souligné" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("underline")}><Icone nom="format_underlined" className="text-lg" /></button>
                <span className="mx-1 h-5 w-px bg-outline-variant" aria-hidden="true" />
                <button type="button" className={OUTIL} title="Aligner à gauche" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("justifyLeft")}><Icone nom="format_align_left" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Centrer" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("justifyCenter")}><Icone nom="format_align_center" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Aligner à droite" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("justifyRight")}><Icone nom="format_align_right" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Justifier" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("justifyFull")}>Justifié</button>
                <span className="mx-1 h-5 w-px bg-outline-variant" aria-hidden="true" />
                <button type="button" className={OUTIL} title="Liste à puces" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("insertUnorderedList")}><Icone nom="format_list_bulleted" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Liste numérotée" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("insertOrderedList")}>1.</button>
                <span className="mx-1 h-5 w-px bg-outline-variant" aria-hidden="true" />
                <button type="button" className={OUTIL} title="Annuler" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("undo")}><Icone nom="undo" className="text-lg" /></button>
                <button type="button" className={OUTIL} title="Rétablir" onMouseDown={(e) => e.preventDefault()} onClick={() => commande("redo")}><Icone nom="redo" className="text-lg" /></button>
              </div>
              <div
                ref={zone}
                contentEditable
                suppressContentEditableWarning
                role="textbox"
                aria-multiline="true"
                aria-label="Texte du document"
                className="min-h-56 rounded-lg border border-outline-variant bg-white p-4 font-body-md text-body-md leading-relaxed text-black focus:outline-none focus:ring-2 focus:ring-primary [&_ol]:list-decimal [&_ol]:pl-6 [&_p]:mb-3 [&_ul]:list-disc [&_ul]:pl-6"
                onInput={() => zone.current && changer({ corps: zone.current.innerHTML })}
                onPaste={(e) => {
                  e.preventDefault();
                  document.execCommand("insertText", false, e.clipboardData.getData("text/plain"));
                }}
              />
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                Placez le curseur dans le texte, puis cliquez sur une variable : elle est remplacée par l'information du dossier dans chaque document, en gras comme sur les exemplaires.
              </p>
            </div>
            <aside className="space-y-3 rounded-lg border border-hairline bg-surface-container-low p-3 lg:max-h-[34rem] lg:overflow-y-auto" aria-label="Variables">
              <div>
                <p className="font-label-lg text-label-lg font-semibold text-on-surface">Variables</p>
                <p className="font-body-sm text-body-sm text-on-surface-variant">Un clic insère la variable à l'endroit du curseur.</p>
              </div>
              {GROUPES.filter((groupe) => certificat || !groupe.titre.startsWith("Le congé")).map((groupe) => (
                <div key={groupe.titre} className="space-y-1">
                  <p className="font-label-sm text-label-sm font-bold uppercase tracking-wide text-on-surface-variant">{groupe.titre}</p>
                  <ul className="space-y-1">
                    {groupe.codes.map((cle) => donnees.champs.find((champ) => champ.code === cle)).filter((champ): champ is ChampModele => Boolean(champ)).map((champ) => (
                      <li key={champ.code}>
                        <button type="button" title={`Exemple : ${champ.exemple}`} onMouseDown={(e) => e.preventDefault()} onClick={() => inserer(champ.code)}
                          className="flex w-full items-start justify-between gap-2 rounded bg-surface-container-lowest px-2.5 py-1.5 text-left hover:bg-primary-fixed">
                          <span className="min-w-0">
                            <span className="block font-body-sm text-body-sm text-on-surface">{champ.libelle}</span>
                            <code className="block truncate font-code-num text-code-num text-on-surface-variant">{`{{${champ.code}}}`}</code>
                          </span>
                          {utilises.has(champ.code) ? <Icone nom="check_circle" className="mt-0.5 shrink-0 text-base text-primary" /> : null}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </aside>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex items-start gap-3 rounded-lg bg-surface-container-low p-3">
                <input type="checkbox" className="mt-0.5 h-4 w-4 accent-primary" checked={contenu.avec_numero} onChange={(e) => changer({ avec_numero: e.target.checked })} />
                <span>
                  <span className="block font-label-md text-label-md font-semibold text-on-surface">Numéro de courrier et date</span>
                  <span className="block font-body-sm text-body-sm text-on-surface-variant">Ajoute la ligne « N° …/MPEEP/… » et « Abidjan, le », la date étant portée par le service courrier.</span>
                </span>
              </label>
              <label className="block space-y-1.5">
                <span className="font-label-md text-label-md font-semibold text-on-surface">Titre de la liste d'ampliations</span>
                <input className={CHAMP} value={contenu.titre_ampliations} maxLength={60} onChange={(e) => changer({ titre_ampliations: e.target.value })} />
              </label>
            </div>
            <label className="block space-y-1.5">
              <span className="font-label-md text-label-md font-semibold text-on-surface">Ampliations <span className="font-normal text-on-surface-variant">— une par ligne ; « (e) » s'accorde au sexe de l'agent</span></span>
              <textarea className="w-full rounded border border-outline-variant bg-surface-container-lowest px-3 py-2 font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary" rows={4} value={contenu.ampliations.join("\n")} onChange={(e) => changer({ ampliations: e.target.value.split("\n") })} />
            </label>
          </div>

          {onglet === "apercu" ? (
            <div className="space-y-2">
              <p className="font-body-sm text-body-sm text-on-surface-variant">Aperçu avec un agent fictif ; chaque document prendra les informations de l'agent concerné.</p>
              <FeuilleRedigee modele={{ ...contenu, ampliations: contenu.ampliations.filter((ligne) => ligne.trim()) }} entree={entree} impression={false} mise={certificat ? MISE_EN_PAGE_COURANTE : undefined} />
            </div>
          ) : null}
        </div>
      )}
    </Modale>
  );
}
