import "@/index.css";
import { createRoot } from "react-dom/client";
import BemAdminDashboard, { type BemDashboardPayload } from "@/components/ui/bem-admin-dashboard";

const mount = document.getElementById("bem-admin-dashboard-root");
const seedEl = document.getElementById("bem-dashboard-bootstrap");

if (mount && seedEl) {
  try {
    const initialData = JSON.parse(seedEl.textContent || "{}") as BemDashboardPayload;
    createRoot(mount).render(<BemAdminDashboard initialData={initialData} />);
  } catch (err) {
    console.error("Gagal menginisialisasi dashboard BEM SSMI:", err);
  }
}
