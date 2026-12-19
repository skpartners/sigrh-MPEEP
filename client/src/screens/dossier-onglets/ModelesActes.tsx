import {
  CadreApercu,
  type AgentDocument,
  FeuilleOfficielle,
  POINTS,
  aStructure,
  dateLongue,
  directionAgent,
  enCasseEmploi,
  dateValide,
  date,
  designation,
  enServiceA,
  fonctionSignataire,
  g,
  nomSignataire,
  nombre,
  ou,
  useSignataire,
  type Ampliation,
  type Morceau,
  type MiseEnPage,
  type Paragraphe,
  type Signataire,
} from "../../ui/DocumentOfficiel";
import { paragraphesModele, useModelesPublies, valeursChamps, type CongeChamps, type ContenuModele, type ModelesPublies } from "../../ui/ModeleRedige";

/*
 * Modèles des actes que l'agent demande (exemplaires de la DAAF). Pour en ajouter un : déposer son exemplaire dans le dossier
 * des modèles, écrire ici sa rédaction et l'inscrire dans MODELES avec le code de l'acte demandable qui le porte.
 */

export type Entree = { agent: AgentDocument; debut: string; fin: string; signataire: Signataire | null; conge?: CongeChamps };

type Modele = {
  titre: string;
  tailleTitre: number;
  avecNumero: boolean;
  mise: MiseEnPage;
  titreAmpliations?: string;
  ampliations: (feminin: boolean) => Ampliation[];
  paragraphes: (entree: Entree) => Paragraphe[];
};

/** Rédaction commune des deux attestations : « Je soussigné … atteste que … ». */
function attestation(entree: Entree, situation: (structure: string, depuis: string, feminin: boolean) => Morceau[]): Paragraphe[] {
  const { agent, signataire } = entree;
  const { civilite, feminin, nom } = designation(agent);
  // « depuis le » : la prise de service au ministère ; à défaut, la première prise de service.
  const depuis = dateValide(agent.situation_saisie.prise_service_ministere) || dateValide(agent.prise_service);
  return [
    {
      interligne: 1.725,
      apres: 1.8,
      morceaux: [
        "Je soussigné ",
        g(`${nomSignataire(signataire)},`),
        " ",
        g(fonctionSignataire(signataire)),
        " du Ministère du Portefeuille de l'Etat et des Entreprises Publiques, atteste que ",
        g(`${civilite} ${nom},`),
        " Matricule ",
        g(ou(agent.matricule)),
        ", ",
        g(ou(enCasseEmploi(agent.situation_saisie.emploi || agent.grade))),
        g(", "),
        ...situation(directionAgent(agent), depuis ? dateLongue(depuis) : POINTS, feminin),
      ],
    },
    { interligne: 1.32, apres: 0.83, morceaux: ["En foi de quoi, la présente attestation lui est délivrée pour servir et valoir ce que de droit."] },
  ];
}

// Le numéro et la date sont dans l'en-tête du Word des attestations, juste sous le bloc officiel.
const MISE_ATTESTATION: MiseEnPage = { avantNumero: 3.5, avantTitre: 3, apresTitre: 1.2, avantSignature: 6, avantAmpliations: 3.5, interligne: 1.725 };

const AMPLIATIONS_ATTESTATION = (feminin: boolean): Ampliation[] => [{ libelle: "CHRONO" }, { libelle: feminin ? "Intéressée" : "Intéressé" }, { libelle: "Dossier" }];

/** Mois entiers les plus proches entre deux dates, pour la durée d'une autorisation. */
function moisEntre(debut: string, fin: string): number {
  return Math.max(Math.round((date(fin).getTime() - date(debut).getTime()) / 86_400_000 / 30.4375), 0);
}

