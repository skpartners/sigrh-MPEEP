import { useQuery } from "@tanstack/react-query";
import { useMemo, useState, type ReactNode } from "react";
import { api } from "../../api/client";
import { Icone } from "../../ui/Icone";
import { CARTE, CHAMP, PageGrh, Section } from "../grh/ui";

type Statut = "conforme" | "deficit" | "surplus" | "non_cartographiee" | "hors_cartographie";
type Ligne = { emploi: string; prevus: number; en_place: number; ecart: number; statut: Statut; disponible_ailleurs: number };
type Structure = {
  id: number;
  nom: string;
  niveau: string;
  postes: number;
  occupes: number;
  en_place: number;
  ecart: number;
  statut: Statut;
  lignes: Ligne[];
  postes_vacants: { id: number; intitule: string; emploi: string }[];
  agents_sans_poste: { matricule: string; nom_complet: string; emploi: string; fonction: string }[];
};
type Situation = { structures: Structure[]; totaux: { structures: number; cartographiees: number; postes: number; en_place: number; deficit: number; surplus: number } };
type Filtre = "toutes" | "deficit" | "surplus" | "conforme" | "non_cartographiee";

const FILTRES: [Filtre, string][] = [["toutes", "Toutes"], ["deficit", "En déficit"], ["surplus", "En surplus"], ["conforme", "Conformes"], ["non_cartographiee", "Non cartographiées"]];
const TON: Record<Statut, string> = {
  conforme: "bg-primary-fixed text-primary",
  deficit: "bg-error-container text-on-error-container",
  surplus: "bg-secondary-fixed text-secondary",
  non_cartographiee: "bg-surface-container text-on-surface-variant",
  hors_cartographie: "bg-surface-container text-on-surface-variant",
};
const LIBELLE_STATUT: Record<Statut, string> = {
  conforme: "Conforme",
  deficit: "En déficit",
  surplus: "En surplus",
  non_cartographiee: "Non cartographiée",
  hors_cartographie: "Hors cartographie",
};

const signe = (valeur: number) => (valeur > 0 ? `+${valeur}` : String(valeur));

/** Situation optimale : la cartographie des postes rapprochée des agents en place. Les écarts orientent la réponse du gestionnaire. */
export function SituationOptimaleScreen() {
  const requete = useQuery({ queryKey: ["situation-optimale"], queryFn: () => api<Situation>("/api/v1/gpeec/situation-optimale/") });
  const [filtre, setFiltre] = useState<Filtre>("toutes");
  const [recherche, setRecherche] = useState("");
  const donnees = requete.data;

  const visibles = useMemo(() => {
    const texte = recherche.trim().toLowerCase();
    return (donnees?.structures ?? []).filter((structure) => (filtre === "toutes" || structure.statut === filtre) && (!texte || structure.nom.toLowerCase().includes(texte)));
  }, [donnees, filtre, recherche]);

  return (
    <PageGrh
      rubrique="GPEEC"
      titre="Situation optimale"
      chargement={requete.isLoading}
      erreur={requete.isError ? "La situation optimale n'a pas pu être chargée." : undefined}
    >
      {donnees ? (
        <>
          <section aria-label="Synthèse" className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <Chiffre libelle="Structures cartographiées" valeur={`${donnees.totaux.cartographiees} / ${donnees.totaux.structures}`} />
            <Chiffre libelle="Postes prévus" valeur={donnees.totaux.postes} />
            <Chiffre libelle="Agents en place" valeur={donnees.totaux.en_place} />
            <Chiffre libelle="Agents manquants" valeur={donnees.totaux.deficit} ton="text-error" />
            <Chiffre libelle="Agents en surplus" valeur={donnees.totaux.surplus} ton="text-secondary" />
          </section>

          <Section titre="Écarts par structure" icone="compare_arrows">
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <div role="group" aria-label="Filtrer" className="inline-flex flex-wrap gap-1">
                {FILTRES.map(([cle, libelle]) => (
                  <button key={cle} type="button" aria-pressed={filtre === cle} onClick={() => setFiltre(cle)} className={`rounded-full px-3 py-1 font-label-md text-label-md ${filtre === cle ? "bg-primary text-on-primary" : "bg-surface-container-low text-on-surface hover:bg-surface-container"}`}>
                    {libelle}
                  </button>
                ))}
              </div>
              <input type="search" value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Chercher une structure" aria-label="Chercher une structure" className={`${CHAMP} !w-64`} />
            </div>
            {donnees.structures.length === 0 ? <p className="py-6 text-center font-body-md text-body-md text-on-surface-variant">Aucune structure.</p> : null}
            {donnees.structures.length > 0 && visibles.length === 0 ? <p className="py-6 text-center font-body-md text-body-md text-on-surface-variant">Aucune structure ne correspond.</p> : null}
            <div className="space-y-3">
              {visibles.map((structure) => <BlocStructure key={structure.id} structure={structure} ouvert={visibles.length <= 3} />)}
            </div>
          </Section>
        </>
      ) : null}
    </PageGrh>
  );
}

