import { positionAffichee } from "../ui/situation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { ApiError, api } from "../api/client";
import type { Dossier, EntiteTutelle } from "../api/types";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../ui/Modale";
import { SelectEmploi, SelectGrade, useNomenclature } from "../ui/Nomenclature";
import { Icone } from "../ui/Icone";
import { Select } from "../ui/Select";

const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

export function SituationModal({ agent, onClose }: { agent: Dossier; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [formulaire, setFormulaire] = useState(agent.situation_saisie);
  const annuaire = useQuery({ queryKey: ["structures"], queryFn: () => api<{ structures: EntiteTutelle[] }>("/api/v1/structures/") });
  const nomenclature = useNomenclature();
  const structures = annuaire.data?.structures ?? [];
  const rattachement = useMemo(
    () => resoudreRattachement(structures, formulaire.service, formulaire.sous_direction, formulaire.direction),
    [structures, formulaire.service, formulaire.sous_direction, formulaire.direction],
  );
  const enregistrer = useMutation({
    mutationFn: (saisie: Dossier["situation_saisie"]) =>
      api<Dossier>(`/api/v1/agents/${encodeURIComponent(agent.matricule)}/`, {
        method: "PATCH",
        body: JSON.stringify(saisie),
      }),
    onSuccess: (dossier) => {
      queryClient.setQueryData(["agent", agent.matricule], dossier);
      queryClient.invalidateQueries({ queryKey: ["agents"] });
      onClose();
    },
  });
  function champ(cle: keyof Dossier["situation_saisie"], valeur: string) {
    setFormulaire((actuel) => ({ ...actuel, [cle]: valeur }));
  }
  function ecrireRattachement(suivant: Chemin) {
    setFormulaire((actuel) => ({
      ...actuel,
      direction: suivant.direction || suivant.structure,
      sous_direction: suivant.sous_direction,
      service: suivant.service,
    }));
  }

  const anneeConnue = /^\d{4}$/.test(agent.situation_saisie.prise_service) ? agent.situation_saisie.prise_service : "";
  const dateFonctionPublique = /^\d{4}-\d{2}-\d{2}$/.test(formulaire.prise_service) ? formulaire.prise_service : "";
  const erreur = enregistrer.error instanceof ApiError ? enregistrer.error.message : enregistrer.isError ? "L'enregistrement n'a pas abouti." : "";

  return (
    <Modale
      titre="Modifier la situation administrative"
      sousTitre={`${agent.nom_complet} · matricule ${agent.matricule}`}
      icone="badge"
      taille="xl"
      onClose={onClose}
      onSubmit={() => enregistrer.mutate(formulaire)}
      enCours={enregistrer.isPending}
      erreur={erreur || (annuaire.isError ? "La liste des structures n'a pas pu être chargée." : undefined)}
      pied={
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="submit" className={BOUTON_PRIMAIRE} disabled={enregistrer.isPending}>
            {enregistrer.isPending ? <Icone nom="progress_activity" className="text-lg motion-spin" /> : null}
            {enregistrer.isPending ? "Enregistrement…" : "Enregistrer"}
          </button>
        </>
      }
    >
        <div className="mt-1 grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-4">
          <label className="block">
            <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Matricule</span>
            <input className={`${CHAMP} text-on-surface-variant`} value={agent.matricule} readOnly />
          </label>
          {annuaire.isError ? (
            <>
              <Saisie libelle="Structure" valeur={agent.structure} onChange={() => undefined} />
              <Saisie libelle="Direction" valeur={formulaire.direction} onChange={(valeur) => champ("direction", valeur)} />
              <Saisie libelle="Sous-Direction" valeur={formulaire.sous_direction} onChange={(valeur) => champ("sous_direction", valeur)} />
              <Saisie libelle="Service" valeur={formulaire.service} onChange={(valeur) => champ("service", valeur)} />
            </>
          ) : (
            <Rattachement
              structures={structures}
              choix={rattachement}
              enChargement={annuaire.isPending}
              onStructure={(nom) => ecrireRattachement({ structure: nom, direction: "", sous_direction: "", service: "" })}
              onDirection={(nom) => ecrireRattachement({ structure: rattachement.structure, direction: nom, sous_direction: "", service: "" })}
              onSousDirection={(nom) => ecrireRattachement({ structure: rattachement.structure, direction: rattachement.direction, sous_direction: nom, service: "" })}
              onService={(nom) => ecrireRattachement({ ...rattachement, service: nom })}
            />
          )}
          <Saisie libelle="Lieu de Travail" valeur={formulaire.localisation} onChange={(valeur) => champ("localisation", valeur)} />
          <label className="block">
            <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Emploi</span>
            <SelectEmploi
              className={CHAMP}
              valeur={formulaire.emploi}
              emplois={nomenclature.data?.emplois ?? []}
              onChange={(libelle, gradeChoisi) => {
                const categorie = nomenclature.data?.grades.find((item) => item.code === gradeChoisi)?.categorie;
                setFormulaire((actuel) => ({
                  ...actuel,
                  emploi: libelle,
                  grade: gradeChoisi || actuel.grade,
                  categorie: categorie || actuel.categorie,
                }));
              }}
            />
          </label>
          <Saisie libelle="Type d'agent" valeur={formulaire.type_agent} onChange={(valeur) => champ("type_agent", valeur)} />
          <Saisie libelle="Mode Recrutement" valeur={formulaire.mode_recrutement} onChange={(valeur) => champ("mode_recrutement", valeur)} />
          <label className="block">
            <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Catégorie</span>
            <Select className={CHAMP} value={formulaire.categorie} onChange={(event) => champ("categorie", event.target.value)}>
              {formulaire.categorie && !["A", "B", "C", "D"].includes(formulaire.categorie) ? <option value={formulaire.categorie}>{formulaire.categorie}</option> : null}
              {["A", "B", "C", "D"].map((lettre) => (
                <option key={lettre} value={lettre}>Catégorie {lettre}</option>
              ))}
            </Select>
          </label>
          <label className="block">
            <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Grade</span>
            <SelectGrade
              className={CHAMP}
              valeur={formulaire.grade}
              grades={nomenclature.data?.grades ?? []}
              onChange={(code, categorie) => setFormulaire((actuel) => ({ ...actuel, grade: code, categorie: categorie || actuel.categorie }))}
            />
          </label>
          <label className="block">
            <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Date de première prise de service (Fonction Publique)</span>
            <input
              type="date"
              className={CHAMP}
              value={dateFonctionPublique}
              onChange={(event) => champ("prise_service", event.target.value || anneeConnue)}
            />
            {anneeConnue && !dateFonctionPublique ? <span className="block mt-1 font-label-sm text-label-sm text-on-surface-variant">Année enregistrée : {anneeConnue}. Choisissez le jour pour la préciser.</span> : null}
          </label>
          <DateSaisie libelle="Date de prise de service dans le ministère" valeur={formulaire.prise_service_ministere} onChange={(valeur) => champ("prise_service_ministere", valeur)} />
          <DateSaisie libelle="Date de prise de service dans l'emploi" valeur={formulaire.prise_service_emploi} onChange={(valeur) => champ("prise_service_emploi", valeur)} />
          <Saisie libelle="Fonction" valeur={formulaire.fonction} onChange={(valeur) => champ("fonction", valeur)} />
          <DateSaisie libelle="Date de prise de service dans la fonction" valeur={formulaire.prise_service_fonction} onChange={(valeur) => champ("prise_service_fonction", valeur)} />
          <div className="block">
            <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Position</span>
            <p aria-readonly="true" className="flex min-h-10 items-center rounded border border-outline-variant bg-surface-container px-3 font-body-md text-body-md text-on-surface-variant">
              {positionAffichee(agent).position}{positionAffichee(agent).detail ? ` · ${positionAffichee(agent).detail}` : ""}
            </p>
            <span className="block mt-1 font-label-sm text-label-sm text-on-surface-variant">Automatique : elle suit les dates du jour (détachement, disponibilité, formation, congés).</span>
          </div>
        </div>
    </Modale>
  );
}

function Saisie({ libelle, valeur, onChange }: { libelle: string; valeur: string; onChange: (valeur: string) => void }) {
  return (
    <label className="block">
      <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">{libelle}</span>
      <input className={CHAMP} value={valeur} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

function DateSaisie({ libelle, valeur, onChange }: { libelle: string; valeur: string; onChange: (valeur: string) => void }) {
  return (
    <label className="block">
      <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">{libelle}</span>
      <input type="date" className={CHAMP} value={valeur} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

const VIDE = "__vide__";

type Chemin = { structure: string; direction: string; sous_direction: string; service: string };

function Rattachement({
  structures, choix, enChargement, onStructure, onDirection, onSousDirection, onService,
}: {
  structures: EntiteTutelle[];
  choix: Chemin;
  enChargement: boolean;
  onStructure: (nom: string) => void;
  onDirection: (nom: string) => void;
  onSousDirection: (nom: string) => void;
  onService: (nom: string) => void;
}) {
  const ancre = ancreDe(structures);
  const structureItem = choisirNom(structures, choix.structure);
  const directionItem = choisirNom(structures, choix.direction, structureItem) ?? (structureItem ? undefined : choisirNom(structures, choix.direction));
  const sousItem = choisirNom(structures, choix.sous_direction, directionItem);
  const optionsDirection = structureItem
    ? directionsDe(structures, structureItem)
    : enfantsDe(structures, ancre).flatMap((parent) => directionsDe(structures, parent));
  return (
    <>
      <ListeLiee libelle="Structure" valeur={choix.structure} options={enfantsDe(structures, ancre)} vide="Choisir" disabled={enChargement} onChange={onStructure} aide="Elle détermine la direction, puis la sous-direction et le service." />
      <ListeLiee libelle="Direction" valeur={choix.direction} options={optionsDirection} vide="Choisir" disabled={enChargement} onChange={onDirection} />
      <ListeLiee libelle="Sous-Direction" valeur={choix.sous_direction} options={sousDirectionsDe(structures, directionItem)} vide="Aucune" disabled={enChargement || !directionItem} onChange={onSousDirection} />
      <ListeLiee libelle="Service" valeur={choix.service} options={servicesDe(structures, sousItem, directionItem)} vide="Aucun" disabled={enChargement || !directionItem} onChange={onService} />
    </>
  );
}

function ListeLiee({
  libelle, valeur, options, vide, disabled, onChange, aide,
}: {
  libelle: string;
  valeur: string;
  options: EntiteTutelle[];
  vide: string;
  disabled?: boolean;
  onChange: (valeur: string) => void;
  aide?: string;
}) {
  const noms = options.map((item) => item.nom);
  const choix = valeur && !noms.some((nom) => cleNom(nom) === cleNom(valeur)) ? [valeur, ...noms] : noms;
  return (
    <label className="block">
      <span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">{libelle}</span>
      <Select recherche className={`${CHAMP} disabled:opacity-60`} value={valeur || VIDE} disabled={disabled} onChange={(event) => onChange(event.target.value === VIDE ? "" : event.target.value)}>
        <option value={VIDE}>{vide}</option>
        {choix.map((nom) => <option key={nom} value={nom}>{nom}</option>)}
      </Select>
      {aide ? <span className="block mt-1 font-label-sm text-label-sm text-on-surface-variant">{aide}</span> : null}
    </label>
  );
}

function cleNom(valeur: string): string {
  return valeur.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("fr").replace(/[()]/g, " ").replace(/\s+/g, " ").trim();
}

function enfantsDe(structures: EntiteTutelle[], parent: string): EntiteTutelle[] {
  return structures.filter((item) => (item.parent || "") === parent).sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
}

function ancreDe(structures: EntiteTutelle[]): string {
  const racines = structures.filter((item) => !item.parent);
  if (racines.length === 1) return racines[0].code;
  const ministeres = structures.filter((item) => item.niveau === "ministere");
  return ministeres.length === 1 ? ministeres[0].code : "";
}

function candidats(structures: EntiteTutelle[], nom: string): EntiteTutelle[] {
  const cle = cleNom(nom);
  if (!cle) return [];
  return structures.filter((item) => cleNom(item.nom) === cle);
}

function sousAncetre(structures: EntiteTutelle[], item: EntiteTutelle, ancetre: string): boolean {
  const parCode = new Map(structures.map((entite) => [entite.code, entite]));
  const vus = new Set<string>();
  let courant: EntiteTutelle | undefined = item;
  while (courant && !vus.has(courant.code)) {
    vus.add(courant.code);
    if (courant.parent === ancetre) return true;
    courant = courant.parent ? parCode.get(courant.parent) : undefined;
  }
  return false;
}

/** Le nom n'est pas unique : on retient la structure qui descend du choix déjà fait, jamais un homonyme d'une autre branche. */
function choisirNom(structures: EntiteTutelle[], nom: string, parent?: EntiteTutelle): EntiteTutelle | undefined {
  const liste = candidats(structures, nom);
  if (parent) return liste.find((item) => item.code !== parent.code && (item.parent === parent.code || sousAncetre(structures, item, parent.code)));
  return liste.length === 1 ? liste[0] : undefined;
}

function directionsDe(structures: EntiteTutelle[], parent: EntiteTutelle | undefined): EntiteTutelle[] {
  if (!parent) return [];
  const enfants = enfantsDe(structures, parent.code);
  const directions = enfants.filter((item) => item.niveau !== "service" && item.niveau !== "sous-direction");
  return directions.length > 0 ? directions : enfants;
}

function sousDirectionsDe(structures: EntiteTutelle[], parent: EntiteTutelle | undefined): EntiteTutelle[] {
  if (!parent) return [];
  const enfants = enfantsDe(structures, parent.code);
  const sous = enfants.filter((item) => item.niveau === "sous-direction");
  return sous.length > 0 ? sous : enfants.filter((item) => item.niveau !== "service" && item.niveau !== "direction-centrale");
}

function servicesDe(structures: EntiteTutelle[], sous: EntiteTutelle | undefined, direction: EntiteTutelle | undefined): EntiteTutelle[] {
  if (sous) return enfantsDe(structures, sous.code);
  if (!direction) return [];
  return enfantsDe(structures, direction.code).filter((item) => item.niveau === "service");
}

function parmi(options: EntiteTutelle[], nom: string): EntiteTutelle | undefined {
  const cle = cleNom(nom);
  return cle ? options.find((item) => cleNom(item.nom) === cle) : undefined;
}

/** Du haut vers le bas : la structure retient la direction, qui retient la sous-direction, qui retient le service. Un homonyme d'une autre branche est ignoré. */
function resoudreRattachement(structures: EntiteTutelle[], service: string, sous: string, direction: string): Chemin {
  if (structures.length === 0) return { structure: "", direction, sous_direction: sous, service };
  const racines = enfantsDe(structures, ancreDe(structures));
  const structureDirecte = parmi(racines, direction);
  const directionsPossibles = racines.flatMap((parent) => directionsDe(structures, parent).filter((item) => cleNom(item.nom) === cleNom(direction)).map((item) => ({ parent, item })));
  let structureItem = structureDirecte;
  let directionItem: EntiteTutelle | undefined;
  if (directionsPossibles.length === 1) {
    structureItem = directionsPossibles[0].parent;
    directionItem = directionsPossibles[0].item;
  } else if (directionsPossibles.length > 1) {
    const retenue = directionsPossibles.find(({ item }) => parmi(sousDirectionsDe(structures, item), sous));
    if (retenue) {
      structureItem = retenue.parent;
      directionItem = retenue.item;
    }
  }
  const sousItem = parmi(sousDirectionsDe(structures, directionItem), sous);
  const serviceItem = parmi(servicesDe(structures, sousItem, directionItem), service);
  return {
    structure: structureItem?.nom ?? "",
    direction: directionItem?.nom ?? "",
    sous_direction: sousItem?.nom ?? "",
    service: serviceItem?.nom ?? "",
  };
}
