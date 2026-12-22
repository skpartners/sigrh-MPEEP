import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { ApiError, api } from "../api/client";
import { useFeedback } from "../ui/Feedback";
import { Icone } from "../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../ui/Modale";

type Colonne = {
  position: number;
  entete: string;
  champ: string | null;
  origine: "memorise" | "devine" | "choisi" | "aucun";
  vides: number;
  distincts: number;
  exemples: string[];
  non_repris: boolean;
};
type ChampAttendu = { champ: string; libelle: string; obligatoire: boolean; repris: boolean };
type Constat = { niveau: "bloquant" | "alerte" | "info"; code: string; titre: string; nombre: number; lignes: number[]; exemples: string[] };
type Analyse = {
  feuille: string;
  feuilles: { titre: string; lignes: number }[];
  ligne_entetes: number;
  lignes_lues: number;
  colonnes: Colonne[];
  champs: ChampAttendu[];
  champs_manquants: string[];
  constats: Constat[];
  apercu: Record<string, string | boolean>[];
  corrections: { champ: string; avant: string; apres: string; nombre: number }[];
  total_corrections: number;
  structures_inconnues: { nom: string; nombre: number }[];
  emplois_inconnus: { nom: string; nombre: number }[];
  grades_inconnus: { nom: string; nombre: number }[];
  vides: { champ: string; nombre: number }[];
  agents_valides: number;
  lignes_ecartees: number;
  crees: number;
  mis_a_jour: number;
  chargeable: boolean;
};
type Resultat = { detail: string };

const PASTILLE: Record<Constat["niveau"], string> = {
  bloquant: "bg-error-container text-on-error-container",
  alerte: "bg-tertiary-fixed text-on-tertiary-fixed",
  info: "bg-surface-container text-on-surface-variant",
};
const NIVEAU: Record<Constat["niveau"], string> = { bloquant: "Ligne écartée", alerte: "À vérifier", info: "Information" };
const ORIGINE: Record<Colonne["origine"], string> = { memorise: "mémorisée", devine: "reconnue", choisi: "choisie", aucun: "non reconnue" };

const pluriel = (n: number, mot: string) => `${n.toLocaleString("fr-FR")} ${mot}${n > 1 ? "s" : ""}`;

