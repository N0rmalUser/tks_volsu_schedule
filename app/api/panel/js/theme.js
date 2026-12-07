// Переключатель темы (как в системе, светлая, тёмная) и сворачивание боковой панели до значков.
// Начальное состояние ставит boot.js; здесь — кнопки и реакция на смену системной темы.

const root = document.documentElement;
const THEMES = ["system", "light", "dark"];
const systemDark = matchMedia("(prefers-color-scheme: dark)");

function read(key, fallback) {
    try {
        return localStorage.getItem(key) ?? fallback;
    } catch {
        return fallback;
    }
}

function save(key, value) {
    try {
        localStorage.setItem(key, value);
    } catch {
        // Без localStorage выбор действует до перезагрузки.
    }
}

let theme = THEMES.includes(read("theme", "system")) ? read("theme", "system") : "system";

function applyTheme() {
    const dark = theme === "dark" || (theme === "system" && systemDark.matches);
    root.dataset.theme = dark ? "dark" : "light";
    document.querySelectorAll("#theme [data-theme]").forEach((button) => {
        const on = button.dataset.theme === theme;
        button.classList.toggle("on", on);
        button.setAttribute("aria-pressed", String(on));
    });
}

export function setupChrome() {
    const switcher = document.getElementById("theme");
    switcher.addEventListener("click", (event) => {
        const button = event.target.closest("[data-theme]");
        if (!button) return;
        // В свёрнутой панели видна только текущая кнопка: нажатие переключает на следующую тему.
        const compact = getComputedStyle(switcher).getPropertyValue("--compact").trim() === "1";
        theme = compact && button.dataset.theme === theme
            ? THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length]
            : button.dataset.theme;
        save("theme", theme);
        applyTheme();
    });
    systemDark.addEventListener("change", () => {
        if (theme === "system") applyTheme();
    });
    applyTheme();

    const toggle = document.getElementById("collapse");
    const syncToggle = () => {
        const collapsed = root.classList.contains("sidebar-collapsed");
        toggle.title = collapsed ? "Развернуть панель" : "Свернуть панель";
        toggle.setAttribute("aria-label", toggle.title);
        toggle.setAttribute("aria-expanded", String(!collapsed));
    };
    toggle.addEventListener("click", () => {
        const collapsed = root.classList.toggle("sidebar-collapsed");
        save("sidebar", collapsed ? "collapsed" : "expanded");
        syncToggle();
    });
    syncToggle();
}
