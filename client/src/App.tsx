import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { etatConnexion, useEnLigne } from "./hors-ligne/connexion";
import { Suspense, lazy, useEffect, useRef, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { RequireAuth } from "./auth/RequireAuth";
import { api, getToken, logout } from "./api/client";
import { TOKEN_KEY } from "./api/adresse";
import { MessagerieProvider } from "./screens/Messagerie";import { CouleursApplication } from "./ui/Couleurs";
import { FeedbackProvider } from "./ui/Feedback";
import { EtiquettesTableaux } from "./ui/EtiquettesTableaux";
import { OngletsDebordants } from "./ui/OngletsDebordants";
import { PageMotion, TopProgress } from "./ui/Motion";
import { GrainEncre, RideauSessionProvider } from "./ui/RideauSession";
import { NouvelleVersion } from "./ui/NouvelleVersion";
import { TempsReelProvider } from "./ui/TempsReel";
import { HorsLigne } from "./hors-ligne/HorsLigne";
import { Chargement } from "./ui/Chargement";
import { GardeErreurs } from "./ui/GardeErreurs";
import { queryClient } from "./hors-ligne/queryClient";

// Chaque écran est un fichier à part, chargé à la première visite de sa route : le premier chargement ne contient que la coquille.
const MotDePasseObligatoireScreen = lazy(() => import("./screens/MotDePasseObligatoireScreen").then((m) => ({ default: m.MotDePasseObligatoireScreen })));
const AbsencesScreen = lazy(() => import("./screens/carrieres/Rubriques").then((m) => ({ default: m.AbsencesScreen })));
const CongesScreen = lazy(() => import("./screens/carrieres/Rubriques").then((m) => ({ default: m.CongesScreen })));
const DisciplineScreen = lazy(() => import("./screens/carrieres/Rubriques").then((m) => ({ default: m.DisciplineScreen })));
const FinCarriereScreen = lazy(() => import("./screens/carrieres/Rubriques").then((m) => ({ default: m.FinCarriereScreen })));
const SituationScreen = lazy(() => import("./screens/carrieres/Rubriques").then((m) => ({ default: m.SituationScreen })));
const DotationScreen = lazy(() => import("./screens/dotation/DotationScreen").then((m) => ({ default: m.DotationScreen })));
const CircuitsScreen = lazy(() => import("./screens/CircuitsScreen").then((m) => ({ default: m.CircuitsScreen })));
const HabilitationsScreen = lazy(() => import("./screens/HabilitationsScreen").then((m) => ({ default: m.HabilitationsScreen })));
const StatistiquesScreen = lazy(() => import("./screens/StatistiquesScreen").then((m) => ({ default: m.StatistiquesScreen })));
const CommunicationScreen = lazy(() => import("./screens/CommunicationScreen").then((m) => ({ default: m.CommunicationScreen })));
const SondageScreen = lazy(() => import("./screens/SondageScreen").then((m) => ({ default: m.SondageScreen })));
const ParametresScreen = lazy(() => import("./screens/ParametresScreen").then((m) => ({ default: m.ParametresScreen })));
const ImpressionScreen = lazy(() => import("./screens/secretariat/ImpressionScreen").then((m) => ({ default: m.ImpressionScreen })));
const CourrierScreen = lazy(() => import("./screens/secretariat/CourrierScreen").then((m) => ({ default: m.CourrierScreen })));
const SecretariatScreen = lazy(() => import("./screens/secretariat/SecretariatScreen").then((m) => ({ default: m.SecretariatScreen })));
const StructuresScreen = lazy(() => import("./screens/StructuresScreen").then((m) => ({ default: m.StructuresScreen })));
const UtilisateursScreen = lazy(() => import("./screens/UtilisateursScreen").then((m) => ({ default: m.UtilisateursScreen })));
const AideScreen = lazy(() => import("./screens/AideScreen").then((m) => ({ default: m.AideScreen })));
const AdhesionScreen = lazy(() => import("./screens/AdhesionScreen").then((m) => ({ default: m.AdhesionScreen })));
const DashboardScreen = lazy(() => import("./screens/DashboardScreen").then((m) => ({ default: m.DashboardScreen })));
const DossierScreen = lazy(() => import("./screens/DossierScreen").then((m) => ({ default: m.DossierScreen })));
const DossiersEnCoursScreen = lazy(() => import("./screens/mon-espace/DossiersEnCoursScreen").then((m) => ({ default: m.DossiersEnCoursScreen })));
const MaTeamScreen = lazy(() => import("./screens/mon-espace/MaTeamScreen").then((m) => ({ default: m.MaTeamScreen })));
const MonEspaceScreen = lazy(() => import("./screens/mon-espace/MonEspaceScreen").then((m) => ({ default: m.MonEspaceScreen })));
const ValidationsScreen = lazy(() => import("./screens/mon-espace/ValidationsScreen").then((m) => ({ default: m.ValidationsScreen })));
const BesoinsScreen = lazy(() => import("./screens/ModuleScreens").then((m) => ({ default: m.BesoinsScreen })));
const CartographieScreen = lazy(() => import("./screens/gpec/CartographieScreen").then((m) => ({ default: m.CartographieScreen })));
const MobiliteInterneScreen = lazy(() => import("./screens/gpec/MobiliteInterneScreen").then((m) => ({ default: m.MobiliteInterneScreen })));
const FormationScreen = lazy(() => import("./screens/formation/FormationScreen").then((m) => ({ default: m.FormationScreen })));
const CguScreen = lazy(() => import("./screens/CguScreen").then((m) => ({ default: m.CguScreen })));
const VerificationDossierScreen = lazy(() => import("./screens/VerificationDossier").then((m) => ({ default: m.VerificationDossierScreen })));
const ConfidentialiteScreen = lazy(() => import("./screens/ConfidentialiteScreen").then((m) => ({ default: m.ConfidentialiteScreen })));
const HomeScreen = lazy(() => import("./screens/HomeScreen").then((m) => ({ default: m.HomeScreen })));
const HubScreen = lazy(() => import("./screens/HubScreen").then((m) => ({ default: m.HubScreen })));
const LoginScreen = lazy(() => import("./screens/LoginScreen").then((m) => ({ default: m.LoginScreen })));
const ProtectionDonneesScreen = lazy(() => import("./screens/ProtectionDonneesScreen").then((m) => ({ default: m.ProtectionDonneesScreen })));
const AgentScreen = lazy(() => import("./screens/AgentScreen").then((m) => ({ default: m.AgentScreen })));
const BilanCarriereScreen = lazy(() => import("./screens/grh/BilanCarriereScreen").then((m) => ({ default: m.BilanCarriereScreen })));
const BilanSatisfactionScreen = lazy(() => import("./screens/grh/BilanSatisfactionScreen").then((m) => ({ default: m.BilanSatisfactionScreen })));
const DistinctionsScreen = lazy(() => import("./screens/grh/DistinctionsScreen").then((m) => ({ default: m.DistinctionsScreen })));
const FormationBilanScreen = lazy(() => import("./screens/grh/FormationSuiviScreen").then((m) => ({ default: m.FormationBilanScreen })));
const FormationSuiviScreen = lazy(() => import("./screens/grh/FormationSuiviScreen").then((m) => ({ default: m.FormationSuiviScreen })));
const GrhAccueilScreen = lazy(() => import("./screens/grh/GrhAccueilScreen").then((m) => ({ default: m.GrhAccueilScreen })));
const ProgrammationScreen = lazy(() => import("./screens/grh/ProgrammationScreen").then((m) => ({ default: m.ProgrammationScreen })));
const ProjetsEtudesScreen = lazy(() => import("./screens/ProjetsEtudesScreen").then((m) => ({ default: m.ProjetsEtudesScreen })));
const TicketsDsiScreen = lazy(() => import("./screens/TicketsDsiScreen").then((m) => ({ default: m.TicketsDsiScreen })));

export function App() {
  return (
    <GardeErreurs pleinePage>
    <QueryClientProvider client={queryClient}>
      <CouleursApplication />
      <BrowserRouter basename="/sigrh" useTransitions={false}>
        <FeedbackProvider>
          <EtiquettesTableaux />
          <OngletsDebordants />
          <TopProgress />
          <NouvelleVersion />
          <RideauSessionProvider>
          <GrainEncre />
          <SessionApplicative>
          <PublicMotion>
            <GardeRoute>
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
            </GardeRoute>
          </PublicMotion>
          </SessionApplicative>
          </RideauSessionProvider>
        </FeedbackProvider>
      </BrowserRouter>
    </QueryClientProvider>
    </GardeErreurs>
  );
}

/** Garde par route : l'erreur d'un écran n'emporte pas la barre ni la session ; changer de page la réarme. */
function GardeRoute({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <GardeErreurs cle={pathname}>
      <Suspense fallback={<Chargement className="min-h-dvh" />}>{children}</Suspense>
    </GardeErreurs>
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