const MODELES: Record<string, Modele> = {
  "attestation-travail": {
    titre: "ATTESTATION DE TRAVAIL",
    tailleTitre: 1.667,
    avecNumero: true,
    mise: MISE_ATTESTATION,
    titreAmpliations: "AMPLIATIONS :",
    ampliations: AMPLIATIONS_ATTESTATION,
    paragraphes: (entree) => attestation(entree, (structure, depuis) => [`est ${enServiceA(structure)} depuis le `, g(`${depuis}.`)]),
  },
  "attestation-presence": {
    titre: "ATTESTATION DE PRESENCE",
    tailleTitre: 1.667,
    avecNumero: true,
    mise: MISE_ATTESTATION,
    titreAmpliations: "AMPLIATIONS :",
    ampliations: AMPLIATIONS_ATTESTATION,
    paragraphes: (entree) => attestation(entree, (structure, depuis, feminin) => [`est ${feminin ? "présente" : "présent"} à son poste de travail, ${aStructure(structure)}, depuis le `, g(`${depuis}.`)]),
  },
  "autorisation-horaire-allaitement": {
    titre: "AUTORISATION D'HORAIRE POUR ALLAITEMENT",
    tailleTitre: 1.333,
    avecNumero: true,
    mise: { avantNumero: 3.5, avantTitre: 6.35, apresTitre: 0.4, avantSignature: 6, avantAmpliations: 3, interligne: 1.32 },
    ampliations: (feminin) => [{ libelle: "MBPE/CAB", apres: 0.83 }, { libelle: "CHRONO", apres: 0.83 }, { libelle: "Dossier" }, { libelle: feminin ? "Intéressée" : "Intéressé" }],
    paragraphes: ({ agent, debut, fin }) => {
      const { civilite, nom } = designation(agent);
      const mois = debut && fin && fin > debut ? moisEntre(debut, fin) : 0;
      return [
        {
          morceaux: [
            "Conformément à l'article ",
            g("23.12 de la loi n° 2015-532 du 20 juillet 2015 "),
            "portant code du ",
            g("travail"),
            `, il est accordé à ${civilite.toLowerCase()} `,
            g(`${nom}, Matricule ${ou(agent.matricule)},`),
            " ",
            g(ou(enCasseEmploi(agent.situation_saisie.emploi || agent.grade))),
            `, ${enServiceA(directionAgent(agent))}, un temps de repos pour allaitement d'une (01) heure par jour sur une durée de ${mois > 0 ? nombre(mois) : POINTS} mois.`,
          ],
        },
        { morceaux: ["Par conséquent, les horaires de service de l'intéressée s'établissent comme suit :"] },
        { interligne: 1.3, apres: 0.67, morceaux: ["Début du service : 07h30 mn."] },
        { interligne: 1.3, apres: 0.67, morceaux: ["Fin de service : 15h30 mn."] },
        {
          apres: 1.17,
          morceaux: [`La présente autorisation prend effet à compter du ${debut ? dateLongue(debut) : POINTS} et prendra fin le ${fin ? dateLongue(fin) : POINTS}.`],
        },
      ];
    },
  },
};

/** Vrai quand un modèle de document est rattaché à cet acte demandable : celui du système, ou un modèle rédigé puis publié. */
export function aModeleActe(code: string, publies: ModelesPublies = {}): boolean {
  return code in MODELES || code in publies;
}

/** Vrai quand le système fournit un modèle d'origine pour cet acte (le rédacteur de modèles s'en inspire). */
export function aModeleDOrigine(code: string): boolean {
  return code in MODELES || code.startsWith("certificat-cessation-");
}

/** Texte de départ du rédacteur de modèles : la rédaction d'origine, avec des champs à la place des informations du dossier. */
export function departModele(code: string): ContenuModele | null {
  return DEPARTS[code] ?? null;
}

const CORPS_ATTESTATION = (suite: string) =>
  `<p style="text-align:justify">Je soussigné {{signataire}}, {{fonction_signataire}} du Ministère du Portefeuille de l'Etat et des Entreprises Publiques, atteste que {{civilite}} {{nom}}, Matricule {{matricule}}, {{emploi}}, ${suite}</p>` +
  `<p style="text-align:justify">En foi de quoi, la présente attestation lui est délivrée pour servir et valoir ce que de droit.</p>`;
