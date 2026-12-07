// Обычный скрипт в <head>, до отрисовки: тема и свёрнутая панель ставятся сразу, без вспышки.
// Встроить нельзя: CSP админки разрешает скрипты только из файлов (script-src 'self').
(() => {
    const root = document.documentElement;
    let theme = "system";
    let collapsed = false;
    try {
        theme = localStorage.getItem("theme") ?? "system";
        collapsed = localStorage.getItem("sidebar") === "collapsed";
    } catch {
        // localStorage недоступен (приватный режим): остаются значения по умолчанию.
    }
    const dark = theme === "dark" || (theme !== "light" && matchMedia("(prefers-color-scheme: dark)").matches);
    root.dataset.theme = dark ? "dark" : "light";
    root.classList.toggle("sidebar-collapsed", collapsed);
})();
