export function setupTheme(select) {
  const media = matchMedia("(prefers-color-scheme: dark)");
  select.value = localStorage.getItem("smartbuy-theme") || "system";
  const apply = () => {
    document.documentElement.dataset.theme = select.value === "system"
      ? (media.matches ? "dark" : "light") : select.value;
  };
  select.addEventListener("change", () => {
    localStorage.setItem("smartbuy-theme", select.value);
    apply();
  });
  media.addEventListener("change", apply);
  apply();
}
