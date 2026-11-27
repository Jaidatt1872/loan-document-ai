import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { LoginPage } from "./pages/LoginPage";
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
      <div className="min-h-screen bg-slate-50">
        <header className="bg-[#0f2744] text-white px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-base font-semibold">LoanDoc AI Verification System</h1>
            <p className="text-xs text-slate-300">
              Signed in as {user.full_name} ({user.role})
            </p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="rounded-md bg-white/10 hover:bg-white/20 px-3 py-1.5 text-xs font-medium"
          >
            Sign Out
          </button>
        </header>
        <main className="max-w-6xl mx-auto p-6">
          <Routes>
            <Route
              path="/"
              element={
                <div className="bg-white rounded-xl border border-slate-200 p-6">
                  <h2 className="text-lg font-semibold text-slate-900">Phase 1 Foundation Ready</h2>
                  <p className="text-sm text-slate-600 mt-1">
                    Authentication and Applicant APIs are active. Full dashboard modules will be connected incrementally.
                  </p>
                </div>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
