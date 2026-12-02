import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { Chargement } from "../../ui/Chargement";
import { Icone } from "../../ui/Icone";
import { AppChrome } from "../AppChrome";
import { DemandesAViser, estPermission, type ATraiter, type Catalogue } from "../DemandesActes";
import { PAGE } from "../grh/ui";

/** Une rubrique par nature de demande, dans l'ordre où les agents les déposent le plus souvent. */
const RUBRIQUES: { titre: string; icone: string; retenir: (item: ATraiter) => boolean }[] = [
  { titre: "Congés à viser", icone: "event_available", retenir: (item) => item.categorie === "conge" },
  { titre: "Permissions à viser", icone: "event_busy", retenir: (item) => estPermission(item) },
  { titre: "Actes à viser", icone: "description", retenir: (item) => item.categorie === "acte" && !estPermission(item) },
  { titre: "Mutations à viser", icone: "swap_horiz", retenir: (item) => item.categorie === "mutation" },
];

/**
 * Mon espace › Mon équipe › Demandes en attente de validation : les demandes des agents de l'équipe arrivées
 * au niveau du responsable connecté, celles qu'il doit viser (congés, permissions, actes, mutations).
 * Le profil, lui, ne garde que les demandes de la personne connectée, pour son suivi personnel.
 */
export function ValidationsScreen() {
  const catalogue = useQuery({ queryKey: ["demandes-actes"], queryFn: () => api<Catalogue>("/api/v1/demandes-actes/") });
  const aTraiter = catalogue.data?.a_traiter ?? [];
  const rubriques = RUBRIQUES.map((rubrique) => ({ ...rubrique, demandes: aTraiter.filter(rubrique.retenir) })).filter((rubrique) => rubrique.demandes.length > 0);

  return (
    <AppChrome>
      <div className={PAGE}>
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-hairline bg-surface-container-lowest p-6" aria-labelledby="titre-validations">
          <div>
            <h2 id="titre-validations" className="flex items-center gap-2 font-headline-sm text-headline-sm font-bold text-on-surface">
              <Icone nom="rule" className="text-xl text-primary" />Demandes en attente de validation{catalogue.data ? ` (${aTraiter.length})` : ""}
            </h2>
            <p className="mt-1 font-body-sm text-body-sm text-on-surface-variant">Les demandes des agents de votre équipe arrivées à votre niveau, qui attendent votre visa.</p>
          </div>
        </section>
        {catalogue.isPending ? (
          <Chargement libelle="Chargement des demandes…" />
        ) : catalogue.isError ? (
          <p role="alert" className="font-body-md text-body-md text-error">Les demandes en attente n’ont pas pu être chargées.</p>
        ) : rubriques.length === 0 ? (
          <p className="rounded-xl border border-hairline bg-surface-container-lowest p-6 font-body-md text-body-md text-on-surface-variant">
            Aucune demande n’attend votre visa pour l’instant.
          </p>
        ) : (
          rubriques.map((rubrique) => <DemandesAViser key={rubrique.titre} demandes={rubrique.demandes} titre={rubrique.titre} icone={rubrique.icone} />)
        )}
      </div>
    </AppChrome>
  );
}
