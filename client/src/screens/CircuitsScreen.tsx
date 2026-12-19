import { Navigate, useLocation } from "react-router-dom";
import { AppChrome } from "./AppChrome";
import { ActesDemandables } from "./circuits/ActesDemandables";
import { ConfigurerCircuits } from "./circuits/ConfigurerCircuits";
import { ElementsConfigurables } from "./circuits/ElementsConfigurables";

export function CircuitsScreen() {
  const { hash } = useLocation();
  if (hash === "#rbac") return <Navigate to="/app/habilitations" replace />;

  return (
    <AppChrome>
      <div className="w-full px-4 sm:px-6 lg:px-8 py-6 mx-auto flex-1">
        <div className="flex flex-col w-full space-y-8">
          <ConfigurerCircuits />

          <ElementsConfigurables famille="conge" />

          <ElementsConfigurables famille="absence" />

          <ActesDemandables />
        </div>
      </div>
    </AppChrome>
  );
}
