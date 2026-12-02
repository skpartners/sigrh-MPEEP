import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api } from "../../api/client";
import { Chargement } from "../../ui/Chargement";
import { dateCourte, nombre, pluriel } from "../../ui/format";
import { Icone } from "../../ui/Icone";
import { usePagination } from "../../ui/Pagination";
import { TableauListe } from "../dotation/commun";
import { CARTE, Etat, TITRE_PARTIE } from "./EtatsPersonnel";

type Fiche = { matricule: string; nom_complet: string; structure: string };
type Equipe = {
  date: string;
  effectif: number;
  presence: {
    presents: number;
    absents: number;
    agents: (Fiche & { situation: string; present: boolean; jusqu_au: string | null; reprise: boolean })[];
  };
  a_venir: (Fiche & { nature: string; type: "conge" | "permission"; debut: string; fin: string | null; statut: string; accorde: boolean })[];
  soldes: (Fiche & { restant: number; reliquat: number; exercices: { annee: number; restant: number; reliquat: boolean }[] })[];
  plan_conges: null | {
    exercice: number;
    statut: string;
    limite_agents: string | null;
    limite_hierarchie: string | null;
    saisis: number;
    chez_moi: number;
    agents: (Fiche & { etat: string; saisi: boolean; chez_moi: boolean; chez: string; periodes: { debut: string; fin: string }[] })[];
  };
  echeances: (Fiche & { position: string; accueil: string; fin: string; jours: number })[];
  departs: (Fiche & { grade: string; fonction: string; date_limite: string; age_limite: number; atteinte: boolean; dossier: string })[];
  formation: {
    collecte: null | { annee: number; date_limite: string; ouverte: boolean; besoins: number; ras: number; sans_reponse: Fiche[] };
    inscriptions: (Fiche & { module: string; debut: string | null; fin: string | null; lieu: string; etat: string; en_cours: boolean })[];
  };
};

const TONS = {
  positif: "bg-primary-fixed text-on-primary-fixed",
  alerte: "bg-error-container text-on-error-container",
  neutre: "bg-surface-container text-on-surface-variant",
} as const;
const NOTE = "font-body-sm text-body-sm text-on-surface-variant";
const CELLULE = "py-3 pr-4";

function Pastille({ ton = "neutre", children }: { ton?: keyof typeof TONS; children: ReactNode }) {
  return <span className={`inline-block px-2 py-0.5 rounded-full font-label-sm text-label-sm whitespace-nowrap ${TONS[ton]}`}>{children}</span>;
}

/** Nom de l'agent, sans lien : le responsable ne consulte pas le profil de ses agents. */
function Agent({ fiche }: { fiche: Fiche }) {
  return (
    <>
      <span className="font-semibold block text-on-surface">{fiche.nom_complet}</span>
      <span className="text-on-surface-variant">{fiche.matricule}{fiche.structure ? ` · ${fiche.structure}` : ""}</span>
    </>
  );
}

/** Choix d'une vue de la liste, sous forme de boutons bascules. */
function Vues<T extends string>({ valeur, options, onChange, libelle }: { valeur: T; options: { code: T; libelle: string }[]; onChange: (v: T) => void; libelle: string }) {
  return (
    <div role="group" aria-label={libelle} className="inline-flex rounded-lg bg-surface-container-low p-1 gap-1">
      {options.map((option) => (
        <button
          key={option.code}
          type="button"
          aria-pressed={valeur === option.code}
          className={`h-8 px-3 rounded-md font-label-md text-label-md transition-colors ${valeur === option.code ? "bg-surface-container-lowest text-primary shadow-sm font-semibold" : "text-on-surface-variant hover:text-on-surface"}`}
          onClick={() => onChange(option.code)}
        >
          {option.libelle}
        </button>
      ))}
    </div>
  );
}

