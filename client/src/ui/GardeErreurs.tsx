import { Component, type ErrorInfo, type ReactNode } from "react";

/**
 * Garde d'erreurs de rendu : une erreur dans un écran affiche un message et un bouton, jamais une page blanche.
 * `cle` : quand elle change (navigation vers une autre route), la garde se réarme.
 * Un script introuvable après une mise en ligne (ancien index, nouveau découpage) se reconnaît et propose de recharger la page.
 */
type Props = { children: ReactNode; cle?: string; pleinePage?: boolean };
type Etat = { erreur: Error | null };

const SCRIPT_INTROUVABLE = /dynamically imported module|Importing a module script failed|Loading chunk|error loading dynamically/i;

export class GardeErreurs extends Component<Props, Etat> {
  state: Etat = { erreur: null };

  static getDerivedStateFromError(erreur: Error): Etat {
    return { erreur };
  }

  componentDidCatch(erreur: Error, info: ErrorInfo) {
    console.error("Erreur d'affichage", erreur, info.componentStack);
  }

  componentDidUpdate(precedent: Props) {
    if (this.state.erreur && precedent.cle !== this.props.cle) this.setState({ erreur: null });
  }

  render() {
    const { erreur } = this.state;
    if (!erreur) return this.props.children;
    const miseAJour = SCRIPT_INTROUVABLE.test(erreur.message);
    return (
      <div role="alert" className={`flex flex-col items-center justify-center gap-4 px-6 py-16 text-center ${this.props.pleinePage ? "min-h-dvh bg-surface" : ""}`}>
        <h2 className="font-headline-md text-headline-md text-on-surface">{miseAJour ? "Une nouvelle version est disponible" : "Cet écran n'a pas pu s'afficher"}</h2>
        <p className="max-w-md font-body-md text-body-md text-on-surface-variant">
          {miseAJour
            ? "L'application vient d'être mise à jour. Rechargez la page pour continuer."
            : "Une erreur inattendue s'est produite. Vos données ne sont pas perdues. Réessayez ; si le problème revient, signalez-le par le service de tickets."}
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          {miseAJour ? null : (
            <button type="button" className="rounded-full bg-primary px-5 py-2.5 font-label-lg text-label-lg font-semibold text-on-primary" onClick={() => this.setState({ erreur: null })}>
              Réessayer
            </button>
          )}
          <button type="button" className="rounded-full border border-outline px-5 py-2.5 font-label-lg text-label-lg font-semibold text-on-surface" onClick={() => window.location.reload()}>
            Recharger la page
          </button>
        </div>
      </div>
    );
  }
}
