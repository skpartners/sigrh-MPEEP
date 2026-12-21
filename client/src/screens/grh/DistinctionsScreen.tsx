import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { ApiError, api } from "../../api/client";
import { ouvreAuClic } from "../../ui/clicLigne";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { Modale } from "../../ui/Modale";
import { CHAMP, LIBELLE, PRIMAIRE, PageGrh, Section } from "./ui";
import { Select } from "../../ui/Select";
import { correspond } from "../../ui/recherche";

const GRADES = ["Chevalier", "Officier", "Commandeur"] as const;
type AgentChoix = { matricule: string; nom_complet: string; structure: string };
type Famille = "ordre_merite" | "prix_excellence";
type Distinction = {
  id: number;
  famille: Famille | "autre";
  grade: string;
  titre: string;
  detail: string;
  etat: string;
  annee: number | null;
  agent: (AgentChoix & { emploi: string; sexe: "H" | "F" }) | null;
};
type Tableau = { distinctions: Distinction[]; agents: AgentChoix[] };

const ROUTE = "/api/v1/carrieres/fin-de-carriere/distinctions/";

function message(erreur: unknown): string {
  return erreur instanceof ApiError ? erreur.message : "La distinction n'a pas été enregistrée.";
}

/** Ordre du mérite de la fonction publique : une distinction est un grade décerné à un agent par le ministère de la Fonction publique. */
export function DistinctionsScreen() {
  const client = useQueryClient();
  const feedback = useFeedback();
  const donnees = useQuery({ queryKey: ["carrieres-fin-carriere"], queryFn: () => api<Tableau>("/api/v1/carrieres/fin-de-carriere/") });
  const [edition, setEdition] = useState<{ distinction?: Distinction } | null>(null);
  const retirer = useMutation({
    mutationFn: (item: Distinction) => api(`${ROUTE}${item.id}/`, { method: "DELETE" }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
      feedback.toast("Distinction retirée");
    },
  });
  const toutes = useMemo(() => donnees.data?.distinctions ?? [], [donnees.data]);
  const [recherche, setRecherche] = useState("");
  const [type, setType] = useState("");
  const [annee, setAnnee] = useState("");
  const [structure, setStructure] = useState("");
  const [sexe, setSexe] = useState("");
  const typeDe = (item: Distinction) => (item.famille === "prix_excellence" ? "Prix d'excellence" : (GRADES as readonly string[]).includes(item.grade) ? `Ordre du mérite · ${item.grade}` : "");
  const types = [...new Set(toutes.map(typeDe).filter(Boolean))].sort();
  const annees = [...new Set(toutes.map((item) => item.annee).filter((valeur): valeur is number => valeur !== null))].sort((a, b) => b - a);
  const structures = [...new Set(toutes.map((item) => item.agent?.structure).filter((valeur): valeur is string => Boolean(valeur)))].sort();
  const filtrees = toutes.filter((item) => {
    const terme = recherche.trim().toLowerCase();
    return (
      (!type || typeDe(item) === type) &&
      (!annee || String(item.annee) === annee) &&
      (!structure || item.agent?.structure === structure) &&
      (!sexe || item.agent?.sexe === sexe) &&
      (!terme || [item.agent?.nom_complet ?? item.titre, item.agent?.matricule ?? "", item.agent?.emploi ?? "", item.agent?.structure ?? ""].some((valeur) => correspond(valeur, terme)))
    );
  });
  const filtreActif = Boolean(recherche || type || annee || structure || sexe);
  const FILTRE = "px-3 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded border-0 focus:ring-1 focus:ring-primary cursor-pointer";

  return (
    <PageGrh
      rubrique="Gestion des politiques de motivation du personnel"
      titre="Distinctions"
      resume="Ordre du mérite (ministère de la Fonction publique) et prix d'excellence (Primature) : les agents distingués."
      chargement={donnees.isLoading}
      erreur={donnees.isError ? "Les distinctions n'ont pas pu être chargées." : undefined}
      actions={<button type="button" className={PRIMAIRE} onClick={() => setEdition({})}><Icone nom="add" className="text-lg" />Nouvelle distinction</button>}
    >
      {donnees.data ? (
        <Section titre="Agents distingués" icone="workspace_premium">
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <div className="relative">
              <Icone nom="search" className="text-lg absolute left-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none" />
              <input type="search" aria-label="Rechercher une distinction" placeholder="Nom, matricule, emploi…" className="w-64 pl-9 pr-3 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded border-0 focus:ring-1 focus:ring-primary" value={recherche} onChange={(event) => setRecherche(event.target.value)} />
            </div>
            <Select aria-label="Filtrer par type" className={FILTRE} value={type} onChange={(event) => setType(event.target.value)}>
              <option value="">Tous les types</option>
              {types.map((valeur) => <option key={valeur} value={valeur}>{valeur}</option>)}
            </Select>
            <Select aria-label="Filtrer par année" className={FILTRE} value={annee} onChange={(event) => setAnnee(event.target.value)}>
              <option value="">Toutes les années</option>
              {annees.map((valeur) => <option key={valeur} value={valeur}>{valeur}</option>)}
            </Select>
            <Select aria-label="Filtrer par structure" className={FILTRE} value={structure} onChange={(event) => setStructure(event.target.value)}>
              <option value="">Toutes les structures</option>
              {structures.map((valeur) => <option key={valeur} value={valeur}>{valeur}</option>)}
            </Select>
            <Select aria-label="Filtrer par sexe" className={FILTRE} value={sexe} onChange={(event) => setSexe(event.target.value)}>
              <option value="">Tous les sexes</option>
              <option value="F">Femmes</option>
              <option value="H">Hommes</option>
            </Select>
            {filtreActif ? (
              <button type="button" className="inline-flex items-center gap-1 px-3 py-1.5 rounded text-primary font-label-sm text-label-sm font-semibold hover:bg-surface-container" onClick={() => { setRecherche(""); setType(""); setAnnee(""); setStructure(""); setSexe(""); }}>
                <Icone nom="filter_alt_off" className="text-sm" />Réinitialiser
              </button>
            ) : null}
            <span className="ml-auto font-label-md text-label-md text-on-surface-variant">{filtrees.length} sur {toutes.length}</span>
          </div>
          <TableDistinctions lignes={filtrees} vide={filtreActif ? "Aucune distinction ne correspond à ces filtres." : undefined} onModifier={(item) => setEdition({ distinction: item })} onRetirer={(item) => retirer.mutate(item)} occupe={retirer.isPending} />
        </Section>
      ) : null}
      {edition && donnees.data ? <FormulaireDistinction distinction={edition.distinction} agents={donnees.data.agents} onClose={() => setEdition(null)} /> : null}
    </PageGrh>
  );
}