const AMPLIATIONS_DEPART = ["CHRONO", "Intéressé(e)", "Dossier"];
// Certificats de cessation de service : une rédaction d'origine par variante, reprise des exemplaires de la DAAF.
const CERTIFICAT = (corps: string): ContenuModele => ({
  titre: "CERTIFICAT DE CESSATION DE SERVICE",
  taille_titre: 1.333,
  avec_numero: true,
  titre_ampliations: "AMPLIATIONS",
  ampliations: ["Chrono", "Dossier", "Intéressé(e)"],
  corps: `${corps}<p style="text-align:justify">En foi de quoi, le présent certificat est établi pour servir et valoir ce que de droit.</p>`,
});
const IDENTITE_CERTIFICAT = "<strong>{{civilite}} {{nom}}, matricule {{matricule}}, {{emploi}},</strong> {{en_service_a}}, ";
const REPRISE_CERTIFICAT = `<p style="text-align:justify">A l'issue de son congé, {{l_interesse}} reprendra le service à son poste habituel, <strong>le {{reprise}}</strong>, à {{heure_reprise}}.</p>`;
const DEPARTS: Record<string, ContenuModele> = {
  "certificat-cessation-annuel": CERTIFICAT(
    `<p style="text-align:justify">${IDENTITE_CERTIFICAT}est bénéficiaire d'un <strong>congé de {{jours}} jours</strong> au titre de l'année <strong>{{exercice}},</strong> allant <strong>du {{du}} au {{dernier_jour}} inclus</strong>.</p>${REPRISE_CERTIFICAT}`,
  ),
  "certificat-cessation-tranche": CERTIFICAT(
    `<p style="text-align:justify">${IDENTITE_CERTIFICAT}bénéficiaire de la {{tranche}} tranche de son <strong>congé annuel de {{jours}} jours</strong> au titre <strong>{{exercice}},</strong> {{a_cesse}} le service le <strong>{{cessation}}, à {{heure_cessation}}</strong>.</p>${REPRISE_CERTIFICAT}`,
  ),
  "certificat-cessation-maternite": CERTIFICAT(
    `<p style="text-align:justify">Le {{fonction_signataire}} soussigné, certifie que <strong>{{civilite}} {{nom}}</strong>, Matricule {{matricule}}, {{emploi}}, {{en_service_a}}, bénéficiaire d'un congé de maternité de {{semaines}} semaines, {{a_cesse}} le service <strong>le {{cessation}}</strong>.</p>` +
      `<p style="text-align:justify">A l'issue de son congé, {{l_interesse}} reprendra le service à son poste <strong>le {{reprise}} à 7h30</strong>.</p>`,
  ),
  "certificat-cessation-paternite": CERTIFICAT(
    `<p style="text-align:justify">Le {{fonction_signataire}} soussigné, certifie que <strong>{{civilite}} {{nom}}</strong>, <strong>matricule {{matricule}}, {{emploi}},</strong> {{en_service_a}}, est bénéficiaire d'un <strong>congé de paternité de {{jours_lettres}} jours</strong>, allant du <strong>{{du}} au {{dernier_jour}}</strong> inclus.</p>${REPRISE_CERTIFICAT}`,
  ),
  "certificat-cessation-autre": CERTIFICAT(
    `<p style="text-align:justify">${IDENTITE_CERTIFICAT}est bénéficiaire d'un <strong>{{conge}}</strong> <strong>de {{jours}} jours</strong>, allant <strong>du {{du}} au {{dernier_jour}} inclus</strong>.</p>${REPRISE_CERTIFICAT}`,
  ),
  "attestation-travail": { titre: "ATTESTATION DE TRAVAIL", taille_titre: 1.667, avec_numero: true, titre_ampliations: "AMPLIATIONS :", ampliations: AMPLIATIONS_DEPART, corps: CORPS_ATTESTATION("est {{en_service_a}} depuis le {{depuis}}.") },
  "attestation-presence": { titre: "ATTESTATION DE PRESENCE", taille_titre: 1.667, avec_numero: true, titre_ampliations: "AMPLIATIONS :", ampliations: AMPLIATIONS_DEPART, corps: CORPS_ATTESTATION("est {{present}} à son poste de travail, {{a_la_direction}}, depuis le {{depuis}}.") },
  "autorisation-horaire-allaitement": {
    titre: "AUTORISATION D'HORAIRE POUR ALLAITEMENT",
    taille_titre: 1.333,
    avec_numero: true,
    titre_ampliations: "AMPLIATIONS",
    ampliations: ["MBPE/CAB", "CHRONO", "Dossier", "Intéressé(e)"],
    corps:
      `<p style="text-align:justify">Conformément à l'article <strong>23.12 de la loi n° 2015-532 du 20 juillet 2015</strong> portant code du <strong>travail</strong>, il est accordé à {{civilite}} {{nom}}, Matricule {{matricule}}, {{emploi}}, {{en_service_a}}, un temps de repos pour allaitement d'une (01) heure par jour sur une durée de {{duree_mois}} mois.</p>` +
      `<p style="text-align:justify">Par conséquent, les horaires de service de l'intéressée s'établissent comme suit :</p>` +
      `<p>Début du service : 07h30 mn.</p><p>Fin de service : 15h30 mn.</p>` +
      `<p style="text-align:justify">La présente autorisation prend effet à compter du {{debut}} et prendra fin le {{fin}}.</p>`,
  },
};

