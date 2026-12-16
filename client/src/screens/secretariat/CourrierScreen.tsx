import { AppChrome } from "../AppChrome";
import { ActesConges } from "./ActesConges";

const PAGE = "w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1 space-y-6";

/** Espace du service courrier : il reçoit l'acte de congé signé, le date, le scanne pour l'archivage, puis le remet à l'agent. */
export function CourrierScreen() {
  return (
    <AppChrome>
      <div className={PAGE}>
        <div className="motion-rise bg-surface-container-lowest p-6 rounded-lg border border-hairline space-y-1.5">
          <p className="font-label-sm text-label-sm text-on-surface-variant uppercase tracking-wider">Service courrier</p>
          <p className="font-body-md text-body-md text-on-surface-variant">
            L'acte de congé signé vous est remis par la secrétaire du DRH ou du DAAF : confirmez sa réception, datez-le et scannez-le pour l'archivage, puis remettez-le à l'agent.
          </p>
        </div>
        <ActesConges titre="Actes de congé à traiter" courrier />
      </div>
    </AppChrome>
  );
}