function TableDistinctions({ lignes, vide = "Aucune distinction enregistrée.", onModifier, onRetirer, occupe }: { lignes: Distinction[]; vide?: string; onModifier: (item: Distinction) => void; onRetirer: (item: Distinction) => void; occupe: boolean }) {
  const tri = [...lignes].sort((a, b) => (b.annee ?? 0) - (a.annee ?? 0) || (a.agent?.nom_complet ?? a.titre).localeCompare(b.agent?.nom_complet ?? b.titre));
  const type = (item: Distinction) => (item.famille === "prix_excellence" ? "Prix d'excellence" : (GRADES as readonly string[]).includes(item.grade) ? `Ordre du mérite · ${item.grade}` : "");
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left border-collapse">
        <thead>
          <tr className="bg-surface-container-low text-on-surface-variant font-label-md text-label-md uppercase tracking-wider">
            <th className="py-2.5 px-4 font-bold">Année</th>
            <th className="py-2.5 px-4 font-bold">Matricule</th>
            <th className="py-2.5 px-4 font-bold">Agent</th>
            <th className="py-2.5 px-4 font-bold">Sexe</th>
            <th className="py-2.5 px-4 font-bold">Emploi</th>
            <th className="py-2.5 px-4 font-bold">Structure</th>
            <th className="py-2.5 px-4 font-bold">Type</th>
            <th className="py-2.5 px-4 font-bold text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-surface-container-low font-body-md text-body-md text-on-surface">
          {tri.length === 0 ? (
            <tr><td colSpan={8} className="py-4 px-4 text-on-surface-variant">{vide}</td></tr>
          ) : tri.map((item) => {
            const nom = item.agent?.nom_complet ?? item.titre;
            return (
              <tr key={item.id} title={`Modifier ${nom}`} onClick={ouvreAuClic(() => onModifier(item))} className="cursor-pointer hover:bg-surface-container-low/50 transition-colors">
                <td className="py-3 px-4 font-code-num text-code-num">{item.annee ?? "—"}</td>
                <td className="py-3 px-4 font-code-num text-code-num">{item.agent?.matricule ?? "—"}</td>
                <td className="py-3 px-4 font-label-md text-label-md font-bold">
                  {nom}
                  {item.detail ? <span className="block font-body-sm text-body-sm font-normal text-on-surface-variant">{item.detail}</span> : null}
                </td>
                <td className="py-3 px-4">{item.agent ? (item.agent.sexe === "F" ? "Femme" : "Homme") : "—"}</td>
                <td className="py-3 px-4">{item.agent?.emploi || "—"}</td>
                <td className="py-3 px-4">{item.agent?.structure || "—"}</td>
                <td className="py-3 px-4">{type(item) ? <span className="px-2 py-0.5 rounded bg-primary/10 text-primary font-label-sm font-bold whitespace-nowrap">{type(item)}</span> : <span className="text-on-surface-variant">À préciser</span>}</td>
                <td className="py-3 px-4 text-right whitespace-nowrap">
                  <button type="button" aria-label={`Modifier ${nom}`} className="p-1.5 rounded text-on-surface-variant hover:bg-surface-container" onClick={() => onModifier(item)}><Icone nom="edit" className="text-base" /></button>
                  <button type="button" aria-label={`Retirer ${nom}`} disabled={occupe} className="p-1.5 rounded text-on-surface-variant hover:text-error hover:bg-surface-container" onClick={() => onRetirer(item)}><Icone nom="delete" className="text-base" /></button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function FormulaireDistinction({ distinction, agents, onClose }: { distinction?: Distinction; agents: AgentChoix[]; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [saisie, setSaisie] = useState({
    matricule: distinction?.agent?.matricule ?? "",
    famille: (distinction?.famille === "prix_excellence" ? "prix_excellence" : "ordre_merite") as Famille,
    grade: (GRADES as readonly string[]).includes(distinction?.grade ?? "") ? (distinction?.grade ?? "") : "",
    annee: String(distinction?.annee ?? new Date().getFullYear()),
    detail: distinction?.detail ?? "",
  });
  const envoi = useMutation({
    mutationFn: () => api(distinction ? `${ROUTE}${distinction.id}/` : ROUTE, { method: distinction ? "PATCH" : "POST", body: JSON.stringify(saisie) }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["carrieres-fin-carriere"] });
      feedback.toast(distinction ? "Distinction mise à jour" : "Distinction ajoutée");
      onClose();
    },
  });
  const champ = (cle: keyof typeof saisie) => (event: { target: { value: string } }) => setSaisie({ ...saisie, [cle]: event.target.value });
  return (
    <Modale titre={distinction ? "Modifier la distinction" : "Nouvelle distinction"} icone="military_tech" taille="lg" onClose={onClose} onSubmit={() => envoi.mutate()} enCours={envoi.isPending} erreur={envoi.isError ? message(envoi.error) : undefined}>
      <div className="space-y-4">
        <label className="block">
          <span className={LIBELLE}>Distinction</span>
          <Select className={CHAMP} value={saisie.famille} onChange={champ("famille")}>
            <option value="ordre_merite">Ordre du mérite de la fonction publique</option>
            <option value="prix_excellence">Prix d'excellence</option>
          </Select>
          <span className="mt-1 block font-body-sm text-body-sm text-on-surface-variant">
            {saisie.famille === "ordre_merite" ? "Décerné par le ministère de la Fonction publique." : "Remis par la Primature."}
          </span>
        </label>
        <label className="block">
          <span className={LIBELLE}>Agent <span className="text-error">*</span></span>
          <Select className={CHAMP} required value={saisie.matricule} onChange={champ("matricule")}>
            <option value="">Choisir un agent…</option>
            {agents.map((agent) => <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.structure}</option>)}
          </Select>
        </label>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {saisie.famille === "ordre_merite" ? (
            <label className="block">
              <span className={LIBELLE}>Grade <span className="text-error">*</span></span>
              <Select className={CHAMP} required value={saisie.grade} onChange={champ("grade")}>
                <option value="">Choisir un grade…</option>
                {GRADES.map((grade) => <option key={grade} value={grade}>{grade}</option>)}
              </Select>
            </label>
          ) : null}
          <label className="block"><span className={LIBELLE}>Année</span><input className={CHAMP} type="number" min={1900} max={2200} value={saisie.annee} onChange={champ("annee")} /></label>
        </div>
        <label className="block"><span className={LIBELLE}>Détail</span><input className={CHAMP} maxLength={240} value={saisie.detail} onChange={champ("detail")} placeholder="Ex. : référence du décret" /></label>
      </div>
    </Modale>
  );
}
