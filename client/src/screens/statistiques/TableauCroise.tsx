import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { ApiError, api } from "../../api/client";
import { Icone } from "../../ui/Icone";
import { BOUTON_SECONDAIRE } from "../../ui/Modale";
import { useFeedback } from "../../ui/Feedback";
import { nombre } from "../../ui/format";
import { exporterClasseurTcd } from "./exportTcd";
import { GrilleTcd } from "./GrilleTcd";
import { calculerTcd, champsUtilises, configVide, deplier, libelleChamp, libelleValeur, niveauxDe, nomPropose, sourceEffective, valeursIndisponibles, type Zone, type Catalogue, type ConfigTcd, type Cube } from "./moteur";
import { VoletChamps, type ActionsVolet } from "./VoletChamps";
import { BarreOutils } from "./tableau-croise/BarreOutils";
import { DialogueFiltre, DialoguePeriode, DialogueValeur } from "./tableau-croise/Dialogues";
import { PanneauGraphique } from "./tableau-croise/PanneauGraphique";
import { CARTE, Chargement, type FeuilleTcd, Modeles, type Requete, resumeSelection } from "./tableau-croise/commun";
export type { FeuilleTcd };

export const MAX_CHAMPS = 8;

export const MAX_VALEURS = 6;

export function cleCube(config: Requete, champs: string[]) {
  return ["tcd-cube", config.source, [...champs].sort().join(","), [...config.croisements].sort().join(","), JSON.stringify(config.periodes)] as const;
}

export function chargerCube(config: Requete, champs: string[]): Promise<Cube> {
  const params = new URLSearchParams({
    source: config.source,
    champs: [...champs].sort().join(","),
    croisements: [...config.croisements].sort().join(","),
    periodes: JSON.stringify(config.periodes),
  });
  return api<Cube>(`/api/v1/statistiques/cube/?${params}`);
}

