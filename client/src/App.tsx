import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { etatConnexion, useEnLigne } from "./hors-ligne/connexion";
import { useEffect, useRef, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { MotDePasseObligatoireScreen } from "./screens/MotDePasseObligatoireScreen";
import { RequireAuth } from "./auth/RequireAuth";
import { AbsencesScreen, CongesScreen, DisciplineScreen, FinCarriereScreen, SituationScreen } from "./screens/carrieres/Rubriques";
import { DotationScreen } from "./screens/dotation/DotationScreen";
import { CircuitsScreen } from "./screens/CircuitsScreen";
import { HabilitationsScreen } from "./screens/HabilitationsScreen";
import { StatistiquesScreen } from "./screens/StatistiquesScreen";
import { CommunicationScreen } from "./screens/CommunicationScreen";
import { SondageScreen } from "./screens/SondageScreen";
import { ParametresScreen } from "./screens/ParametresScreen";
import { ImpressionScreen } from "./screens/secretariat/ImpressionScreen";
import { CourrierScreen } from "./screens/secretariat/CourrierScreen";
import { SecretariatScreen } from "./screens/secretariat/SecretariatScreen";
import { StructuresScreen } from "./screens/StructuresScreen";
import { UtilisateursScreen } from "./screens/UtilisateursScreen";
import { AideScreen } from "./screens/AideScreen";
import { AdhesionScreen } from "./screens/AdhesionScreen";
import { DashboardScreen } from "./screens/DashboardScreen";
import { DossierScreen } from "./screens/DossierScreen";
import { DossiersEnCoursScreen } from "./screens/mon-espace/DossiersEnCoursScreen";
import { MaTeamScreen } from "./screens/mon-espace/MaTeamScreen";
import { MonEspaceScreen } from "./screens/mon-espace/MonEspaceScreen";
import { ValidationsScreen } from "./screens/mon-espace/ValidationsScreen";
import { BesoinsScreen } from "./screens/ModuleScreens";
import { CartographieScreen } from "./screens/gpec/CartographieScreen";
import { MobiliteInterneScreen } from "./screens/gpec/MobiliteInterneScreen";
import { FormationScreen } from "./screens/formation/FormationScreen";
import { CguScreen } from "./screens/CguScreen";
import { VerificationDossierScreen } from "./screens/VerificationDossier";
import { ConfidentialiteScreen } from "./screens/ConfidentialiteScreen";
import { HomeScreen } from "./screens/HomeScreen";
import { HubScreen } from "./screens/HubScreen";
import { LoginScreen } from "./screens/LoginScreen";
import { ProtectionDonneesScreen } from "./screens/ProtectionDonneesScreen";
import { api, getToken, logout } from "./api/client";
import { TOKEN_KEY } from "./api/adresse";
import { MessagerieProvider } from "./screens/Messagerie";
import { CouleursApplication } from "./ui/Couleurs";
import { FeedbackProvider } from "./ui/Feedback";
import { EtiquettesTableaux } from "./ui/EtiquettesTableaux";
import { PageMotion, TopProgress } from "./ui/Motion";
import { NouvelleVersion } from "./ui/NouvelleVersion";
import { TempsReelProvider } from "./ui/TempsReel";
import { HorsLigne } from "./hors-ligne/HorsLigne";
import { queryClient } from "./hors-ligne/queryClient";
import { AgentScreen } from "./screens/AgentScreen";
import { BilanCarriereScreen } from "./screens/grh/BilanCarriereScreen";
import { BilanSatisfactionScreen } from "./screens/grh/BilanSatisfactionScreen";
import { DistinctionsScreen } from "./screens/grh/DistinctionsScreen";
import { FormationBilanScreen, FormationSuiviScreen } from "./screens/grh/FormationSuiviScreen";
import { GrhAccueilScreen } from "./screens/grh/GrhAccueilScreen";
import { ProgrammationScreen } from "./screens/grh/ProgrammationScreen";
import { ProjetsEtudesScreen } from "./screens/ProjetsEtudesScreen";
import { TicketsDsiScreen } from "./screens/TicketsDsiScreen";

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <CouleursApplication />
      <BrowserRouter basename="/sigrh" useTransitions={false}>
        <FeedbackProvider>
          <EtiquettesTableaux />
          <TopProgress />
          <NouvelleVersion />
          <SessionApplicative>
          <PublicMotion>
            <Routes>
              <Route path="/" element={<HomeScreen />} />
              <Route path="/connexion" element={<LoginScreen />} />
              <Route path="/verification/:jeton" element={<VerificationDossierScreen />} />
              <Route path="/conditions-generales" element={<CguScreen />} />
              <Route path="/confidentialite" element={<ConfidentialiteScreen />} />
              <Route path="/protection-des-donnees" element={<ProtectionDonneesScreen />} />
              <Route path="/mot-de-passe" element={<MotDePasseObligatoireScreen />} />
              <Route path="/app/adhesion" element={<RequireAuth sansAdhesion><AdhesionScreen /></RequireAuth>} />
              <Route path="/app" element={<RequireAuth><HubScreen /></RequireAuth>} />
              <Route path="/app/vue-densemble" element={<Navigate to="/app/tableau-de-bord" replace />} />
              <Route path="/app/tableau-de-bord" element={<RequireAuth><DashboardScreen /></RequireAuth>} />
              <Route path="/app/mon-espace" element={<RequireAuth><MonEspaceScreen /></RequireAuth>} />
              <Route path="/app/mon-espace/dossiers" element={<RequireAuth><DossiersEnCoursScreen /></RequireAuth>} />
              <Route path="/app/mon-equipe" element={<Navigate to="/app/mon-equipe/validations" replace />} />
              <Route path="/app/mon-equipe/validations" element={<RequireAuth><ValidationsScreen /></RequireAuth>} />
              <Route path="/app/mon-equipe/ma-team" element={<RequireAuth><MaTeamScreen /></RequireAuth>} />
              <Route path="/app/dossiers" element={<RequireAuth><DossierScreen /></RequireAuth>} />
              <Route path="/app/dossiers/:matricule" element={<RequireAuth><DossierScreen /></RequireAuth>} />
              <Route path="/app/agents" element={<RequireAuth><AgentScreen /></RequireAuth>} />
              <Route path="/app/agents/:matricule" element={<RequireAuth><AgentScreen /></RequireAuth>} />
              <Route path="/app/carrieres" element={<Navigate to="/app/carrieres/situation-administrative" replace />} />
              <Route path="/app/carrieres/dotation" element={<Navigate to="/app/gpec/recrutement" replace />} />
              <Route path="/app/carrieres/situation-administrative" element={<RequireAuth><SituationScreen /></RequireAuth>} />
              <Route path="/app/carrieres/absences" element={<RequireAuth><AbsencesScreen /></RequireAuth>} />
              <Route path="/app/carrieres/conges" element={<RequireAuth><CongesScreen /></RequireAuth>} />
              <Route path="/app/carrieres/procedures-disciplinaires" element={<RequireAuth><DisciplineScreen /></RequireAuth>} />
              <Route path="/app/carrieres/fin-de-carriere" element={<RequireAuth><FinCarriereScreen /></RequireAuth>} />
              <Route path="/app/formation" element={<RequireAuth><FormationScreen /></RequireAuth>} />
              <Route path="/app/gpec" element={<Navigate to="/app/gpec/expression-des-besoins" replace />} />
              <Route path="/app/gpec/cartographie" element={<RequireAuth><CartographieScreen /></RequireAuth>} />
              <Route path="/app/gpec/mobilite-interne" element={<RequireAuth><MobiliteInterneScreen /></RequireAuth>} />
              <Route path="/app/gpec/expression-des-besoins" element={<RequireAuth><BesoinsScreen /></RequireAuth>} />
              <Route path="/app/grh/dotation/*" element={<Navigate to="/app/gpec/recrutement" replace />} />
              <Route path="/app/gpec/recrutement" element={<RequireAuth><DotationScreen /></RequireAuth>} />
              <Route path="/app/grh" element={<RequireAuth><GrhAccueilScreen /></RequireAuth>} />
              <Route path="/app/grh/tableau-de-bord" element={<RequireAuth key="grh"><DashboardScreen portee="grh" /></RequireAuth>} />
              <Route path="/app/grh/bilan-carriere" element={<RequireAuth><BilanCarriereScreen /></RequireAuth>} />
              <Route path="/app/grh/distinctions" element={<RequireAuth><DistinctionsScreen /></RequireAuth>} />
              <Route path="/app/grh/formation/suivi" element={<RequireAuth><FormationSuiviScreen /></RequireAuth>} />
              <Route path="/app/grh/formation/bilan" element={<RequireAuth><FormationBilanScreen /></RequireAuth>} />
              <Route path="/app/grh/programmation/conference" element={<RequireAuth><ProgrammationScreen etape="conference" /></RequireAuth>} />
              <Route path="/app/grh/programmation/catalogue" element={<RequireAuth><ProgrammationScreen etape="catalogue" /></RequireAuth>} />
              <Route path="/app/grh/programmation/bilan" element={<RequireAuth><BilanSatisfactionScreen /></RequireAuth>} />
              <Route path="/app/circuits" element={<RequireAuth><CircuitsScreen /></RequireAuth>} />
              <Route path="/app/habilitations" element={<RequireAuth><HabilitationsScreen /></RequireAuth>} />
              <Route path="/app/statistiques" element={<RequireAuth><StatistiquesScreen /></RequireAuth>} />
              <Route path="/app/utilisateurs" element={<RequireAuth><UtilisateursScreen /></RequireAuth>} />
              <Route path="/app/structures" element={<RequireAuth><StructuresScreen /></RequireAuth>} />
              <Route path="/app/parametres" element={<RequireAuth><ParametresScreen /></RequireAuth>} />
              <Route path="/app/courrier" element={<RequireAuth><CourrierScreen /></RequireAuth>} />
              <Route path="/app/secretariat" element={<RequireAuth><SecretariatScreen /></RequireAuth>} />
              <Route path="/app/secretariat/imprimer/:reference" element={<RequireAuth><ImpressionScreen /></RequireAuth>} />
              <Route path="/app/communication" element={<RequireAuth><CommunicationScreen /></RequireAuth>} />
              <Route path="/app/projets-etudes-rh" element={<RequireAuth><ProjetsEtudesScreen /></RequireAuth>} />
              <Route path="/app/tickets-dsi" element={<RequireAuth><TicketsDsiScreen /></RequireAuth>} />
              <Route path="/app/sondage" element={<RequireAuth><SondageScreen /></RequireAuth>} />
              <Route path="/app/aide" element={<RequireAuth><AideScreen /></RequireAuth>} />
            </Routes>
          </PublicMotion>
          </SessionApplicative>
        </FeedbackProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

// Les écrans /app animent leur contenu dans AppChrome, pour que la barre latérale reste immobile.
function PublicMotion({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  if (pathname.startsWith("/app")) return children;
  return <PageMotion>{children}</PageMotion>;
}

/**
 * Temps réel et messagerie, montés une seule fois au-dessus des écrans : le WebSocket ne se
 * reconnecte pas à chaque navigation et le panneau de messagerie reste ouvert d'un écran à l'autre.
 * Actifs seulement dans l'application (/app), avec une session ouverte.
 */
const INACTIVITE_DEFAUT_MIN = 15;
const INACTIVITE_HORS_LIGNE_DEFAUT_MIN = 5;
const CLE_ACTIVITE = "sigrh_derniere_activite";

function SessionApplicative({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const versConnexion = useRef(navigate);
  versConnexion.current = navigate;
  const actif = pathname.startsWith("/app") && Boolean(getToken());
  const reglages = useQuery({
    queryKey: ["parametres"],
    queryFn: () => api<{ inactivite_minutes: number; inactivite_hors_ligne_minutes: number }>("/api/v1/parametres/"),
    enabled: actif,
    staleTime: 30_000,
  });
  // Sans connexion, le serveur ne peut plus fermer la session ni révoquer un jeton : elle se ferme plus vite.
  const connecte = useEnLigne();
  const enLigneMinutes = reglages.data?.inactivite_minutes || INACTIVITE_DEFAUT_MIN;
  const minutes = connecte ? enLigneMinutes : Math.min(enLigneMinutes, reglages.data?.inactivite_hors_ligne_minutes || INACTIVITE_HORS_LIGNE_DEFAUT_MIN);
  const inactiviteMs = minutes * 60 * 1000;

  useEffect(() => {
    // « Se souvenir de moi » : le jeton est gardé sur le terminal pour 3 jours, la fermeture sur inactivité ne s'applique pas (le serveur ferme la session à l'échéance).
    const memorisee = localStorage.getItem(TOKEN_KEY) !== null;
    if (!actif || memorisee) return;
    let delai = 0;
    let dernier = 0;
    const noter = () => localStorage.setItem(CLE_ACTIVITE, String(Date.now()));
    const expirer = () => {
      const depuis = Date.now() - Number(localStorage.getItem(CLE_ACTIVITE) || 0);
      if (depuis < inactiviteMs) {
        delai = window.setTimeout(expirer, inactiviteMs - depuis);
        return;
      }
      // Un onglet resté ouvert ne ferme pas la session d'un autre onglet encore utilisé.
      if (!window.location.pathname.includes("/app") || !getToken()) return;
      void logout().finally(() => versConnexion.current("/connexion", { replace: true }));
    };
    const armer = () => {
      const maintenant = Date.now();
      if (maintenant - dernier < 1000) return;
      dernier = maintenant;
      noter();
      window.clearTimeout(delai);
      delai = window.setTimeout(expirer, inactiviteMs);
    };
    // Hors connexion, le temps déjà écoulé compte : la coupure (ou la réouverture du poste) ne remet pas le délai à zéro.
    if (etatConnexion()) armer();
    else expirer();
    const evenements = ["pointerdown", "pointermove", "keydown", "wheel", "touchstart", "scroll"] as const;
    evenements.forEach((nom) => window.addEventListener(nom, armer, { passive: true, capture: true }));
    return () => {
      window.clearTimeout(delai);
      evenements.forEach((nom) => window.removeEventListener(nom, armer, { capture: true }));
    };
  }, [actif, inactiviteMs]);

  return (
    <TempsReelProvider actif={actif}>
      <MessagerieProvider actif={actif && pathname !== "/app/adhesion" && pathname !== "/mot-de-passe"}>{children}</MessagerieProvider>
      <HorsLigne actif={actif} />
    </TempsReelProvider>
  );
}
