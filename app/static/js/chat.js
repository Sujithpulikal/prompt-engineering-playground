import { byId, comparisonTable, element, initProducts, json, loadCatalog, loadWishlist, productCard, request, toast } from "./products.js";
import { readEvents } from "./stream.js";
import { setupTheme } from "./theme.js";

let conversation = null;
let controller = null;
let switching = false;
const titles = { chat: "Shopping assistant", catalog: "Product catalog", wishlist: "Wishlist" };
const toolLabels = {
  search_products: "Search catalog", get_product_details: "Read product details", compare_products: "Compare products",
  check_budget: "Check budget", check_availability: "Check stock", find_alternatives: "Find alternatives",
  calculate_discount: "Calculate discount",
};

function showView(name) {
  for (const view of Object.keys(titles)) byId(`${view}-view`).hidden = view !== name;
  for (const button of document.querySelectorAll("[data-view]")) {
    if (button.dataset.view === name) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  byId("view-title").textContent = titles[name];
  if (name === "catalog") loadCatalog().catch(error => { byId("catalog-status").textContent = error.message; });
  if (name === "wishlist") loadWishlist().catch(error => { byId("wishlist-status").textContent = error.message; });
}

function appendMessage(role, content, answer = null) {
  const node = element("article", null, `message ${role}`);
  node.append(element("strong", role === "user" ? "You" : "SmartBuy AI"), element("p", content));
  if (answer?.recommendations?.length) {
    const cards = element("div", null, "cards");
    cards.append(...answer.recommendations.map(item => productCard(item.product, item)));
    node.append(cards);
  }
  if (answer?.comparison) node.append(comparisonTable(answer.comparison));
  byId("messages").append(node);
  byId("welcome").hidden = true;
  const scroll = byId("chat-scroll");
  scroll.scrollTop = scroll.scrollHeight;
  return node;
}

function setConversation(id) {
  conversation = id;
  if (id) localStorage.setItem("smartbuy-conversation", id);
  else localStorage.removeItem("smartbuy-conversation");
}

function resetActivity() {
  setStatus("Idle", "idle");
  for (const id of ["iterations", "tool-count", "elapsed", "tokens"]) byId(id).textContent = "—";
  byId("activity-list").replaceChildren();
  byId("activity-empty").hidden = false;
}

function setStatus(label, status) {
  byId("run-status").textContent = label;
  byId("run-status").dataset.status = status;
}

async function refreshConversations() {
  const items = await json("/api/conversations");
  const list = byId("conversations");
  list.replaceChildren();
  for (const item of items) {
    const row = element("li");
    const open = element("button", item.title);
    const remove = element("button", "×");
    open.title = item.title;
    if (item.id === conversation) open.setAttribute("aria-current", "true");
    open.addEventListener("click", () => loadConversation(item.id).catch(error => toast(error.message)));
    remove.setAttribute("aria-label", `Delete ${item.title}`);
    remove.addEventListener("click", () => confirmDelete(item.id));
    row.append(open, remove);
    list.append(row);
  }
}

function confirmDelete(id) {
  if (controller || switching) { toast("Wait for the current operation to finish."); return; }
  const dialog = byId("delete-dialog");
  dialog.returnValue = "";
  dialog.addEventListener("close", async () => {
    if (dialog.returnValue !== "delete") return;
    try {
      await request(`/api/conversations/${id}`, { method: "DELETE" });
      if (conversation === id) {
        setConversation(null);
        byId("messages").replaceChildren();
        byId("welcome").hidden = false;
        resetActivity();
      }
      await refreshConversations();
      toast("Conversation deleted.");
    } catch (error) { toast(error.message); }
  }, { once: true });
  dialog.showModal();
}

async function loadConversation(id) {
  if (controller || switching) { toast("Wait for the current operation to finish."); return; }
  switching = true;
  try {
    const data = await json(`/api/conversations/${id}`);
    setConversation(id);
    showView("chat");
    resetActivity();
    byId("messages").replaceChildren();
    byId("welcome").hidden = data.messages.length > 0;
    for (const message of data.messages) appendMessage(message.role, message.content, message.details);
    await refreshConversations();
  } finally { switching = false; }
}

async function newConversation() {
  if (controller || switching) { toast("Wait for the current operation to finish."); return; }
  switching = true;
  try {
    const data = await json("/api/conversations", { method: "POST" });
    setConversation(data.id);
    showView("chat");
    byId("messages").replaceChildren();
    byId("welcome").hidden = false;
    resetActivity();
    await refreshConversations();
    byId("message").focus();
  } catch (error) { toast(error.message); }
  finally { switching = false; }
}

function addStep(text) {
  byId("activity-empty").hidden = true;
  const list = byId("activity-list");
  list.append(element("li", text));
}

function updateTokens(data) {
  byId("tokens").textContent = `${data.input_tokens ?? "—"} / ${data.output_tokens ?? "—"}`;
}

async function submit(input) {
  if (!input || controller || switching) return;
  showView("chat");
  resetActivity();
  setStatus("Working", "running");
  controller = new AbortController();
  byId("send").disabled = true;
  byId("stop").hidden = false;
  const userMessage = appendMessage("user", input);
  const waiting = appendMessage("assistant", "Working on your request…");
  let started = false;
  try {
    const response = await request("/api/chat/stream", { method: "POST", signal: controller.signal,
      body: JSON.stringify({ message: input, conversation_id: conversation }) });
    await readEvents(response, event => {
      const data = event.data;
      const label = toolLabels[data.tool] || "Catalog tool";
      switch (event.event_type) {
        case "run_started":
          started = true;
          setConversation(data.conversation_id);
          addStep(data.model_name === "local" ? "Direct reply" : "Processing your request");
          break;
        case "model_requested": byId("iterations").textContent = data.iteration; break;
        case "model_completed": updateTokens(data); break;
        case "tool_selected": byId("tool-count").textContent = data.tool_calls; break;
        case "tool_started": addStep(label); break;
        case "tool_completed": addStep(`${label} · ${data.product_count} product(s)`); break;
        case "tool_failed": addStep(`${label} · ${data.message}`); break;
        case "error": addStep(data.message); break;
        case "final_response": waiting.remove(); appendMessage("assistant", data.text, data); break;
        case "run_completed":
          setStatus(data.status === "completed" ? "Complete" : "Failed", data.status);
          byId("iterations").textContent = data.total_iterations;
          byId("tool-count").textContent = data.total_tool_calls;
          byId("elapsed").textContent = `${(data.execution_time_ms / 1000).toFixed(2)} s`;
          updateTokens(data);
          break;
      }
    });
  } catch (error) {
    setStatus(error.name === "AbortError" ? "Stopped" : "Error", "failed");
    const message = error.name === "AbortError" ? "Response stopped." : error.message;
    if (waiting.isConnected) waiting.remove();
    if (!started) {
      userMessage.remove();
      byId("message").value = input;
    }
    appendMessage("assistant", message);
  } finally {
    controller = null;
    byId("stop").hidden = true;
    byId("send").disabled = false;
    refreshConversations().catch(error => toast(error.message));
  }
}

setupTheme(byId("theme"));
for (const button of document.querySelectorAll("[data-view]")) button.addEventListener("click", () => showView(button.dataset.view));
for (const button of document.querySelectorAll("[data-prompt]")) button.addEventListener("click", () => submit(button.dataset.prompt));
byId("new-chat").addEventListener("click", newConversation);
byId("stop").addEventListener("click", () => controller?.abort());
byId("chat-form").addEventListener("submit", event => {
  event.preventDefault();
  const field = byId("message");
  if (!field.value.trim() || controller || switching) return;
  const text = field.value.trim();
  field.value = "";
  submit(text);
});
byId("message").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    byId("chat-form").requestSubmit();
  }
});
byId("settings").addEventListener("click", async () => {
  byId("settings-dialog").showModal();
  const status = byId("configuration");
  status.textContent = "Checking configuration…";
  try {
    const response = await fetch("/ready");
    const config = await response.json();
    status.textContent = config.gemini_configured ? `Configured model: ${config.model}`
      : "Add GEMINI_API_KEY to .env and restart to enable shopping recommendations.";
  } catch (error) { status.textContent = error.message; }
});

initProducts().catch(error => toast(error.message));
const previous = localStorage.getItem("smartbuy-conversation");
if (previous) loadConversation(previous).catch(() => { setConversation(null); refreshConversations().catch(error => toast(error.message)); });
else refreshConversations().catch(error => toast(error.message));