function Chiffre({ libelle, valeur, ton = "text-on-surface" }: { libelle: string; valeur: number | string; ton?: string }) {
  return (
    <div className={`${CARTE} px-4 py-3`}>
      <p className="font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">{libelle}</p>
      <p className={`font-headline-md text-headline-md font-bold ${ton}`}>{typeof valeur === "number" ? valeur.toLocaleString("fr-FR") : valeur}</p>
    </div>
  );
}

function Badge({ statut, texte }: { statut: Statut; texte?: string }) {
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 font-label-sm text-label-sm font-semibold ${TON[statut]}`}>{texte ?? LIBELLE_STATUT[statut]}</span>;
}

function piste(ligne: Ligne): string {
  if (ligne.prevus === 0) return "Emploi non prévu dans la cartographie";
  if (ligne.ecart < 0) return ligne.disponible_ailleurs > 0 ? `Mobilité interne possible : ${ligne.disponible_ailleurs} en surplus ailleurs` : "Formation, puis recrutement";
  if (ligne.ecart > 0) return "Mobilité vers une autre structure";
  return "—";
}

function BlocStructure({ structure, ouvert }: { structure: Structure; ouvert: boolean }) {
  const cartographiee = structure.postes > 0;
  return (
    <details open={ouvert && cartographiee} className="group rounded-lg border border-hairline bg-white">
      <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 px-4 py-3">
        <span className="flex items-center gap-2 font-label-md text-label-md font-bold text-on-surface">
          <Icone nom="chevron_right" className="text-lg transition-transform group-open:rotate-90" />
          {structure.nom}
        </span>
        <span className="flex flex-wrap items-center gap-2 font-label-sm text-label-sm text-on-surface-variant">
          {cartographiee ? <span>{structure.postes} poste{structure.postes > 1 ? "s" : ""} · {structure.en_place} en place</span> : null}
          <Badge statut={structure.statut} texte={cartographiee && structure.statut !== "conforme" ? `${LIBELLE_STATUT[structure.statut]} (${signe(structure.ecart)})` : undefined} />
        </span>
      </summary>
      <div className="space-y-4 border-t border-hairline px-4 py-3">
        {!cartographiee ? (
          <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun poste n'est cartographié pour cette structure : l'écart ne peut pas être établi. {structure.en_place > 0 ? `${structure.en_place} agent${structure.en_place > 1 ? "s sont" : " est"} en place.` : ""}</p>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-body-sm text-body-sm">
                <thead>
                  <tr className="text-on-surface-variant">
                    <th scope="col" className="py-1.5 pr-3 font-semibold">Emploi</th>
                    <th scope="col" className="py-1.5 pr-3 text-right font-semibold">Postes prévus</th>
                    <th scope="col" className="py-1.5 pr-3 text-right font-semibold">En place</th>
                    <th scope="col" className="py-1.5 pr-3 text-right font-semibold">Écart</th>
                    <th scope="col" className="py-1.5 font-semibold">Piste</th>
                  </tr>
                </thead>
                <tbody>
                  {structure.lignes.map((ligne) => (
                    <tr key={ligne.emploi} className="border-t border-hairline">
                      <td className="py-2 pr-3 font-semibold text-on-surface">{ligne.emploi}</td>
                      <td className="py-2 pr-3 text-right">{ligne.prevus}</td>
                      <td className="py-2 pr-3 text-right">{ligne.en_place}</td>
                      <td className="py-2 pr-3 text-right"><Badge statut={ligne.prevus === 0 ? "hors_cartographie" : ligne.statut} texte={signe(ligne.ecart)} /></td>
                      <td className="py-2 text-on-surface-variant">{piste(ligne)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <Liste titre={`Postes vacants (${structure.postes_vacants.length})`} vide="Aucun poste vacant.">
                {structure.postes_vacants.map((poste) => <li key={poste.id}><span className="font-semibold text-on-surface">{poste.intitule}</span>{poste.emploi ? <span className="text-on-surface-variant"> · {poste.emploi}</span> : null}</li>)}
              </Liste>
              <Liste titre={`Agents sans poste cartographié (${structure.agents_sans_poste.length})`} vide="Tous les agents en place occupent un poste.">
                {structure.agents_sans_poste.map((agent) => <li key={agent.matricule}><span className="font-semibold text-on-surface">{agent.nom_complet}</span><span className="text-on-surface-variant"> · {agent.matricule}{agent.emploi ? ` · ${agent.emploi}` : ""}</span></li>)}
              </Liste>
            </div>
          </>
        )}
      </div>
    </details>
  );
}

function Liste({ titre, vide, children }: { titre: string; vide: string; children: ReactNode[] }) {
  return (
    <div>
      <p className="mb-1 font-label-sm text-label-sm font-semibold uppercase tracking-wide text-on-surface-variant">{titre}</p>
      {children.length > 0 ? <ul className="max-h-48 space-y-1 overflow-auto font-body-sm text-body-sm">{children}</ul> : <p className="font-body-sm text-body-sm text-on-surface-variant">{vide}</p>}
    </div>
  );
}
