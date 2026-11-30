export function srcArmoiries(): string {
  return `${import.meta.env.BASE_URL}logo.png`;
}

/** Sceau rond : les armoiries de la République. */
export function Embleme({ src, alt, className = "h-12 w-12" }: { src: string; alt: string; className?: string }) {
  return (
    <span className={`inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-surface-container-lowest ring-1 ring-hairline ${className}`}>
      <img src={src} alt={alt} className="h-full w-full object-contain p-[10%]" />
    </span>
  );
}

/** Page de connexion : les armoiries seules. */
export function LogoAvecArmoiries({ className }: { className?: string }) {
  const taille = className ?? "h-16 w-16 court:h-12 court:w-12 tres-court:h-10 tres-court:w-10";
  return (
    <span className="mx-auto inline-flex">
      <Embleme src={srcArmoiries()} alt="Armoiries de la République de Côte d'Ivoire" className={taille} />
    </span>
  );
}
