import { FormEvent, useEffect, useState } from "react";
import { fetchEmployees, loginEmployee } from "../api/client";
import { EmployeeOption } from "../types/api";

interface Props {
  initialNotice?: string | null;
  onLogin: (token: string) => void;
}

export function LoginScreen({ initialNotice = null, onLogin }: Props) {
  const [employees, setEmployees] = useState<EmployeeOption[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(initialNotice);

  useEffect(() => {
    let cancelled = false;
    fetchEmployees()
      .then((list) => {
        if (cancelled) return;
        setEmployees(list);
        if (list.length > 0) {
          setSelectedId(String(list[0].id));
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError("Unable to load employees. Is the backend running?");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!selectedId || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const tokenResp = await loginEmployee(Number(selectedId));
      onLogin(tokenResp.access_token);
    } catch {
      setError("Sign-in failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="brand-badge" aria-hidden="true">AS</div>
        <h1>Acme Software HR Assistant</h1>
        <p className="login-subtitle">Select your employee profile to sign in.</p>
        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}
        <form onSubmit={handleSubmit} className="login-form">
          <label htmlFor="employee-select">Sign in as</label>
          <select
            id="employee-select"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            disabled={loading || submitting || employees.length === 0}
          >
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>
                {emp.name}
              </option>
            ))}
          </select>
          <button
            type="submit"
            className="primary-btn"
            disabled={loading || submitting || !selectedId}
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>
      </section>
    </main>
  );
}
