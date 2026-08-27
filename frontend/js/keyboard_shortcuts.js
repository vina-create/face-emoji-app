const LEGEND = [
  { key: "S", label: "Save snapshot" },
  { key: "C", label: "Clear chat" },
  { key: "M", label: "Toggle music" },
  { key: "T", label: "Cycle themes" },
  { key: "E", label: "Toggle session" },
  { key: "H", label: "Toggle history chips" },
  { key: "Esc", label: "Close modal" },
  { key: "Ctrl+Shift+D", label: "Open dashboard" },
];

export function renderShortcutLegend(container) {
  if (!container) {
    return;
  }
  container.innerHTML = "";
  LEGEND.forEach((entry) => {
    const item = document.createElement("span");
    item.innerHTML = `<code>${entry.key}</code> ${entry.label}`;
    container.appendChild(item);
  });
}

export function registerKeyboardShortcuts(actions) {
  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === "d") {
      event.preventDefault();
      actions.openDashboard?.();
      return;
    }

    if (event.target instanceof HTMLElement) {
      const tag = event.target.tagName.toLowerCase();
      if ((tag === "input" || tag === "textarea") && event.key !== "Escape") {
        return;
      }
    }

    switch (event.key.toLowerCase()) {
      case "s":
        event.preventDefault();
        actions.takeSnapshot?.();
        break;
      case "c":
        event.preventDefault();
        actions.clearChat?.();
        break;
      case "m":
        event.preventDefault();
        actions.toggleMusic?.();
        break;
      case "t":
        event.preventDefault();
        actions.cycleTheme?.();
        break;
      case "e":
        event.preventDefault();
        actions.toggleSession?.();
        break;
      case "h":
        event.preventDefault();
        actions.toggleHistory?.();
        break;
      case "escape":
        event.preventDefault();
        actions.closeModals?.();
        break;
      default:
        break;
    }
  });
}