/** Mon équipe : présence du jour, congés, carrière et formation des agents que le responsable encadre. */
export function SectionsEquipe() {
  const requete = useQuery({ queryKey: ["dashboard-equipe"], queryFn: () => api<Equipe>("/api/v1/dashboard/equipe/") });
  const d = requete.data;
  if (requete.isError && !d) return <p role="alert" className={`${CARTE} text-error`}>Les informations de l'équipe n'ont pas pu être chargées.</p>;
  if (!d) return <div className={CARTE}><Chargement libelle="Chargement de l'équipe…" /></div>;
  if (d.effectif === 0) {
    return (
      <div className={`${CARTE} text-center`}>
        <Icone nom="groups" className="text-3xl text-primary" />
        <p className="font-label-lg text-label-lg text-on-surface mt-1">Aucun agent n'est rattaché à votre équipe</p>
        <p className={NOTE}>Les agents de la structure que vous dirigez apparaîtront ici.</p>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-6">
      <h2 className={TITRE_PARTIE}><Icone nom="today" className="text-2xl" />I. L'équipe au quotidien</h2>
      <Presence presence={d.presence} />
      <AVenir lignes={d.a_venir} />

      <h2 className={TITRE_PARTIE}><Icone nom="beach_access" className="text-2xl" />II. Congés</h2>
      <Soldes lignes={d.soldes} />
      <PlanConges plan={d.plan_conges} />

      <h2 className={TITRE_PARTIE}><Icone nom="badge" className="text-2xl" />III. Carrière</h2>
      <Echeances lignes={d.echeances} />
      <Departs lignes={d.departs} />

      <h2 className={TITRE_PARTIE}><Icone nom="school" className="text-2xl" />IV. Formation</h2>
      <Collecte collecte={d.formation.collecte} />
      <Formations lignes={d.formation.inscriptions} />
    </div>
  );
}

function Presence({ presence }: { presence: Equipe["presence"] }) {
  const [vue, setVue] = useState<"absents" | "tous">(presence.absents ? "absents" : "tous");
  const lignes = vue === "absents" ? presence.agents.filter((agent) => !agent.present) : presence.agents;
  const page = usePagination(lignes, vue);
  return (
    <Etat titre="Qui est là aujourd'hui">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <p className="font-body-md text-body-md text-on-surface">
          <span className="font-bold">{pluriel(presence.presents, "agent")}</span> au poste
          {" · "}
          <span className={presence.absents ? "font-bold text-error" : "font-bold"}>{nombre(presence.absents)}</span> absent{presence.absents > 1 ? "s" : ""} ou hors du poste
        </p>
        <Vues
          libelle="Agents affichés"
          valeur={vue}
          onChange={setVue}
          options={[{ code: "absents", libelle: `Absents (${presence.absents})` }, { code: "tous", libelle: "Toute l'équipe" }]}
        />
      </div>
      <TableauListe colonnes={["Agent", "Situation du jour", "Retour prévu"]} vide={lignes.length ? null : "Toute l'équipe est au poste aujourd'hui."} page={{ ...page, libelle: "agent" }}>
        {page.visibles.map((agent) => (
          <tr key={agent.matricule} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={agent} /></td>
            <td className={CELLULE}><Pastille ton={agent.present ? "positif" : "neutre"}>{agent.situation}</Pastille></td>
            <td className={`${CELLULE} whitespace-nowrap`}>
              {agent.jusqu_au ? (agent.reprise ? `Reprise le ${dateCourte(agent.jusqu_au)}` : `Jusqu'au ${dateCourte(agent.jusqu_au)}`) : "—"}
            </td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function AVenir({ lignes }: { lignes: Equipe["a_venir"] }) {
  const page = usePagination(lignes, "a-venir");
  return (
    <Etat titre="Congés et permissions des 30 prochains jours">
      <p className={`${NOTE} mb-4`}>Les départs accordés et ceux encore en circuit de validation, pour organiser le service.</p>
      <TableauListe colonnes={["Agent", "Nature", "Période", "Statut"]} vide={lignes.length ? null : "Aucun congé ni permission ne commence dans les 30 prochains jours."} page={{ ...page, libelle: "départ" }}>
        {page.visibles.map((ligne, index) => (
          <tr key={`${ligne.matricule}-${ligne.debut}-${index}`} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={ligne} /></td>
            <td className={CELLULE}>{ligne.nature}</td>
            <td className={`${CELLULE} whitespace-nowrap`}>
              Du {dateCourte(ligne.debut)}
              {ligne.fin ? <span className="block text-on-surface-variant">{ligne.type === "conge" ? `Reprise le ${dateCourte(ligne.fin)}` : `Au ${dateCourte(ligne.fin)}`}</span> : null}
            </td>
            <td className={CELLULE}><Pastille ton={ligne.accorde ? "positif" : "neutre"}>{ligne.statut}</Pastille></td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function Soldes({ lignes }: { lignes: Equipe["soldes"] }) {
  const page = usePagination(lignes, "soldes");
  const reliquats = lignes.filter((ligne) => ligne.reliquat > 0).length;
  return (
    <Etat titre="Soldes de congés">
      <p className={`${NOTE} mb-4`}>
        Jours de congé annuel restant à prendre.
        {reliquats ? ` ${pluriel(reliquats, "agent")} ${reliquats > 1 ? "ont" : "a"} encore des reliquats d'exercices anciens : à faire prendre en priorité.` : ""}
      </p>
      <TableauListe colonnes={["Agent", "Jours restants", "Dont reliquats", "Par exercice"]} vide={lignes.length ? null : "Aucun jour de congé ne reste à prendre."} page={{ ...page, libelle: "agent" }}>
        {page.visibles.map((ligne) => (
          <tr key={ligne.matricule} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={ligne} /></td>
            <td className={`${CELLULE} font-bold tabular-nums`}>{nombre(ligne.restant)} j</td>
            <td className={`${CELLULE} tabular-nums`}>{ligne.reliquat ? <span className="font-semibold text-error">{nombre(ligne.reliquat)} j</span> : "—"}</td>
            <td className={CELLULE}>
              <span className="flex flex-wrap gap-1.5">
                {ligne.exercices.map((exercice) => (
                  <Pastille key={exercice.annee} ton={exercice.reliquat ? "alerte" : "neutre"}>{exercice.annee} · {exercice.restant} j</Pastille>
                ))}
              </span>
            </td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function PlanConges({ plan }: { plan: Equipe["plan_conges"] }) {
  const [vue, setVue] = useState<"tous" | "attente" | "moi">("tous");
  const agents = plan?.agents ?? [];
  const lignes = vue === "attente" ? agents.filter((agent) => !agent.saisi) : vue === "moi" ? agents.filter((agent) => agent.chez_moi) : agents;
  const page = usePagination(lignes, vue);
  if (!plan) {
    return <Etat titre="Plan de congés"><p className={NOTE}>Aucune campagne de planification des congés n'a encore été ouverte.</p></Etat>;
  }
  const sansDates = agents.length - plan.saisis;
  return (
    <Etat titre={`Plan de congés ${plan.exercice}`}>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div className="space-y-1">
          <p className="font-body-md text-body-md text-on-surface">
            <span className="font-bold">{nombre(plan.saisis)}</span> sur {pluriel(agents.length, "agent")} ont saisi leurs dates
            {plan.chez_moi ? <> · <span className="font-bold text-error">{nombre(plan.chez_moi)}</span> attendent votre avis</> : null}
          </p>
          <p className={NOTE}>
            Campagne : {plan.statut}
            {plan.limite_agents ? ` · saisie des agents jusqu'au ${dateCourte(plan.limite_agents)}` : ""}
            {plan.limite_hierarchie ? ` · avis des responsables jusqu'au ${dateCourte(plan.limite_hierarchie)}` : ""}
          </p>
        </div>
        <Vues
          libelle="Agents affichés"
          valeur={vue}
          onChange={setVue}
          options={[
            { code: "tous", libelle: "Toute l'équipe" },
            { code: "attente", libelle: `Sans dates (${sansDates})` },
            { code: "moi", libelle: `À mon avis (${plan.chez_moi})` },
          ]}
        />
      </div>
      <TableauListe colonnes={["Agent", "Où en est le plan", "Dates retenues"]} vide={lignes.length ? null : "Aucun agent dans cette vue."} page={{ ...page, libelle: "agent" }}>
        {page.visibles.map((agent) => (
          <tr key={agent.matricule} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={agent} /></td>
            <td className={CELLULE}>
              <Pastille ton={!agent.saisi || agent.chez_moi ? "alerte" : "neutre"}>{agent.chez_moi ? "À votre avis" : agent.etat}</Pastille>
              {agent.chez && !agent.chez_moi ? <span className="block text-on-surface-variant mt-1">{agent.chez}</span> : null}
            </td>
            <td className={`${CELLULE} whitespace-nowrap`}>
              {agent.periodes.length
                ? agent.periodes.map((periode) => <span key={periode.debut} className="block">Du {dateCourte(periode.debut)}, reprise le {dateCourte(periode.fin)}</span>)
                : "—"}
            </td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function Echeances({ lignes }: { lignes: Equipe["echeances"] }) {
  const page = usePagination(lignes, "echeances");
  return (
    <Etat titre="Échéances de position des 90 prochains jours">
      <p className={`${NOTE} mb-4`}>Détachements, mises à disposition, disponibilités et positions hors-cadre qui prennent fin : préparez le retour ou le renouvellement.</p>
      <TableauListe colonnes={["Agent", "Position", "Fin", "Reste"]} vide={lignes.length ? null : "Aucune position ne prend fin dans les 90 prochains jours."} page={{ ...page, libelle: "échéance" }}>
        {page.visibles.map((ligne) => (
          <tr key={`${ligne.matricule}-${ligne.fin}`} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={ligne} /></td>
            <td className={CELLULE}>{ligne.position}{ligne.accueil ? <span className="block text-on-surface-variant">{ligne.accueil}</span> : null}</td>
            <td className={`${CELLULE} whitespace-nowrap`}>{dateCourte(ligne.fin)}</td>
            <td className={CELLULE}><Pastille ton={ligne.jours <= 30 ? "alerte" : "neutre"}>{pluriel(ligne.jours, "jour")}</Pastille></td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function Departs({ lignes }: { lignes: Equipe["departs"] }) {
  const page = usePagination(lignes, "departs");
  return (
    <Etat titre="Départs à la retraite dans les 3 ans">
      <p className={`${NOTE} mb-4`}>Les agents qui atteignent la limite d'âge : la relève et la passation sont à préparer.</p>
      <TableauListe colonnes={["Agent", "Fonction", "Limite d'âge", "Date de départ", "Dossier de retraite"]} vide={lignes.length ? null : "Aucun départ à la retraite dans les 3 prochaines années."} page={{ ...page, libelle: "agent" }}>
        {page.visibles.map((ligne) => (
          <tr key={ligne.matricule} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={ligne} /></td>
            <td className={CELLULE}>{ligne.fonction || "—"}{ligne.grade ? <span className="block text-on-surface-variant">Grade {ligne.grade}</span> : null}</td>
            <td className={`${CELLULE} whitespace-nowrap`}>{ligne.age_limite} ans</td>
            <td className={`${CELLULE} whitespace-nowrap`}>
              <span className={ligne.atteinte ? "font-semibold text-error" : ""}>{dateCourte(ligne.date_limite)}</span>
              {ligne.atteinte ? <span className="block text-error">Limite atteinte</span> : null}
            </td>
            <td className={CELLULE}>{ligne.dossier}</td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}

function Collecte({ collecte }: { collecte: Equipe["formation"]["collecte"] }) {
  const page = usePagination(collecte?.sans_reponse ?? [], "collecte");
  if (!collecte) {
    return <Etat titre="Collecte des besoins de formation"><p className={NOTE}>Aucune collecte des besoins de formation n'a encore été lancée.</p></Etat>;
  }
  const attente = collecte.sans_reponse.length;
  return (
    <Etat titre={`Collecte des besoins de formation ${collecte.annee}`}>
      <div className="flex flex-wrap items-center gap-2 mb-2">
        <Pastille ton={collecte.ouverte ? "positif" : "neutre"}>{collecte.ouverte ? `Ouverte jusqu'au ${dateCourte(collecte.date_limite)}` : "Close"}</Pastille>
        <Pastille>{pluriel(collecte.besoins, "agent")} avec des besoins</Pastille>
        <Pastille>{nombre(collecte.ras)} RAS</Pastille>
        <Pastille ton={attente ? "alerte" : "positif"}>{attente ? `${nombre(attente)} sans réponse` : "Toute l'équipe a répondu"}</Pastille>
      </div>
      {attente ? (
        <>
          <p className={`${NOTE} mb-4`}>{collecte.ouverte ? "Rappelez-leur de répondre depuis leur profil, onglet Formation, avant la date limite." : "Ces agents n'ont pas répondu avant la clôture."}</p>
          <TableauListe colonnes={["Agent sans réponse"]} vide={null} page={{ ...page, libelle: "agent" }}>
            {page.visibles.map((agent) => (
              <tr key={agent.matricule} className="border-b border-hairline text-on-surface align-top">
                <td className={CELLULE}><Agent fiche={agent} /></td>
              </tr>
            ))}
          </TableauListe>
        </>
      ) : null}
    </Etat>
  );
}

function Formations({ lignes }: { lignes: Equipe["formation"]["inscriptions"] }) {
  const page = usePagination(lignes, "formations");
  return (
    <Etat titre="Formations en cours et à venir">
      <TableauListe colonnes={["Agent", "Module", "Dates", "Lieu", "Candidature"]} vide={lignes.length ? null : "Aucun agent de l'équipe n'est inscrit à une formation en cours ou à venir."} page={{ ...page, libelle: "inscription" }}>
        {page.visibles.map((ligne, index) => (
          <tr key={`${ligne.matricule}-${ligne.module}-${index}`} className="border-b border-hairline text-on-surface align-top">
            <td className={CELLULE}><Agent fiche={ligne} /></td>
            <td className={CELLULE}>{ligne.module}{ligne.en_cours ? <span className="block mt-1"><Pastille ton="positif">En cours</Pastille></span> : null}</td>
            <td className={`${CELLULE} whitespace-nowrap`}>{ligne.debut ? `Du ${dateCourte(ligne.debut)}` : "À planifier"}{ligne.fin ? <span className="block text-on-surface-variant">au {dateCourte(ligne.fin)}</span> : null}</td>
            <td className={CELLULE}>{ligne.lieu || "—"}</td>
            <td className={CELLULE}>{ligne.etat}</td>
          </tr>
        ))}
      </TableauListe>
    </Etat>
  );
}
