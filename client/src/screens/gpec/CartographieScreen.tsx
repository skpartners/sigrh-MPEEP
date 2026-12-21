import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useRef, useState, type ReactElement } from "react";
import { ApiError, api, telecharger, type ErreurLigne } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { Modale } from "../../ui/Modale";
import { Select } from "../../ui/Select";
import { CARTE, CHAMP, LIBELLE, PageGrh, PRIMAIRE, SECOND, Section } from "../grh/ui";

type Poste = { id: number; intitule: string; emploi_id: number | null; emploi: string; titulaire: { matricule: string; nom_complet: string } | null };
type Structure = { id: number; nom: string; niveau: string; parent_id: number | null; postes: Poste[] };
type Cartographie = { structures: Structure[]; emplois: { id: number; libelle: string }[] };
type Vue = "tableau" | "organigramme";
type Edition = { structure: Structure; poste: Poste | null };

const CLE = ["cartographie"];
const BADGE_OCCUPE = "inline-flex items-center gap-1 rounded-full bg-primary-fixed px-2 py-0.5 font-label-sm text-label-sm font-semibold text-primary";
const BADGE_VACANT = "inline-flex items-center gap-1 rounded-full bg-secondary-fixed px-2 py-0.5 font-label-sm text-label-sm font-semibold text-secondary";

