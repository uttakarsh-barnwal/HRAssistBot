import { useEffect, useState } from "react";
import { UnauthorizedError, fetchMe } from "./api/client";
import { ChatScreen } from "./components/ChatScreen";
import { LoginScreen } from "./components/LoginScreen";
import { EmployeeProfile } from "./types/api";

const TOKEN_STORAGE_KEY = "hrassist_jwt";

export function App() {
  const [token, setToken] = useState<string | null>(() => {
    try {
      return sessionStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  });
  const [profile, setProfile] = useState<EmployeeProfile | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setProfile(null);
      return;
    }
    let cancelled = false;
    fetchMe(token)
      .then((me) => {
        if (!cancelled) {
          setProfile(me);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof UnauthorizedError) {
          handleUnauthorized();
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  function handleLogin(newToken: string) {
    setNotice(null);
    try {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, newToken);
    } catch {
      // Ignore storage errors; token stays in memory.
    }
    setToken(newToken);
  }

  function handleLogout() {
    try {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // Ignore storage errors.
    }
    setToken(null);
    setProfile(null);
  }

  function handleUnauthorized() {
    handleLogout();
    setNotice("Your session expired. Please sign in again.");
  }

  if (!token) {
    return <LoginScreen initialNotice={notice} onLogin={handleLogin} />;
  }

  return (
    <ChatScreen
      token={token}
      profile={profile}
      onLogout={handleLogout}
      onUnauthorized={handleUnauthorized}
    />
  );
}

export default App;
