import { useState, type ReactNode } from "react";
import { dateCourte } from "../../ui/format";
import { usePerimetre, type Personne, type Service } from "./SelecteurPersonnes";

/**
 * Le bordereau d'imputation : la même feuille que le bordereau de transmission d'e-DIEM. Les libellés sont d'imprimerie ;
 * tout ce qui est rempli (valeurs, croix dans les cases, observations) est écrit au stylo bleu (voir `.bordereau` dans app.css).
 */

export type CaseInstruction = { cle: string; libelle: string };
export type ColonnesInstructions = CaseInstruction[][];

/** Un dossier est un courrier reçu ou une tâche confiée sans courrier : même feuille, point de départ différent. */
export type NatureDossier = "courrier" | "tache";

/** Ce que dit le bordereau d'un dossier (calculé côté serveur, comme pour le PDF). */
export type ContenuFiche = {
  nature: NatureDossier;
  /** Pour une tâche, ce qu'il y a à faire (sa ligne sur la feuille). */
  a_faire: string;
  decideur: string;
  services: { nom: string; coche: boolean }[];
  collaborateurs: { nom: string; fonction: string }[];
  instructions: { cle: string; libelle: string; coche: boolean }[][];
  observations: string;
};

export type DonneesBordereau = {
  reference: string;
  objet: string;
  provenance: string;
  reference_courrier: string;
  date_courrier: string | null;
  recu_le: string;
  delai: string | null;
  responsable_suivi: { nom_complet: string } | null;
  responsable_execution: { nom_complet: string } | null;
  piece_nom: string;
  confidentiel?: boolean;
  fiche: ContenuFiche;
};

/** « N° » est déjà imprimé sur la feuille : une référence saisie avec ou sans ce préfixe s'écrit pareil. */
export const sansNumero = (reference: string) => reference.replace(/^\s*N°\s*/i, "").trim();

export function EnTeteBordereau({ nature = "courrier", confidentiel = false, onConfidentiel }: { nature?: NatureDossier; confidentiel?: boolean; onConfidentiel?: (valeur: boolean) => void }) {
  return (
    <>
      <header className="bd-tete">
        <div>
          <p>Ministère du Portefeuille de l'État</p>
          <p>et des Entreprises Publiques</p>
          <p>-------------</p>
          <p>Direction des Ressources Humaines</p>
          <p>-------------</p>
        </div>
        <div className="bd-tete-droite">
          <p>République de Côte d'Ivoire</p>
          <p>Union – Discipline – Travail</p>
          <p>----------</p>
        </div>
      </header>
      <h3 className="bd-titre">{nature === "tache" ? "BORDEREAU D'IMPUTATION D'UNE TÂCHE" : "BORDEREAU D'IMPUTATION DU COURRIER"}</h3>
      {onConfidentiel ? (
        <label className="bd-case bd-case-rouge mb-3">
          <input type="checkbox" checked={confidentiel} onChange={(event) => onConfidentiel(event.target.checked)} />
          <span>Confidentiel</span>
        </label>
      ) : confidentiel ? (
        <p className="mb-3 rounded border-2 border-red-600 py-1 text-center font-extrabold tracking-widest text-red-600">CONFIDENTIEL</p>
      ) : null}
    </>
  );
}

/** Une case carrée : la croix est écrite au stylo bleu quand elle est cochée. Sans `onChange`, elle est en lecture seule. */
export function Case({ libelle, cochee, onChange, stylo = false, detail }: { libelle: string; cochee: boolean; onChange?: () => void; stylo?: boolean; detail?: string }) {
  return (
    <label className="bd-case">
      <input type="checkbox" checked={cochee} disabled={!onChange} onChange={onChange} />
      <span className={stylo ? "bd-case-stylo" : undefined}>
        {libelle}
        {detail ? <small className="block text-[0.7rem] leading-tight text-neutral-500">{detail}</small> : null}
      </span>
    </label>
  );
}

/** Les douze cases « Instructions », en quatre colonnes de trois comme sur le papier. */
export function CasesInstructions({ colonnes, cochees, onChange }: { colonnes: ColonnesInstructions; cochees: string[]; onChange?: (cochees: string[]) => void }) {
  const basculer = (cle: string) => onChange?.(cochees.includes(cle) ? cochees.filter((item) => item !== cle) : [...cochees, cle]);
  return (
    <div className={`bd-cases bd-cases-4${onChange ? " bd-cases-edition" : ""}`}>
      {colonnes.map((colonne, rang) => (
        <div key={rang}>
          {colonne.map((item) => (
            <Case key={item.cle} libelle={item.libelle} cochee={cochees.includes(item.cle)} onChange={onChange ? () => basculer(item.cle) : undefined} />
          ))}
        </div>
      ))}
    </div>
  );
}

