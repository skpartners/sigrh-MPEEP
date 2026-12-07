import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, api } from "../api/client";
import { Chargement } from "../ui/Chargement";
import { dateCourte, pluriel } from "../ui/format";
import { Icone } from "../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../ui/Modale";
import { useAction } from "../ui/useAction";
import { AppChrome } from "./AppChrome";
import { ENTETE_PAGE, LISTE_FIXE } from "./grh/ui";

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1";
const CARTE = "rounded-xl border border-hairline bg-surface-container-lowest";
const CHAMP = "w-full rounded-lg border border-outline-variant bg-surface-container-lowest px-3 py-2 text-on-surface focus:outline-none focus:ring-2 focus:ring-primary resize-y";

type Statut = "ouvert" | "en_cours" | "resolu";
type Ticket = {
  id: number;
  reference: string;
  nom: string;
  matricule: string;
  courriel: string;
  telephone: string;
  categorie: string;
  categorie_libelle: string;
  objet: string;
  description: string;
  statut: Statut;
  statut_libelle: string;
  cree_le: string;
  resolu_le: string | null;
  reponse: string;
  traite_par: string;
  connecte: boolean;
};
type FileTickets = { ouverts: number; en_cours: number; resolus: number; tickets: Ticket[] };

const TON_STATUT: Record<Statut, string> = {
  ouvert: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
  en_cours: "bg-primary/10 text-primary",
  resolu: "bg-surface-container text-on-surface-variant",
};

function depuis(iso: string): string {
  const jours = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  return jours <= 0 ? "aujourd'hui" : `il y a ${pluriel(jours, "jour")}`;
}

/**
 * La file des tickets déposés depuis la page d'accueil, réservée à l'administrateur : il prend un ticket en charge, le résout et
 * laisse une réponse (le demandeur connecté en est notifié ; les autres sont rappelés par le courriel ou le téléphone laissés).
 */
export function TicketsDsiScreen() {
  const file = useQuery({ queryKey: ["tickets-dsi"], queryFn: () => api<FileTickets>("/api/v1/tickets/", { cache: "no-store" }) });
  const [onglet, setOnglet] = useState<"a_traiter" | "resolus">("a_traiter");
  const [choisi, setChoisi] = useState<number | null>(null);

  const donnees = file.data;
  const lignes = (donnees?.tickets ?? []).filter((ticket) => (onglet === "resolus") === (ticket.statut === "resolu"));
  const aTraiter = donnees ? donnees.ouverts + donnees.en_cours : 0;
  const selection = lignes.find((ticket) => ticket.id === choisi) ?? lignes[0] ?? null;
  const refus = file.error instanceof ApiError && file.error.status === 403;

  return (
    <AppChrome>
      <div className={PAGE}>
        <div className={ENTETE_PAGE}>
          <p className="font-body-md text-body-md text-on-surface-variant">
            Les demandes d'assistance déposées depuis la page d'accueil : difficultés de connexion, d'enrôlement ou de synchronisation d'un matricule.
          </p>
        </div>

        {file.isPending ? <Chargement libelle="Chargement des tickets…" /> : null}
        {file.isError ? (
          <p className="font-body-md text-body-md text-error" role="alert">
            {refus ? "Les tickets DSI sont réservés à l'administrateur." : "Les tickets n'ont pas pu être chargés."}
          </p>
        ) : null}

        {donnees ? (
          <>
            <div role="tablist" className="mb-4 inline-flex gap-1 rounded-lg border border-hairline bg-surface-container-low p-1">
              {([["a_traiter", "À traiter", aTraiter], ["resolus", "Résolus", donnees.resolus]] as const).map(([code, libelle, nombre]) => (
                <button
                  key={code}
                  type="button"
                  role="tab"
                  aria-selected={onglet === code}
                  onClick={() => { setOnglet(code); setChoisi(null); }}
                  className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 font-label-md text-label-md ${onglet === code ? "bg-surface-container-lowest font-bold text-primary shadow-sm" : "text-on-surface-variant hover:text-on-surface"}`}
                >
                  {libelle}
                  <span className="font-code-num text-code-num">{nombre}</span>
                </button>
              ))}
            </div>

            {lignes.length === 0 ? (
              <section className={`${CARTE} max-w-3xl p-6 sm:p-8`}>
                <p className="font-body-md text-body-md text-on-surface-variant">
                  {onglet === "a_traiter" ? "Aucun ticket à traiter : la file est vide." : "Aucun ticket résolu pour le moment."}
                </p>
              </section>
            ) : (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                <nav aria-label="Tickets" className={`${LISTE_FIXE} lg:col-span-5`}>
                  {lignes.map((ticket) => (
                    <button
                      key={ticket.id}
                      type="button"
                      aria-current={ticket.id === selection?.id}
                      onClick={() => setChoisi(ticket.id)}
                      className={`w-full rounded-xl border p-4 text-left transition-colors ${ticket.id === selection?.id ? "border-primary bg-surface-container-lowest ring-1 ring-primary" : "border-hairline bg-surface-container-lowest hover:bg-surface-container-low"}`}
                    >
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="font-code-num text-label-sm text-on-surface-variant">{ticket.reference}</span>
                        <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[ticket.statut]}`}>{ticket.statut_libelle}</span>
                      </span>
                      <span className="mt-1 block font-label-lg text-label-lg font-bold text-on-surface">{ticket.objet}</span>
                      <span className="mt-0.5 block font-body-sm text-body-sm text-on-surface-variant">
                        {ticket.nom}{ticket.matricule ? ` · ${ticket.matricule}` : ""} · {depuis(ticket.cree_le)}
                      </span>
                    </button>
                  ))}
                </nav>
                <div className="min-w-0 lg:col-span-7">{selection ? <DetailTicket key={selection.id} ticket={selection} /> : null}</div>
              </div>
            )}
          </>
        ) : null}
      </div>
    </AppChrome>
  );
}

