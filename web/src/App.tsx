import { useState } from "react";
import { isSignedIn, signOut, type Source } from "./api";
import Chat from "./Chat";
import Documents from "./Documents";
import Login from "./Login";
import Viewer from "./Viewer";

export default function App() {
  const [signedIn, setSignedIn] = useState(isSignedIn);
  const [source, setSource] = useState<Source | null>(null);

  if (!signedIn) return <Login onDone={() => setSignedIn(true)} />;

  return (
    <div className="app">
      <header>
        <h1>Assistant documentaire industriel</h1>
        <span>Données fictives</span>
        <button
          onClick={() => {
            signOut();
            setSignedIn(false);
            setSource(null);
          }}
        >
          Se déconnecter
        </button>
      </header>
      <main>
        <Documents />
        <Chat onOpen={setSource} />
        {source && <Viewer source={source} onClose={() => setSource(null)} />}
      </main>
    </div>
  );
}
