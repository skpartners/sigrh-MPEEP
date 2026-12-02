import { useQuery } from "@tanstack/react-query";
import { useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, mediaUrl, telecharger } from "../api/client";
import type { Dashboard, Kpi, SessionUser, Ton } from "../api/types";
import { Pagination, usePagination } from "../ui/Pagination";
import { Portrait } from "../ui/PhotoProfil";
import { useFeedback, wait } from "../ui/Feedback";
import { useAction } from "../ui/useAction";
import { EASE_IN, EASE_OUT, Skeleton, reducedMotion } from "../ui/Motion";
import { AppChrome } from "./AppChrome";
import { BoutonExcel } from "./dashboard/Etats";
import { EtatsPersonnel } from "./dashboard/EtatsPersonnel";
import { SectionsEquipe } from "./dashboard/SectionsEquipe";
import { exporterVisas } from "./dashboard/exportsTdb";
import { Icone } from "../ui/Icone";

/** Actes affichés par page dans la file des visas. */
const VISAS_PAR_PAGE = 2;
const CARD = "bg-surface-container-lowest rounded-xl border border-hairline";

const CATEGORIE_ICONE: Record<string, string> = {
  carriere: "arrow_upward",
  social: "real_estate_agent",
  conge: "beach_access",
  formation: "school",
};
/** Où lire le tableau de bord : celui de Mon équipe (périmètre du responsable) ou celui de la GRH (tout le personnel). */
const SOURCES = {
  equipe: { cle: ["dashboard"], base: "/api/v1/dashboard/" },
  grh: { cle: ["dashboard", "grh"], base: "/api/v1/grh/tableau-de-bord/" },
} as const;
export type PorteeTableau = keyof typeof SOURCES;

export function DashboardScreen({ portee = "equipe" }: { portee?: PorteeTableau }) {
  const feedback = useFeedback();
  const source = SOURCES[portee];
  const equipe = portee === "equipe";
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<SessionUser>("/api/v1/me/"), staleTime: Infinity });
  const tableau = useQuery({ queryKey: source.cle, queryFn: () => api<Dashboard>(source.base) });
  const data = tableau.data;

  async function exporterPilotage() {
    const exercice = data?.exercice ?? new Date().getFullYear();
    await feedback.run(
      "Préparation du rapport…",
      () => telecharger(`${source.base}rapport/`, `rapport-pilotage-${exercice}.pdf`),
      { success: { title: "Rapport exporté" }, error: "L'export n'a pas abouti" },
    );
  }

  return (
    <AppChrome>
      <div className="w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1">
        <div className="flex flex-col w-full gap-6">
          {/* Bandeau de pilotage : qui, quel exercice, quelle campagne, et l'export du rapport. */}
          <header className="relative overflow-hidden rounded-xl bg-primary-container text-on-primary-container px-5 py-6 sm:px-8 sm:py-7">
            <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-5">
              <div className="min-w-0 space-y-2">
                <h1 className="font-headline-xl text-headline-xl text-balance">
                  {me.data ? `Bonjour, ${me.data.nom_complet}` : "Bonjour"}
                </h1>
                <p className="font-body-md text-body-md text-on-primary/80 flex flex-wrap items-center gap-x-3 gap-y-1">
                  {me.data ? (
                    <>
                      <span>{me.data.fonction}</span>
                      <span className="w-1 h-1 rounded-full bg-on-primary/50" aria-hidden="true"></span>
                      <span className="tabular-nums">Matricule {me.data.matricule}</span>
                      <span className="w-1 h-1 rounded-full bg-on-primary/50" aria-hidden="true"></span>
                    </>
                  ) : null}
                  <span>Exercice {data?.exercice ?? new Date().getFullYear()}</span>
                  <span className="w-1 h-1 rounded-full bg-on-primary/50" aria-hidden="true"></span>
                  <span>{portee === "grh" ? "Tout le personnel du ministère" : "Mon équipe"}</span>
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                {data?.campagne?.libelle ? (
                  <p className="flex items-center gap-2.5 rounded-lg bg-on-primary/10 px-3.5 py-2 font-body-sm text-body-sm">
                    <Icone nom="event" className="text-xl" />
                    <span className="leading-tight">
                      <span className="block font-semibold">{data.campagne.libelle}</span>
                      {data.campagne.cloture ? <span className="block text-on-primary/80">Clôture : {data.campagne.cloture}</span> : null}
                    </span>
                  </p>
                ) : null}
                {/* Le rapport 360 est un outil de pilotage GRH : il reste au tableau de bord de la GRH. */}
                {equipe ? null : (
                  <button
                    type="button"
                    className="inline-flex items-center gap-2 h-10 px-4 rounded-lg bg-surface-container-lowest text-primary font-label-lg text-label-lg shadow-sm transition-transform duration-150 hover:-translate-y-px active:translate-y-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-primary"
                    onClick={() => void exporterPilotage()}
                  >
                    <Icone nom="picture_as_pdf" className="text-xl" />
                    Rapport 360
                  </button>
                )}
              </div>
            </div>
          </header>

          {tableau.isError ? (
            <div className={`${CARD} p-6`} role="alert">
              <p className="font-label-lg text-label-lg text-error">Le tableau de bord n'a pas pu être chargé.</p>
              <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">Vérifiez votre connexion au réseau ministériel.</p>
              <button type="button" className="mt-3 h-8 px-3 rounded bg-primary-container text-on-primary-container font-label-md text-label-md hover:bg-primary" onClick={() => tableau.refetch()}>
                Réessayer
              </button>
            </div>
          ) : null}

          <BandeIndicateurs kpis={data?.kpis} />

          {/* Mon équipe : les visas du responsable sont dans « Demandes en attente de validation » ; la file des visas DRH reste à la GRH. */}
          {equipe ? <SectionsEquipe /> : <FileVisas visas={data?.visas} signatureUrl={me.data?.signature_url ?? ""} />}

          <EtatsPersonnel base={`${source.base}etats/`} equipe={equipe} />

        </div>
      </div>
    </AppChrome>
  );
}