function Rubrique({ libelle, children }: { libelle: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="font-label-sm text-label-sm text-on-surface-variant">{libelle}</dt>
      <dd className="font-body-md text-body-md text-on-surface">{children}</dd>
    </div>
  );
}

function DetailTicket({ ticket }: { ticket: Ticket }) {
  const { agir } = useAction();
  const [reponse, setReponse] = useState(ticket.reponse);
  const route = `/api/v1/tickets/${ticket.id}/`;

  function changer(statut: Statut, succes: string) {
    return agir<Ticket>({ attente: "Mise à jour du ticket…", route, methode: "PATCH", corps: { statut, reponse }, succes });
  }

  return (
    <section className={`${CARTE} space-y-5 p-5 sm:p-6`}>
      <header>
        <p className="flex flex-wrap items-center gap-2">
          <span className="font-code-num text-label-sm text-on-surface-variant">{ticket.reference}</span>
          <span className={`rounded-full px-2 py-0.5 font-label-sm text-label-sm ${TON_STATUT[ticket.statut]}`}>{ticket.statut_libelle}</span>
          <span className="rounded bg-surface-container px-2 py-0.5 font-label-sm text-label-sm text-on-surface-variant">{ticket.categorie_libelle}</span>
        </p>
        <h2 className="mt-1 font-headline-sm text-headline-sm font-bold text-on-surface">{ticket.objet}</h2>
      </header>

      <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
        <Rubrique libelle="Demandeur">
          {ticket.nom}
          {ticket.connecte ? <span className="ml-2 rounded bg-primary/10 px-1.5 py-0.5 font-label-sm text-label-sm text-primary">Connecté</span> : null}
        </Rubrique>
        <Rubrique libelle="Matricule">{ticket.matricule || "—"}</Rubrique>
        <Rubrique libelle="Courriel">
          {ticket.courriel ? <a className="text-primary hover:underline" href={`mailto:${ticket.courriel}?subject=${encodeURIComponent(`${ticket.reference} — ${ticket.objet}`)}`}>{ticket.courriel}</a> : "—"}
        </Rubrique>
        <Rubrique libelle="Téléphone">
          {ticket.telephone ? <a className="text-primary hover:underline" href={`tel:${ticket.telephone.replace(/\s/g, "")}`}>{ticket.telephone}</a> : "—"}
        </Rubrique>
        <Rubrique libelle="Déposé le">{dateCourte(ticket.cree_le)} · {depuis(ticket.cree_le)}</Rubrique>
        <Rubrique libelle={ticket.resolu_le ? "Résolu le" : "Pris en charge par"}>
          {ticket.resolu_le ? `${dateCourte(ticket.resolu_le)}${ticket.traite_par ? ` · ${ticket.traite_par}` : ""}` : ticket.traite_par || "—"}
        </Rubrique>
      </dl>

      <div>
        <p className="font-label-sm text-label-sm text-on-surface-variant">Description</p>
        <p className="mt-1 whitespace-pre-wrap font-body-md text-body-md text-on-surface">{ticket.description}</p>
      </div>

      <label className="block space-y-1">
        <span className="font-label-sm text-label-sm text-on-surface-variant">Réponse ou note de résolution</span>
        <textarea className={CHAMP} rows={4} maxLength={2000} value={reponse} onChange={(evenement) => setReponse(evenement.target.value)} placeholder="Ce qui a été fait, ou ce que le demandeur doit faire. Il en est notifié s'il était connecté." />
      </label>

      <div className="flex flex-wrap items-center gap-2">
        {ticket.statut === "ouvert" ? (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => void changer("en_cours", "Ticket pris en charge")}>
            <Icone nom="play_arrow" className="text-lg" />Prendre en charge
          </button>
        ) : null}
        {ticket.statut !== "resolu" ? (
          <button type="button" className={BOUTON_PRIMAIRE} onClick={() => void changer("resolu", "Ticket résolu")}>
            <Icone nom="check_circle" className="text-lg" />Marquer résolu
          </button>
        ) : (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => void changer("en_cours", "Ticket rouvert")}>
            <Icone nom="undo" className="text-lg" />Rouvrir
          </button>
        )}
        {reponse !== ticket.reponse ? (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => void changer(ticket.statut, "Note enregistrée")}>
            Enregistrer la note
          </button>
        ) : null}
      </div>
    </section>
  );
}
