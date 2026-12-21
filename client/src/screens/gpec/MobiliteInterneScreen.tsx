import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../../api/client";
import { useFeedback } from "../../ui/Feedback";
import { Icone } from "../../ui/Icone";
import { Modale } from "../../ui/Modale";
import { Select } from "../../ui/Select";
import { PositionsModal } from "../carrieres/PositionsModal";
import { CARTE, CHAMP, LIBELLE, PageGrh, PRIMAIRE, SECOND, Section } from "../grh/ui";

type Candidat = { matricule: string; nom_complet: string; emploi: string; fonction: string; origine: string; origine_id: number };
type Proposition = { structure: { id: number; nom: string }; emploi: string; manque: number; candidats: Candidat[] };
type Mutation = {
  id: number;
  reference: string;
  agent: { matricule: string; nom_complet: string };
  origine: string;
  destination: string;
  motif: string;
  statut: "en_cours" | "accordee" | "refusee";
  statut_libelle: string;
  etape: string;
  depose_le: string;
};
type Position = {
  id: number;
  agent: { matricule: string; nom_complet: string };
  type_libelle: string;
  motif: string;
  date_debut: string;
  date_fin: string;
  structure_accueil: string;
  etat: "en_cours" | "a_venir" | "terminee";
};
const ETAT: Record<Position["etat"], { libelle: string; classe: string }> = {
  en_cours: { libelle: "En cours", classe: "bg-primary-fixed text-primary" },
  a_venir: { libelle: "À venir", classe: "bg-secondary-fixed text-secondary" },
  terminee: { libelle: "Terminée", classe: "bg-surface-container text-on-surface-variant" },
};
type Donnees = { peut_demander: boolean; agents: { matricule: string; nom_complet: string; structure: string }[]; structures: { id: number; nom: string }[]; propositions: Proposition[]; mutations: Mutation[]; positions: Position[] };
type Demande = { proposition: Proposition; candidat: Candidat } | null;

const CLE = ["mobilite-interne", "v2"];
const TON: Record<Mutation["statut"], string> = {
  en_cours: "bg-secondary-fixed text-secondary",
  accordee: "bg-primary-fixed text-primary",
  refusee: "bg-error-container text-on-error-container",
};
const date = (iso: string) => (iso ? new Date(iso).toLocaleDateString("fr-FR") : "—");

