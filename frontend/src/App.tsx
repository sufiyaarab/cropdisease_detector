import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, RequireAccount, RequireSession } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { AdminPage } from "./pages/AdminPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { OutbreaksPage } from "./pages/OutbreaksPage";
import { PlantPage } from "./pages/PlantPage";
import { PlantsPage } from "./pages/PlantsPage";
import { ResultPage } from "./pages/ResultPage";
import { ScanPage } from "./pages/ScanPage";
import { SeverityPage } from "./pages/SeverityPage";

// Route map. It follows the user-flow diagram:
//   Landing page (landing/index.html) -> Home -> Disease detection | My plants | Local outbreaks
// No login is needed to use the app: visitors get a guest session. Saving plants needs an account,
// and people can log in or sign up from any page (top bar).
export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<RequireSession />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/scan" element={<ScanPage />} />
              <Route path="/scans/:id" element={<ResultPage />} />
              <Route path="/scans/:id/severity" element={<SeverityPage />} />
              <Route path="/outbreaks" element={<OutbreaksPage />} />
              <Route element={<RequireAccount />}>
                <Route path="/plants" element={<PlantsPage />} />
                <Route path="/plants/:id" element={<PlantPage />} />
                <Route path="/admin" element={<AdminPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
