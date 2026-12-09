export const byId = id => document.getElementById(id);
const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const selection = new Map();
const saved = new Set();
let toastTimer;
let page = 1;

export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function toast(message) {
  const node = byId("toast");
  node.textContent = message;
  node.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.hidden = true; }, 5000);
}

export async function request(path, options = {}) {
  const response = await fetch(path, { ...options, headers: {
    ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers,
  } });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Check the supplied values and try again.");
  }
  return response;
}

export async function json(path, options) {
  return (await request(path, options)).json();
}

function button(label, listener) {
  const control = element("button", label);
  control.type = "button";
  control.addEventListener("click", listener);
  return control;
}

function readable(key) {
  const value = key.replaceAll("_", " ");
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function valueLabel(value) {
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return value ?? "—";
}

function stock(product) {
  return product.stock_quantity ? "In stock" : "Out of stock";
}

function syncActions() {
  for (const control of document.querySelectorAll("[data-compare-id]")) {
    const active = selection.has(Number(control.dataset.compareId));
    control.textContent = active ? "Selected" : "Compare";
    control.setAttribute("aria-pressed", String(active));
  }
  for (const control of document.querySelectorAll("[data-save-id]")) {
    const active = saved.has(Number(control.dataset.saveId));
    control.textContent = active ? "♥ Saved" : "♡ Save";
    control.setAttribute("aria-pressed", String(active));
  }
  byId("compare-tray").hidden = selection.size === 0;
  byId("compare-count").textContent = `${selection.size} selected`;
  byId("show-compare").disabled = selection.size < 2;
}

async function toggleSave(product, refresh) {
  if (saved.has(product.id)) {
    await request(`/api/wishlist/${product.id}`, { method: "DELETE" });
    saved.delete(product.id);
    toast("Removed from wishlist.");
  } else {
    await request("/api/wishlist", { method: "POST", body: JSON.stringify({ product_id: product.id }) });
    saved.add(product.id);
    toast("Saved to wishlist.");
  }
  syncActions();
  if (refresh) await loadWishlist();
}

export function productCard(product, recommendation = null, refresh = false) {
  const card = element("article", null, "card");
  const image = element("img", null, "product-image");
  image.src = "/static/images/product-placeholder.png";
  image.alt = "";
  image.loading = "lazy";
  card.append(image, element("small", `${product.brand} · ${product.category}`), element("h3", product.name));
  const discount = product.original_price > product.price
    ? Math.round((product.original_price - product.price) / product.original_price * 100) : 0;
  card.append(element("div", rupees.format(product.price), "price"));
  if (discount) card.append(element("small", `${discount}% off · Was ${rupees.format(product.original_price)}`));
  card.append(element("small", `★ ${product.rating} · ${product.review_count} reviews · ${product.warranty_months} mo warranty`),
    element("span", stock(product), `stock ${product.stock_quantity ? "in-stock" : "out-of-stock"}`),
    element("small", Object.entries(product.specifications).map(([key, value]) => `${readable(key)} ${valueLabel(value)}`).join(" · ")));
  if (recommendation) {
    const status = recommendation.optional_alternative ? "Optional alternative"
      : (recommendation.matches_requirements ? "Matches requirements" : "Requirements unverified");
    const budget = recommendation.budget_compatible === null ? ""
      : (recommendation.budget_compatible ? " · Within budget" : " · Over budget");
    card.append(element("strong", status + budget), element("p", recommendation.explanation));
  }
  const actions = element("div", null, "card-actions");
  const compare = button(selection.has(product.id) ? "Selected" : "Compare", () => {
    if (selection.has(product.id)) selection.delete(product.id);
    else if (selection.size < 5) selection.set(product.id, product);
    else toast("Select up to five products.");
    syncActions();
  });
  compare.dataset.compareId = product.id;
  compare.setAttribute("aria-pressed", String(selection.has(product.id)));
  const save = button(saved.has(product.id) ? "♥ Saved" : "♡ Save", async () => {
    save.disabled = true;
    try { await toggleSave(product, refresh); }
    catch (error) { toast(error.message); }
    finally { save.disabled = false; }
  });
  save.dataset.saveId = product.id;
  save.setAttribute("aria-pressed", String(saved.has(product.id)));
  actions.append(compare, save);
  card.append(actions);
  return card;
}

export function comparisonTable(comparison) {
  const wrapper = element("div", null, "table-scroll");
  wrapper.tabIndex = 0;
  wrapper.setAttribute("role", "region");
  wrapper.setAttribute("aria-label", "Scrollable product comparison");
  const table = element("table");
  const { products, tradeoffs } = comparison;
  const head = table.createTHead().insertRow();
  for (const title of ["Feature", ...products.map(product => product.name)]) {
    const cell = element("th", title);
    cell.scope = "col";
    head.append(cell);
  }
  const body = table.createTBody();
  const rows = [
    ["Price", product => rupees.format(product.price)],
    ["Rating", product => `${product.rating} / 5`],
    ["Warranty", product => `${product.warranty_months} months`],
    ["Availability", stock],
    ...Array.from(new Set(products.flatMap(product => Object.keys(product.specifications))))
      .map(key => [readable(key), product => valueLabel(product.specifications[key])]),
    ...["advantages", "limitations"].map(key => [readable(key), product =>
      tradeoffs.find(item => item.product_id === product.id)?.[key].join(" · ") || "—"]),
  ];
  for (const [label, getValue] of rows) {
    const values = products.map(getValue);
    const row = body.insertRow();
    if (new Set(values).size > 1) row.className = "difference";
    const header = element("th", label);
    header.scope = "row";
    row.append(header);
    for (const value of values) row.append(element("td", value));
  }
  wrapper.append(table);
  return wrapper;
}

export async function loadCatalog() {
  const filters = new URLSearchParams(new FormData(byId("filters")));
  for (const [key, value] of [...filters]) if (!value.trim()) filters.delete(key);
  filters.set("page", page);
  byId("catalog-status").textContent = "Loading catalog…";
  const data = await json(`/api/products?${filters}`);
  byId("catalog-products").replaceChildren(...data.items.map(product => productCard(product)));
  byId("catalog-status").textContent = data.total ? `${data.total} demonstration products` : "No products match these filters.";
  byId("current-page").textContent = `Page ${data.page}`;
  byId("previous-page").disabled = data.page === 1;
  byId("next-page").disabled = data.page * data.page_size >= data.total;
}

export async function loadWishlist() {
  const products = await json("/api/wishlist");
  saved.clear();
  for (const product of products) saved.add(product.id);
  byId("wishlist-status").textContent = products.length ? `${products.length} saved products` : "Your wishlist is empty. Save products to find them here.";
  byId("wishlist-products").replaceChildren(...products.map(product => productCard(product, null, true)));
  syncActions();
}

export async function initProducts() {
  const load = () => loadCatalog().catch(error => { byId("catalog-status").textContent = error.message; });
  byId("filters").addEventListener("submit", event => { event.preventDefault(); page = 1; load(); });
  byId("previous-page").addEventListener("click", () => { page--; load(); });
  byId("next-page").addEventListener("click", () => { page++; load(); });
  byId("clear-compare").addEventListener("click", () => { selection.clear(); syncActions(); });
  byId("show-compare").addEventListener("click", async () => {
    try {
      const data = await json("/api/products/compare", {
        method: "POST", body: JSON.stringify({ product_ids: [...selection.keys()] }),
      });
      byId("compare-content").replaceChildren(comparisonTable(data));
      byId("compare-dialog").showModal();
    } catch (error) { toast(error.message); }
  });
  const categories = await json("/api/categories");
  for (const category of categories) byId("categories").add(new Option(category, category));
  await loadWishlist();
}
