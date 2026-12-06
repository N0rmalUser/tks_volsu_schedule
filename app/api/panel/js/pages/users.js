import { api } from "../api.js";
import { $, $$, attr, h, render } from "../dom.js";
import { formatAge, formatDate, plural, PLATFORM_NAMES, ROLE_NAMES } from "../format.js";
import { openUserCard, userTarget } from "./user-card.js";

const PAGE_SIZE = 50;
const TEACHERS = ["преподаватель", "преподавателя", "преподавателей"];

const filters = { platform: "", role: "", bot_blocked: "", search: "", offset: 0 };
let page = null;
let links = null;
let selectedKey = null;

const blockedDot = (user) => user.bot_blocked
    ? h`<span class="blocked-dot" title="Заблокировал бота" aria-label="Заблокировал бота"></span>`
    : "";

const keyOf = (user) => `${user.platform}/${user.platform_user_id}`;

function segmented(name, values) {
    return h`<div class="segmented" data-filter="${name}">${Object.entries(values).map(([value, title]) =>
        h`<button type="button" data-value="${value}" class="${filters[name] === value ? "on" : ""}">${title}</button>`)}</div>`;
}

function statTiles(stats) {
    const count = (map, key) => map[key] ?? 0;
    const sum = (map) => Object.values(map).reduce((a, b) => a + b, 0);
    const teachers = (n) => h`<small>${n ? `из них ${plural(n, TEACHERS)}` : "преподавателей нет"}</small>`;
    return h`<div class="stats">
        <div class="stat"><b>${sum(stats.users_by_platform)}</b><span>всего</span>${teachers(sum(stats.teachers_by_platform))}</div>
        <div class="stat"><b>${count(stats.users_by_platform, "telegram")}</b><span>в Telegram</span>${teachers(count(stats.teachers_by_platform, "telegram"))}</div>
        <div class="stat"><b>${count(stats.users_by_platform, "vk")}</b><span>в VK</span>${teachers(count(stats.teachers_by_platform, "vk"))}</div>
        <div class="stat"><b>${stats.users_blocked}</b><span>заблокировали бота</span></div>
    </div>`;
}

export async function usersPage() {
    let stats;
    [links, stats] = await Promise.all([api("GET", "/admin/links"), api("GET", "/admin/stats")]);

    render(h`
        <h1>Пользователи</h1>
        ${statTiles(stats)}
        <div class="filters">
            ${segmented("platform", { "": "Все", telegram: "Telegram", vk: "VK" })}
            ${segmented("role", { "": "Все роли", student: "Студенты", teacher: "Преподаватели", admin: "Админы" })}
            ${segmented("bot_blocked", { "": "Любой статус", true: "Заблокировали бота" })}
            <input type="search" id="user-search" placeholder="Поиск по ID" inputmode="numeric" value="${filters.search}">
        </div>
        <div class="card" id="users-table"><p class="hint">Загрузка…</p></div>
    `);

    $$("[data-filter]").forEach((group) => {
        group.addEventListener("click", (event) => {
            const button = event.target.closest("button");
            if (!button) return;
            filters[group.dataset.filter] = button.dataset.value;
            filters.offset = 0;
            $$("button", group).forEach((b) => b.classList.toggle("on", b === button));
            load();
        });
    });

    let searchTimer;
    $("#user-search").addEventListener("input", (event) => {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => {
            filters.search = event.target.value.replace(/[^\d-]/g, "");
            filters.offset = 0;
            load();
        }, 350);
    });

    await load();
}

async function load() {
    const query = new URLSearchParams({ limit: PAGE_SIZE });
    for (const [key, value] of Object.entries(filters)) if (value) query.set(key, value);
    try {
        page = await api("GET", `/users?${query}`);
    } catch (error) {
        if (error.status !== 401) render(h`<p class="result error">${error.message}</p>`, $("#users-table"));
        return;
    }
    renderTable();
}

function renderTable() {
    const box = $("#users-table");
    if (!box) return;
    const { items, total } = page;
    const { offset } = filters;

    render(h`
        ${items.length ? h`<table class="users">
            <colgroup><col class="c-platform"><col class="c-id"><col class="c-role"><col><col class="c-age"></colgroup>
            <thead><tr><th>Платформа</th><th>ID</th><th>Роль</th><th>Чьё расписание</th><th>С нами</th></tr></thead>
            <tbody>${items.map((user, index) => h`<tr data-user-row data-index="${index}" class="${keyOf(user) === selectedKey ? "selected" : ""}">
                <td><span class="badge ${user.platform}">${PLATFORM_NAMES[user.platform]}</span></td>
                <td class="num">${user.platform_user_id}</td>
                <td><span class="badge ${user.role}">${ROLE_NAMES[user.role]}</span></td>
                <td class="ellipsis">${userTarget(user)}</td>
                <td class="age" title="${formatDate(user.created_at)}">${blockedDot(user)}${formatAge(user.created_at)}</td>
            </tr>`)}</tbody>
        </table>` : h`<p class="empty">Никого не нашлось.</p>`}
        ${total > PAGE_SIZE ? h`<div class="pager">
            <button id="prev" ${attr(offset === 0, "disabled")}>← Назад</button>
            <span class="label">${offset + 1}–${offset + items.length} из ${total}</span>
            <button id="next" ${attr(offset + PAGE_SIZE >= total, "disabled")}>Вперёд →</button>
        </div>` : h`<p class="label" style="margin:8px 0 0">Всего: ${total}</p>`}
    `, box);

    $$("tbody tr", box).forEach((row) => row.addEventListener("click", () => select(items[Number(row.dataset.index)])));
    $("#prev", box)?.addEventListener("click", () => {
        filters.offset = Math.max(0, offset - PAGE_SIZE);
        load();
    });
    $("#next", box)?.addEventListener("click", () => {
        filters.offset = offset + PAGE_SIZE;
        load();
    });
}

function highlight() {
    $$("tbody tr").forEach((row) => {
        row.classList.toggle("selected", keyOf(page.items[Number(row.dataset.index)]) === selectedKey);
    });
}

function select(user) {
    selectedKey = keyOf(user);
    highlight();
    openUserCard(user, links, {
        onChange: (updated) => {
            const index = page.items.findIndex((item) => keyOf(item) === keyOf(updated));
            if (index >= 0) page.items[index] = updated;
            renderTable();
        },
        onClose: () => {
            selectedKey = null;
            highlight();
        },
    });
}
