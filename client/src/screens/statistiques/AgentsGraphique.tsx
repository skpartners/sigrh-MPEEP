import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../../api/client";
import { telechargerClasseur } from "../../ui/classeurXlsx";
import { Icone } from "../../ui/Icone";
import { BOUTON_PRIMAIRE, BOUTON_SECONDAIRE, Modale } from "../../ui/Modale";
import { Chargement } from "../../ui/Chargement";
import { nombre } from "../../ui/format";
import { champsUtilises, type ConfigTcd } from "./moteur";

type LigneAgent = { matricule: string; nom: string; prenoms: string; valeurs: string[] };
type Reponse = { champs: { code: string; libelle: string }[]; lignes: LigneAgent[]; tronque: boolean };

/**
 * Agents qui composent le graphique affiché : les filtres du tableau et, le cas échéant,
 * la barre ou la part choisie. Le classeur reprend exactement cette liste.
 */
export function AgentsGraphique({ config, titre, chemin, axes, onClose }: {
  config: ConfigTcd;
  titre: string;
  /** Valeurs des champs de lignes, du plus général au plus fin. Vide : tout le graphique. */
  chemin: string[];
  axes: string[];
  onClose: () => void;
}) {
  const champs = champsUtilises(config);
  const requete = useQuery({
    queryKey: ["tcd-agents", config.source, [...champs].sort().join(","), [...config.croisements].sort().join(","), JSON.stringify(config.periodes)],
    queryFn: () => {
      const params = new URLSearchParams({
        source: config.source,
        champs: [...champs].sort().join(","),
        croisements: [...config.croisements].sort().join(","),
        periodes: JSON.stringify(config.periodes),
      });
      return api<Reponse>(`/api/v1/statistiques/agents/?${params}`);
    },
  });
  const [recherche, setRecherche] = useState("");
  const [exportEnCours, setExportEnCours] = useState(false);
  const [erreurExport, setErreurExport] = useState("");

  const retenues = useMemo(() => {
    const corps = requete.data;
    if (!corps) return [];
    const index = new Map(corps.champs.map((champ, rang) => [champ.code, rang]));
    const mot = recherche.trim().toLowerCase();
    return corps.lignes.filter((ligne) => {
      if (!correspond(ligne, index, config, chemin, axes)) return false;
      if (!mot) return true;
      const texte = `${ligne.matricule} ${ligne.nom} ${ligne.prenoms} ${ligne.valeurs.join(" ")}`.toLowerCase();
      return texte.includes(mot);
    });
  }, [requete.data, recherche, config, chemin, axes]);

  const personnes = new Set(retenues.map((ligne) => ligne.matricule)).size;
  const colonnes = (requete.data?.champs ?? []).filter((champ) => axes.includes(champ.code) || config.colonnes.includes(champ.code));

  async function exporter() {
    setErreurExport("");
    setExportEnCours(true);
    try {
      const entete = { gras: true, couleur: "FFFFFF", fond: "04532A" };
      const titres = ["Matricule", "Nom", "Prénoms", ...colonnes.map((champ) => champ.libelle)];
      const index = new Map((requete.data?.champs ?? []).map((champ, rang) => [champ.code, rang]));
      await telechargerClasseur([{
        nom: "Agents",
        largeurs: [16, 22, 28, ...colonnes.map(() => 24)],
        figer: { lignes: 1, colonnes: 1 },
        filtre: `A1:${colonneExcel(titres.length)}${retenues.length + 1}`,
        lignes: [
          { cellules: titres.map((titreColonne) => ({ v: titreColonne, s: entete })) },
          ...retenues.map((ligne) => ({
            cellules: [
              { v: ligne.matricule },
              { v: ligne.nom },
              { v: ligne.prenoms },
              ...colonnes.map((champ) => ({ v: ligne.valeurs[index.get(champ.code) ?? 0] ?? "" })),
            ],
          })),
        ],
      }], `agents-${slug(titre)}.xlsx`);
    } catch {
      setErreurExport("Le classeur n’a pas pu être préparé.");
    } finally {
      setExportEnCours(false);
    }
  }

  const precision = chemin.filter(Boolean).join(" · ");

  return (
    <Modale
      titre="Agents concernés"
      sousTitre={precision ? `${titre} · ${precision}` : titre}
      icone="group"
      taille="xl"
      onClose={onClose}
      pied={
        <>
          <button type="button" className={BOUTON_SECONDAIRE} onClick={onClose}>Fermer</button>
          <button type="button" className={BOUTON_PRIMAIRE} disabled={exportEnCours || retenues.length === 0} onClick={() => void exporter()}>
            <Icone nom={exportEnCours ? "progress_activity" : "download"} className={exportEnCours ? "motion-spin" : ""} />
            Exporter les noms
          </button>
        </>
      }
    >
      {requete.isLoading ? <Chargement /> : null}
      {requete.isError ? (
        <p role="alert" className="text-sm text-error">{requete.error instanceof ApiError ? requete.error.message : "Les agents n’ont pas pu être chargés."}</p>
      ) : null}
      {requete.data ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <label className="min-w-[14rem] flex-1">
              <span className="sr-only">Rechercher un agent</span>
              <input value={recherche} onChange={(event) => setRecherche(event.target.value)} placeholder="Nom, prénom ou matricule…" className="h-9 w-full rounded border border-outline-variant bg-surface-container-lowest px-3 font-body-sm text-body-sm text-on-surface" />
            </label>
            <p className="font-body-sm text-body-sm text-on-surface-variant">
              {nombre(personnes)} agent{personnes > 1 ? "s" : ""}
              {retenues.length !== personnes ? ` · ${nombre(retenues.length)} lignes` : ""}
            </p>
          </div>
          {requete.data.tronque ? <p className="text-sm text-on-surface-variant">La liste s’arrête à 8 000 lignes. Affinez le graphique pour voir tout le monde.</p> : null}
          {erreurExport ? <p role="alert" className="text-sm text-error">{erreurExport}</p> : null}
          {retenues.length === 0 ? (
            <p className="font-body-sm text-on-surface-variant">Aucun agent ne correspond à cette partie du graphique.</p>
          ) : (
            <div className="max-h-[24rem] overflow-auto rounded-lg border border-hairline">
              <table className="w-full border-collapse text-left font-body-sm text-body-sm">
                <thead className="sticky top-0 bg-surface-container-low">
                  <tr>
                    <th className="px-3 py-2 font-label-sm text-label-sm">Matricule</th>
                    <th className="px-3 py-2 font-label-sm text-label-sm">Agent</th>
                    {colonnes.map((champ) => <th key={champ.code} className="px-3 py-2 font-label-sm text-label-sm">{champ.libelle}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {retenues.map((ligne, rang) => (
                    <tr key={`${ligne.matricule}-${rang}`} className="border-t border-hairline">
                      <td className="px-3 py-2 font-code-num text-on-surface-variant">{ligne.matricule}</td>
                      <td className="px-3 py-2">
                        <Link to={`/app/dossiers/${encodeURIComponent(ligne.matricule)}`} className="font-semibold text-primary hover:underline">
                          {`${ligne.nom} ${ligne.prenoms}`.trim()}
                        </Link>
                      </td>
                      {colonnes.map((champ) => (
                        <td key={champ.code} className="px-3 py-2 text-on-surface">{ligne.valeurs[requete.data.champs.findIndex((item) => item.code === champ.code)] ?? ""}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}
    </Modale>
  );
}

function correspond(ligne: LigneAgent, index: Map<string, number>, config: ConfigTcd, chemin: string[], axes: string[]): boolean {
  for (const [code, choix] of Object.entries(config.selections)) {
    const rang = index.get(code);
    if (rang === undefined) continue;
    const valeur = ligne.valeurs[rang] ?? "";
    if (choix.inclus && !choix.inclus.includes(valeur)) return false;
    if (choix.exclus?.includes(valeur)) return false;
  }
  return chemin.every((morceau, rang) => {
    const code = axes[rang];
    const place = index.get(code);
    return place !== undefined && ligne.valeurs[place] === morceau;
  });
}

function colonneExcel(indice: number): string {
  let nom = "";
  let reste = indice;
  while (reste) {
    const modulo = (reste - 1) % 26;
    nom = String.fromCharCode(65 + modulo) + nom;
    reste = Math.floor((reste - 1) / 26);
  }
  return nom;
}

function slug(texte: string): string {
  const propre = texte.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").replace(/^-|-$/g, "");
  return (propre || "graphique").slice(0, 50);
}