/**
 * Section I du bordereau en saisie : les services (les cases à cocher) et les collaborateurs de celui qui impute, rien de plus.
 * Un service reçoit le dossier par son responsable. `de` : le matricule de celui qui a décidé, vide pour soi-même.
 */
export function ChoixImputation({ de, personnes, onPersonnes, services, onServices }: {
  de: string;
  personnes: Personne[];
  onPersonnes: (valeur: Personne[]) => void;
  services: Service[];
  onServices: (valeur: Service[]) => void;
}) {
  const perimetre = usePerimetre("a", de);
  const [recherche, setRecherche] = useState("");
  const terme = recherche.trim().toLowerCase();

  if (perimetre.isPending) return <p className="bd-choix-vide">Chargement de vos collaborateurs et de vos services…</p>;
  if (perimetre.isError) return <p className="bd-choix-vide" role="alert">La liste de vos collaborateurs et de vos services n'a pas pu être chargée.</p>;
  const { collaborateurs, services: disponibles } = perimetre.data;
  if (collaborateurs.length === 0 && disponibles.length === 0) {
    return <p className="bd-choix-vide">Aucun collaborateur ni service à qui imputer : on n'impute qu'à ceux que l'on encadre.</p>;
  }
  const choisis = new Set(personnes.map((item) => item.matricule));
  const visibles = collaborateurs.filter((item) => !terme || [item.nom_complet, item.matricule, item.fonction, item.structure].some((texte) => texte.toLowerCase().includes(terme)));
  const basculerPersonne = (personne: Personne) => onPersonnes(choisis.has(personne.matricule) ? personnes.filter((item) => item.matricule !== personne.matricule) : [...personnes, personne]);
  const basculerService = (service: Service) => onServices(services.some((item) => item.id === service.id) ? services.filter((item) => item.id !== service.id) : [...services, service]);

  return (
    <div className="space-y-2">
      {disponibles.length > 0 ? (
        <div className="bd-cases bd-cases-3 bd-cases-edition" role="group" aria-label="Services">
          {disponibles.map((service) => (
            <Case key={service.id} libelle={service.nom} cochee={services.some((item) => item.id === service.id)} onChange={() => basculerService(service)} detail={`Reçu par ${service.responsables.map((item) => item.nom_complet).join(", ")}`} />
          ))}
        </div>
      ) : null}
      {collaborateurs.length > 0 ? (
        <div>
          <p className="bd-sous-titre">Collaborateurs{personnes.length ? ` (${personnes.length} choisi${personnes.length > 1 ? "s" : ""})` : ""} :</p>
          {collaborateurs.length > 8 ? (
            <input type="search" className="mb-1 w-full rounded border border-neutral-300 px-2 py-1 text-sm" placeholder="Chercher un collaborateur" aria-label="Chercher un collaborateur" value={recherche} onChange={(event) => setRecherche(event.target.value)} />
          ) : null}
          <div className="bd-cases bd-cases-2 bd-cases-edition max-h-56 overflow-auto" role="group" aria-label="Collaborateurs">
            {visibles.map((personne) => (
              <Case key={personne.matricule} libelle={personne.nom_complet} cochee={choisis.has(personne.matricule)} onChange={() => basculerPersonne(personne)} stylo />
            ))}
            {visibles.length === 0 ? <p className="bd-choix-vide">Personne ne correspond.</p> : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function Champ({ libelle, valeur }: { libelle: string; valeur: string }) {
  return (
    <p>
      <span className="bd-etiquette">{libelle}</span> <span className="bd-stylo">{valeur}</span>
    </p>
  );
}

/** Le bordereau d'un dossier, en lecture seule. Pour une tâche : « Demandé par » à la place de l'expéditeur, aucune référence de courrier. */
export function BordereauLecture({ dossier, enTete }: { dossier: DonneesBordereau; enTete?: ReactNode }) {
  const { fiche } = dossier;
  const tache = fiche.nature === "tache";
  const numero = sansNumero(dossier.reference_courrier);
  const imputee = fiche.services.length > 0 || fiche.collaborateurs.length > 0;
  const responsables = (
    <tr>
      <td><Champ libelle="Responsable du suivi :" valeur={dossier.responsable_suivi?.nom_complet ?? "—"} /></td>
      <td><Champ libelle="Responsable de l'exécution :" valeur={dossier.responsable_execution?.nom_complet ?? "—"} /></td>
    </tr>
  );
  const objet = (
    <tr>
      <td colSpan={2}>
        <p className="bd-etiquette">Objet :</p>
        <p className="bd-stylo">{dossier.objet}</p>
      </td>
    </tr>
  );
  return (
    <article className="bordereau" aria-label={tache ? "Bordereau d'imputation d'une tâche" : "Bordereau d'imputation du courrier"}>
      {enTete ?? <EnTeteBordereau nature={fiche.nature} confidentiel={dossier.confidentiel} />}
      {dossier.piece_nom ? (
        <p className="mb-3">
          <span className="bd-etiquette">{tache ? "Document joint :" : "Courrier joint :"}</span> <span className="bd-stylo">{dossier.piece_nom}</span>
        </p>
      ) : null}
      <table className="bd-id tableau-fixe">
        <tbody>
          {tache ? (
            <>
              <tr>
                <td><Champ libelle="Demandé par :" valeur={fiche.decideur || "—"} /></td>
                <td><Champ libelle="Enregistrement :" valeur={`N° ${dossier.reference}`} /></td>
              </tr>
              <tr>
                <td><Champ libelle="Confiée le :" valeur={dateCourte(dossier.recu_le)} /></td>
                <td><Champ libelle="Délai de traitement :" valeur={dateCourte(dossier.delai)} /></td>
              </tr>
              {objet}
              {fiche.a_faire.trim() ? (
                <tr>
                  <td colSpan={2}>
                    <p className="bd-etiquette">Ce qu'il y a à faire :</p>
                    <p className="bd-stylo whitespace-pre-line">{fiche.a_faire}</p>
                  </td>
                </tr>
              ) : null}
              {responsables}
            </>
          ) : (
            <>
              <tr>
                <td colSpan={2}><Champ libelle="Expéditeur :" valeur={dossier.provenance || "—"} /></td>
              </tr>
              <tr>
                <td><Champ libelle="Référence :" valeur={numero ? `N° ${numero}` : "—"} /></td>
                <td><Champ libelle="Date d'arrivée :" valeur={dateCourte(dossier.recu_le)} /></td>
              </tr>
              <tr>
                <td><Champ libelle="Date du courrier :" valeur={dateCourte(dossier.date_courrier)} /></td>
                <td><Champ libelle="Enregistrement :" valeur={`N° ${dossier.reference}`} /></td>
              </tr>
              {objet}
              <tr>
                <td><Champ libelle="Délai de traitement :" valeur={dateCourte(dossier.delai)} /></td>
                <td><Champ libelle="Imputation décidée par :" valeur={fiche.decideur || "—"} /></td>
              </tr>
              {responsables}
            </>
          )}
        </tbody>
      </table>

      <p className="bd-section">{tache ? "I. TÂCHE CONFIÉE À" : "I. IMPUTATION DU COURRIER / DRH"}</p>
      {fiche.services.length > 0 ? (
        <div className="bd-cases bd-cases-3">
          {fiche.services.map((service) => <Case key={service.nom} libelle={service.nom} cochee={service.coche} />)}
        </div>
      ) : null}
      {fiche.collaborateurs.length > 0 ? (
        <>
          <p className="bd-sous-titre">Collaborateurs :</p>
          <div className="bd-cases bd-cases-2">
            {fiche.collaborateurs.map((personne) => <Case key={personne.nom} libelle={personne.nom} cochee stylo />)}
          </div>
        </>
      ) : null}
      {!imputee ? <p className="bd-vide mb-2">{tache ? "Tâche non encore confiée." : "Dossier non encore imputé."}</p> : null}

      <p className="bd-section">II. INSTRUCTIONS</p>
      <CasesInstructions
        colonnes={fiche.instructions.map((colonne) => colonne.map(({ cle, libelle }) => ({ cle, libelle })))}
        cochees={fiche.instructions.flat().filter((item) => item.coche).map((item) => item.cle)}
      />

      <div className="bd-obs">
        <p className="bd-etiquette">Observations :</p>
        {fiche.observations.trim() ? <p className="bd-stylo whitespace-pre-line">{fiche.observations}</p> : <p className="bd-vide">Aucune observation.</p>}
      </div>
    </article>
  );
}
