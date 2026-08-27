export const THEMES = ["dark", "light", "neon", "pastel"];

export function switchTheme(name) {
  const safeTheme = THEMES.includes(name) ? name : "dark";
  document.documentElement.setAttribute("data-theme", safeTheme);
  localStorage.setItem("face-emoji-theme", safeTheme);
  document.dispatchEvent(new CustomEvent("themechange", { detail: { theme: safeTheme } }));
  return safeTheme;
}

export function restoreTheme() {
  return switchTheme(localStorage.getItem("face-emoji-theme") || "dark");
}

export function cycleTheme() {
  const current = document.documentElement.getAttribute("data-theme") || "dark";
  const currentIndex = THEMES.indexOf(current);
  const next = THEMES[(currentIndex + 1) % THEMES.length];
  return switchTheme(next);
}
