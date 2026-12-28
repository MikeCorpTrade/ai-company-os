import { createRoot, hydrateRoot } from "react-dom/client";

import { Bench } from "./bench";
import "./bench.css";

const root = document.getElementById("root")!;
if (root.hasChildNodes()) {
  hydrateRoot(root, <Bench />);
} else {
  createRoot(root).render(<Bench />);
}
// Repère pour les tests : les gestionnaires d'événements sont en place.
requestAnimationFrame(() => {
  document.documentElement.dataset.ready = "true";
});