const TON_PASTILLE: Record<Ton, string> = {
  primary: "bg-primary-fixed text-on-primary-fixed",
  secondary: "bg-secondary-fixed text-on-secondary-fixed",
  tertiary: "bg-tertiary-fixed text-on-tertiary-fixed",
};
const TON_BADGE: Record<Kpi["badge_ton"], string> = {
  positif: "bg-primary-fixed text-on-primary-fixed",
  alerte: "bg-error-container text-on-error-container",
  neutre: "bg-surface-container text-on-surface-variant",
};

/** Les indicateurs clés en une seule bande : des filets les séparent, la place se partage selon la largeur réelle. */
function BandeIndicateurs({ kpis }: { kpis: Kpi[] | undefined }) {
  if (kpis && kpis.length === 0) return null;
  return (
    <section aria-label="Indicateurs clés" className="rounded-xl border border-hairline bg-hairline overflow-hidden">
      <ul className="grid gap-px grid-cols-[repeat(auto-fit,minmax(min(100%,15rem),1fr))]">
        {kpis === undefined
          ? [0, 1, 2, 3].map((index) => (
              <li key={index} className="bg-surface-container-lowest p-5"><Skeleton className="h-24 rounded-lg" /></li>
            ))
          : kpis.map((kpi) => (
              <li key={kpi.libelle} className="motion-content bg-surface-container-lowest p-5 flex flex-col gap-3 min-w-0">
                <div className="flex items-center justify-between gap-3">
                  <span className="flex items-center gap-2.5 min-w-0">
                    <span className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${TON_PASTILLE[kpi.ton] ?? TON_PASTILLE.primary}`}>
                      <Icone nom={kpi.icone} className="text-xl" />
                    </span>
                    <span className="font-label-lg text-label-lg text-on-surface-variant">{kpi.libelle}</span>
                  </span>
                  {kpi.badge ? (
                    <span className={`font-label-sm text-label-sm px-2 py-0.5 rounded-full whitespace-nowrap ${TON_BADGE[kpi.badge_ton] ?? TON_BADGE.neutre}`}>{kpi.badge}</span>
                  ) : null}
                </div>
                <p className="flex items-baseline gap-1.5">
                  <span className="font-headline-xl text-headline-xl text-on-surface tabular-nums">{kpi.valeur}</span>
                  {kpi.unite ? <span className="font-body-md text-body-md text-on-surface-variant">{kpi.unite}</span> : null}
                </p>
                {kpi.jauge ? (
                  <div>
                    <div
                      className="h-1.5 rounded-full bg-surface-container overflow-hidden"
                      role="progressbar"
                      aria-valuenow={Math.round(kpi.jauge.pourcentage)}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-label={kpi.libelle}
                    >
                      <div className="h-full rounded-full bg-primary motion-fill" style={{ width: `${Math.min(100, Math.max(2, kpi.jauge.pourcentage))}%` }} />
                    </div>
                    <div className="mt-1.5 flex justify-between gap-2 font-label-sm text-label-sm text-on-surface-variant">
                      <span>{kpi.jauge.gauche}</span>
                      <span>{kpi.jauge.droite}</span>
                    </div>
                  </div>
                ) : null}
                {kpi.ventilation?.length ? (
                  <dl className="grid grid-cols-[repeat(auto-fit,minmax(6.5rem,1fr))] gap-2 border-t border-hairline pt-3">
                    {kpi.ventilation.map((part) => (
                      <div key={part.libelle} className="min-w-0">
                        <dt className="font-label-sm text-label-sm text-on-surface-variant truncate">{part.libelle}</dt>
                        <dd className="font-label-lg text-label-lg font-semibold text-on-surface tabular-nums">{part.valeur}</dd>
                      </div>
                    ))}
                  </dl>
                ) : null}
                {kpi.detail || kpi.tendance ? (
                  <p className="font-body-sm text-body-sm text-on-surface-variant mt-auto">
                    {kpi.detail}
                    {kpi.detail && kpi.tendance ? " · " : ""}
                    {kpi.tendance ? <span className="font-semibold text-on-surface">{kpi.tendance}</span> : null}
                  </p>
                ) : null}
              </li>
            ))}
      </ul>
    </section>
  );
}

type Visa = Dashboard["visas"][number];
type Traitement = "visa" | "complement";

const SCEAU: Record<Traitement, { libelle: string; style: string; toast: string }> = {
  visa: { libelle: "Visé", style: "border-primary text-primary bg-primary-fixed/80", toast: "Visa DRH apposé" },
  complement: { libelle: "Renvoyé", style: "border-secondary text-secondary bg-secondary-fixed/80", toast: "Demande de complément envoyée" },
};

/** File des visas : traiter un acte le scelle puis le retire de la file. */
function FileVisas({ visas, signatureUrl }: { visas: Dashboard["visas"] | undefined; signatureUrl: string }) {
  const [traites, setTraites] = useState<Set<number>>(() => new Set());
  const restants = useMemo(
    () => [...(visas ?? [])].filter((visa) => !traites.has(visa.id)).sort((a, b) => Number(b.urgent) - Number(a.urgent)),
    [visas, traites],
  );
  const urgents = restants.filter((visa) => visa.urgent).length;
  // Un acte traité quitte la file : la page reste la même, ou recule si elle se vide.
  const { page, pages, total, visibles, aller } = usePagination(restants, "visas", VISAS_PAR_PAGE);

  return (
    <section className={`${CARD} overflow-hidden flex flex-col`} aria-labelledby="titre-visas">
      <div className="p-5 flex flex-wrap items-center justify-between gap-3 bg-surface-container-low/40">
        <div className="flex items-center gap-2.5">
          <Icone nom="rule" className="text-primary text-2xl" />
          <div>
            <h2 id="titre-visas" className="font-headline-sm text-headline-sm text-on-surface">Actes en attente de votre visa</h2>
            {signatureUrl ? null : (
              <p className="font-label-sm text-label-sm text-error font-semibold mt-1">Déposez votre signature dans le menu de profil avant d'apposer un visa.</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
        {visas ? (
          <span className="font-code-num text-code-num px-2.5 py-1 rounded bg-secondary-fixed text-on-secondary-fixed font-bold" aria-live="polite">
            {/* Le compteur rebondit quand un acte quitte la file (pas au premier affichage). */}
            <span key={restants.length} className={traites.size > 0 ? "motion-bump" : undefined}>
              {urgents} urgent{urgents > 1 ? "s" : ""} sur {restants.length}
            </span>
          </span>
        ) : null}
          <BoutonExcel titre="Actes en attente de votre visa" onExporter={() => exporterVisas(restants)} disabled={!visas} />
        </div>
      </div>
      <ul className="p-5 space-y-4">
        {visas === undefined ? [0, 1, 2].map((index) => <li key={index}><Skeleton className="h-24 rounded-lg" /></li>) : null}
        {visas && restants.length === 0 ? (
          <li className="motion-content p-6 text-center">
            <Icone nom="task_alt" className="text-3xl text-primary" />
            <p className="font-label-lg text-label-lg text-on-surface mt-1">Aucun acte n'attend votre visa</p>
            <p className="font-body-sm text-body-sm text-on-surface-variant">La file est à jour.</p>
          </li>
        ) : null}
        {visibles.map((visa) => (
          <VisaLigne key={visa.id} visa={visa} signatureUrl={signatureUrl} onTraite={(id) => setTraites((ancien) => new Set(ancien).add(id))} />
        ))}
      </ul>
      <div className="mt-auto">
        <Pagination page={page} pages={pages} total={total} aller={aller} libelle="acte" />
      </div>
    </section>
  );
}

function VisaLigne({ visa, signatureUrl, onTraite }: { visa: Visa; signatureUrl: string; onTraite: (id: number) => void }) {
  const { agir, rafraichir } = useAction();
  const ref = useRef<HTMLLIElement>(null);
  const [sceau, setSceau] = useState<Traitement | null>(null);
  const [signatureApposee, setSignatureApposee] = useState("");

  async function traiter(mode: Traitement) {
    const question =
      mode === "visa"
        ? `Apposer votre visa sur l'acte de ${visa.agent.nom_complet} ?`
        : `Demander un complément pour le dossier de ${visa.agent.nom_complet} ?`;
    const reponse = await agir<{ reference: string; signature: string }>({
      confirmation: question,
      confirmLabel: mode === "visa" ? "Apposer le visa" : "Renvoyer",
      attente: mode === "visa" ? "Apposition du visa DRH…" : "Envoi de la demande de complément…",
      route: `/api/v1/visas/${visa.id}/decision/`,
      corps: { decision: mode },
      succes: SCEAU[mode].toast,
      detail: (r) => (r.reference ? `${visa.agent.nom_complet} · ${r.reference}` : `${visa.agent.nom_complet} a été notifié.`),
      // Les données ne se rafraîchissent qu'après la sortie animée de la ligne.
      rafraichir: false,
    });
    if (!reponse) return;

    // 1. La signature frappe la ligne. 2. La ligne glisse hors de la file. 3. L'espace se referme.
    if (mode === "visa" && reponse.signature) setSignatureApposee(reponse.signature);
    setSceau(mode);
    const el = ref.current;
    const reduit = reducedMotion();
    await wait(reduit ? 400 : 700);
    if (el && !reduit) {
      await el.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateX(56px)" }], {
        duration: 240,
        easing: EASE_IN,
        fill: "forwards",
      }).finished;
      const style = getComputedStyle(el);
      el.style.overflow = "hidden";
      await el.animate(
        [
          { height: `${el.offsetHeight}px`, marginTop: style.marginTop, paddingTop: style.paddingTop, paddingBottom: style.paddingBottom },
          { height: "0px", marginTop: "0px", paddingTop: "0px", paddingBottom: "0px" },
        ],
        { duration: 220, easing: EASE_OUT, fill: "forwards" },
      ).finished;
    }
    onTraite(visa.id);
    void rafraichir();
  }

  return (
    <li
      ref={ref}
      className={`motion-content relative p-4 rounded-lg transition-colors duration-300 flex flex-col md:flex-row md:items-center justify-between gap-4 ${sceau ? "bg-primary-fixed/40" : "bg-surface-container-low/50 hover:bg-surface-container-high/40"}`}
    >
      <div className="flex items-start gap-3.5 min-w-0">
        <Portrait agent={visa.agent} className="w-11 h-11 rounded-full bg-primary-fixed text-on-primary-fixed shrink-0 font-label-lg text-label-lg" />
        <div className="space-y-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Link to={`/app/dossiers/${encodeURIComponent(visa.agent.matricule)}`} className="font-label-lg text-label-lg text-on-surface font-semibold hover:text-primary hover:underline rounded">
              {visa.agent.nom_complet}
            </Link>
            <span className="font-code-num text-code-num text-on-surface-variant font-medium">Mat. {visa.agent.matricule}</span>
            <span className="font-label-sm text-label-sm px-2 py-0.5 rounded bg-surface-container text-primary font-bold">{visa.agent.organisme_sigle}</span>
          </div>
          <p className="font-body-sm text-body-sm text-on-surface font-medium flex items-start gap-1.5">
            <Icone nom={CATEGORIE_ICONE[visa.categorie] ?? "description"} className="text-base text-primary" />
            {visa.objet}
          </p>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-label-sm text-label-sm text-on-surface-variant">
            <span className={`flex items-center gap-1 ${visa.urgent ? "text-error font-bold" : ""}`}>
              <Icone nom="schedule" className="text-sm" />
              {visa.echeance}
            </span>
            <span aria-hidden="true">•</span>
            <span className="text-primary font-semibold flex items-center gap-1">
              <Icone nom="check_circle" className="text-sm" />
              {visa.visa_amont}
            </span>
          </div>
        </div>
      </div>
      <div className={`flex items-center gap-2 shrink-0 self-end md:self-center transition-opacity duration-200 ${sceau ? "opacity-0 pointer-events-none" : ""}`}>
        <button className="px-3 py-1.5 rounded bg-surface-container-high text-on-surface hover:bg-surface-container font-label-md text-label-md" type="button" onClick={() => traiter("complement")}>
          Complément
        </button>
        <button
          className="px-3.5 py-1.5 rounded bg-primary hover:bg-primary-container text-on-primary font-label-md text-label-md font-semibold shadow-sm flex items-center gap-1.5"
          type="button"
          onClick={() => traiter("visa")}
        >
          {signatureUrl ? (
            <img src={mediaUrl(signatureUrl)} alt="" className="h-5 max-w-[4.5rem] object-contain bg-white rounded-sm" />
          ) : (
            <Icone nom="draw" className="text-sm" />
          )}
          <span>Apposer le visa</span>
        </button>
      </div>
      {sceau ? (
        <span
          role="status"
          className={`visa-stamp absolute right-6 top-1/2 -mt-7 h-14 px-3 rounded-lg border-2 flex items-center gap-1.5 font-headline-sm text-headline-sm font-bold uppercase tracking-widest shadow-sm bg-white ${SCEAU[sceau].style}`}
        >
          {sceau === "visa" && signatureApposee ? (
            <img src={signatureApposee} alt="" className="h-10 max-w-[9rem] object-contain" />
          ) : (
            <Icone nom={sceau === "visa" ? "verified" : "undo"} className="text-2xl" />
          )}
          {SCEAU[sceau].libelle}
        </span>
      ) : null}
    </li>
  );
}