export function TableauCroise({ feuille, catalogue, onChange, onEnregistrer, onDupliquer, onSupprimer, enregistrement, integre = false }: {
  feuille: FeuilleTcd;
  catalogue: Catalogue | undefined;
  onChange: (modifier: (feuille: FeuilleTcd) => FeuilleTcd) => void;
  onEnregistrer: () => void;
  onDupliquer: () => void;
  onSupprimer: () => void;
  enregistrement: boolean;
  /** Éditeur intégré à un état composé : l'enregistrement, la copie et la suppression appartiennent à l'état. */
  integre?: boolean;
}) {
  const feedback = useFeedback();
  const [volet, setVolet] = useState(false);
  const [filtre, setFiltre] = useState<string | null>(null);
  const [reglage, setReglage] = useState<number | null>(null);
  const config = feuille.config;
  const source = sourceEffective(catalogue, config);
  const champs = champsUtilises(config);
  const [refus, setRefus] = useState<string | null>(null);
  const [periode, setPeriode] = useState<string | null>(null);

  // Un tableau enregistré avec « Structure » seul s'ouvre en hiérarchie, sans compter comme une modification.
  useEffect(() => {
    if (source && deplier(config, source) !== config) onChange((courante) => ({ ...courante, config: deplier(courante.config, source) }));
  }, [config, source, onChange]);

  const requete = useQuery({
    queryKey: cleCube(config, champs),
    queryFn: () => chargerCube(config, champs),
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  });
  const cube = requete.data?.source.code === config.source ? requete.data : undefined;
  const resultat = useMemo(() => calculerTcd(cube, config), [cube, config]);

  // Tant que le nom n'a pas été saisi, il se recompose à chaque changement du tableau.
  function modifier(transformer: (config: ConfigTcd) => ConfigTcd | null) {
    onChange((courante) => {
      const suivante = transformer(courante.config);
      if (!suivante) return courante;
      const nom = suivante.nom_auto ? nomPropose(suivante, sourceEffective(catalogue, suivante)) : courante.nom;
      return { ...courante, nom, config: suivante, modifiee: true };
    });
  }

  function croiser(code: string) {
    const choix = source?.croisements?.find((item) => item.code === code);
    if (!choix) return;
    if (!choix.possible) {
      setRefus(`Croisement impossible avec « ${choix.libelle} ». ${choix.motif}`);
      return;
    }
    setRefus(null);
    modifier((courante) => (courante.croisements.includes(code) ? null : { ...courante, croisements: [...courante.croisements, code] }));
  }

  function decroiser(code: string) {
    const prefixe = `x.${code}.`;
    modifier((courante) => {
      const garde = (champ: string) => !champ.startsWith(prefixe);
      const selections = Object.fromEntries(Object.entries(courante.selections).filter(([champ]) => garde(champ)));
      const valeurs = courante.valeurs.filter((valeur) => garde(valeur.mesure));
      const periodes = { ...courante.periodes };
      delete periodes[code];
      return {
        ...courante,
        periodes,
        croisements: courante.croisements.filter((item) => item !== code),
        filtres: courante.filtres.filter(garde),
        colonnes: courante.colonnes.filter(garde),
        lignes: courante.lignes.filter(garde),
        selections,
        valeurs: valeurs.length ? valeurs : configVide().valeurs,
      };
    });
  }

  /** Deux sources croisées ne se détaillent pas ensemble : la seconde est refusée, avec la raison. */
  function detailRefuse(code: string): string | null {
    const champ = source?.champs.find((item) => item.code === code);
    if (!champ?.detail) return null;
    const autre = champsUtilises(config)
      .map((place) => source?.champs.find((item) => item.code === place))
      .find((item) => item?.detail && item.detail !== champ.detail);
    if (!autre) return null;
    return `« ${champ.groupe} · ${champ.libelle} » ne peut pas s'ajouter : le tableau détaille déjà « ${autre.groupe} » avec « ${autre.libelle} ». `
      + `Chaque enregistrement de l'une serait répété pour chaque enregistrement de l'autre et les totaux seraient faux : `
      + `gardez le détail d'une seule source. Les autres restent disponibles en « oui / non » et en totaux par agent.`;
  }

  /** Place un champ dans une zone ; un champ hiérarchique (« Structure ») y place tous ses niveaux, dans l'ordre. */
  function placer(code: string, zone: Exclude<Zone, "valeurs">, position?: number) {
    const codes = niveauxDe(code, source) ?? [code];
    modifier((courante) => {
      const places = champsUtilises(courante);
      const nouveaux = codes.filter((item) => !places.includes(item));
      if (places.length + nouveaux.length > MAX_CHAMPS) {
        feedback.toast("Tableau complet", `Un tableau croise au plus ${MAX_CHAMPS} champs.`, "error");
        return null;
      }
      const dejaDansLignes = courante.lignes.some((item) => codes.includes(item));
      const suivante: ConfigTcd = {
        ...courante,
        filtres: courante.filtres.filter((item) => !codes.includes(item)),
        colonnes: courante.colonnes.filter((item) => !codes.includes(item)),
        lignes: courante.lignes.filter((item) => !codes.includes(item)),
      };
      // Le rang est compté dans la liste avant le déplacement : on retire d'abord ce qui précède et qui change de place.
      const avant = courante[zone];
      const rangBrut = position ?? avant.length;
      const decalage = avant.slice(0, rangBrut).filter((item) => codes.includes(item)).length;
      const liste = [...suivante[zone]];
      liste.splice(Math.max(0, Math.min(rangBrut - decalage, liste.length)), 0, ...codes);
      return { ...suivante, [zone]: liste, replies: zone === "lignes" || dejaDansLignes ? [] : suivante.replies };
    });
  }

  const actions: ActionsVolet = {
    placerChamp: (code, zone, position) => {
      const motif = detailRefuse(code);
      if (motif) {
        setRefus(motif);
        return;
      }
      placer(code, zone, position);
    },
    retirerChamp: (code) => modifier((courante) => {
      // Retirer un champ hiérarchique retire tous ses niveaux.
      const codes = [code, ...(niveauxDe(code, source) ?? [])];
      const selections = { ...courante.selections };
      codes.forEach((item) => delete selections[item]);
      return {
        ...courante,
        filtres: courante.filtres.filter((item) => !codes.includes(item)),
        colonnes: courante.colonnes.filter((item) => !codes.includes(item)),
        lignes: courante.lignes.filter((item) => !codes.includes(item)),
        selections,
        replies: courante.lignes.some((item) => codes.includes(item)) ? [] : courante.replies,
      };
    }),
    ajouterValeur: (mesure, position) => modifier((courante) => {
      if (courante.valeurs.length >= MAX_VALEURS) {
        feedback.toast("Valeurs complètes", `Un tableau affiche au plus ${MAX_VALEURS} valeurs.`, "error");
        return null;
      }
      const numerique = source?.mesures.find((item) => item.code === mesure)?.numerique ?? false;
      const valeurs = [...courante.valeurs];
      valeurs.splice(position ?? valeurs.length, 0, { mesure, agregat: numerique ? "somme" : "nombre", affichage: "valeur" });
      return { ...courante, valeurs };
    }),
    deplacerValeur: (indice, position) => modifier((courante) => {
      const valeurs = [...courante.valeurs];
      const [element] = valeurs.splice(indice, 1);
      if (!element) return null;
      valeurs.splice(position > indice ? position - 1 : position, 0, element);
      return { ...courante, valeurs };
    }),
    retirerValeur: (indice) => modifier((courante) => {
      const valeurs = courante.valeurs.filter((_, rang) => rang !== indice);
      return { ...courante, valeurs: valeurs.length ? valeurs : configVide().valeurs };
    }),
    filtrer: (code) => setFiltre(code),
    regler: (indice) => setReglage(indice),
  };

  const vierge = !config.lignes.length && !config.colonnes.length && !config.filtres.length;

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_21rem] xl:items-start">
      <div className="min-w-0 space-y-4">
        <BarreOutils
          feuille={feuille}
          catalogue={catalogue}
          enCours={requete.isFetching}
          enregistrement={enregistrement}
          onNom={(nom) => onChange((courante) => {
            // Un nom effacé redevient le nom proposé, qui suit de nouveau le tableau.
            const auto = !nom.trim();
            const config = { ...courante.config, nom_auto: auto };
            return { ...courante, config, nom: auto ? nomPropose(config, sourceEffective(catalogue, config)) : nom, modifiee: true };
          })}
          onNomAuto={() => modifier((courante) => ({ ...courante, nom_auto: true }))}
          onSource={(code) => {
            setRefus(null);
            modifier((courante) => (code === courante.source ? null : { ...configVide(code), graphique: courante.graphique, options: courante.options, nom_auto: courante.nom_auto }));
          }}
          source={source}
          refus={refus}
          onFermerRefus={() => setRefus(null)}
          onCroiser={croiser}
          onDecroiser={decroiser}
          onPeriode={setPeriode}
          onActualiser={() => void requete.refetch()}
          onEnregistrer={onEnregistrer}
          onDupliquer={onDupliquer}
          onSupprimer={onSupprimer}
          integre={integre}
          onExporter={() => {
            if (!cube) return;
            exporterClasseurTcd([{ nom: feuille.nom, config, cube, source }]);
            feedback.toast("Classeur prêt", "Le tableau, son graphique Excel et ses données sont dans le fichier.");
          }}
          onVolet={() => setVolet((valeur) => !valeur)}
          modifier={modifier}
          resultat={resultat}
        />

        <section className={`${CARTE} p-4 sm:p-5`}>
          {config.filtres.length > 0 && (
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <span className="font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">Filtres du rapport</span>
              {config.filtres.map((code) => (
                <button key={code} type="button" className="inline-flex items-center gap-2 rounded border border-outline-variant bg-secondary-container/30 px-3 py-1.5 font-body-sm text-body-sm text-on-surface hover:bg-secondary-container/50" onClick={() => setFiltre(code)}>
                  <span className="font-semibold">{libelleChamp(code, source)}</span>
                  <span className="text-on-surface-variant">{resumeSelection(code, config, resultat)}</span>
                  <Icone nom="expand_more" />
                </button>
              ))}
            </div>
          )}
          {[...config.lignes, ...config.colonnes].some((code) => config.selections[code]) && (
            <div className="mb-4 flex flex-wrap items-center gap-2">
              <span className="font-label-sm text-label-sm uppercase tracking-wide text-on-surface-variant">Éléments masqués</span>
              {[...config.lignes, ...config.colonnes].filter((code) => config.selections[code]).map((code) => (
                <span key={code} className="inline-flex items-center gap-1 rounded-full bg-surface-container px-3 py-1 font-body-sm text-body-sm text-on-surface">
                  <button type="button" className="hover:underline" onClick={() => setFiltre(code)}>
                    {libelleChamp(code, source)} : {resumeSelection(code, config, resultat)}
                  </button>
                  <button
                    type="button"
                    className="ml-1 text-on-surface-variant hover:text-error"
                    aria-label={`Effacer le filtre sur ${libelleChamp(code, source)}`}
                    onClick={() => modifier((courante) => {
                      const selections = { ...courante.selections };
                      delete selections[code];
                      return { ...courante, selections };
                    })}
                  >
                    <Icone nom="close" />
                  </button>
                </span>
              ))}
            </div>
          )}

          {cube?.detail && (
            <p className="mb-3 flex items-start gap-2 rounded-lg bg-primary/5 px-3 py-2 font-body-sm text-body-sm text-on-surface">
              <Icone nom="info" className="mt-0.5 shrink-0 text-primary" />
              <span>
                Détail de « {source?.croisements?.find((item) => item.code === cube.detail)?.libelle ?? cube.detail} » : un agent compte une fois
                dans chaque élément où il apparaît, mais une seule fois dans les sous-totaux et le total. Le nombre compte des agents distincts ;
                les autres mesures de cette source portent sur ses enregistrements.
              </span>
            </p>
          )}
          {valeursIndisponibles(cube, config).length > 0 && (
            <p role="alert" className="mb-3 flex items-start gap-2 rounded-lg border border-error/40 bg-error/5 px-3 py-2 font-body-sm text-body-sm text-on-surface">
              <Icone nom="warning" className="mt-0.5 shrink-0 text-error" />
              <span>
                {valeursIndisponibles(cube, config).map((valeur) => `« ${libelleValeur(valeur, source)} »`).join(", ")} ne se calcule pas ici : quand une source
                croisée est détaillée, un agent peut figurer sur plusieurs lignes et ses valeurs propres seraient comptées plusieurs fois.
                Retirez ces valeurs ou le champ détaillé.
              </span>
            </p>
          )}
          {requete.isError && !cube && (
            <p className="text-error">{requete.error instanceof ApiError ? requete.error.message : "Le tableau n'a pas pu être calculé."}</p>
          )}
          {!cube && requete.isLoading && <Chargement />}
          {cube && (
            <>
              {vierge && <Modeles onChoisir={(modele) => modifier((courante) => ({ ...configVide(), ...modele.config, graphique: { ...configVide().graphique, ...modele.config.graphique }, nom_auto: courante.nom_auto }))} />}
              {resultat.vide ? (
                <p className="rounded-lg bg-surface-container-low px-4 py-6 text-center font-body-md text-body-md text-on-surface-variant">
                  Aucun enregistrement ne correspond aux filtres.
                </p>
              ) : (
                <div className={requete.isFetching ? "opacity-60 transition-opacity" : "transition-opacity"}>
                  <GrilleTcd
                    resultat={resultat}
                    config={config}
                    source={source}
                    onBasculer={(cle) => modifier((courante) => ({
                      ...courante,
                      replies: courante.replies.includes(cle) ? courante.replies.filter((item) => item !== cle) : [...courante.replies, cle],
                    }))}
                  />
                </div>
              )}
              <p className="mt-3 font-body-sm text-body-sm text-on-surface-variant">
                {cube.source.libelle} · {nombre(resultat.enregistrements)} enregistrement{resultat.enregistrements > 1 ? "s" : ""} retenu{resultat.enregistrements > 1 ? "s" : ""} sur {nombre(cube.total)}
                {" · "}calculé à {new Date(cube.calcule_le).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}
              </p>
            </>
          )}
        </section>

        {config.graphique.visible ? (
          cube && !resultat.vide && <PanneauGraphique feuille={feuille} resultat={resultat} source={source} modifier={modifier} />
        ) : (
          <button type="button" className={BOUTON_SECONDAIRE} onClick={() => modifier((courante) => ({ ...courante, graphique: { ...courante.graphique, visible: true } }))}>
            <Icone nom="bar_chart" className="text-lg" />
            Afficher le graphique croisé
          </button>
        )}
      </div>

      <aside className={`${CARTE} p-4 xl:sticky xl:top-[calc(var(--haut-entete,4rem)+1rem)] order-first xl:order-none ${volet ? "block" : "hidden"} xl:block`}>
        <VoletChamps config={config} source={source} actions={actions} onFermer={() => setVolet(false)} />
      </aside>

      {filtre && (
        <DialogueFiltre
          code={filtre}
          config={config}
          cube={cube}
          source={source}
          onClose={() => setFiltre(null)}
          onValider={(exclus) => {
            modifier((courante) => {
              const selections = { ...courante.selections };
              if (exclus.length) selections[filtre] = { exclus };
              else delete selections[filtre];
              return { ...courante, selections };
            });
            setFiltre(null);
          }}
        />
      )}
      {periode && (
        <DialoguePeriode
          libelle={source?.croisements?.find((item) => item.code === periode)?.libelle ?? periode}
          annees={source?.croises?.[periode]?.annees ?? []}
          initiale={config.periodes[periode] ?? { de: null, a: null }}
          onClose={() => setPeriode(null)}
          onValider={(choix) => {
            const code = periode;
            modifier((courante) => {
              const periodes = { ...courante.periodes };
              if (choix.de === null && choix.a === null) delete periodes[code];
              else periodes[code] = choix;
              return { ...courante, periodes };
            });
            setPeriode(null);
          }}
        />
      )}
      {reglage !== null && config.valeurs[reglage] && (
        <DialogueValeur
          indice={reglage}
          config={config}
          source={source}
          onClose={() => setReglage(null)}
          onValider={(valeur) => {
            modifier((courante) => ({ ...courante, valeurs: courante.valeurs.map((item, rang) => (rang === reglage ? valeur : item)) }));
            setReglage(null);
          }}
        />
      )}
    </div>
  );
}
