import { Embleme, LogoMinistere, srcArmoiries } from "./Logo";

/**
 * Marque commune. Barre du haut de l'application (compact) : les armoiries seules, pour tenir dans la hauteur de la barre.
 * Pages d'accueil, juridiques et de vérification : le logotype officiel du ministère, suivi du nom du système.
 */
export function MarqueSigrh({ compact = false }: { compact?: boolean }) {
  if (!compact) {
    return (
      <span className="flex items-center gap-space-md min-w-0">
        <LogoMinistere className="h-11 sm:h-12" />
        <span aria-hidden="true" className="hidden xl:block h-8 w-px bg-hairline" />
        <span className="hidden xl:block truncate font-label-lg text-label-lg uppercase tracking-tight text-primary">SIGRH-PORTEFEUILLE</span>
      </span>
    );
  }
  const taille = "h-8 w-8 sm:h-10 sm:w-10";
  return (
    <span className={`flex items-center min-w-0 ${compact ? "gap-2 sm:gap-3" : "gap-space-md"}`}>
      <Embleme src={srcArmoiries()} alt="Armoiries de la République de Côte d'Ivoire" className={taille} />
      <span className={`flex min-w-0 flex-col ${compact ? "hidden sm:flex" : ""}`}>
        <span className="truncate font-label-lg text-label-lg uppercase tracking-tight text-primary">
          SIGRH-PORTEFEUILLE
        </span>
        <span
          className="max-w-xl truncate font-label-sm text-label-sm text-on-surface-variant"
          title="Ministère du Portefeuille de l'État et des Entreprises Publiques"
        >
          Ministère du Portefeuille de l'État et des Entreprises Publiques
        </span>
      </span>
    </span>
  );
}