/** Cartographie des postes de travail par structure : l'emploi attendu et l'agent qui occupe chaque poste. */
export function CartographieScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const requete = useQuery({ queryKey: CLE, queryFn: () => api<Cartographie>("/api/v1/cartographie/") });
  const fichierRef = useRef<HTMLInputElement>(null);
  const [vue, setVue] = useState<Vue>("tableau");
  const [recherche, setRecherche] = useState("");
  const [edition, setEdition] = useState<Edition | null>(null);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState("");
  const [lignesErreur, setLignesErreur] = useState<ErreurLigne[]>([]);
  const donnees = requete.data;

  const totaux = useMemo(() => {
    const postes = (donnees?.structures ?? []).flatMap((structure) => structure.postes);
    const occupes = postes.filter((poste) => poste.titulaire).length;
    return { structures: donnees?.structures.length ?? 0, postes: postes.length, occupes, vacants: postes.length - occupes };
  }, [donnees]);

  const visibles = useMemo(() => {
    const texte = recherche.trim().toLowerCase();
    const structures = donnees?.structures ?? [];
    if (!texte) return structures;
    return structures
      .map((structure) => (structure.nom.toLowerCase().includes(texte)
        ? structure
        : { ...structure, postes: structure.postes.filter((poste) => `${poste.intitule} ${poste.emploi} ${poste.titulaire?.nom_complet ?? ""} ${poste.titulaire?.matricule ?? ""}`.toLowerCase().includes(texte)) }))
      .filter((structure) => structure.postes.length > 0 || structure.nom.toLowerCase().includes(texte));
  }, [donnees, recherche]);

  async function charger(fichier: File) {
    setChargement(true);
    setErreur("");
    setLignesErreur([]);
    try {
      const corps = new FormData();
      corps.set("fichier", fichier);
      const reponse = await api<{ creees: number; corrigees: number }>("/api/v1/cartographie/fichier/", { method: "POST", body: corps });
      feedback.toast("Postes enregistrés", `${reponse.creees} créé${reponse.creees > 1 ? "s" : ""}, ${reponse.corrigees} mis à jour.`, "success");
      await client.invalidateQueries({ queryKey: CLE });
    } catch (cause) {
      if (cause instanceof ApiError) {
        setErreur(cause.message);
        setLignesErreur(cause.erreurs);
      } else {
        setErreur("Le fichier n'a pas pu être chargé.");
      }
    } finally {
      setChargement(false);
      if (fichierRef.current) fichierRef.current.value = "";
    }
  }

  async function retirer(structure: Structure, poste: Poste) {
    if (!(await feedback.confirm(`Retirer le poste « ${poste.intitule} » de ${structure.nom} ?`, { confirmLabel: "Supprimer" }))) return;
    await feedback.run("Suppression…", async () => {
      await api(`/api/v1/cartographie/postes/${poste.id}/`, { method: "DELETE" });
      await client.invalidateQueries({ queryKey: CLE });
    }, { success: { title: "Poste retiré" }, error: "La suppression n'a pas abouti." });
  }

  const vide = donnees && totaux.postes === 0;

  return (
    <PageGrh
      rubrique="Gestion des Postes, Effectifs et Compétences"
      titre="Cartographie des postes de travail"
      chargement={requete.isLoading}
      erreur={requete.isError ? "La cartographie n'a pas pu être chargée." : undefined}
    >
      {donnees ? (
        <>
          <section aria-label="Synthèse" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Chiffre libelle="Structures" valeur={totaux.structures} />
            <Chiffre libelle="Postes de travail" valeur={totaux.postes} />
            <Chiffre libelle="Postes occupés" valeur={totaux.occupes} />
            <Chiffre libelle="Postes vacants" valeur={totaux.vacants} accent />
          </section>

          <Section titre="Postes par structure" icone="account_tree">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <div role="group" aria-label="Vue" className="inline-flex overflow-hidden rounded border border-outline-variant">
                  {([["tableau", "table_rows", "Tableau"], ["organigramme", "lan", "Organigramme"]] as const).map(([cle, icone, libelle]) => (
                    <button key={cle} type="button" aria-pressed={vue === cle} onClick={() => setVue(cle)} className={`inline-flex items-center gap-1.5 px-3 py-1.5 font-label-md text-label-md ${vue === cle ? "bg-primary text-on-primary" : "bg-surface-container-lowest text-on-surface hover:bg-surface-container-low"}`}>
                      <Icone nom={icone} className="text-lg" />{libelle}
                    </button>
                  ))}
                </div>
                <input type="search" value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Chercher une structure, un poste, un agent" aria-label="Chercher" className={`${CHAMP} !w-72`} />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input ref={fichierRef} type="file" accept=".xlsx" className="sr-only" aria-label="Classeur Excel des postes" onChange={(e) => { const fichier = e.target.files?.[0]; if (fichier) void charger(fichier); }} />
                <button type="button" className={PRIMAIRE} disabled={chargement} onClick={() => fichierRef.current?.click()}>
                  <Icone nom={chargement ? "progress_activity" : "upload_file"} className={`text-lg ${chargement ? "motion-spin" : ""}`} />Charger un fichier Excel
                </button>
                <button type="button" className={SECOND} onClick={() => void telecharger("/api/v1/cartographie/modele/", "modele-cartographie-postes.xlsx")}>
                  <Icone nom="download" className="text-lg" />Modèle Excel
                </button>
                {donnees.structures.length > 0 ? (
                  <button type="button" className={SECOND} onClick={() => setEdition({ structure: donnees.structures[0], poste: null })}>
                    <Icone nom="add" className="text-lg" />Ajouter un poste
                  </button>
                ) : null}
              </div>
            </div>
            {erreur ? <p role="alert" className="mb-3 text-sm text-error">{erreur}</p> : null}
            {lignesErreur.length > 0 ? (
              <ul className="mb-3 max-h-48 space-y-1 overflow-auto rounded-lg bg-error-container/50 px-3 py-2" aria-label="Lignes incorrectes">
                {lignesErreur.slice(0, 30).map((item) => (
                  <li key={`${item.ligne}-${item.message}`} className="font-body-sm text-body-sm text-on-error-container">{item.ligne ? `Ligne ${item.ligne} : ` : ""}{item.message}</li>
                ))}
                {lignesErreur.length > 30 ? <li className="font-body-sm text-body-sm text-on-error-container">et {lignesErreur.length - 30} autres lignes</li> : null}
              </ul>
            ) : null}

            {vide ? <p className="rounded-lg bg-surface-container-low px-4 py-6 text-center font-body-md text-body-md text-on-surface-variant">Aucun poste n'est encore cartographié. Chargez un fichier Excel ou ajoutez un poste.</p> : null}
            {visibles.length === 0 && !vide ? <p className="py-6 text-center font-body-md text-body-md text-on-surface-variant">Aucun résultat.</p> : null}
            {vue === "tableau" ? (
              <div className="space-y-3">
                {visibles.map((structure) => (
                  <BlocStructure key={structure.id} structure={structure} ouvert={Boolean(recherche.trim()) || structure.postes.length > 0 && visibles.length <= 3} onAjouter={() => setEdition({ structure, poste: null })} onModifier={(poste) => setEdition({ structure, poste })} onRetirer={(poste) => void retirer(structure, poste)} />
                ))}
              </div>
            ) : (
              <Organigramme structures={visibles} onModifier={(structure, poste) => setEdition({ structure, poste })} />
            )}
          </Section>
        </>
      ) : null}
      {edition && donnees ? <FormulaireDePoste structures={donnees.structures} emplois={donnees.emplois} edition={edition} onClose={() => setEdition(null)} /> : null}
    </PageGrh>
  );
}

