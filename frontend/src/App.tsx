import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { DashboardLayout } from "./layouts/DashboardLayout";
import { ApplicantsPage } from "./pages/ApplicantsPage";
import { AssistantPage } from "./pages/AssistantPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DocumentIntelligencePage } from "./pages/DocumentIntelligencePage";
import { LoginPage } from "./pages/LoginPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { ReportsPage } from "./pages/ReportsPage";
import { UploadPage } from "./pages/UploadPage";
import { VerificationPage } from "./pages/VerificationPage";
import type { User } from "./types/api";

export function App() {
  const [user, setUser] = useState<User | null>(() => {
    const saved = localStorage.getItem("loan_ai_user");
    return saved ? (JSON.parse(saved) as User) : null;
  });

  function handleLogin(loggedInUser: User, token: string) {
    localStorage.setItem("loan_ai_token", token);
    localStorage.setItem("loan_ai_user", JSON.stringify(loggedInUser));
    setUser(loggedInUser);
  }

  function handleLogout() {
    localStorage.removeItem("loan_ai_token");
    localStorage.removeItem("loan_ai_user");
    setUser(null);
  }

  if (!user) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <BrowserRouter>
      <DashboardLayout user={user} onLogout={handleLogout}>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/applicants" element={<ApplicantsPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/intelligence" element={<DocumentIntelligencePage />} />
          <Route path="/verification" element={<VerificationPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/monitoring" element={<MonitoringPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </DashboardLayout>
    </BrowserRouter>
  );
}

export default App;
