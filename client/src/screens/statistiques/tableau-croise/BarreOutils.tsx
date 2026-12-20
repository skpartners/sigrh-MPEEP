import { Icone } from "../../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE } from "../../../ui/Modale";
import { textePeriode, type Catalogue, type ConfigTcd, type ResultatTcd, type SourceCatalogue } from "../moteur";
import { Select } from "../../../ui/Select";
import { CARTE, CHAMP, Case, Deroulant, type FeuilleTcd } from "./commun";

export function BarreOutils({ integre, feuille, catalogue, enCours, enregistrement, onNom, onNomAuto, onSource, source, refus, onFermerRefus, onCroiser, onDecroiser, onPeriode, onActualiser, onEnregistrer, onDupliquer, onSupprimer, onExporter, onVolet, modifier, resultat }: {
  feuille: FeuilleTcd;
  catalogue: Catalogue | undefined;
  onNomAuto: () => void;
  source: SourceCatalogue | undefined;
  refus: string | null;
  onFermerRefus: () => void;
  onCroiser: (code: string) => void;
  onDecroiser: (code: string) => void;
  onPeriode: (code: string) => void;
  enCours: boolean;
  enregistrement: boolean;
  integre: boolean;
  onNom: (nom: string) => void;
  onSource: (code: string) => void;
  onActualiser: () => void;
  onEnregistrer: () => void;
  onDupliquer: () => void;
  onSupprimer: () => void;
  onExporter: () => void;
  onVolet: () => void;
  modifier: (transformer: (config: ConfigTcd) => ConfigTcd | null) => void;
  resultat: ResultatTcd;
}) {
  const config = feuille.config;
  const groupes = resultat.lignes.filter((ligne) => ligne.groupe).map((ligne) => ligne.noeud.cle);
  return (
    <section className={`${CARTE} p-4 sm:p-5 space-y-3`}>
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <label className="flex flex-col gap-1 font-label-sm text-label-sm text-on-surface-variant">
            Nom du tableau
            <input className={`${CHAMP} font-label-md`} value={feuille.nom} maxLength={160} onChange={(event) => onNom(event.target.value)} />
          </label>
          <p className="flex flex-wrap items-center gap-2 font-body-sm text-body-sm text-on-surface-variant">
            {config.nom_auto ? "Nom composé d'après le tableau : il suit vos changements." : "Nom saisi."}
            {!config.nom_auto && (
              <button type="button" className="text-primary hover:underline" onClick={onNomAuto}>Revenir au nom composé</button>
            )}
          </p>
        </div>
      </div>
      <label className="flex flex-col gap-1 font-label-sm text-label-sm text-on-surface-variant sm:max-w-sm">
        Source de données
        <Select className={CHAMP} value={config.source} onChange={(event) => onSource(event.target.value)}>
          {(catalogue?.sources ?? []).map((item) => <option key={item.code} value={item.code}>{item.libelle}</option>)}
        </Select>
      </label>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <span className="font-label-sm text-label-sm text-on-surface-variant">Croiser avec</span>
        {config.croisements.map((code) => (
          <span key={code} className="inline-flex items-center gap-1 self-start rounded-full bg-primary/10 px-3 py-1 font-body-sm text-body-sm text-on-surface">
            <button
              type="button"
              className="inline-flex items-center gap-1.5 hover:underline"
              title="Choisir la période de cette source"
              onClick={() => onPeriode(code)}
            >
              {source?.croisements?.find((item) => item.code === code)?.libelle ?? code}
              <span className="text-on-surface-variant">· {textePeriode(config.periodes[code]) || "toutes les années"}</span>
              <Icone nom="date_range" />
            </button>
            <button type="button" className="ml-1 text-on-surface-variant hover:text-error" aria-label={`Ne plus croiser avec ${code}`} onClick={() => onDecroiser(code)}>
              <Icone nom="close" />
            </button>
          </span>
        ))}
        <Select
          className={`${CHAMP} sm:w-64`}
          value=""
          aria-label="Croiser avec une autre source"
          onChange={(event) => onCroiser(event.target.value)}
        >
          <option value="">{config.croisements.length ? "Ajouter une source…" : "Choisir une source…"}</option>
          {(source?.croisements ?? []).filter((item) => !config.croisements.includes(item.code)).map((item) => (
            <option key={item.code} value={item.code}>{item.possible ? item.libelle : `${item.libelle} — impossible`}</option>
          ))}
        </Select>
      </div>
      {refus && (
        <div role="alert" className="flex items-start gap-3 rounded-lg border border-error/40 bg-error/5 px-3 py-2 font-body-sm text-body-sm text-on-surface">
          <Icone nom="warning" className="mt-0.5 shrink-0 text-error" />
          <p className="flex-1">{refus}</p>
          <button type="button" className="shrink-0 text-on-surface-variant hover:text-on-surface" aria-label="Fermer le message" onClick={onFermerRefus}>
            <Icone nom="close" />
          </button>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {!integre && (
          <button type="button" className={BOUTON_PRIMAIRE} onClick={onEnregistrer} disabled={enregistrement || (!feuille.modifiee && feuille.id !== null)}>
            <Icone nom="save" className="text-lg" />
            {feuille.id !== null && !feuille.mien ? "Enregistrer une copie" : "Enregistrer"}
          </button>
        )}
        <button type="button" className={BOUTON_SECONDAIRE} onClick={onActualiser} disabled={enCours}>
          <Icone nom="refresh" className={`text-lg${enCours ? " motion-spin" : ""}`} />
          Actualiser
        </button>
        <Deroulant libelle="Disposition" icone="tune">
          <div className="w-72 space-y-3 p-2">
            <fieldset className="flex flex-col gap-1">
              <legend className="font-label-sm text-label-sm text-on-surface-variant">Trier les lignes</legend>
              {([
                ["libelle-asc", "Étiquette, de A à Z"],
                ["libelle-desc", "Étiquette, de Z à A"],
                ["valeur-desc", "Première valeur, décroissante"],
                ["valeur-asc", "Première valeur, croissante"],
              ] as const).map(([code, libelle]) => {
                const actuel = `${config.tri.par}-${config.tri.sens}` === code;
                return (
                  <button
                    key={code}
                    type="button"
                    className={`w-full rounded px-2 py-1.5 text-left font-label-md text-label-md hover:bg-surface-container-low ${actuel ? "bg-surface-container-low font-bold" : "text-on-surface"}`}
                    aria-pressed={actuel}
                    onClick={() => {
                      const [par, sens] = code.split("-") as [ConfigTcd["tri"]["par"], ConfigTcd["tri"]["sens"]];
                      modifier((courante) => ({ ...courante, tri: { par, sens } }));
                    }}
                  >
                    {libelle}
                  </button>
                );
              })}
            </fieldset>
            <fieldset className="space-y-1.5">
              <legend className="font-label-sm text-label-sm text-on-surface-variant">Totaux</legend>
              <Case libelle="Sous-totaux des groupes" coche={config.options.sous_totaux} onChange={(valeur) => modifier((courante) => ({ ...courante, options: { ...courante.options, sous_totaux: valeur } }))} />
              <Case libelle="Ligne « Total général »" coche={config.options.total_lignes} onChange={(valeur) => modifier((courante) => ({ ...courante, options: { ...courante.options, total_lignes: valeur } }))} />
              <Case libelle="Colonne « Total général »" coche={config.options.total_colonnes} onChange={(valeur) => modifier((courante) => ({ ...courante, options: { ...courante.options, total_colonnes: valeur } }))} />
            </fieldset>
            {groupes.length > 0 && (
              <div className="flex gap-2">
                <button type="button" className={`${BOUTON_SECONDAIRE} flex-1`} onClick={() => modifier((courante) => ({ ...courante, replies: [] }))}>
                  <Icone nom="unfold_more" />
                  Tout développer
                </button>
                <button type="button" className={`${BOUTON_SECONDAIRE} flex-1`} onClick={() => modifier((courante) => ({ ...courante, replies: groupes }))}>
                  <Icone nom="unfold_less" />
                  Tout réduire
                </button>
              </div>
            )}
          </div>
        </Deroulant>
        <button type="button" className={BOUTON_SECONDAIRE} onClick={onExporter} disabled={resultat.vide && !resultat.enregistrements}>
          <Icone nom="download" className="text-lg" />
          Exporter (Excel)
        </button>
        <button type="button" className={`${BOUTON_SECONDAIRE} xl:hidden`} onClick={onVolet}>
          <Icone nom="format_list_bulleted" className="text-lg" />
          Champs
        </button>
        <div className={`ml-auto flex items-center gap-2${integre ? " hidden" : ""}`}>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onDupliquer}>
            <Icone nom="content_copy" className="text-lg" />
            Dupliquer
          </button>
          {(feuille.mien || feuille.id === null) && (
            <button type="button" className={`${BOUTON_SECONDAIRE} text-error`} onClick={onSupprimer}>
              <Icone nom="delete" className="text-lg" />
              Supprimer
            </button>
          )}
        </div>
      </div>
      {feuille.id !== null && !feuille.mien && (
        <p className="font-body-sm text-body-sm text-on-surface-variant">
          Tableau de {feuille.auteur}. Vos changements restent sur cet écran ; « Enregistrer une copie » les garde dans un tableau à vous.
        </p>
      )}
    </section>
  );
}