/** Chargement de la base du personnel telle que l'administration la tient : colonnes, constat, aperçu, puis chargement. */
export function ChargementBase({ factices }: { factices: boolean }) {
  const client = useQueryClient();
  const feedback = useFeedback();
  const [fichier, setFichier] = useState<File | null>(null);
  const [feuille, setFeuille] = useState<string | null>(null);
  const [choix, setChoix] = useState<Record<string, string>>({});
  const [analyse, setAnalyse] = useState<Analyse | null>(null);
  const [erreur, setErreur] = useState("");
  const [resultat, setResultat] = useState<Resultat | null>(null);
  const [occupe, setOccupe] = useState(false);
  const [remplacer, setRemplacer] = useState(true);
  const entree = useRef<HTMLInputElement>(null);

  function corps(f: File, feuilleVoulue: string | null, choisis: Record<string, string>) {
    const donnees = new FormData();
    donnees.set("fichier", f);
    if (feuilleVoulue) donnees.set("feuille", feuilleVoulue);
    if (Object.keys(choisis).length) donnees.set("correspondance", JSON.stringify(choisis));
    return donnees;
  }

  async function lire(f: File, feuilleVoulue: string | null, choisis: Record<string, string>) {
    setErreur("");
    setOccupe(true);
    try {
      setAnalyse(await api<Analyse>("/api/v1/parametres/effectif/base/analyser/", { method: "POST", body: corps(f, feuilleVoulue, choisis) }));
    } catch (cause) {
      setAnalyse(null);
      setErreur(cause instanceof ApiError ? cause.message : "Le fichier n'a pas pu être lu.");
    } finally {
      setOccupe(false);
    }
  }

  function choisirFichier(f: File | null) {
    setFichier(f);
    setAnalyse(null);
    setResultat(null);
    setErreur("");
    setChoix({});
    setFeuille(null);
    if (!f) return;
    if (!f.name.toLowerCase().endsWith(".xlsx")) { setErreur("Le fichier doit être un classeur Excel au format .xlsx."); return; }
    void lire(f, null, {});
  }

  function relire(feuilleVoulue: string | null, choisis: Record<string, string>) {
    setFeuille(feuilleVoulue);
    setChoix(choisis);
    if (fichier) void lire(fichier, feuilleVoulue, choisis);
  }

  function changerColonne(colonne: Colonne, champ: string) {
    // Un champ n'alimente qu'une colonne : l'autre colonne qui l'avait est mise de côté.
    const suivant = { ...choix, [colonne.entete]: champ };
    if (champ && analyse) for (const autre of analyse.colonnes) if (autre.entete !== colonne.entete && autre.champ === champ) suivant[autre.entete] = "";
    relire(feuille, suivant);
  }

  async function charger() {
    if (!fichier || !analyse) return;
    const purge = factices && remplacer;
    const message = `${pluriel(analyse.agents_valides, "agent")} vont être chargés (${analyse.crees} nouveau${analyse.crees > 1 ? "x" : ""}, ${analyse.mis_a_jour} mis à jour)`
      + `${analyse.lignes_ecartees ? `, ${pluriel(analyse.lignes_ecartees, "ligne")} écartée${analyse.lignes_ecartees > 1 ? "s" : ""}` : ""}. Chaque agent reçoit un compte de connexion (matricule@2026, à changer à la première connexion).`
      + `${purge ? " Les données de démonstration seront supprimées." : ""} Continuer ?`;
    if (!(await feedback.confirm(message))) return;
    setOccupe(true);
    const donnees = corps(fichier, feuille ?? analyse.feuille, choix);
    donnees.set("remplacer", purge ? "true" : "false");
    try {
      const reponse = await feedback.run("Chargement de la base du personnel…", () => api<Resultat>("/api/v1/parametres/effectif/base/charger/", { method: "POST", body: donnees }), { success: { title: "Base du personnel chargée" } });
      setResultat(reponse);
      setAnalyse(null);
      setFichier(null);
      setChoix({});
      if (entree.current) entree.current.value = "";
      await client.invalidateQueries();
    } catch (cause) {
      setErreur(cause instanceof ApiError ? cause.message : "Le chargement n'a pas abouti.");
    } finally {
      setOccupe(false);
    }
  }

  return (
    <div className="space-y-3">
      <p className="font-body-sm text-body-sm text-on-surface">
        Chargez directement la base du personnel de l'administration, sans la remettre au format d'un modèle. SIGRH reconnaît les colonnes, normalise les valeurs, dresse le constat du fichier ; vous contrôlez, puis vous chargez.
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <input
          ref={entree}
          type="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          aria-label="Base du personnel de l'administration"
          className="text-sm file:mr-3 file:h-9 file:rounded file:border file:border-outline-variant file:bg-surface-container-lowest file:px-3"
          onChange={(e) => choisirFichier(e.target.files?.[0] ?? null)}
        />
        {analyse && analyse.feuilles.length > 1 ? (
          <label className="flex items-center gap-2 font-body-sm text-body-sm text-on-surface">
            Feuille
            <select className="h-8 rounded border border-outline-variant bg-surface-container-lowest px-2" value={feuille ?? analyse.feuille} onChange={(e) => relire(e.target.value, {})}>
              {analyse.feuilles.map((f) => <option key={f.titre} value={f.titre}>{f.titre} ({f.lignes} lignes)</option>)}
            </select>
          </label>
        ) : null}
        {occupe ? <span role="status" className="font-body-sm text-body-sm text-on-surface-variant">Lecture en cours…</span> : null}
      </div>
      {erreur ? <p role="alert" className="font-body-sm text-body-sm text-error">{erreur}</p> : null}
      {resultat ? <p role="status" className="rounded-lg bg-primary-fixed/50 px-3 py-2 font-body-sm text-body-sm text-on-surface">{resultat.detail}</p> : null}

      {analyse ? (
        <div className="space-y-4">
          <p className="font-body-sm text-body-sm text-on-surface">
            Feuille « {analyse.feuille} » : en-têtes à la ligne {analyse.ligne_entetes}, {pluriel(analyse.lignes_lues, "ligne")} de données.
          </p>

          <section aria-label="Correspondance des colonnes">
            <h3 className="font-label-md text-label-md text-on-surface">1. Correspondance des colonnes</h3>
            <p className="font-body-sm text-body-sm text-on-surface-variant">
              En haut, les colonnes du classeur ; dessous, la colonne attendue par SIGRH. Corrigez ce qui n'a pas été deviné : votre choix est mémorisé pour les chargements suivants.
            </p>
            {analyse.champs_manquants.length ? (
              <p role="alert" className="mt-2 rounded-lg bg-error-container/50 px-3 py-2 font-body-sm text-body-sm text-on-error-container">
                Colonnes obligatoires non reconnues : {analyse.champs_manquants.join(", ")}. Choisissez-les dans les listes ci-dessous.
              </p>
            ) : null}
            <div className="mt-2 overflow-x-auto rounded-lg border border-hairline">
              <div className="flex min-w-max">
                {analyse.colonnes.map((c) => (
                  <div key={c.position} className={`w-44 shrink-0 border-r border-hairline last:border-r-0 ${c.champ ? "" : "bg-surface-container-low"}`}>
                    <div className="border-b border-hairline bg-surface-container px-2 py-1.5">
                      <p className="truncate font-label-md text-label-md text-on-surface" title={c.entete}>{c.entete || "(sans titre)"}</p>
                      <p className="truncate font-body-sm text-body-sm text-on-surface-variant" title={c.exemples.join(" · ")}>{c.exemples[0] ?? "colonne vide"}</p>
                      <p className="font-body-sm text-body-sm text-on-surface-variant">{c.vides ? `${pluriel(c.vides, "vide")}` : "complète"}</p>
                    </div>
                    <div className="p-2">
                      <select
                        aria-label={`Colonne attendue pour « ${c.entete} »`}
                        className="h-8 w-full rounded border border-outline-variant bg-surface-container-lowest px-1 font-body-sm text-body-sm"
                        value={c.champ ?? ""}
                        onChange={(e) => changerColonne(c, e.target.value)}
                      >
                        <option value="">— Ignorer —</option>
                        {analyse.champs.map((ch) => (
                          <option key={ch.champ} value={ch.champ}>{ch.libelle}{ch.obligatoire ? " *" : ""}{ch.repris ? "" : " (non repris)"}</option>
                        ))}
                      </select>
                      <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">{c.champ ? `${ORIGINE[c.origine]}${c.non_repris ? " · non reprise" : ""}` : "ignorée"}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </section>

          {!analyse.champs_manquants.length ? (
            <>
              <section aria-label="Constat">
                <h3 className="font-label-md text-label-md text-on-surface">2. Constat du fichier</h3>
                <p className="mt-1 font-body-sm text-body-sm text-on-surface">
                  {pluriel(analyse.agents_valides, "agent")} chargeable{analyse.agents_valides > 1 ? "s" : ""} ({analyse.crees} nouveau{analyse.crees > 1 ? "x" : ""}, {analyse.mis_a_jour} déjà connu{analyse.mis_a_jour > 1 ? "s" : ""})
                  {analyse.lignes_ecartees ? `, ${pluriel(analyse.lignes_ecartees, "ligne")} écartée${analyse.lignes_ecartees > 1 ? "s" : ""}` : ""}
                  {analyse.total_corrections ? `, ${analyse.total_corrections.toLocaleString("fr-FR")} valeurs normalisées` : ""}.
                </p>
                <ul className="mt-2 space-y-2">
                  {analyse.constats.map((c) => (
                    <li key={c.code} className="rounded-lg border border-hairline px-3 py-2">
                      <details>
                        <summary className="flex cursor-pointer flex-wrap items-center gap-2 font-body-sm text-body-sm text-on-surface">
                          <span className={`rounded px-1.5 py-0.5 font-label-md text-label-md ${PASTILLE[c.niveau]}`}>{NIVEAU[c.niveau]}</span>
                          <span>{c.titre}</span>
                          <strong>{c.nombre.toLocaleString("fr-FR")}</strong>
                        </summary>
                        {c.exemples.length ? (
                          <ul className="mt-2 space-y-0.5 pl-2">
                            {c.exemples.map((e) => <li key={e} className="font-body-sm text-body-sm text-on-surface-variant">{e}</li>)}
                            {c.nombre > c.exemples.length ? <li className="font-body-sm text-body-sm text-on-surface-variant">et {c.nombre - c.exemples.length} autres</li> : null}
                          </ul>
                        ) : null}
                        {c.lignes.length && c.niveau !== "info" ? <p className="mt-1 pl-2 font-body-sm text-body-sm text-on-surface-variant">Lignes : {c.lignes.join(", ")}{c.nombre > c.lignes.length ? "…" : ""}</p> : null}
                      </details>
                    </li>
                  ))}
                  {!analyse.constats.length ? <li className="font-body-sm text-body-sm text-on-surface-variant">Rien à signaler.</li> : null}
                </ul>
                {analyse.vides.length ? (
                  <p className="mt-2 font-body-sm text-body-sm text-on-surface-variant">
                    Valeurs vides parmi les agents chargeables : {analyse.vides.map((v) => `${v.champ} (${v.nombre})`).join(", ")}.
                  </p>
                ) : null}
                {analyse.structures_inconnues.length ? (
                  <details className="mt-2">
                    <summary className="cursor-pointer font-body-sm text-body-sm text-on-surface">{pluriel(analyse.structures_inconnues.length, "structure")} du classeur absente{analyse.structures_inconnues.length > 1 ? "s" : ""} des Structures (gardée{analyse.structures_inconnues.length > 1 ? "s" : ""} comme texte, sans rattachement à l'organigramme)</summary>
                    <ul className="mt-1 space-y-0.5 pl-4">{analyse.structures_inconnues.map((s) => <li key={s.nom} className="font-body-sm text-body-sm text-on-surface-variant">{s.nom} · {pluriel(s.nombre, "agent")}</li>)}</ul>
                  </details>
                ) : null}
                {analyse.emplois_inconnus.length ? (
                  <details className="mt-2">
                    <summary className="cursor-pointer font-body-sm text-body-sm text-on-surface">{pluriel(analyse.emplois_inconnus.length, "emploi")} absent{analyse.emplois_inconnus.length > 1 ? "s" : ""} du référentiel des emplois</summary>
                    <ul className="mt-1 space-y-0.5 pl-4">{analyse.emplois_inconnus.map((s) => <li key={s.nom} className="font-body-sm text-body-sm text-on-surface-variant">{s.nom} · {pluriel(s.nombre, "agent")}</li>)}</ul>
                  </details>
                ) : null}
                {analyse.corrections.length ? (
                  <details className="mt-2">
                    <summary className="cursor-pointer font-body-sm text-body-sm text-on-surface">Exemples de normalisation</summary>
                    <ul className="mt-1 space-y-0.5 pl-4">{analyse.corrections.map((c) => <li key={`${c.champ}-${c.avant}`} className="font-body-sm text-body-sm text-on-surface-variant">{c.champ} : « {c.avant} » → « {c.apres} » · {c.nombre}</li>)}</ul>
                  </details>
                ) : null}
              </section>

              <section aria-label="Aperçu">
                <h3 className="font-label-md text-label-md text-on-surface">3. Aperçu après normalisation</h3>
                <div className="mt-2 overflow-x-auto rounded-lg border border-hairline">
                  <table className="min-w-max font-body-sm text-body-sm">
                    <thead className="bg-surface-container">
                      <tr>{["Ligne", "Matricule", "Nom", "Prénoms", "Sexe", "Naissance", "Emploi", "Grade", "Statut", "Structure", "Entrée"].map((t) => <th key={t} className="px-2 py-1 text-left font-label-md text-label-md">{t}</th>)}</tr>
                    </thead>
                    <tbody>
                      {analyse.apercu.map((a) => (
                        <tr key={String(a.ligne)} className="border-t border-hairline">
                          {["ligne", "matricule", "nom", "prenoms", "sexe", "date_naissance", "emploi", "grade", "type_agent", "structure", "prise_service_ministere"].map((k) => <td key={k} className="px-2 py-1 text-on-surface">{String(a[k] || "—")}</td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">Les {analyse.apercu.length} premiers agents sur {analyse.agents_valides.toLocaleString("fr-FR")}.</p>
              </section>
            </>
          ) : null}

          {analyse.chargeable ? (
            <div className="space-y-2">
              {factices ? (
                <label className="flex items-start gap-2 font-body-sm text-body-sm text-on-surface">
                  <input type="checkbox" className="mt-1" checked={remplacer} onChange={(e) => setRemplacer(e.target.checked)} />
                  <span>Remplacer les données de démonstration par ce chargement (agents, demandes, actes, formations, besoins et comptes de test disparaissent ; les référentiels et les structures restent).</span>
                </label>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <button type="button" className={BOUTON_PRIMAIRE} disabled={occupe} onClick={() => void charger()}>
                  <Icone nom="upload_file" className="text-lg" />Charger {pluriel(analyse.agents_valides, "agent")}
                </button>
                <button type="button" className={BOUTON_SECONDAIRE} disabled={occupe} onClick={() => choisirFichier(null)}>Annuler</button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
