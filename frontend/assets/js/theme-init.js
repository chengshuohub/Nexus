"use strict";

// Apply the saved theme before first paint (external file so the CSP can
// forbid inline scripts).
try {
  const saved = localStorage.getItem("vps-panel-theme");
  document.documentElement.dataset.theme = ["dark", "light", "glass"].includes(saved) ? saved : "dark";
} catch (_) {
  document.documentElement.dataset.theme = "dark";
}
