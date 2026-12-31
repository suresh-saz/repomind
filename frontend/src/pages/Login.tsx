import { useState } from "react";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";

export default function Login({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run } = useRun();
  return (
    <form className="login" onSubmit={(e) => {
      e.preventDefault();
      // both buttons submit, so the browser checks the fields for either one
      const button = (e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
      run(async () => {
        const { token } = await api(button?.value === "register" ? "/auth/register" : "/auth/login", { email, password });
        sessionStorage.setItem("token", token);
        onDone();
      });
    }}>
      <h1>RepoMind</h1>
      <p>Understand, debug, trace and verify a codebase, with the source lines as proof.</p>
      <label>Email<input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></label>
      <label>Password<input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" /></label>
      <small className="muted">At least 8 characters</small>
      <div className="row">
        <button value="login" disabled={busy}>Sign in</button>
        <button value="register" className="secondary" disabled={busy}>Create account</button>
      </div>
      <p className="error" role="alert">{error}</p>
    </form>
  );
}