function Chiffre({ libelle, valeur, accent = false }: { libelle: string; valeur: number; accent?: boolean }) {
  return (
    <div className={`${CARTE} px-4 py-3`}>
      <p className="font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">{libelle}</p>
      <p className={`font-headline-md text-headline-md font-bold ${accent ? "text-secondary" : "text-on-surface"}`}>{valeur.toLocaleString("fr-FR")}</p>
    </div>
  );
}

function Titulaire({ poste }: { poste: Poste }) {
  return poste.titulaire ? (
    <span>
      <span className="font-semibold text-on-surface">{poste.titulaire.nom_complet}</span>
      <span className="ml-2 text-on-surface-variant">{poste.titulaire.matricule}</span>
    </span>
  ) : (
    <span className={BADGE_VACANT}><Icone nom="person_off" className="text-sm" />Vacant</span>
  );
}

function BlocStructure({ structure, ouvert, onAjouter, onModifier, onRetirer }: { structure: Structure; ouvert: boolean; onAjouter: () => void; onModifier: (poste: Poste) => void; onRetirer: (poste: Poste) => void }) {
  const occupes = structure.postes.filter((poste) => poste.titulaire).length;
  return (
    <details open={ouvert} className="group rounded-lg border border-hairline bg-white">
      <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 px-4 py-3">
        <span className="flex items-center gap-2 font-label-md text-label-md font-bold text-on-surface">
          <Icone nom="chevron_right" className="text-lg transition-transform group-open:rotate-90" />
          {structure.nom}
        </span>
        <span className="flex items-center gap-2">
          <span className={BADGE_OCCUPE}>{occupes} occupé{occupes > 1 ? "s" : ""}</span>
          <span className={BADGE_VACANT}>{structure.postes.length - occupes} vacant{structure.postes.length - occupes > 1 ? "s" : ""}</span>
        </span>
      </summary>
      <div className="border-t border-hairline px-4 py-3">
        {structure.postes.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left font-body-sm text-body-sm">
              <thead>
                <tr className="text-on-surface-variant">
                  <th scope="col" className="py-1.5 pr-3 font-semibold">Poste</th>
                  <th scope="col" className="py-1.5 pr-3 font-semibold">Emploi attendu</th>
                  <th scope="col" className="py-1.5 pr-3 font-semibold">Titulaire</th>
                  <th scope="col" className="py-1.5 text-right font-semibold"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {structure.postes.map((poste) => (
                  <tr key={poste.id} className="border-t border-hairline">
                    <td className="py-2 pr-3 font-semibold text-on-surface">{poste.intitule}</td>
                    <td className="py-2 pr-3 text-on-surface-variant">{poste.emploi || "—"}</td>
                    <td className="py-2 pr-3"><Titulaire poste={poste} /></td>
                    <td className="py-2 text-right whitespace-nowrap">
                      <button type="button" className="rounded p-1 text-primary hover:bg-surface-container" aria-label={`Modifier ${poste.intitule}`} onClick={() => onModifier(poste)}><Icone nom="edit" className="text-lg" /></button>
                      <button type="button" className="rounded p-1 text-error hover:bg-error-container/50" aria-label={`Supprimer ${poste.intitule}`} onClick={() => onRetirer(poste)}><Icone nom="delete" className="text-lg" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun poste pour cette structure.</p>
        )}
        <button type="button" className={`${SECOND} mt-3`} onClick={onAjouter}><Icone nom="add" className="text-lg" />Ajouter un poste</button>
      </div>
    </details>
  );
}

/** Les structures rangées selon leur rattachement : chaque structure contient ses subdivisions et montre ses postes en pastilles. */
function Organigramme({ structures, onModifier }: { structures: Structure[]; onModifier: (structure: Structure, poste: Poste) => void }) {
  const ids = new Set(structures.map((structure) => structure.id));
  const enfants = new Map<number | null, Structure[]>();
  for (const structure of structures) {
    const parent = structure.parent_id !== null && ids.has(structure.parent_id) ? structure.parent_id : null;
    enfants.set(parent, [...(enfants.get(parent) ?? []), structure]);
  }
  const noeud = (structure: Structure): ReactElement => {
    const sous = enfants.get(structure.id) ?? [];
    return (
      <li key={structure.id} className="relative">
        <div className="rounded-lg border border-hairline bg-white p-3 shadow-sm">
          <p className="font-label-md text-label-md font-bold text-on-surface">{structure.nom}</p>
          {structure.postes.length > 0 ? (
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {structure.postes.map((poste) => (
                <li key={poste.id}>
                  <button
                    type="button"
                    onClick={() => onModifier(structure, poste)}
                    title={poste.titulaire ? `${poste.titulaire.nom_complet} (${poste.titulaire.matricule})` : "Poste vacant"}
                    className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-left font-label-sm text-label-sm ${poste.titulaire ? "border-primary/30 bg-primary-fixed text-primary" : "border-dashed border-secondary bg-white text-secondary"}`}
                  >
                    <Icone nom={poste.titulaire ? "person" : "person_off"} className="text-sm" />
                    {poste.intitule}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        {sous.length > 0 ? <ul className="ml-4 mt-2 space-y-2 border-l-2 border-hairline pl-4">{sous.map(noeud)}</ul> : null}
      </li>
    );
  };
  return <ul className="space-y-2">{(enfants.get(null) ?? []).map(noeud)}</ul>;
}

function FormulaireDePoste({ structures, emplois, edition, onClose }: { structures: Structure[]; emplois: Cartographie["emplois"]; edition: Edition; onClose: () => void }) {
  const client = useQueryClient();
  const { poste } = edition;
  const [structure, setStructure] = useState(String(edition.structure.id));
  const [intitule, setIntitule] = useState(poste?.intitule ?? "");
  const [emploi, setEmploi] = useState(poste?.emploi_id ? String(poste.emploi_id) : "");
  const [matricule, setMatricule] = useState(poste?.titulaire?.matricule ?? "");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState("");

  async function enregistrer() {
    if (!intitule.trim()) {
      setErreur("L'intitulé du poste est obligatoire.");
      return;
    }
    setEnCours(true);
    setErreur("");
    try {
      const corps = { structure: Number(structure), intitule, emploi: emploi ? Number(emploi) : null, matricule: matricule.trim() };
      await api(poste ? `/api/v1/cartographie/postes/${poste.id}/` : "/api/v1/cartographie/postes/", { method: poste ? "PATCH" : "POST", body: JSON.stringify(corps), headers: { "Content-Type": "application/json" } });
      await client.invalidateQueries({ queryKey: CLE });
      onClose();
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "Le poste n'a pas pu être enregistré.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <Modale titre={poste ? "Modifier le poste" : "Ajouter un poste"} icone="badge" onClose={onClose} onSubmit={() => void enregistrer()} enCours={enCours} erreur={erreur || undefined}>
      <div className="space-y-4">
        <div>
          <label className={LIBELLE} htmlFor="poste-structure">Structure</label>
          <Select id="poste-structure" className={CHAMP} value={structure} onChange={(e) => setStructure(e.target.value)} recherche>
            {structures.map((item) => <option key={item.id} value={item.id}>{item.nom}</option>)}
          </Select>
        </div>
        <div>
          <label className={LIBELLE} htmlFor="poste-intitule">Intitulé du poste</label>
          <input id="poste-intitule" className={CHAMP} value={intitule} maxLength={200} onChange={(e) => setIntitule(e.target.value)} />
        </div>
        <div>
          <label className={LIBELLE} htmlFor="poste-emploi">Emploi attendu</label>
          <Select id="poste-emploi" className={CHAMP} value={emploi} onChange={(e) => setEmploi(e.target.value)} recherche>
            <option value="">Non précisé</option>
            {emplois.map((item) => <option key={item.id} value={item.id}>{item.libelle}</option>)}
          </Select>
        </div>
        <div>
          <label className={LIBELLE} htmlFor="poste-matricule">Matricule du titulaire</label>
          <input id="poste-matricule" className={CHAMP} value={matricule} onChange={(e) => setMatricule(e.target.value)} placeholder="Vide si le poste est vacant" />
        </div>
      </div>
    </Modale>
  );
}
