import { useState, type FormEvent } from "react";
import { signIn } from "./api";

export default function Login({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await signIn(email, password);
      onDone();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <form className="login" onSubmit={submit}>
      <h1>Assistant documentaire industriel</h1>
      <p>Entreprise fictive - toutes les données sont inventées.</p>
      <label>
        Adresse e-mail
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      </label>
      <label>
        Mot de passe
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </label>
      <button type="submit">Se connecter</button>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
