import { Chargement } from "../../ui/Chargement";
import { useQuery } from "@tanstack/react-query";
import { createContext, Fragment, useContext, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { dateCourte, nombre } from "../../ui/format";
import { Icone } from "../../ui/Icone";
import { usePagination } from "../../ui/Pagination";
import { CHAMP, Recherche, TableauListe } from "../dotation/commun";
import { Select } from "../../ui/Select";
import { correspond } from "../../ui/recherche";

type Personne = {
  matricule: string; nom_complet: string; grade: string; structure: string; sexe: string;
  date_limite?: string; age_limite?: number; dossier?: string; categorie_a?: boolean;
};
type Ventilation = { libelle: string; hommes: number; femmes: number; total: number; agents: Personne[] };
type Programme = { programme: string; hommes: number; femmes: number; total: number; agents: Personne[]; structures: Ventilation[] };
type Etats = {
  date: string;
  perimetre: boolean;
  socio_demographie: {
    total: number; hommes: number; femmes: number;
    par_programme: Programme[];
    par_categorie: Ventilation[]; par_grade: Ventilation[]; par_statut: Ventilation[]; par_famille: Ventilation[]; par_tranche_age: Ventilation[];
  };
  sorties: {
    projection: { libelle: string; total: number; hommes: number; femmes: number; cadres_a: number; agents: Personne[] }[];
    admis: {
      debut: number; fin: number; par_annee: { annee: number; total: number }[];
      agents: { matricule: string; nom_complet: string; grade: string; sexe: string; structure: string; age_limite: number; date_limite: string; annee: number; dossier: string; atteinte: boolean }[];
    };
  };
  autres: {
    responsables: {
      structures: { structure: string; niveau: string; programme: string; responsables: { matricule: string; nom_complet: string; fonction: string; role: string; interim: boolean }[] }[];
      structures_total: number; structures_pourvues: number; agents: number;
    };
    detail: { famille: string; emploi: string; grade: string; genre: string; structure: string; effectif: number; agents: Personne[] }[];
  };
};

export const CARTE = "bg-surface-container-lowest rounded-xl border border-hairline p-6";
/** Les noms mènent au dossier GRH, sauf dans Mon équipe : le responsable n'a pas accès au profil de ses agents. */
const LiensDossiers = createContext(true);
export const TITRE_PARTIE ="font-headline-sm text-headline-sm text-on-primary-container bg-primary-container rounded-xl px-5 py-3.5 font-bold flex items-center gap-3 shadow-sm";
const TITRE_ETAT = "font-headline-sm text-headline-sm text-on-surface font-bold";

function personnesDe(agents: Personne[], sexe: "" | "H" | "F" | "A"): Personne[] {
  if (sexe === "F") return agents.filter((agent) => agent.sexe === "Femme");
  if (sexe === "H") return agents.filter((agent) => agent.sexe === "Homme");
  if (sexe === "A") return agents.filter((agent) => agent.categorie_a);
  return agents;
}

/** Le chiffre ouvre la liste des agents qu'il compte. */
function Compte({ valeur, actif, libelle, onClick }: { valeur: number; actif: boolean; libelle: string; onClick: () => void }) {
  if (!valeur) return <>{nombre(0)}</>;
  return (
    <button type="button" aria-expanded={actif} aria-label={libelle} className={`tabular-nums underline-offset-2 hover:underline ${actif ? "font-bold text-primary" : "text-primary"}`} onClick={onClick}>
      {nombre(valeur)}
    </button>
  );
}

function ListePersonnes({ agents }: { agents: Personne[] }) {
  const liens = useContext(LiensDossiers);
  return (
    <ul className="my-2 space-y-1.5 rounded-lg bg-surface-container-low px-3 py-2">
      {agents.map((agent) => (
        <li key={agent.matricule} className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
          {liens
            ? <Link to={`/app/dossiers/${encodeURIComponent(agent.matricule)}`} className="font-semibold text-primary hover:underline">{agent.nom_complet}</Link>
            : <span className="font-semibold text-on-surface">{agent.nom_complet}</span>}
          <span className="text-on-surface-variant">{agent.matricule}</span>
          <span>{agent.sexe}</span>
          <span>{agent.grade}</span>
          <span>{agent.structure}</span>
          {agent.date_limite ? <span>Départ le {dateCourte(agent.date_limite)} ({agent.age_limite} ans){agent.dossier ? ` · ${agent.dossier}` : ""}</span> : null}
        </li>
      ))}
    </ul>
  );
}

function Barre({ part }: { part: number }) {
  return (
    <div className="w-full min-w-16 h-2 bg-surface-container rounded-full overflow-hidden" aria-hidden="true">
      <div className="h-full bg-primary rounded-full motion-fill" style={{ width: `${Math.max(2, part)}%` }} />
    </div>
  );
}

/** Une ventilation des effectifs, avec le genre et la part de chaque modalité. */
function TableauVentile({ lignes, libelle }: { lignes: Ventilation[]; libelle: string }) {
  const [ouvert, setOuvert] = useState("");
  const total = lignes.reduce((n, l) => n + l.total, 0);
  const hommes = lignes.reduce((n, l) => n + l.hommes, 0);
  const femmes = lignes.reduce((n, l) => n + l.femmes, 0);
  const basculer = (cle: string) => setOuvert((actuel) => actuel === cle ? "" : cle);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left font-body-sm text-body-sm">
        <thead>
          <tr className="border-b border-hairline text-on-surface-variant font-label-sm">
            <th className="py-2 pr-4 font-medium">{libelle}</th>
            <th className="py-2 pr-4 font-medium text-right">Hommes</th>
            <th className="py-2 pr-4 font-medium text-right">Femmes</th>
            <th className="py-2 pr-4 font-medium text-right">Total</th>
            <th className="py-2 font-medium w-40">Part</th>
          </tr>
        </thead>
        <tbody>
          {lignes.length === 0 ? <tr><td colSpan={5} className="py-4 text-on-surface-variant">Aucun agent.</td></tr> : lignes.map((l) => {
            const cle = (sexe: string) => `${l.libelle}|${sexe}`;
            const actif = ouvert.startsWith(`${l.libelle}|`) ? ouvert.slice(l.libelle.length + 1) as "" | "H" | "F" : "";
            return (
              <Fragment key={l.libelle}>
                <tr className="border-b border-hairline text-on-surface">
                  <td className="py-2 pr-4 font-semibold">{l.libelle}</td>
                  <td className="py-2 pr-4 text-right"><Compte valeur={l.hommes} actif={ouvert === cle("H")} libelle={`Hommes de ${l.libelle}`} onClick={() => basculer(cle("H"))} /></td>
                  <td className="py-2 pr-4 text-right"><Compte valeur={l.femmes} actif={ouvert === cle("F")} libelle={`Femmes de ${l.libelle}`} onClick={() => basculer(cle("F"))} /></td>
                  <td className="py-2 pr-4 text-right font-bold"><Compte valeur={l.total} actif={ouvert === cle("")} libelle={`Agents de ${l.libelle}`} onClick={() => basculer(cle(""))} /></td>
                  <td className="py-2"><span className="flex items-center gap-2"><Barre part={total ? (l.total * 100) / total : 0} /><span className="w-12 text-right text-on-surface-variant">{total ? Math.round((l.total * 1000) / total) / 10 : 0} %</span></span></td>
                </tr>
                {ouvert === cle("H") || ouvert === cle("F") || ouvert === cle("") ? (
                  <tr className="border-b border-hairline"><td colSpan={5}><ListePersonnes agents={personnesDe(l.agents, actif)} /></td></tr>
                ) : null}
              </Fragment>
            );
          })}
        </tbody>
        <tfoot>
          <tr className="font-bold text-on-surface">
            <td className="py-2 pr-4">Total</td>
            <td className="py-2 pr-4 text-right">{nombre(hommes)}</td>
            <td className="py-2 pr-4 text-right">{nombre(femmes)}</td>
            <td className="py-2 pr-4 text-right">{nombre(total)}</td>
            <td />
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

export function Etat({ titre, children, className = "" }: { titre: string; children: ReactNode; className?: string }) {
  return (
    <section className={`${CARTE} ${className}`}>
      <h3 className={`${TITRE_ETAT} mb-4`}>{titre}</h3>
      {children}
    </section>
  );
}

/** Les états du personnel du ministère : caractéristiques socio-démographiques, sorties de carrière et autres états. */
export function EtatsPersonnel({ base = "/api/v1/dashboard/etats/", equipe = false }: { base?: string; equipe?: boolean }) {
  const [periode, setPeriode] = useState({ debut: "2024", fin: "2030" });
  const requete = useQuery({
    queryKey: ["dashboard-etats", base, periode.debut, periode.fin],
    queryFn: () => api<Etats>(`${base}?debut=${periode.debut}&fin=${periode.fin}`),
    placeholderData: (precedent) => precedent,
    retry: false,
  });
  const d = requete.data;
  if (requete.isError && !d) return <p role="alert" className={`${CARTE} text-error`}>Les états du personnel n'ont pas pu être chargés (vérifiez la période).</p>;
  if (!d) return <div className={CARTE}><Chargement libelle="Chargement des états…" /></div>;
  const s = d.socio_demographie;
  // Mon équipe : la seule composition de l'équipe ; programmes, sorties et autres états relèvent du pilotage GRH.
  if (equipe) {
    return (
      <LiensDossiers.Provider value={false}>
        <div className="flex flex-col gap-6">
          <h2 className={TITRE_PARTIE}><Icone nom="groups" className="text-2xl" />V. Composition de l'équipe</h2>
          <Etat titre="Effectifs par catégorie"><TableauVentile lignes={s.par_categorie} libelle="Catégorie" /></Etat>
          <Etat titre="Effectifs par grade"><TableauVentile lignes={s.par_grade} libelle="Grade" /></Etat>
          <Etat titre="Tranche d'âge des agents"><TableauVentile lignes={s.par_tranche_age} libelle="Tranche d'âge" /></Etat>
        </div>
      </LiensDossiers.Provider>
    );
  }
  return (
    <div className="flex flex-col gap-6">
      <h2 className={TITRE_PARTIE}><Icone nom="groups" className="text-2xl" />I. Caractéristiques socio-démographiques</h2>
      <EffectifsParStructure programmes={s.par_programme} />
      <Etat titre="Effectifs du personnel par catégorie"><TableauVentile lignes={s.par_categorie} libelle="Catégorie" /></Etat>
      <Etat titre="Effectifs du personnel par statut"><TableauVentile lignes={s.par_statut} libelle="Statut" /></Etat>
      <Etat titre="Effectifs du personnel par grade"><TableauVentile lignes={s.par_grade} libelle="Grade" /></Etat>
      <Etat titre="Effectifs du personnel par famille d'emploi"><TableauVentile lignes={s.par_famille} libelle="Famille d'emploi" /></Etat>
      <Etat titre="Tranche d'âge des agents"><TableauVentile lignes={s.par_tranche_age} libelle="Tranche d'âge" /></Etat>

      <h2 className={TITRE_PARTIE}><Icone nom="event_busy" className="text-2xl" />II. État des sorties de carrière</h2>
      <Projection lignes={d.sorties.projection} />
      <AgentsAdmis admis={d.sorties.admis} periode={periode} onPeriode={setPeriode} />

      <h2 className={TITRE_PARTIE}><Icone nom="account_tree" className="text-2xl" />III. Autres états</h2>
      <Responsables donnees={d.autres.responsables} />
      <DetailAgents lignes={d.autres.detail} />
    </div>
  );
}

function EffectifsParStructure({ programmes }: { programmes: Programme[] }) {
  const [ouverts, setOuverts] = useState<Set<string>>(new Set());
  const [liste, setListe] = useState("");
  const basculer = (p: string) => setOuverts((actuel) => { const suivant = new Set(actuel); if (!suivant.delete(p)) suivant.add(p); return suivant; });
  const basculerListe = (cle: string) => setListe((actuel) => actuel === cle ? "" : cle);
  const total = programmes.reduce((n, p) => n + p.total, 0);
  return (
    <Etat titre="Effectifs du personnel par structure, par programme et par genre">
      <div className="overflow-x-auto">
        <table className="w-full text-left font-body-sm text-body-sm">
          <thead>
            <tr className="border-b border-hairline text-on-surface-variant font-label-sm">
              <th className="py-2 pr-4 font-medium">Programme / structure</th>
              <th className="py-2 pr-4 font-medium text-right">Hommes</th>
              <th className="py-2 pr-4 font-medium text-right">Femmes</th>
              <th className="py-2 pr-4 font-medium text-right">Total</th>
              <th className="py-2 font-medium w-40">Part</th>
            </tr>
          </thead>
          <tbody>
            {programmes.length === 0 ? <tr><td colSpan={5} className="py-4 text-on-surface-variant">Aucun agent.</td></tr> : programmes.map((p) => {
              const ouvert = ouverts.has(p.programme);
              return (
                <Fragment key={p.programme}>
                  <tr className="border-b border-hairline bg-surface-container-low/60 font-semibold text-on-surface">
                    <td className="py-2 pr-4">
                      <button type="button" aria-expanded={ouvert} aria-label={`${ouvert ? "Replier" : "Déplier"} ${p.programme}`} className="inline-flex items-center gap-1.5 text-left" onClick={() => basculer(p.programme)}>
                        <Icone nom={ouvert ? "expand_more" : "chevron_right"} className="text-lg" />{p.programme}
                      </button>
                    </td>
                    <td className="py-2 pr-4 text-right"><Compte valeur={p.hommes} actif={liste === `p|${p.programme}|H`} libelle={`Hommes de ${p.programme}`} onClick={() => basculerListe(`p|${p.programme}|H`)} /></td>
                    <td className="py-2 pr-4 text-right"><Compte valeur={p.femmes} actif={liste === `p|${p.programme}|F`} libelle={`Femmes de ${p.programme}`} onClick={() => basculerListe(`p|${p.programme}|F`)} /></td>
                    <td className="py-2 pr-4 text-right font-bold"><Compte valeur={p.total} actif={liste === `p|${p.programme}|`} libelle={`Agents de ${p.programme}`} onClick={() => basculerListe(`p|${p.programme}|`)} /></td>
                    <td className="py-2"><span className="flex items-center gap-2"><Barre part={total ? (p.total * 100) / total : 0} /><span className="w-12 text-right font-normal text-on-surface-variant">{total ? Math.round((p.total * 1000) / total) / 10 : 0} %</span></span></td>
                  </tr>
                  {liste.startsWith(`p|${p.programme}|`) ? (
                    <tr className="border-b border-hairline"><td colSpan={5}><ListePersonnes agents={personnesDe(p.agents, liste.endsWith("|F") ? "F" : liste.endsWith("|H") ? "H" : "")} /></td></tr>
                  ) : null}
                  {ouvert ? p.structures.map((st) => {
                    const cle = `s|${p.programme}|${st.libelle}`;
                    return (
                      <Fragment key={st.libelle}>
                        <tr className="border-b border-hairline text-on-surface">
                          <td className="py-2 pr-4 pl-9">{st.libelle}</td>
                          <td className="py-2 pr-4 text-right"><Compte valeur={st.hommes} actif={liste === `${cle}|H`} libelle={`Hommes de ${st.libelle}`} onClick={() => basculerListe(`${cle}|H`)} /></td>
                          <td className="py-2 pr-4 text-right"><Compte valeur={st.femmes} actif={liste === `${cle}|F`} libelle={`Femmes de ${st.libelle}`} onClick={() => basculerListe(`${cle}|F`)} /></td>
                          <td className="py-2 pr-4 text-right"><Compte valeur={st.total} actif={liste === `${cle}|`} libelle={`Agents de ${st.libelle}`} onClick={() => basculerListe(`${cle}|`)} /></td>
                          <td />
                        </tr>
                        {liste.startsWith(`${cle}|`) ? (
                          <tr className="border-b border-hairline"><td colSpan={5}><ListePersonnes agents={personnesDe(st.agents, liste.endsWith("|F") ? "F" : liste.endsWith("|H") ? "H" : "")} /></td></tr>
                        ) : null}
                      </Fragment>
                    );
                  }) : null}
                </Fragment>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="font-bold text-on-surface">
              <td className="py-2 pr-4">Total</td>
              <td className="py-2 pr-4 text-right">{nombre(programmes.reduce((n, p) => n + p.hommes, 0))}</td>
              <td className="py-2 pr-4 text-right">{nombre(programmes.reduce((n, p) => n + p.femmes, 0))}</td>
              <td className="py-2 pr-4 text-right">{nombre(total)}</td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
    </Etat>
  );
}

function Projection({ lignes }: { lignes: Etats["sorties"]["projection"] }) {
  const [ouvert, setOuvert] = useState("");
  const plus = Math.max(1, ...lignes.map((l) => l.total));
  const basculer = (cle: string) => setOuvert((actuel) => actuel === cle ? "" : cle);
  return (
    <Etat titre="Projection de sortie de carrière pour motif de limite d'âge">
      <div className="overflow-x-auto">
        <table className="w-full text-left font-body-sm text-body-sm">
          <thead>
            <tr className="border-b border-hairline text-on-surface-variant font-label-sm">
              <th className="py-2 pr-4 font-medium">Année</th>
              <th className="py-2 pr-4 font-medium text-right">Hommes</th>
              <th className="py-2 pr-4 font-medium text-right">Femmes</th>
              <th className="py-2 pr-4 font-medium text-right">Total</th>
              <th className="py-2 pr-4 font-medium text-right">Dont catégorie A</th>
              <th className="py-2 font-medium w-40">Départs</th>
            </tr>
          </thead>
          <tbody>
            {lignes.map((l) => {
              const cle = (filtre: string) => `${l.libelle}|${filtre}`;
              const filtre = ouvert.startsWith(`${l.libelle}|`) ? ouvert.slice(l.libelle.length + 1) as "" | "H" | "F" | "A" : "";
              return (
                <Fragment key={l.libelle}>
                  <tr className="border-b border-hairline text-on-surface">
                    <td className="py-2 pr-4 font-semibold">{l.libelle}</td>
                    <td className="py-2 pr-4 text-right"><Compte valeur={l.hommes} actif={ouvert === cle("H")} libelle={`Hommes, ${l.libelle}`} onClick={() => basculer(cle("H"))} /></td>
                    <td className="py-2 pr-4 text-right"><Compte valeur={l.femmes} actif={ouvert === cle("F")} libelle={`Femmes, ${l.libelle}`} onClick={() => basculer(cle("F"))} /></td>
                    <td className="py-2 pr-4 text-right font-bold"><Compte valeur={l.total} actif={ouvert === cle("")} libelle={`Agents, ${l.libelle}`} onClick={() => basculer(cle(""))} /></td>
                    <td className="py-2 pr-4 text-right"><Compte valeur={l.cadres_a} actif={ouvert === cle("A")} libelle={`Catégorie A, ${l.libelle}`} onClick={() => basculer(cle("A"))} /></td>
                    <td className="py-2"><Barre part={(l.total * 100) / plus} /></td>
                  </tr>
                  {ouvert === cle("H") || ouvert === cle("F") || ouvert === cle("") || ouvert === cle("A") ? (
                    <tr className="border-b border-hairline"><td colSpan={6}><ListePersonnes agents={personnesDe(l.agents, filtre)} /></td></tr>
                  ) : null}
                </Fragment>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="font-bold text-on-surface">
              <td className="py-2 pr-4">Total</td>
              <td className="py-2 pr-4 text-right">{nombre(lignes.reduce((n, l) => n + l.hommes, 0))}</td>
              <td className="py-2 pr-4 text-right">{nombre(lignes.reduce((n, l) => n + l.femmes, 0))}</td>
              <td className="py-2 pr-4 text-right">{nombre(lignes.reduce((n, l) => n + l.total, 0))}</td>
              <td className="py-2 pr-4 text-right">{nombre(lignes.reduce((n, l) => n + l.cadres_a, 0))}</td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
    </Etat>
  );
}

function AgentsAdmis({ admis, periode, onPeriode }: { admis: Etats["sorties"]["admis"]; periode: { debut: string; fin: string }; onPeriode: (p: { debut: string; fin: string }) => void }) {
  const [recherche, setRecherche] = useState("");
  const terme = recherche.trim().toLowerCase();
  const lignes = useMemo(() => admis.agents.filter((a) => !terme || [a.nom_complet, a.matricule, a.grade, a.structure].some((v) => correspond(v, terme))), [admis.agents, terme]);
  const page = usePagination(lignes, terme + admis.debut + admis.fin);
  return (
    <Etat titre={`Agents admis à faire valoir leur droit à la retraite sur la période ${admis.debut}-${admis.fin}`}>
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <label className="block"><span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Du</span><input className={`${CHAMP} w-28`} type="number" min={1990} max={2100} value={periode.debut} onChange={(e) => onPeriode({ ...periode, debut: e.target.value })} /></label>
        <label className="block"><span className="block font-label-sm text-label-sm text-on-surface-variant mb-1">Au</span><input className={`${CHAMP} w-28`} type="number" min={1990} max={2100} value={periode.fin} onChange={(e) => onPeriode({ ...periode, fin: e.target.value })} /></label>
        <Recherche valeur={recherche} onChange={setRecherche} libelle="Rechercher un agent admis" placeholder="Agent, grade, structure…" />
      </div>
      <div className="flex flex-wrap gap-2 mb-4">
        {admis.par_annee.map((a) => (
          <span key={a.annee} className="px-3 py-1 rounded-full bg-surface-container-low font-label-sm text-label-sm text-on-surface">
            <span className="font-bold">{a.annee}</span> · {nombre(a.total)}
          </span>
        ))}
      </div>
      <TableauListe colonnes={["Agent", "Grade", "Structure", "Limite d'âge", "Date de départ", "Dossier"]} vide={lignes.length ? null : admis.agents.length ? "Aucun agent ne correspond à cette recherche." : "Aucun agent n'atteint la limite d'âge sur cette période."} page={{ ...page, libelle: "agent" }}>
        {page.visibles.map((a) => (
          <tr key={a.matricule} className="border-b border-hairline text-on-surface align-top">
            <td className="py-3 pr-4"><Link to={`/app/dossiers/${encodeURIComponent(a.matricule)}`} className="font-semibold block text-primary hover:underline">{a.nom_complet}</Link><span className="text-on-surface-variant">{a.matricule}</span></td>
            <td className="py-3 pr-4">{a.grade || "—"}</td>
            <td className="py-3 pr-4">{a.structure}</td>
            <td className="py-3 pr-4">{a.age_limite} ans</td>
            <td className="py-3 pr-4 whitespace-nowrap"><span className={a.atteinte ? "text-error font-semibold" : ""}>{dateCourte(a.date_limite)}</span></td>
            <td className="py-3 pr-4">{a.dossier}</td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function Responsables({ donnees }: { donnees: Etats["autres"]["responsables"] }) {
  const [recherche, setRecherche] = useState("");
  const terme = recherche.trim().toLowerCase();
  const lignes = useMemo(() => donnees.structures.filter((l) => !terme || [l.structure, l.programme, ...l.responsables.map((r) => r.nom_complet)].some((v) => correspond(v, terme))), [donnees.structures, terme]);
  const page = usePagination(lignes, terme);
  return (
    <Etat titre="Agents ayant des postes de responsabilité par structure">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <Recherche valeur={recherche} onChange={setRecherche} libelle="Rechercher une structure" placeholder="Structure, programme, responsable…" />
        <p className="font-body-sm text-body-sm text-on-surface-variant">{nombre(donnees.structures_pourvues)} structure{donnees.structures_pourvues > 1 ? "s" : ""} sur {nombre(donnees.structures_total)} ont un responsable désigné.</p>
      </div>
      <TableauListe colonnes={["Structure", "Programme", "Responsable(s)"]} vide={lignes.length ? null : donnees.structures.length ? "Aucune structure ne correspond à cette recherche." : "Aucun responsable n'est désigné."} page={{ ...page, libelle: "structure" }}>
        {page.visibles.map((l) => (
          <tr key={l.structure} className="border-b border-hairline text-on-surface align-top">
            <td className="py-3 pr-4"><span className="font-semibold block">{l.structure}</span><span className="text-on-surface-variant">{l.niveau}</span></td>
            <td className="py-3 pr-4">{l.programme}</td>
            <td className="py-3 pr-4">
              <ul className="space-y-1">
                {l.responsables.map((r) => <li key={`${r.matricule}-${r.interim}`}><Link to={`/app/dossiers/${encodeURIComponent(r.matricule)}`} className="font-semibold text-primary hover:underline">{r.nom_complet}</Link> <span className="text-on-surface-variant">· {r.fonction || r.role}{r.interim ? " (intérim)" : ""}</span></li>)}
              </ul>
            </td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function DetailAgents({ lignes }: { lignes: Etats["autres"]["detail"] }) {
  const [ouvert, setOuvert] = useState("");
  const [recherche, setRecherche] = useState("");
  const [famille, setFamille] = useState("");
  const familles = useMemo(() => [...new Set(lignes.map((l) => l.famille))].sort(), [lignes]);
  const terme = recherche.trim().toLowerCase();
  const filtrees = useMemo(() => lignes.filter((l) => (!famille || l.famille === famille) && (!terme || [l.emploi, l.grade, l.structure, l.famille, ...l.agents.flatMap((agent) => [agent.nom_complet, agent.matricule])].some((v) => correspond(v, terme)))), [lignes, famille, terme]);
  const page = usePagination(filtrees, `${terme}|${famille}`);
  const total = filtrees.reduce((n, l) => n + l.effectif, 0);
  return (
    <Etat titre="Agents du ministère par famille d'emploi, par emploi, par grade, par genre et par structure">
      <div className="flex flex-wrap items-center gap-3 mb-4">
        <Recherche valeur={recherche} onChange={setRecherche} libelle="Rechercher dans l'état" placeholder="Emploi, grade, structure…" />
        <Select aria-label="Filtrer par famille d'emploi" className={`${CHAMP} w-auto`} value={famille} onChange={(e) => setFamille(e.target.value)}>
          <option value="">Toutes les familles d'emploi</option>
          {familles.map((f) => <option key={f} value={f}>{f}</option>)}
        </Select>
        <span className="font-body-sm text-body-sm text-on-surface-variant">{nombre(total)} agent{total > 1 ? "s" : ""}</span>
      </div>
      <TableauListe colonnes={["Famille d'emploi", "Emploi", "Grade", "Genre", "Structure", "Effectif"]} vide={filtrees.length ? null : "Aucun agent ne correspond à ces critères."} page={{ ...page, libelle: "ligne" }}>
        {page.visibles.map((l) => {
          const cle = `${l.famille}|${l.emploi}|${l.grade}|${l.genre}|${l.structure}`;
          return (
            <Fragment key={cle}>
              <tr className="border-b border-hairline text-on-surface align-top">
                <td className="py-2.5 pr-4">{l.famille}</td>
                <td className="py-2.5 pr-4 font-semibold">{l.emploi}</td>
                <td className="py-2.5 pr-4">{l.grade}</td>
                <td className="py-2.5 pr-4">{l.genre}</td>
                <td className="py-2.5 pr-4">{l.structure}</td>
                <td className="py-2.5 pr-4 text-right font-bold"><Compte valeur={l.effectif} actif={ouvert === cle} libelle={`Agents de ${l.emploi}, ${l.structure}`} onClick={() => setOuvert((actuel) => actuel === cle ? "" : cle)} /></td>
              </tr>
              {ouvert === cle ? <tr className="border-b border-hairline"><td colSpan={6}><ListePersonnes agents={l.agents} /></td></tr> : null}
            </Fragment>
          );
        })}
      </TableauListe>
    </Etat>
  );
}
