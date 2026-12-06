import { api } from "../api.js";
import { $, $$, attr, h, render } from "../dom.js";
import { formatTime, logSummary, PLATFORM_NAMES, SERVICE_NAMES } from "../format.js";
import { onPageLeave, routeParams } from "../router.js";

const PAGE_SIZE = 100;
const LIVE_INTERVAL = 3000;
const SERVICES = { "": "Все", backend: "Бэкенд", telegram: "Telegram", vk: "VK", worker: "Воркер" };
const LEVELS = { "": "Все", warning: "Предупреждения", error: "Ошибки" };

let filters = {};
let items = [];
let hasMore = false;
let liveTimer = null;
let expanded = new Set();

onPageLeave(() => clearInterval(liveTimer));

function readFilters() {
    const params = routeParams();
    return {
        service: params.get("service") ?? "",
        level: params.get("level") ?? "",
        event: params.get("event") ?? "",
        q: params.get("q") ?? "",
        platform: params.get("platform") ?? "",
        user_id: params.get("user_id") ?? "",
        http: params.get("http") === "1",
        live: true,
    };
}

function query(extra = {}) {
    const params = new URLSearchParams({ limit: PAGE_SIZE });
    for (const key of ["service", "level", "event", "q", "platform", "user_id"]) {
        if (filters[key]) params.set(key, filters[key]);
    }
    if (!filters.http && filters.event !== "http.request") params.append("exclude_event", "http.request");
    for (const [key, value] of Object.entries(extra)) params.set(key, value);
    return `/admin/logs?${params}`;
}

function segmented(name, values) {
    return h`<div class="segmented" data-filter="${name}">${Object.entries(values).map(([value, title]) =>
        h`<button type="button" data-value="${value}" class="${filters[name] === value ? "on" : ""}">${title}</button>`)}</div>`;
}

export async function logsPage() {
    filters = readFilters();
    expanded = new Set();
    const events = await api("GET", "/admin/logs/events");
    if (filters.event && !(filters.event in events)) events[filters.event] = 0;

    render(h`
        <div class="page-head"><h1>Логи</h1>
            <label class="toggle"><input type="checkbox" id="live" ${attr(filters.live, "checked")}> Обновлять сами</label>
        </div>
        <div class="filters">
            ${segmented("service", SERVICES)}
            ${segmented("level", LEVELS)}
        </div>
        <div class="filters">
            <select id="event">
                <option value="">Все события</option>
                ${Object.entries(events).map(([event, count]) => h`<option value="${event}" ${attr(event === filters.event, "selected")}>${event}${count ? ` (${count})` : ""}</option>`)}
            </select>
            <input type="search" id="q" placeholder="Поиск по тексту" value="${filters.q}">
            <label class="toggle"><input type="checkbox" id="http" ${attr(filters.http, "checked")}> HTTP-запросы</label>
            <span id="user-filter"></span>
        </div>
        <div class="card" id="logs"><p class="hint">Загрузка…</p></div>
    `);

    $$("[data-filter]").forEach((group) => group.addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;
        filters[group.dataset.filter] = button.dataset.value;
        $$("button", group).forEach((b) => b.classList.toggle("on", b === button));
        reload();
    }));
    $("#event").addEventListener("change", (event) => {
        filters.event = event.target.value;
        reload();
    });
    let searchTimer;
    $("#q").addEventListener("input", (event) => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
            filters.q = event.target.value.trim();
            reload();
        }, 350);
    });
    $("#http").addEventListener("change", (event) => {
        filters.http = event.target.checked;
        reload();
    });
    $("#live").addEventListener("change", (event) => {
        filters.live = event.target.checked;
        setLive();
    });

    await reload();
    setLive();
}

function renderUserFilter() {
    const box = $("#user-filter");
    if (!filters.user_id) {
        box.innerHTML = "";
        return;
    }
    render(h`<span class="chip">${PLATFORM_NAMES[filters.platform] ?? filters.platform} ${filters.user_id}
        <button type="button" class="x" title="Показать всех">×</button></span>`, box);
    $(".x", box).addEventListener("click", () => {
        filters.user_id = "";
        filters.platform = "";
        reload();
    });
}

async function reload() {
    renderUserFilter();
    const page = await api("GET", query());
    items = page.items;
    hasMore = page.has_more;
    renderList();
}

async function loadOlder(button) {
    button.disabled = true;
    const page = await api("GET", query({ before_id: items.at(-1).id }));
    items = items.concat(page.items);
    hasMore = page.has_more;
    renderList();
}

async function pollNew() {
    if (!$("#logs") || document.hidden) return;
    const page = await api("GET", query(items.length ? { after_id: items[0].id } : {}));
    if (!page.items.length) return;
    items = page.items.concat(items);
    renderList(new Set(page.items.map((item) => item.id)));
}

function setLive() {
    clearInterval(liveTimer);
    if (filters.live) liveTimer = setInterval(() => pollNew().catch(() => {}), LIVE_INTERVAL);
}

function renderList(fresh = new Set()) {
    const box = $("#logs");
    if (!box) return;
    if (!items.length) {
        render(h`<p class="empty">Записей нет.</p>`, box);
        return;
    }
    render(h`
        <div class="log-table">${items.map((record) => h`<div class="log-row level-${record.level}${fresh.has(record.id) ? " fresh" : ""}${expanded.has(record.id) ? " open" : ""}" data-id="${record.id}">
            <span class="time" title="${new Date(record.ts).toLocaleString("ru-RU")}">${formatTime(record.ts)}</span>
            <span class="badge">${SERVICE_NAMES[record.service] ?? record.service}</span>
            <span class="event"><i class="lvl"></i>${record.event}</span>
            ${record.user_id
                ? h`<a class="user" href="#/logs?platform=${record.platform ?? ""}&user_id=${record.user_id}" title="Все записи пользователя">${PLATFORM_NAMES[record.platform] ?? ""} ${record.user_id}</a>`
                : h`<span class="user"></span>`}
            <span class="summary">${logSummary(record)}</span>
            ${expanded.has(record.id) ? h`<pre>${JSON.stringify(record.data, null, 2)}</pre>` : ""}
        </div>`)}</div>
        ${hasMore ? h`<button id="older" class="ghost">Показать старше</button>` : ""}
    `, box);

    $$(".log-row", box).forEach((row) => row.addEventListener("click", (event) => {
        if (event.target.closest("a") || window.getSelection()?.toString()) return;
        const id = Number(row.dataset.id);
        if (expanded.has(id)) expanded.delete(id);
        else expanded.add(id);
        renderList();
    }));
    $("#older", box)?.addEventListener("click", (event) => loadOlder(event.currentTarget));
}
