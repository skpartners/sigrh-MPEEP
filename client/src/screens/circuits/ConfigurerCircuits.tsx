import { FilVisas } from "../../ui/FilVisas";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { api } from "../../api/client";
import type { CircuitConfigure, ConfigurationCircuits, ElementCircuit } from "../../api/types";
import { ouvreAuClic } from "../../ui/clicLigne";
import { useFeedback } from "../../ui/Feedback";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";
import { Icone } from "../../ui/Icone";
import { Select } from "../../ui/Select";

const CARD = "rounded-xl bg-surface-container-lowest border border-hairline";
const CHAMP = "w-full h-10 px-3 rounded border border-outline-variant bg-surface-container-lowest font-body-md text-body-md text-on-surface focus:outline-none focus:ring-2 focus:ring-primary";

type EtapeSaisie = { instance: string; fonction: string };
type Edition = { id: number | null; nom: string; etapes: EtapeSaisie[]; selection: string[] };

function cle(famille: string, code: string): string {
  return `${famille}:${code}`;
}

export function ConfigurerCircuits() {
  const feedback = useFeedback();
  const client = useQueryClient();
  const titreId = useId();
  const [edition, setEdition] = useState<Edition | null>(null);
  const configuration = useQuery({
    queryKey: ["circuits-config"],
    queryFn: () => api<ConfigurationCircuits>("/api/v1/circuits/configuration/"),
  });
  const data = configuration.data;

  function ouvrir(circuit: CircuitConfigure | null) {
    setEdition({
      id: circuit?.id ?? null,
      nom: circuit?.nom ?? "",
      etapes: circuit?.etapes.map((etape) => ({ instance: etape.instance, fonction: etape.fonction })) ?? [
        { instance: "", fonction: "" },
      ],
      selection: circuit ? circuit.attributions.map((item) => cle(item.famille, item.code)) : [],
    });
  }

  /** Le circuit par défaut du congé annuel devient un vrai circuit : ses visas avant le visa RH sont modifiables. */
  function personnaliserCongeAnnuel() {
    const defaut = data?.circuit_conge_annuel ?? [];
    const rh = defaut.findIndex((etape) => etape.instance.startsWith("Visa RH"));
    // Un visa du circuit par défaut se confie à un rôle de la liste (« Visa du chef de service » → « Chef de service »).
    const ROLE_DU_VISA: Record<string, string> = { "Visa du chef de service": "Chef de service", "Visa de la sous-direction": "Sous directeur", "Visa DRH": "Directeur" };
    const visas = defaut.slice(1, rh > 0 ? rh : 2).map((etape) => {
      const role = data?.roles.find((item) => item.role === (ROLE_DU_VISA[etape.instance] ?? etape.instance));
      return { instance: role?.role ?? "", fonction: role?.description ?? etape.fonction ?? "" };
    });
    setEdition({ id: null, nom: "Circuit du congé annuel", etapes: visas.length > 0 ? visas : [{ instance: "", fonction: "" }], selection: [cle("conge", "conge-annuel")] });
  }

  /** Le congé annuel quitte ce circuit et suit de nouveau le circuit par défaut ; le circuit est conservé. */
  async function revenirAuDefaut(circuit: CircuitConfigure) {
    const confirme = await feedback.confirm("Revenir au circuit par défaut du congé annuel ?", {
      message: `Le congé annuel suivra de nouveau le circuit par défaut du système. Le circuit « ${circuit.nom} » est conservé${circuit.attributions.length > 1 ? " pour ses autres attributions" : " : vous pourrez le réattribuer"}.`,
      confirmLabel: "Revenir au circuit par défaut",
    });
    if (!confirme) return;
    const corps = {
      nom: circuit.nom,
      etapes: circuit.etapes.map((etape) => ({ instance: etape.instance, fonction: etape.fonction })),
      attributions: circuit.attributions.filter((item) => !(item.famille === "conge" && item.code === "conge-annuel")).map((item) => ({ famille: item.famille, code: item.code })),
    };
    try {
      await feedback.run("Retour au circuit par défaut…", () => api(`/api/v1/circuits/configuration/${circuit.id}/`, { method: "PUT", body: JSON.stringify(corps) }), {
        error: "Le retour au circuit par défaut a échoué",
        success: { title: "Circuit par défaut rétabli", message: "Le congé annuel suit de nouveau le circuit par défaut du système." },
      });
      await client.invalidateQueries({ queryKey: ["circuits-config"] });
    } catch {
      /* le toast d'erreur est déjà affiché */
    }
  }

  async function basculer(circuit: CircuitConfigure) {
    const activer = !circuit.actif;
    if (!activer) {
      const confirme = await feedback.confirm(`Désactiver le circuit « ${circuit.nom} » ?`, {
        message: "Les congés, les absences et les actes qui lui sont attribués suivront le circuit par défaut. Le circuit est conservé : vous pourrez le réactiver.",
        confirmLabel: "Désactiver",
      });
      if (!confirme) return;
    }
    try {
      await feedback.run(activer ? "Réactivation du circuit…" : "Désactivation du circuit…", () => api(`/api/v1/circuits/configuration/${circuit.id}/`, { method: "PATCH", body: JSON.stringify({ actif: activer }) }), {
        error: activer ? "Le circuit n'a pas été réactivé" : "Le circuit n'a pas été désactivé",
        success: { title: activer ? "Circuit réactivé" : "Circuit désactivé" },
      });
      await client.invalidateQueries({ queryKey: ["circuits-config"] });
    } catch {
      /* le toast d'erreur est déjà affiché */
    }
  }

  async function supprimer(circuit: CircuitConfigure) {
    const confirme = await feedback.confirm(`Supprimer le circuit « ${circuit.nom} » ?`, {
      message: "Le circuit est retiré définitivement. Les demandes déjà déposées gardent leur parcours.",
      confirmLabel: "Supprimer",
    });
    if (!confirme) return;
    try {
      await feedback.run("Suppression du circuit…", () => api(`/api/v1/circuits/configuration/${circuit.id}/`, { method: "DELETE" }), {
        error: "Le circuit n'a pas été supprimé",
        success: { title: "Circuit supprimé" },
      });
      await client.invalidateQueries({ queryKey: ["circuits-config"] });
    } catch {
      /* le toast d'erreur est déjà affiché */
    }
  }

  return (
    <section className="space-y-4 rounded-xl bg-surface-container-lowest border border-hairline p-6" aria-labelledby={titreId}>
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h2 id={titreId} className="font-headline-md text-headline-md text-on-surface">Configurer un circuit</h2>
        </div>
        <button
          type="button"
          onClick={() => ouvrir(null)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label-lg text-label-lg hover:bg-primary-container transition-colors shrink-0"
        >
          <Icone nom="add" className="text-lg" />
          Nouveau circuit
        </button>
      </div>

      {configuration.isError ? (
        <div className={`${CARD} p-6`} role="alert">
          <p className="font-label-lg text-label-lg text-error">Les circuits configurés n'ont pas pu être chargés.</p>
          <button type="button" className="mt-3 h-10 px-4 rounded bg-primary-container text-on-primary-container font-label-lg text-label-lg hover:bg-primary" onClick={() => configuration.refetch()}>
            Réessayer
          </button>
        </div>
      ) : (
        <div className="space-y-3">
            {data?.circuit_conge_annuel ? (
              <article className={`${CARD} p-5 space-y-4`}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <h3 className="font-headline-sm text-headline-sm text-on-surface">Circuit avec N+1 · en vigueur</h3>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="px-2.5 py-1 rounded bg-surface-container font-label-sm text-label-sm font-semibold text-on-surface-variant">Circuit par défaut du système</span>
                    <button type="button" onClick={personnaliserCongeAnnuel} className="px-3 py-1.5 rounded bg-surface-container text-on-surface font-label-md text-label-md hover:bg-surface-container-high">
                      Personnaliser
                    </button>
                  </div>
                </div>
                <FilVisas
                  modele
                  enCours={false}
                  libelle="Étapes du circuit"
                  visas={data.circuit_conge_annuel.map((etape) => ({ ordre: etape.ordre, instance: etape.instance, avis: "", titulaire: etape.fonction ?? "", date: "" }))}
                />
                <p className="font-body-sm text-body-sm text-on-surface-variant">
                  Circuit par défaut avec N+1, celui des congés et des absences{(data?.actes_avec_n1 ?? []).length > 0 ? `, ainsi que de ${data?.actes_avec_n1.join(", ")}` : ""} : l'accord du N+1, puis le visa RH ou sous-direction et le parcours papier de l'acte. « Personnaliser » permet de changer ou d'ajouter des visas avant eux, pour le congé annuel.
                </p>
              </article>
            ) : null}
            {(data?.circuits_actes_defaut ?? []).map((defaut) => (
              <article key={defaut.nom} className={`${CARD} p-5 space-y-4`}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <h3 className="font-headline-sm text-headline-sm text-on-surface">{defaut.nom}</h3>
                  <span className="px-2.5 py-1 rounded bg-surface-container font-label-sm text-label-sm font-semibold text-on-surface-variant">Circuit par défaut du système</span>
                </div>
                <FilVisas
                  modele
                  enCours={false}
                  libelle="Étapes du circuit"
                  visas={defaut.etapes.map((etape) => ({ ordre: etape.ordre, instance: etape.instance, avis: "", titulaire: etape.fonction ?? "", date: "" }))}
                />
                <p className="font-body-sm text-body-sm text-on-surface-variant">
                  {defaut.sans_n1 ? "Le N+1 n'intervient pas : après le visa RH, l'acte suit le même parcours papier que le congé (rédaction, signature, service courrier, remise à l'agent)." : "L'accord du N+1 est demandé en premier, comme pour un congé."}{" "}
                  {defaut.actes.length > 0 ? `Actes concernés : ${defaut.actes.join(", ")}.` : "Aucun acte ne suit ce circuit pour l'instant."}
                </p>
              </article>
            ))}
            {data === undefined ? (
              <div className={`${CARD} h-40`} />
            ) : data.circuits.length === 0 && !data.circuit_conge_annuel ? (
              <div className={`${CARD} p-6`}>
                <p className="font-label-lg text-label-lg text-on-surface">Aucun circuit configuré</p>
                <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                  Créez un circuit, indiquez qui vise, puis cochez le congé ou l'absence auquel il s'applique.
                </p>
              </div>
            ) : (
              data.circuits.map((circuit) => (
                <article key={circuit.id} title={`Modifier ${circuit.nom}`} onClick={ouvreAuClic(() => ouvrir(circuit))} className={`cursor-pointer ${CARD} p-5 space-y-4 hover:bg-surface-container-low/40 ${circuit.actif ? "" : "opacity-70"}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-headline-sm text-headline-sm text-on-surface">{circuit.nom}</h3>
                      {circuit.actif ? null : <span className="px-2.5 py-1 rounded bg-surface-container font-label-sm text-label-sm font-semibold text-on-surface-variant">Désactivé</span>}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <button type="button" onClick={() => ouvrir(circuit)} className="px-3 py-1.5 rounded bg-surface-container text-on-surface font-label-md text-label-md hover:bg-surface-container-high">
                        Modifier
                      </button>
                      {circuit.attributions.some((item) => item.famille === "conge" && item.code === "conge-annuel") ? (
                        <button type="button" onClick={() => void revenirAuDefaut(circuit)} className="px-3 py-1.5 rounded bg-surface-container text-on-surface font-label-md text-label-md hover:bg-surface-container-high">
                          Revenir au circuit par défaut
                        </button>
                      ) : null}
                      <button type="button" onClick={() => basculer(circuit)} className={`px-3 py-1.5 rounded bg-surface-container font-label-md text-label-md hover:bg-surface-container-high ${circuit.actif ? "text-error" : "text-primary"}`}>
                        {circuit.actif ? "Désactiver" : "Réactiver"}
                      </button>
                      {circuit.actif ? null : (
                        <button type="button" onClick={() => void supprimer(circuit)} className="px-3 py-1.5 rounded bg-surface-container font-label-md text-label-md text-error hover:bg-surface-container-high">
                          Supprimer
                        </button>
                      )}
                    </div>
                  </div>
                  <FilVisas
                    modele
                    enCours={false}
                    libelle="Étapes du circuit"
                    visas={circuit.etapes.map((etape) => ({ ordre: etape.ordre, instance: etape.instance, avis: "", titulaire: etape.fonction ?? "", date: "" }))}
                  />
                  <div className="flex flex-wrap gap-2">
                    {circuit.attributions.length === 0 ? (
                      <span className="font-body-sm text-body-sm text-on-surface-variant">Attribué à aucun élément.</span>
                    ) : (
                      circuit.attributions.map((item) => (
                        <span key={cle(item.famille, item.code)} className="px-2.5 py-1 rounded bg-primary-fixed text-on-primary-fixed font-label-sm text-label-sm font-semibold">
                          {item.libelle}
                        </span>
                      ))
                    )}
                  </div>
                </article>
              ))
            )}
        </div>
      )}

      {edition && data ? (
        <Editeur
          edition={edition}
          elements={data.elements}
          circuits={data.circuits}
          roles={data.roles}
          onChange={setEdition}
          onFermer={() => setEdition(null)}
        />
      ) : null}
    </section>
  );
}

function Editeur({
  edition,
  elements,
  circuits,
  roles,
  onChange,
  onFermer,
}: {
  edition: Edition;
  elements: ConfigurationCircuits["elements"];
  circuits: CircuitConfigure[];
  roles: ConfigurationCircuits["roles"];
  onChange: (edition: Edition) => void;
  onFermer: () => void;
}) {
  const feedback = useFeedback();
  const client = useQueryClient();
  const titre = edition.id == null ? "Nouveau circuit" : "Modifier le circuit";

  function etapes(suivantes: EtapeSaisie[]) {
    onChange({ ...edition, etapes: suivantes });
  }

  function basculer(clef: string) {
    const selection = edition.selection.includes(clef)
      ? edition.selection.filter((item) => item !== clef)
      : [...edition.selection, clef];
    onChange({ ...edition, selection });
  }

  async function enregistrer() {
    const etapes = edition.etapes
      .map((etape) => ({ instance: etape.instance.trim(), fonction: etape.fonction.trim() }))
      .filter((etape) => etape.instance);
    if (!edition.nom.trim() || etapes.length === 0) {
      feedback.toast("Circuit incomplet", "Indiquez un nom et choisissez au moins un rôle.", "error");
      return;
    }
    const corps = {
      nom: edition.nom.trim(),
      etapes,
      attributions: edition.selection.map((clef) => {
        const index = clef.indexOf(":");
        return { famille: clef.slice(0, index), code: clef.slice(index + 1) };
      }),
    };
    const route = edition.id == null ? "/api/v1/circuits/configuration/" : `/api/v1/circuits/configuration/${edition.id}/`;
    try {
      await feedback.run(
        "Enregistrement du circuit…",
        () => api(route, { method: edition.id == null ? "POST" : "PUT", body: JSON.stringify(corps) }),
        {
          error: "Le circuit n'a pas été enregistré",
          success: {
            title: "Circuit enregistré",
            message: "Il s'applique aux congés, aux absences et aux actes que vous lui avez attribués.",
          },
        },
      );
      await client.invalidateQueries({ queryKey: ["circuits-config"] });
      onFermer();
    } catch {
      /* le toast d'erreur est déjà affiché */
    }
  }

  return (
    <Modale
      titre={titre}
      sousTitre={edition.selection.includes(cle("conge", "conge-annuel")) ? "Le dépôt de l'agent précède ces visas ; pour le congé annuel, le visa RH ou sous-direction puis le parcours papier de l'acte les suivent toujours." : "Le dépôt de l'agent précède toujours ces visas."}
      icone="account_tree"
      taille="xl"
      onClose={onFermer}
      pied={
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onFermer}>
            Annuler
          </button>
          <button type="button" className={BOUTON_PRIMAIRE} onClick={enregistrer}>
            Enregistrer
          </button>
        </>
      }
    >
      <div className="space-y-6">
        <label className="block space-y-1.5">
          <span className="font-label-md text-label-md text-on-surface font-semibold">Nom du circuit</span>
          <input id="circuit-nom" className={CHAMP} value={edition.nom} onChange={(event) => onChange({ ...edition, nom: event.target.value })} />
        </label>

        <fieldset className="space-y-3">
          <legend className="font-label-md text-label-md text-on-surface font-semibold">Étapes de validation</legend>
          <ol className="space-y-2">
            {edition.etapes.map((etape, index) => {
              const connu = roles.some((role) => role.role === etape.instance);
              return (
              <li key={index} className="grid grid-cols-1 sm:grid-cols-[auto_1fr_1fr_auto] gap-2 items-center">
                <span className="w-7 h-7 rounded-full bg-primary text-on-primary font-code-num text-code-num flex items-center justify-center font-bold">{index + 1}</span>
                <Select
                  className={CHAMP}
                  aria-label={`Rôle de l'étape ${index + 1}`}
                  value={etape.instance}
                  onChange={(event) => {
                    const role = roles.find((item) => item.role === event.target.value);
                    const suivantes = edition.etapes.slice();
                    suivantes[index] = { instance: role?.role ?? "", fonction: role?.description ?? "" };
                    etapes(suivantes);
                  }}
                >
                  <option value="">Choisir un rôle</option>
                  {etape.instance && !connu ? <option value={etape.instance}>{etape.instance}</option> : null}
                  {roles.map((role) => (
                    <option key={role.role} value={role.role}>{role.role}</option>
                  ))}
                </Select>
                <span className="font-body-sm text-body-sm text-on-surface-variant px-1">
                  {etape.fonction || "La fonction suit le rôle"}
                </span>
                <span className="flex items-center gap-1">
                  <button type="button" aria-label={`Monter l'étape ${index + 1}`} disabled={index === 0} onClick={() => deplacer(edition.etapes, index, -1, etapes)} className="p-1 rounded text-on-surface-variant hover:bg-surface-container disabled:opacity-30">
                    <Icone nom="arrow_upward" className="text-lg" />
                  </button>
                  <button type="button" aria-label={`Descendre l'étape ${index + 1}`} disabled={index === edition.etapes.length - 1} onClick={() => deplacer(edition.etapes, index, 1, etapes)} className="p-1 rounded text-on-surface-variant hover:bg-surface-container disabled:opacity-30">
                    <Icone nom="arrow_downward" className="text-lg" />
                  </button>
                  <button
                    type="button"
                    aria-label={`Retirer l'étape ${index + 1}`}
                    disabled={edition.etapes.length === 1}
                    onClick={() => etapes(edition.etapes.filter((_, position) => position !== index))}
                    className="p-1 rounded text-on-surface-variant hover:bg-surface-container disabled:opacity-30"
                  >
                    <Icone nom="close" className="text-lg" />
                  </button>
                </span>
              </li>
              );
            })}
          </ol>
          <button
            type="button"
            disabled={edition.etapes.length >= 8}
            onClick={() => etapes([...edition.etapes, { instance: "", fonction: "" }])}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded bg-surface-container text-on-surface font-label-md text-label-md hover:bg-surface-container-high disabled:opacity-40"
          >
            <Icone nom="add" className="text-base" />
            Ajouter une étape
          </button>
        </fieldset>

        <fieldset className="space-y-4">
          <legend className="font-label-md text-label-md text-on-surface font-semibold">Attribuer à</legend>
          <Choix famille="conge" titre="Congés" elements={elements.conges} edition={edition} circuits={circuits} onBasculer={basculer} />
          <Choix famille="absence" titre="Absences" elements={elements.absences} edition={edition} circuits={circuits} onBasculer={basculer} />
          <Choix famille="acte" titre="Actes demandés par les agents" elements={elements.actes} edition={edition} circuits={circuits} onBasculer={basculer} />
        </fieldset>

      </div>
    </Modale>
  );
}

function Choix({
  famille,
  titre,
  elements,
  edition,
  circuits,
  onBasculer,
}: {
  famille: "conge" | "absence" | "acte";
  titre: string;
  elements: ElementCircuit[];
  edition: Edition;
  circuits: CircuitConfigure[];
  onBasculer: (clef: string) => void;
}) {
  const racines = elements.filter((item) => !item.parent);
  const enfants = (parent: string) => elements.filter((item) => item.parent === parent);
  const simples = racines.filter((item) => enfants(item.code).length === 0);
  const familles = racines.filter((item) => enfants(item.code).length > 0);
  return (
    <div className="space-y-2">
      <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wide">{titre}</p>
      {simples.length > 0 ? (
        <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {simples.map((element) => (
            <li key={element.code}>
              <Case element={element} famille={famille} edition={edition} circuits={circuits} onBasculer={onBasculer} />
            </li>
          ))}
        </ul>
      ) : null}
      {familles.map((parent) => (
        <div key={parent.code} className="rounded-lg border border-hairline p-2 space-y-2">
          <Case element={parent} famille={famille} edition={edition} circuits={circuits} onBasculer={onBasculer} />
          <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2 pl-4 border-l border-hairline ml-3">
            {enfants(parent.code).map((element) => (
              <li key={element.code}>
                <Case element={element} famille={famille} edition={edition} circuits={circuits} onBasculer={onBasculer} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

function Case({
  element,
  famille,
  edition,
  circuits,
  onBasculer,
}: {
  element: ElementCircuit;
  famille: "conge" | "absence" | "acte";
  edition: Edition;
  circuits: CircuitConfigure[];
  onBasculer: (clef: string) => void;
}) {
  const clef = cle(famille, element.code);
  const coche = edition.selection.includes(clef);
  const ailleurs = element.circuit_id != null && element.circuit_id !== edition.id
    ? circuits.find((item) => item.id === element.circuit_id)?.nom
    : "";
  return (
    <label className={`flex items-start gap-3 p-3 rounded-lg cursor-pointer transition-colors ${coche ? "bg-primary-fixed" : "bg-surface-container-low hover:bg-surface-container"}`}>
      <input className="accent-primary h-4 w-4 mt-0.5" type="checkbox" checked={coche} onChange={() => onBasculer(clef)} />
      <span>
        <span className="font-label-md text-label-md text-on-surface block">{element.libelle}</span>
        {ailleurs && !coche ? <span className="font-label-sm text-label-sm text-on-surface-variant">Déjà attribué à {ailleurs}</span> : null}
      </span>
    </label>
  );
}

function deplacer(etapes: EtapeSaisie[], index: number, sens: -1 | 1, appliquer: (etapes: EtapeSaisie[]) => void) {
  const cible = index + sens;
  if (cible < 0 || cible >= etapes.length) return;
  const suivantes = etapes.slice();
  [suivantes[index], suivantes[cible]] = [suivantes[cible], suivantes[index]];
  appliquer(suivantes);
}
