import { createContext, useContext, type ReactNode } from "react";
import { Dossier } from "../../api/types";
import { positionAffichee } from "../../ui/situation";
import { Icone } from "../../ui/Icone";
import { CHAMPS_PROFIL } from "../../ui/validation";
import { Select } from "../../ui/Select";

// « Ma team » et les demandes à viser ont quitté le profil : ils sont dans Mon espace › Mon équipe.
export type OngletProfil = "profil" | "documents" | "conges" | "permissions" | "demandes" | "formation" | "besoins" | "disposition" | "evenements";

/** Onglets dont la pastille reste affichée tant que l'exigence n'est pas respectée. */
export const EXIGENCES = new Set<OngletProfil>(["profil", "documents", "besoins", "formation", "evenements"]);

export const ONGLETS: OngletProfil[] = ["profil", "documents", "conges", "permissions", "demandes", "formation", "besoins", "disposition", "evenements"];

export const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1";

const MOTS_VIDES_SIGLE = new Set(["de", "des", "du", "d", "et", "la", "le", "les", "l", "au", "aux", "en", "par", "pour", "sur", "a", "un", "une", "dans"]);

function sigle(texte: string): string {
  const mots = texte
    .split(/[\s'’-]+/)
    .map((mot) => mot.trim())
    .filter((mot) => mot && !MOTS_VIDES_SIGLE.has(mot.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "")));
  if (mots.length <= 1) return texte.trim();
  return mots.map((mot) => mot.normalize("NFD").replace(/\p{M}/gu, "").charAt(0).toUpperCase()).join("");
}

/** Un libellé trop long devient ses initiales (« Administrateur des services financiers option Finances générales » → ASF · FG). Le survol garde le texte entier. */
function libelleCourt(texte: string, limite = 32): string {
  const propre = texte.trim();
  if (propre.length <= limite) return propre;
  const parties = propre.split(/\s+option\s+/i);
  if (parties.length > 1) {
    const compose = [sigle(parties[0]), ...parties.slice(1).map(sigle)].filter(Boolean).join(" · ");
    if (compose.length <= limite) return compose;
  }
  const court = sigle(propre);
  if (court !== propre && court.length <= limite) return court;
  return `${propre.slice(0, limite - 1).trimEnd()}…`;
}

export function textePosition(agent: Parameters<typeof positionAffichee>[0]): string {
  const poste = positionAffichee(agent);
  return poste.detail ? `${poste.position} · ${poste.detail}` : poste.position;
}

export function Mention({ libelle, valeur, classe = "bg-surface-container-low text-on-surface-variant" }: { libelle: string; valeur: string; classe?: string }) {
  const visible = libelleCourt(valeur);
  return (
    <span className={`max-w-full px-2.5 py-1 rounded font-label-sm ${classe}`} title={visible === valeur ? undefined : `${libelle} : ${valeur}`}>
      {libelle} : {visible}
    </span>
  );
}

export const CARD = "bg-surface-container-lowest rounded-xl border border-hairline p-6";

export type Brouillon = Record<string, string>;

export const EditionContexte = createContext<{ edition: boolean; brouillon: Brouillon; maj: (cle: string, valeur: string) => void; exigees: Set<string> }>({
  edition: false, brouillon: {}, maj: () => undefined, exigees: new Set(),
});

/**
 * Renseignements que l'agent doit toujours fournir sur son profil : état civil, coordonnées, personne à contacter.
 * Ce qui dépend d'une situation (date du mariage et conjoint si marié, nom de jeune fille…) n'est jamais compté ni exigé,
 * pas plus que le téléphone secondaire ou la pièce d'identité (versée à part).
 */
export function informationsExigees(agent: Dossier): { exigees: Set<string>; absentes: number } {
  const ec = agent.etat_civil;
  const valeurs: Record<string, string | undefined> = {
    nom: ec.nom, prenoms: ec.prenoms, sexe: ec.sexe_code, date_naissance: ec.date_naissance, lieu_naissance: ec.lieu_naissance,
    statut_matrimonial: ec.statut_matrimonial_code, adresse_residence: ec.adresse_residence, ville: ec.ville, telephone: ec.telephone,
    courriel: ec.courriel, contact_urgence_nom: ec.contact_urgence_nom, contact_urgence_telephone: ec.contact_urgence_telephone,
  };
  const cles = Object.keys(valeurs);
  return { exigees: new Set(cles), absentes: cles.filter((cle) => !valeurs[cle]?.trim()).length };
}

export const OPTIONS_NIVEAU: [string, string][] = [["", "Non renseigné"], ["cepe", "CEPE"], ["bepc", "BEPC"], ["bac", "BAC"], ["licence", "Licence"], ["master", "Master"], ["doctorat", "Doctorat"]];

export function Champ({ label, value, nom, type = "text", options }: {
  label: string; value?: string | number | null; nom?: string; type?: "text" | "date" | "email" | "tel"; options?: [string, string][];
}) {
  const { edition, brouillon, maj, exigees } = useContext(EditionContexte);
  const requis = Boolean(nom && exigees.has(nom));
  if (edition && nom) {
    const id = `profil-${nom}`;
    const valeur = brouillon[nom] ?? "";
    const regle = CHAMPS_PROFIL[nom];
    const probleme = regle?.controle?.(valeur) ?? null;
    return (
      <div className="py-3 border-b border-hairline min-w-0">
        <label htmlFor={id} className="font-label-sm text-label-sm text-on-surface-variant block">{label}{requis ? <span className="text-error"> *</span> : null}</label>
        {options ? (
          <Select id={id} value={valeur} onChange={(e) => maj(nom, e.target.value)} className={`${CHAMP_FORM} mt-1`}>
            {options.map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
          </Select>
        ) : (
          <input id={id} type={type} value={valeur} onChange={(e) => maj(nom, e.target.value)} placeholder={regle?.placeholder}
            inputMode={type === "tel" ? "tel" : undefined} autoComplete={type === "tel" ? "tel" : type === "email" ? "email" : "off"}
            aria-invalid={probleme ? true : undefined} aria-describedby={probleme ? `${id}-erreur` : undefined}
            max={type === "date" ? new Date().toISOString().slice(0, 10) : undefined}
            className={`${CHAMP_FORM} mt-1 ${probleme ? "border-error focus:ring-error" : ""}`} />
        )}
        {probleme ? <p id={`${id}-erreur`} role="alert" className="mt-1 text-sm text-error">{probleme}</p> : null}
      </div>
    );
  }
  return (
    <div className="py-3 border-b border-hairline min-w-0">
      <dt className="font-label-sm text-label-sm text-on-surface-variant">{label}{requis ? <span className="text-error"> *</span> : null}</dt>
      <dd className="mt-1 font-body-md text-body-md text-on-surface font-semibold break-words">
        {value !== undefined && value !== null && String(value).trim() ? String(value) : <span className={requis ? "font-semibold text-error" : "font-normal text-on-surface-variant"}>Non renseigné</span>}
      </dd>
    </div>
  );
}

export const TYPES_PIECE: [string, string][] = [
  ["cni", "Carte nationale d’identité (CNI)"],
  ["passeport", "Passeport"],
  ["attestation", "Attestation d’identité"],
  ["permis", "Permis de conduire"],
  ["consulaire", "Carte consulaire"],
];

export const CHAMP_FORM = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface";

export function valeurAdmin(valeur: string): string {
  return /^\d{4}-\d{2}-\d{2}$/.test(valeur) ? dateFr(valeur) : valeur;
}

/** « (8 ans) » à la suite de la date de naissance ; vide si la date est illisible. */
export function ageDe(iso: string): string {
  const naissance = new Date(iso);
  if (Number.isNaN(naissance.getTime())) return "";
  const aujourdhui = new Date();
  let ans = aujourdhui.getFullYear() - naissance.getFullYear();
  if (aujourdhui < new Date(aujourdhui.getFullYear(), naissance.getMonth(), naissance.getDate())) ans -= 1;
  if (ans < 0) return "";
  return ans === 0 ? " (moins d’un an)" : ` (${ans} an${ans > 1 ? "s" : ""})`;
}

export function dateFr(iso?: string) {
  if (!iso) return "";
  const [annee, mois, jour] = iso.split("-");
  return annee && mois && jour ? `${jour}/${mois}/${annee}` : iso;
}

export function Bloc({ titre, icone, children }: { titre: string; icone: string; children: ReactNode }) {
  return (
    <section className={CARD}>
      <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold mb-4 flex items-center gap-2">
        <Icone nom={icone} className="text-primary text-xl" />{titre}
      </h2>
      {children}
    </section>
  );
}

/**
 * Documents obligatoires qui manquent : seulement les types que le catalogue marque « Obligatoire », tels que l'onglet Documents
 * les présente. Les pièces « selon la situation » (acte de mariage, actes des enfants) et les facultatives n'y comptent pas.
 */
export function documentsObligatoiresAbsents(agent: Dossier): number {
  return agent.catalogue_documents
    .flatMap((rubrique) => rubrique.types.filter((type) => type.obligatoire).map((type) => ({ rubrique, type })))
    .filter(({ rubrique, type }) => !agent.pieces.some((piece) => piece.categorie === rubrique.libelle && (piece.intitule === type.libelle || piece.intitule.startsWith(`${type.libelle} — `)))).length;
}

/** Acte (ou permission) que le circuit a validé : à la signature, ou délivré. */
export function acteValide(demande: Dossier["demandes"][number]): boolean {
  return demande.etape.startsWith("Validée") || demande.etape.startsWith("Clôturée : acte délivré");
}
