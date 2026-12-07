import { api, AUTH_REQUIRED } from "../api.js";
import { $, busy, h, render, toast } from "../dom.js";
import { eventName, formatAge, formatDate, formatSeen, formatTime, logSummary, PLATFORM_NAMES, ROLE_NAMES } from "../format.js";
import { onPageLeave } from "../router.js";

const card = document.createElement("aside");
card.className = "drawer";
card.hidden = true;
document.body.append(card);

let callbacks = null;

export function closeUserCard() {
    if (card.hidden) return;
    card.hidden = true;
    const onClose = callbacks?.onClose;
    callbacks = null;
    onClose?.();
}

onPageLeave(closeUserCard);
window.addEventListener(AUTH_REQUIRED, closeUserCard);
document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeUserCard();
});
document.addEventListener("click", (event) => {
    if (!card.hidden && !card.contains(event.target) && !event.target.closest("[data-user-row]")) closeUserCard();
});

/** Чьё расписание открывается по кнопке «Расписание на сегодня»: выбор по умолчанию или последнее просмотренное. */
export function userTarget(user) {
    const isTeacher = user.role === "teacher";
    const chosen = isTeacher ? user.default_teacher : user.default_group;
    const last = isTeacher ? user.teacher : user.group;
    return (chosen ?? last)?.name ?? "—";
}

function conversationLink(user, links) {
    if (user.platform === "telegram") {
        if (!links?.telegram_topic) return { hint: "Чтобы открыть топик, бэкенду нужен ADMIN_CHAT_ID" };
        if (!user.tg_topic_id) return { hint: "Топика ещё нет: пользователь не нажимал «Начать»" };
        return { url: links.telegram_topic.replace("{topic_id}", user.tg_topic_id), title: "Открыть топик в Telegram" };
    }
    if (!links?.vk_dialog) return { hint: "Чтобы открыть диалог, задайте VK_GROUP_ID в .env" };
    return { url: links.vk_dialog.replace("{user_id}", user.platform_user_id), title: "Открыть диалог в VK" };
}

function chosen(entity, last) {
    if (entity) return h`${entity.name} <span class="label">по умолчанию</span>`;
    return last?.name ?? "—";
}

const ACTIVITY_SIZE = 8;

/** Что именно: открытое расписание или изменённые поля. */
function activityDetail(record) {
    const { name, changes } = record.data;
    if (name) return h` <b>${name}</b>`;
    if (changes && typeof changes === "object") {
        return h` <span class="label">${Object.entries(changes).map(([field, value]) =>
            `${field}: ${field === "role" ? ROLE_NAMES[value]?.toLowerCase() ?? value : value ?? "—"}`).join(", ")}</span>`;
    }
    return "";
}

/** Что пользователь делал последним: из логов ботов и бэкенда (без HTTP-запросов). */
async function loadActivity(user) {
    const params = new URLSearchParams({
        platform: user.platform,
        user_id: user.platform_user_id,
        exclude_event: "http.request",
        limit: ACTIVITY_SIZE,
    });
    params.append("exclude_event", "bot.update");
    let page;
    try {
        page = await api("GET", `/admin/logs?${params}`);
    } catch {
        page = { items: [] };
    }
    const box = $("#activity", card);
    if (!box) return;
    render(page.items.length
        ? h`<ul class="activity-list">${page.items.map((record) => h`<li>
            <span class="label" title="${formatDate(record.ts)}">${formatTime(record.ts)}</span>
            <span>${eventName(record.event)}${activityDetail(record)}</span>
            ${record.level === "error" ? h`<span class="bad-text" title="${logSummary(record)}">ошибка</span>` : ""}
        </li>`)}</ul>`
        : h`<p class="empty">Записей пока нет</p>`, box);
}

/** onChange(updated) — роль изменилась; onClose() — карточку закрыли. */
export function openUserCard(user, links, { onChange, onClose }) {
    callbacks = { onChange, onClose };
    const link = conversationLink(user, links);

    render(h`
        <button class="x close" title="Закрыть" aria-label="Закрыть">×</button>
        <h2><span class="badge ${user.platform}">${PLATFORM_NAMES[user.platform]}</span> ${user.platform_user_id}</h2>
        <div class="label">Роль</div>
        <div class="segmented" id="role">${Object.entries(ROLE_NAMES).map(([value, title]) =>
            h`<button type="button" data-role="${value}" class="${user.role === value ? "on" : ""}">${title}</button>`)}</div>
        <dl class="info">
            <dt>С нами</dt><dd>${formatAge(user.created_at)}<br><span class="label">${formatDate(user.created_at)}</span></dd>
            <dt>Последний раз</dt><dd>${formatSeen(user.last_seen_at)}${user.last_seen_at ? h`<br><span class="label">${formatDate(user.last_seen_at)}</span>` : ""}</dd>
            <dt>Расписание</dt><dd>${userTarget(user)}</dd>
            <dt>Группа</dt><dd>${chosen(user.default_group, user.group)}</dd>
            <dt>Преподаватель</dt><dd>${chosen(user.default_teacher, user.teacher)}</dd>
            <dt>Бот</dt><dd>${user.bot_blocked ? h`<span class="bad-text">заблокирован пользователем</span>` : "работает"}</dd>
            ${user.platform === "telegram" ? h`<dt>Трекинг</dt><dd>${user.tg_tracking ? "включён" : "выключен"}</dd>` : ""}
        </dl>
        <div class="activity">
            <div class="card-head"><span class="label">Последние действия</span>
                <a href="#/logs?platform=${user.platform}&user_id=${user.platform_user_id}">Все записи →</a></div>
            <div id="activity"><p class="hint">Загрузка…</p></div>
        </div>
        ${link.url
            ? h`<a class="open-link" href="${link.url}" target="_blank" rel="noopener">${link.title}</a>`
            : h`<p class="hint" style="margin:20px 0 0">${link.hint}</p>`}
    `, card);
    loadActivity(user);
    card.hidden = false;

    $(".close", card).addEventListener("click", closeUserCard);
    $("#role", card).addEventListener("click", async (event) => {
        const button = event.target.closest("button");
        if (!button || button.dataset.role === user.role) return;
        await busy(button, async () => {
            try {
                const path = `/users/${user.platform}/${user.platform_user_id}`;
                const updated = await api("PATCH", path, { role: button.dataset.role });
                toast(`Роль: ${ROLE_NAMES[updated.role].toLowerCase()}`);
                onChange(updated);
                openUserCard(updated, links, { onChange, onClose });
            } catch (error) {
                toast(error.message, true);
            }
        });
    });
}
