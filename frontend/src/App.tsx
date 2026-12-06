import { useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { getOperatorSession, type OperatorSession } from "./api/client";
import { AuthModal } from "./components/AuthModal";
import { SimulateCallModal } from "./components/SimulateCallModal";
import { DashboardLayout } from "./layouts/DashboardLayout";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { CallExplorerPage } from "./pages/CallExplorerPage";
import { CallInspectorPage } from "./pages/CallInspectorPage";
import { LandingPage } from "./pages/LandingPage";
import { LiveMonitoringPage } from "./pages/LiveMonitoringPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PoliciesPage } from "./pages/PoliciesPage";
import { RegressionTestingPage } from "./pages/RegressionTestingPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ViolationsPage } from "./pages/ViolationsPage";

export function App() {
  const navigate = useNavigate();
  const [session, setSession] = useState<OperatorSession>(() => getOperatorSession());
  const [dateRange, setDateRange] = useState("today");
  const [simOpen, setSimOpen] = useState(false);
  const [authOpen, setAuthOpen] = useState(false);
  const [refreshSignal, setRefreshSignal] = useState(0);

  return (
    <>
      <Routes>
        <Route path="/" element={<LandingPage onOpenLogin={() => setAuthOpen(true)} />} />

        <Route
          path="/dashboard"
          element={
            <DashboardLayout
              session={session}
              dateRange={dateRange}
              onDateRangeChange={setDateRange}
              onOpenAuth={() => setAuthOpen(true)}
              onOpenSim={() => setSimOpen(true)}
              refreshSignal={refreshSignal}
            />
          }
        >
          <Route index element={<OverviewPage refreshSignal={refreshSignal} />} />
          <Route
            path="live"
            element={
              <LiveMonitoringPage
                onEventReceived={() => setRefreshSignal((s) => s + 1)}
              />
            }
          />
          <Route path="audits" element={<CallExplorerPage refreshSignal={refreshSignal} />} />
          <Route
            path="audits/:callId"
            element={
              <CallInspectorPage
                refreshSignal={refreshSignal}
                onCallUpdated={() => setRefreshSignal((s) => s + 1)}
              />
            }
          />
          <Route path="policies" element={<PoliciesPage refreshSignal={refreshSignal} />} />
          <Route path="analytics" element={<AnalyticsPage refreshSignal={refreshSignal} />} />
          <Route path="regression" element={<RegressionTestingPage />} />
          <Route path="incidents" element={<ViolationsPage refreshSignal={refreshSignal} />} />
          <Route
            path="settings"
            element={
              <SettingsPage
                onOpenAuth={() => setAuthOpen(true)}
                refreshSignal={refreshSignal}
              />
            }
          />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>

      <SimulateCallModal
        open={simOpen}
        onClose={() => setSimOpen(false)}
        onSubmitted={(newCallId) => {
          setRefreshSignal((s) => s + 1);
          if (newCallId) {
            navigate(`/dashboard/audits/${encodeURIComponent(newCallId)}`);
          }
        }}
      />

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onSessionChanged={(next) => {
          setSession(next);
          setRefreshSignal((s) => s + 1);
        }}
      />
    </>
  );
}

export default App;
