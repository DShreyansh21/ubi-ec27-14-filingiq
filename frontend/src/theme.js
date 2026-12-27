// Dark is the default. The choice is remembered in this browser only.
const KEY = "filingiq_theme";

export function loadTheme() {
  try {
    return localStorage.getItem(KEY) === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

export function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // storage is blocked: the theme still works until the page is closed
  }
}
