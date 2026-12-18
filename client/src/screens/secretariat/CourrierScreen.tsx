import { AppChrome } from "../AppChrome";
import { ActesConges } from "./ActesConges";

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1 space-y-6";

/** Espace du service courrier : il reçoit l'acte de congé signé, le date, le scanne pour l'archivage, puis le remet à l'agent. */
export function CourrierScreen() {
  return (
    <AppChrome>
      <div className={PAGE}>
        <ActesConges titre="Actes de congé à traiter" courrier />
      </div>
    </AppChrome>
  );
}