/** Feuille d'un modèle rédigé et publié, remplie d'après le dossier. */
export function FeuilleRedigee({ modele, entree, impression, mise = MISE_ATTESTATION }: { modele: ContenuModele; entree: Entree; impression: boolean; mise?: MiseEnPage }) {
  return (
    <FeuilleOfficielle
      titre={modele.titre}
      tailleTitre={modele.taille_titre}
      avecNumero={modele.avec_numero}
      impression={impression}
      mise={mise}
      titreAmpliations={modele.titre_ampliations}
      paragraphes={paragraphesModele(modele.corps, valeursChamps(entree))}
      ampliations={modele.ampliations.map((libelle) => ({ libelle: libelle.replace("(e)", entree.agent.etat_civil.sexe_code === "F" ? "e" : "") }))}
    />
  );
}

/** Feuille du document que délivre l'acte, à l'écran ou pour le papier. */
export function FeuilleActe({ agent, code, debut = "", fin = "", impression = false }: { agent: AgentDocument; code: string; debut?: string; fin?: string; impression?: boolean }) {
  const signataire = useSignataire();
  const publie = useModelesPublies()[code];
  // Le modèle publié fait foi : il remplace celui du système pour les demandes de cet acte.
  if (publie) return <FeuilleRedigee modele={publie} entree={{ agent, debut, fin, signataire }} impression={impression} />;
  const modele = MODELES[code];
  if (!modele) return null;
  return (
    <FeuilleOfficielle
      titre={modele.titre}
      tailleTitre={modele.tailleTitre}
      avecNumero={modele.avecNumero}
      impression={impression}
      mise={modele.mise}
      titreAmpliations={modele.titreAmpliations}
      paragraphes={modele.paragraphes({ agent, debut, fin, signataire })}
      ampliations={modele.ampliations(agent.etat_civil.sexe_code === "F")}
    />
  );
}

/** Aperçu du document que délivrera l'acte demandé, rempli d'après le dossier et la saisie. */
export function ApercuActe({ agent, code, debut = "", fin = "" }: { agent: AgentDocument; code: string; debut?: string; fin?: string }) {
  const publie = useModelesPublies()[code];
  const modele = MODELES[code];
  const titre = publie?.titre ?? modele?.titre;
  if (!titre) return null;
  return (
    <CadreApercu id="titre-apercu-acte" titre={titre.charAt(0) + titre.slice(1).toLowerCase()}>
      <FeuilleActe agent={agent} code={code} debut={debut} fin={fin} />
    </CadreApercu>
  );
}

/** Texte du corps d'un acte, paragraphe par paragraphe : sert à contrôler la rédaction contre les exemplaires. */
export function corpsActe(code: string, entree: Entree): string[] {
  const modele = MODELES[code];
  return modele ? modele.paragraphes(entree).map((paragraphe) => paragraphe.morceaux.map((morceau) => (typeof morceau === "string" ? morceau : morceau.gras)).join("")) : [];
}
