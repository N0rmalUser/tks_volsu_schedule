import { $$, h, render } from "./dom.js";

const HOME = "/metrics";

const routes = new Map();
const leaveHooks = [];
let leaveGuard = null;
let currentHash = location.hash;

/** nav — какой пункт меню подсветить. */
export function addRoute(path, nav, page) {
    routes.set(path, { nav, page });
}

/** Хук на смену страницы, например закрыть плавающую карточку. */
export function onPageLeave(hook) {
    leaveHooks.push(hook);
}

/** Страница с несохранёнными изменениями ставит функцию guard(silent): false — уходить нельзя. */
export function setLeaveGuard(guard) {
    leaveGuard = guard;
}

export function routeParams() {
    return new URLSearchParams(location.hash.split("?")[1] ?? "");
}

export function canLeave(silent = false) {
    return !leaveGuard || leaveGuard(silent);
}

export async function route() {
    let path = (location.hash.slice(1) || "/").split("?")[0];
    if (!routes.has(path)) {
        // replaceState не вызывает hashchange, поэтому страница рисуется ниже, а не повторным route().
        path = HOME;
        history.replaceState(null, "", `#${HOME}`);
    }
    const found = routes.get(path);

    currentHash = location.hash;
    leaveGuard = null;
    leaveHooks.forEach((hook) => hook());
    $$("[data-nav]", document).forEach((a) => a.classList.toggle("active", a.dataset.nav === found.nav));
    render(h`<p class="hint">Загрузка…</p>`);
    try {
        await found.page();
    } catch (error) {
        if (error.status !== 401) render(h`<div class="card"><p class="result error">${error.message}</p></div>`);
    }
}

window.addEventListener("hashchange", () => {
    if (!canLeave()) {
        history.replaceState(null, "", currentHash);
        return;
    }
    route();
});

window.addEventListener("beforeunload", (event) => {
    if (!canLeave(true)) event.preventDefault();
});