/** Mobilité interne : combler un déficit par un agent déjà en place ailleurs, et suivre les mutations et les disponibilités. */
export function MobiliteInterneScreen() {
  // `select` complète aussi les données déjà gardées en mémoire (cache hors ligne) sous une ancienne forme de réponse.
  const requete = useQuery({
    queryKey: CLE,
    queryFn: () => api<Partial<Donnees>>("/api/v1/gpeec/mobilite-interne/"),
    select: (brut): Donnees => ({ peut_demander: false, agents: [], structures: [], propositions: [], mutations: [], positions: [], ...brut }),
  });
  const [demande, setDemande] = useState<Demande>(null);
  const [libre, setLibre] = useState(false);
  const [choixAgent, setChoixAgent] = useState(false);
  const [position, setPosition] = useState<{ matricule: string; nom: string } | null>(null);
  const client = useQueryClient();
  const donnees = requete.data;

  return (
    <PageGrh
      rubrique="Gestion des Postes, Effectifs et Compétences"
      titre="Mobilité interne"
      chargement={requete.isLoading}
      erreur={requete.isError ? "La mobilité interne n'a pas pu être chargée." : undefined}
    >
      {donnees ? (
        <>
          <Section titre="Déficits à combler en interne" icone="swap_horiz">
            {donnees.propositions.length === 0 ? (
              <p className="py-4 text-center font-body-md text-body-md text-on-surface-variant">Aucun déficit à combler.</p>
            ) : (
              <div className="space-y-3">
                {donnees.propositions.map((proposition) => (
                  <details key={`${proposition.structure.id}-${proposition.emploi}`} open={proposition.candidats.length > 0 && donnees.propositions.length <= 4} className="group rounded-lg border border-hairline bg-white">
                    <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 px-4 py-3">
                      <span className="flex items-center gap-2 font-label-md text-label-md font-bold text-on-surface">
                        <Icone nom="chevron_right" className="text-lg transition-transform group-open:rotate-90" />
                        {proposition.structure.nom} · {proposition.emploi}
                      </span>
                      <span className="flex items-center gap-2 font-label-sm text-label-sm">
                        <span className="rounded-full bg-error-container px-2 py-0.5 font-semibold text-on-error-container">Manque {proposition.manque}</span>
                        <span className={`rounded-full px-2 py-0.5 font-semibold ${proposition.candidats.length ? "bg-primary-fixed text-primary" : "bg-surface-container text-on-surface-variant"}`}>
                          {proposition.candidats.length} candidat{proposition.candidats.length > 1 ? "s" : ""} en interne
                        </span>
                      </span>
                    </summary>
                    <div className="border-t border-hairline px-4 py-3">
                      {proposition.candidats.length === 0 ? (
                        <p className="font-body-sm text-body-sm text-on-surface-variant">Aucun agent disponible en interne pour cet emploi : formation, puis recrutement.</p>
                      ) : (
                        <ul className="divide-y divide-hairline">
                          {proposition.candidats.map((candidat) => (
                            <li key={candidat.matricule} className="flex flex-wrap items-center justify-between gap-2 py-2 font-body-sm text-body-sm">
                              <span>
                                <span className="font-semibold text-on-surface">{candidat.nom_complet}</span>
                                <span className="text-on-surface-variant"> · {candidat.matricule} · actuellement à {candidat.origine}</span>
                              </span>
                              {donnees.peut_demander ? (
                                <button type="button" className={SECOND} onClick={() => setDemande({ proposition, candidat })}>
                                  <Icone nom="swap_horiz" className="text-lg" />Demander la mutation
                                </button>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </details>
                ))}
              </div>
            )}
          </Section>

          <Section titre="Mutations" icone="assignment_turned_in">
            {donnees.peut_demander ? (
              <div className="mb-4">
                <button type="button" className={PRIMAIRE} onClick={() => setLibre(true)}>
                  <Icone nom="add" className="text-lg" />Nouvelle mutation
                </button>
              </div>
            ) : null}
            {donnees.mutations.length === 0 ? (
              <p className="py-4 text-center font-body-md text-body-md text-on-surface-variant">Aucune demande de mutation.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left font-body-sm text-body-sm">
                  <thead>
                    <tr className="text-on-surface-variant">
                      {["Référence", "Agent", "De", "Vers", "Déposée le", "Statut"].map((titre) => <th key={titre} scope="col" className="py-1.5 pr-3 font-semibold">{titre}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {donnees.mutations.map((mutation) => (
                      <tr key={mutation.id} className="border-t border-hairline">
                        <td className="py-2 pr-3 text-on-surface-variant">{mutation.reference}</td>
                        <td className="py-2 pr-3 font-semibold text-on-surface">{mutation.agent.nom_complet}</td>
                        <td className="py-2 pr-3">{mutation.origine || "—"}</td>
                        <td className="py-2 pr-3">{mutation.destination}</td>
                        <td className="py-2 pr-3">{date(mutation.depose_le)}</td>
                        <td className="py-2">
                          <span className={`inline-flex rounded-full px-2 py-0.5 font-label-sm text-label-sm font-semibold ${TON[mutation.statut]}`}>{mutation.statut_libelle}</span>
                          {mutation.statut === "en_cours" && mutation.etape ? <span className="ml-2 text-on-surface-variant">{mutation.etape}</span> : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          <Section titre="Positions administratives" icone="event_busy">
            {donnees.peut_demander ? (
              <div className="mb-4">
                <button type="button" className={PRIMAIRE} onClick={() => setChoixAgent(true)}>
                  <Icone nom="add" className="text-lg" />Mettre un agent en position
                </button>
              </div>
            ) : null}
            {donnees.positions.length === 0 ? (
              <p className="py-4 text-center font-body-md text-body-md text-on-surface-variant">Aucun agent en détachement, mise à disposition, disponibilité ou hors-cadre.</p>
            ) : (
              <div className={`${CARTE} overflow-x-auto`}>
                <table className="w-full text-left font-body-sm text-body-sm">
                  <thead>
                    <tr className="text-on-surface-variant">
                      {["Agent", "Position", "Accueil", "Du", "Au", "État"].map((titre) => <th key={titre} scope="col" className="px-3 py-1.5 font-semibold">{titre}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {donnees.positions.map((item) => (
                      <tr key={item.id} data-ouvrable title={donnees.peut_demander ? `Demander une mobilité pour ${item.agent.nom_complet}` : undefined} className={`border-t border-hairline ${donnees.peut_demander ? "cursor-pointer hover:bg-surface-container-low" : ""}`} onClick={donnees.peut_demander ? () => setPosition({ matricule: item.agent.matricule, nom: item.agent.nom_complet }) : undefined}>
                        <td className="px-3 py-2 font-semibold text-on-surface">{item.agent.nom_complet}<span className="ml-2 font-normal text-on-surface-variant">{item.agent.matricule}</span></td>
                        <td className="px-3 py-2">{item.type_libelle}</td>
                        <td className="px-3 py-2 text-on-surface-variant">{item.structure_accueil || "—"}</td>
                        <td className="px-3 py-2">{date(item.date_debut)}</td>
                        <td className="px-3 py-2">{item.date_fin ? date(item.date_fin) : "Sans terme fixé"}</td>
                        <td className="px-3 py-2"><span className={`inline-flex rounded-full px-2 py-0.5 font-label-sm text-label-sm font-semibold ${ETAT[item.etat].classe}`}>{ETAT[item.etat].libelle}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </>
      ) : null}
      {demande ? <FormulaireMutation demande={demande} agents={[]} structures={[]} onClose={() => setDemande(null)} /> : null}
      {choixAgent && donnees ? <ChoixAgent agents={donnees.agents} onClose={() => setChoixAgent(false)} onChoisi={(agent) => { setChoixAgent(false); setPosition({ matricule: agent.matricule, nom: agent.nom_complet }); }} /> : null}
      {position ? <PositionsModal matricule={position.matricule} nom={position.nom} onClose={() => { setPosition(null); void client.invalidateQueries({ queryKey: CLE }); }} /> : null}
      {libre && donnees ? <FormulaireMutation demande={null} agents={donnees.agents} structures={donnees.structures} onClose={() => setLibre(false)} /> : null}
    </PageGrh>
  );
}

function FormulaireMutation({ demande, agents, structures, onClose }: { demande: Demande; agents: Donnees["agents"]; structures: Donnees["structures"]; onClose: () => void }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [matricule, setMatricule] = useState(demande?.candidat.matricule ?? "");
  const [structure, setStructure] = useState(demande ? String(demande.proposition.structure.id) : "");
  const [motif, setMotif] = useState(demande ? `Combler un déficit sur l'emploi « ${demande.proposition.emploi} » à ${demande.proposition.structure.nom}.` : "");
  const [souhaitee, setSouhaitee] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState("");

  async function envoyer() {
    if (!matricule || !structure) {
      setErreur("Choisissez l'agent et la structure demandée.");
      return;
    }
    setEnCours(true);
    setErreur("");
    try {
      await api("/api/v1/mobilite/mutations/", {
        method: "POST",
        body: JSON.stringify({ matricule, structure: Number(structure), motif, date_souhaitee: souhaitee || null }),
      });
      const nom = demande?.candidat.nom_complet ?? agents.find((agent) => agent.matricule === matricule)?.nom_complet ?? "";
      const cible = demande?.proposition.structure.nom ?? structures.find((item) => String(item.id) === structure)?.nom ?? "";
      feedback.toast("Mutation demandée", `${nom} → ${cible}.`, "success");
      await client.invalidateQueries({ queryKey: CLE });
      onClose();
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "La demande n'a pas pu être enregistrée.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <Modale titre="Demander la mutation" sousTitre={demande ? `${demande.candidat.nom_complet} : ${demande.candidat.origine} → ${demande.proposition.structure.nom}` : undefined} icone="swap_horiz" onClose={onClose} onSubmit={() => void envoyer()} enCours={enCours} erreur={erreur || undefined} libelleValider="Demander la mutation">
      <div className="space-y-4">
        {demande ? null : (
          <>
            <div>
              <label className={LIBELLE} htmlFor="mutation-agent">Agent</label>
              <Select id="mutation-agent" className={CHAMP} value={matricule} onChange={(e) => setMatricule(e.target.value)} recherche>
                <option value="">Choisir un agent</option>
                {agents.map((agent) => <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.matricule} · {agent.structure}</option>)}
              </Select>
            </div>
            <div>
              <label className={LIBELLE} htmlFor="mutation-structure">Structure demandée</label>
              <Select id="mutation-structure" className={CHAMP} value={structure} onChange={(e) => setStructure(e.target.value)} recherche>
                <option value="">Choisir une structure</option>
                {structures.map((item) => <option key={item.id} value={item.id}>{item.nom}</option>)}
              </Select>
            </div>
          </>
        )}
        <div>
          <label className={LIBELLE} htmlFor="mutation-motif">Motif</label>
          <textarea id="mutation-motif" className={`${CHAMP} !h-24 py-2`} value={motif} maxLength={500} onChange={(e) => setMotif(e.target.value)} />
        </div>
        <div>
          <label className={LIBELLE} htmlFor="mutation-date">Date souhaitée (facultative)</label>
          <input id="mutation-date" type="date" className={CHAMP} value={souhaitee} onChange={(e) => setSouhaitee(e.target.value)} />
        </div>
      </div>
    </Modale>
  );
}

/** Étape préalable : l'agent à mettre en position ; la fenêtre des positions de son dossier s'ouvre ensuite. */
function ChoixAgent({ agents, onClose, onChoisi }: { agents: Donnees["agents"]; onClose: () => void; onChoisi: (agent: Donnees["agents"][number]) => void }) {
  const [matricule, setMatricule] = useState("");
  const [erreur, setErreur] = useState("");
  return (
    <Modale
      titre="Mettre un agent en position"
      sousTitre="Détachement, mise à disposition, disponibilité ou hors-cadre."
      icone="event_busy"
      onClose={onClose}
      libelleValider="Continuer"
      erreur={erreur || undefined}
      onSubmit={() => {
        const agent = agents.find((item) => item.matricule === matricule);
        if (!agent) setErreur("Choisissez un agent.");
        else onChoisi(agent);
      }}
    >
      <label className={LIBELLE} htmlFor="position-agent">Agent</label>
      <Select id="position-agent" className={CHAMP} value={matricule} onChange={(e) => setMatricule(e.target.value)} recherche>
        <option value="">Choisir un agent</option>
        {agents.map((agent) => <option key={agent.matricule} value={agent.matricule}>{agent.nom_complet} · {agent.matricule} · {agent.structure}</option>)}
      </Select>
    </Modale>
  );
}
