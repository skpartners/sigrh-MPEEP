import { Embleme, LogoMinistere, srcArmoiries } from "./Logo";

/**
 * Marque commune. Pages d'accueil, juridiques et de vérification : le logotype du ministère, suivi du nom du système.
 * Barre du haut de l'application (compact) : le logotype dès que la place le permet, sinon les armoiries seules.
 */
export function MarqueSigrh({ compact = false, sansNom = false }: { compact?: boolean; sansNom?: boolean }) {
  if (compact) {
    return (
      <span className="flex items-center min-w-0">
        <span className="hidden md:flex items-center gap-3 min-w-0">
          <LogoMinistere className="h-10 lg:h-11" />
          {/* Le nom « SIGRH » s'efface quand le bouton de menu prend de la place : il se superposait aux icônes de la barre. */}
          <span aria-hidden="true" className={`h-7 w-px bg-hairline ${sansNom ? "hidden" : ""}`} />
          <span className={`font-label-lg text-label-lg uppercase tracking-tight text-primary ${sansNom ? "sr-only" : ""}`}>SIGRH</span>
        </span>
        <Embleme src={srcArmoiries()} alt="Armoiries de la République de Côte d'Ivoire" className="md:hidden h-8 w-8 sm:h-10 sm:w-10" />
      </span>
    );
  }
  return (
    <span className="flex items-center gap-space-md min-w-0">
      <LogoMinistere className="h-11 sm:h-12" />
      <span aria-hidden="true" className="hidden sm:block h-8 w-px bg-hairline" />
      <span className="hidden sm:block truncate font-label-lg text-label-lg uppercase tracking-tight text-primary">SIGRH</span>
    </span>
  );
}
