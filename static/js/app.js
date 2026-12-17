(function () {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

  window.showToast = function (msg, type = "success") {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = msg;
    container.appendChild(el);
    setTimeout(() => el.remove(), 3200);
  };

  function formatRupiah(num) {
    return "Rp " + Math.round(num || 0).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }
  window.formatRupiah = formatRupiah;

  // Cart Drawer controls
  const drawer = document.getElementById("cart-drawer");
  const backdrop = document.getElementById("drawer-backdrop");
  window.openCartDrawer = function () {
    drawer?.classList.add("open");
    backdrop?.classList.add("open");
  };
  window.closeCartDrawer = function () {
    drawer?.classList.remove("open");
    backdrop?.classList.remove("open");
  };

  function renderCartDrawer(cart) {
    const count = cart.item_count || 0;
    const badge = document.getElementById("header-cart-count");
    if (badge) badge.textContent = count;
    document.querySelectorAll("[data-cart-badge]").forEach((el) => {
      el.textContent = count;
      el.style.display = count > 0 ? "inline-flex" : "none";
    });

    const body = document.getElementById("drawer-cart-items");
    const subtotalEl = document.getElementById("drawer-subtotal");
    if (!body || !subtotalEl) return;

    subtotalEl.textContent = cart.subtotal_formatted || "Rp 0";
    if (!cart.items || cart.items.length === 0) {
      body.innerHTML = `
        <div style="text-align:center;padding:40px 16px;color:var(--muted);">
          <div style="display:grid;place-items:center;margin-bottom:12px;color:var(--ink);">
            <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/></svg>
          </div>
          <p style="margin:0 0 16px;font-weight:600;color:var(--ink);">Keranjang belanja masih kosong</p>
          <a href="/katalog" class="btn btn-primary btn-sm">Jelajahi Produk</a>
        </div>`;
      return;
    }

    body.innerHTML = cart.items.map(item => `
      <div class="drawer-item-row">
        <img src="${item.image_url}" alt="${item.name}" class="drawer-item-thumb">
        <div style="flex:1;min-width:0;">
          <a href="/produk/${item.slug}" style="font-family:var(--font-heading);font-weight:600;font-size:14px;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--ink);">${item.name}</a>
          ${item.variant_label ? `<div style="font-size:12px;color:var(--muted);">Varian: ${item.variant_label}</div>` : ""}
          <div style="font-weight:800;font-size:14px;color:var(--ink);margin:4px 0;font-variant-numeric:tabular-nums;">${item.unit_price_formatted}</div>
          <div style="display:flex;align-items:center;justify-content:space-between;margin-top:6px;">
            <div class="qty-stepper" style="height:28px;">
              <button type="button" onclick="updateCartQty(${item.cart_id}, ${item.quantity - 1})" style="height:28px;width:28px;">-</button>
              <input type="text" readonly value="${item.quantity}" style="width:32px;font-size:12.5px;">
              <button type="button" onclick="updateCartQty(${item.cart_id}, ${item.quantity + 1})" style="height:28px;width:28px;">+</button>
            </div>
            <button type="button" onclick="removeCartItem(${item.cart_id})" style="background:none;border:none;color:var(--danger);font-size:12.5px;font-weight:700;cursor:pointer;">Hapus</button>
          </div>
        </div>
      </div>
    `).join("");
  }

  window.addToCart = async function (productId, variantId = null, quantity = 1, openDrawer = true) {
    try {
      const resp = await fetch("/api/cart/add", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({ product_id: productId, variant_id: variantId, quantity: quantity }),
      });
      const data = await resp.json();
      if (!data.ok) {
        showToast(data.error || "Gagal menambah ke keranjang", "error");
        return false;
      }
      renderCartDrawer(data.cart);
      showToast("Produk ditambahkan ke keranjang", "success");
      if (openDrawer) openCartDrawer();
      return true;
    } catch (e) {
      showToast("Terjadi kesalahan koneksi.", "error");
      return false;
    }
  };

  window.updateCartQty = async function (cartId, qty) {
    const resp = await fetch("/api/cart/update", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify({ cart_id: cartId, quantity: qty }),
    });
    const data = await resp.json();
    if (data.ok) {
      renderCartDrawer(data.cart);
      if (window.location.pathname === "/keranjang") window.location.reload();
    }
  };

  window.removeCartItem = async function (cartId) {
    const resp = await fetch("/api/cart/remove", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify({ cart_id: cartId }),
    });
    const data = await resp.json();
    if (data.ok) {
      renderCartDrawer(data.cart);
      if (window.location.pathname === "/keranjang") window.location.reload();
    }
  };

  window.toggleWishlist = async function (productId, btn) {
    const resp = await fetch("/api/wishlist/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify({ product_id: productId }),
    });
    if (resp.status === 401) {
      window.location.href = "/login?next=" + encodeURIComponent(window.location.pathname);
      return;
    }
    const data = await resp.json();
    if (data.ok) {
      btn.classList.toggle("active", data.saved);
      btn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="${data.saved ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/></svg>`;
      showToast(data.saved ? "Disimpan ke wishlist" : "Dihapus dari wishlist", "success");
    }
  };

  // Instant search autocomplete
  const searchInput = document.getElementById("header-search-input");
  const dropdown = document.getElementById("search-dropdown");
  let searchTimer = null;
  if (searchInput && dropdown) {
    searchInput.addEventListener("input", () => {
      clearTimeout(searchTimer);
      const q = searchInput.value.trim();
      if (q.length < 2) {
        dropdown.classList.remove("open");
        dropdown.innerHTML = "";
        return;
      }
      searchTimer = setTimeout(async () => {
        const res = await fetch(`/api/products/suggest?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        if (!data.items || data.items.length === 0) {
          dropdown.classList.remove("open");
          return;
        }
        dropdown.innerHTML = data.items.map(it => `
          <a class="suggest-item" href="/produk/${it.slug}">
            <img src="${it.image_url}" alt="${it.name}">
            <div style="min-width:0;flex:1;">
              <div style="font-family:var(--font-heading);font-weight:600;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--ink);">${it.name}</div>
              <div style="font-size:12px;color:var(--muted);">${it.category_name}</div>
            </div>
            <div style="font-weight:800;font-size:13px;color:var(--ink);font-variant-numeric:tabular-nums;">${it.price_formatted}</div>
          </a>`).join("");
        dropdown.classList.add("open");
      }, 220);
    });
    document.addEventListener("click", (e) => {
      if (!searchInput.contains(e.target) && !dropdown.contains(e.target)) {
        dropdown.classList.remove("open");
      }
    });
  }

  // Flash Sale Countdown
  const countdownEl = document.getElementById("flash-countdown");
  if (countdownEl && countdownEl.dataset.end) {
    const endTime = new Date(countdownEl.dataset.end.replace(" ", "T")).getTime();
    function tick() {
      const diff = Math.max(0, endTime - Date.now());
      const h = String(Math.floor(diff / 3600000)).padStart(2, "0");
      const m = String(Math.floor((diff % 3600000) / 60000)).padStart(2, "0");
      const s = String(Math.floor((diff % 60000) / 1000)).padStart(2, "0");
      countdownEl.textContent = `${h} : ${m} : ${s}`;
    }
    tick();
    setInterval(tick, 1000);
  }

  // Mobile floating pill controls (Search + Menu Drawer)
  const siteHeader = document.getElementById("site-header");
  const mobileMenuPanel = document.getElementById("mobile-menu-panel");
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");
  const mobileSearchBtn = document.getElementById("mobile-search-btn");
  const headerSearchInput = document.getElementById("header-search-input");

  window.closeMobileOverlays = function () {
    siteHeader?.classList.remove("is-menu-open", "is-search-open");
    if (mobileMenuPanel) mobileMenuPanel.hidden = true;
    mobileMenuBtn?.setAttribute("aria-expanded", "false");
    mobileSearchBtn?.setAttribute("aria-expanded", "false");
  };

  window.toggleMobileMenu = function () {
    if (!siteHeader || !mobileMenuPanel) return;
    const opening = mobileMenuPanel.hidden;
    window.closeMobileOverlays();
    if (opening) {
      mobileMenuPanel.hidden = false;
      siteHeader.classList.add("is-menu-open");
      mobileMenuBtn?.setAttribute("aria-expanded", "true");
    }
  };

  window.toggleMobileSearch = function (forceOpen = false) {
    if (!siteHeader) return;
    const opening = forceOpen || !siteHeader.classList.contains("is-search-open");
    window.closeMobileOverlays();
    if (opening) {
      siteHeader.classList.add("is-search-open");
      mobileSearchBtn?.setAttribute("aria-expanded", "true");
      window.scrollTo({ top: 0, behavior: "smooth" });
      setTimeout(() => headerSearchInput?.focus(), 80);
    }
  };

  window.toggleCatalogFilters = function () {
    const panel = document.getElementById("catalog-filter-panel");
    const btn = document.getElementById("catalog-filter-toggle");
    if (!panel || !btn) return;
    const open = panel.classList.toggle("is-open");
    btn.setAttribute("aria-expanded", String(open));
  };

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      window.closeCartDrawer();
      window.closeMobileOverlays();
    }
  });

  document.addEventListener("click", (e) => {
    if (siteHeader && !siteHeader.contains(e.target) && !e.target.closest(".mobile-bottom-nav")) {
      window.closeMobileOverlays();
    }
    const label = e.target.closest(".radio-card");
    if (label && label.parentElement) {
      label.parentElement.querySelectorAll(".radio-card").forEach((el) => el.classList.remove("selected"));
      label.classList.add("selected");
    }
  });

  // Sync mobile badge initial visibility
  document.querySelectorAll("[data-cart-badge]").forEach((el) => {
    if ((parseInt(el.textContent || "0", 10) || 0) <= 0) {
      el.style.display = "none";
    }
  });
})();
