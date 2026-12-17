function addVariantRow() {
  const tbody = document.getElementById("variants-tbody");
  if (!tbody) return;
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td><input type="text" name="variant_name[]" class="form-control" value="Ukuran / Warna" placeholder="Ukuran"></td>
    <td><input type="text" name="variant_value[]" class="form-control" placeholder="Contoh: L - Hitam" required></td>
    <td><input type="text" name="variant_sku[]" class="form-control" placeholder="SKU-VARIAN"></td>
    <td><input type="number" name="variant_price_diff[]" class="form-control" value="0"></td>
    <td><input type="number" name="variant_stock[]" class="form-control" value="10" min="0"></td>
    <td><button type="button" class="btn btn-danger btn-sm" onclick="this.closest('tr').remove()">Hapus</button></td>
  `;
  tbody.appendChild(tr);
}

function addSpecRow() {
  const tbody = document.getElementById("specs-tbody");
  if (!tbody) return;
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td><input type="text" name="spec_key[]" class="form-control" placeholder="Contoh: Bahan"></td>
    <td><input type="text" name="spec_value[]" class="form-control" placeholder="Contoh: Cotton Fleece 330gsm"></td>
    <td><button type="button" class="btn btn-danger btn-sm" onclick="this.closest('tr').remove()">Hapus</button></td>
  `;
  tbody.appendChild(tr);
}

async function runDokuSignatureTest() {
  const out = document.getElementById("doku-test-output");
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  if (!out) return;
  out.textContent = "Menghitung Digest SHA-256 & HMAC-SHA256 Signature...";
  const resp = await fetch("/admin/doku/test-signature", {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
  });
  const data = await resp.json();
  out.textContent = JSON.stringify(data, null, 2);
}

function toggleAdminSidebar(forceOpen) {
  const sidebar = document.getElementById("admin-sidebar");
  const backdrop = document.getElementById("admin-drawer-backdrop");
  const btn = document.querySelector(".admin-menu-toggle");
  if (!sidebar || !backdrop) return;
  const next = typeof forceOpen === "boolean" ? forceOpen : !sidebar.classList.contains("open");
  sidebar.classList.toggle("open", next);
  backdrop.classList.toggle("open", next);
  btn?.setAttribute("aria-expanded", String(next));
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") toggleAdminSidebar(false);
});
