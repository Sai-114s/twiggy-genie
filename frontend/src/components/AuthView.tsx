import { FormEvent, useState } from "react";
import { ApiError, loginUser, registerUser } from "../api";

interface AuthViewProps {
  onAuthenticated: (token: string, email: string) => void;
}

export function AuthView({ onAuthenticated }: AuthViewProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError(null);
    setLoading(true);
    try {
      if (mode === "register") {
        await registerUser(email.trim(), password);
      }
      const res = await loginUser(email.trim(), password);
      onAuthenticated(res.access_token, email.trim());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="auth-shell">
      <form className="auth-card" onSubmit={handleSubmit}>
        <h1 className="brand-title">Twiggy Genie</h1>
        <p className="brand-sub">
          {mode === "login" ? "Sign in to order with Genie" : "Create your Twiggy Genie account"}
        </p>

        {error && <div className="error-banner" role="alert">{error}</div>}

        <div className="field">
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />
        </div>

        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Minimum 8 characters"
          />
        </div>

        <button className="btn-primary" type="submit" disabled={loading} style={{ width: "100%" }}>
          {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
        </button>

        <div style={{ marginTop: 14, textAlign: "center", fontSize: "0.88rem" }}>
          {mode === "login" ? (
            <button type="button" className="btn-secondary" onClick={() => setMode("register")}>
              Need an account? Register
            </button>
          ) : (
            <button type="button" className="btn-secondary" onClick={() => setMode("login")}>
              Already have an account? Sign In
            </button>
          )}
        </div>
      </form>
    </main>
  );
}
