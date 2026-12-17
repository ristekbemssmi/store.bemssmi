import "@/index.css";
import { createRoot } from "react-dom/client";
import BemStorefrontHero, { type BemHeroProps } from "@/components/ui/bem-storefront-hero";

const mount = document.getElementById("bem-storefront-hero-root");
const seedEl = document.getElementById("bem-hero-bootstrap");

if (mount && seedEl) {
  try {
    const props = JSON.parse(seedEl.textContent || "{}") as BemHeroProps;
    createRoot(mount).render(<BemStorefrontHero {...props} />);
  } catch (err) {
    console.error("Gagal memuat hero storefront BEM SSMI:", err);
  }
}
