import { Suspense } from "react";
import MuseumApp from "./components/museum-app";
export default function Home() {
  return (
    <Suspense
      fallback={
        <main className="loading-app">
          <p className="brand">தலைமுறை</p>
          <p role="status">Opening your museum…</p>
        </main>
      }
    >
      <MuseumApp />
    </Suspense>
  );
}
