import { api } from "../api.js";
import { barList, bindTips, columnChart, heatmap, lineChart, uptimeStrip } from "../charts.js";
import { $, $$, h, render } from "../dom.js";
import { eventName, formatAgo, formatTime, logSummary, plural, SERVICE_NAMES } from "../format.js";
import { onPageLeave } from "../router.js";

const RANGES = { "24h": "Сутки", "7d": "Неделя", "30d": "Месяц", "365d": "Год" };
const RANGE_SUFFIX = { "24h": "за сутки", "7d": "за неделю", "30d": "за месяц", "365d": "за год" };
const PLATFORM_SERIES = [
    { key: "telegram", label: "Telegram" },
    { key: "vk", label: "VK" },
];
const SERVICE_SERIES = ["backend", "telegram", "vk", "worker"].map((key) => ({ key, label: SERVICE_NAMES[key] }));
const DAY_KINDS = { today: "Сегодня", tomorrow: "Завтра", other: "Другой день" };
const ISSUES = [
    ["retry_after", "Telegram ограничил частоту", "callback.retry_after"],
    ["network_error", "Сбои сети Telegram", "callback.network_error"],
    ["backend_unavailable", "Бот не достучался до бэкенда", "backend.unavailable"],
    ["import_failed", "Упавшие импорты расписания", "schedule.import_failed"],
];
const STATUS_REFRESH = 30_000;

let range = "7d";
let statusTimer = null;

onPageLeave(() => clearInterval(statusTimer));

export async function metricsPage() {
    render(h`
        <div class="page-head">
            <h1>Метрики</h1>
            <div class="segmented" id="range">${Object.entries(RANGES).map(([value, title]) =>
                h`<button type="button" data-range="${value}" class="${value === range ? "on" : ""}">${title}</button>`)}</div>
        </div>
        <section id="status"></section>
        <div id="metrics"></div>
    `);

    $("#range").addEventListener("click", async (event) => {
        const button = event.target.closest("button");
        if (!button || button.dataset.range === range) return;
        range = button.dataset.range;
        $$("#range button").forEach((b) => b.classList.toggle("on", b === button));
        await loadMetrics();
    });

    await Promise.all([loadStatus(), loadMetrics()]);
    clearInterval(statusTimer);
    statusTimer = setInterval(() => loadStatus().catch(() => {}), STATUS_REFRESH);
}

async function loadStatus() {
    const status = await api("GET", "/admin/status");
    const box = $("#status");
    if (!box) return;
    const now = new Date(status.now);
    const hours = Array.from({ length: 24 }, (_, index) => {
        const hour = new Date(now);
        hour.setMinutes(0, 0, 0);
        hour.setHours(hour.getHours() - 23 + index);
        return `${hour.getHours()}:00–${hour.getHours() + 1}:00`;
    });

    const down = status.services.filter((service) => !service.alive).length;
    render(h`<div class="console">
        <div class="console-head">
            <h2>${down ? `Не отвечает: ${down} из ${status.services.length}` : "Все сервисы на связи"}</h2>
            <span class="label">последние 24 часа · обновляется каждые 30 с</span>
        </div>
        <div class="services">
        ${status.services.map((service) => h`<div class="service ${service.alive ? "alive" : "down"}">
            <div class="service-head">
                <i class="lamp" aria-hidden="true"></i>
                <b>${SERVICE_NAMES[service.service]}</b>
                <span class="state">${service.alive ? "работает" : service.last_seen ? "не отвечает" : "не запускался"}</span>
            </div>
            <p class="label">${serviceMeta(service)}</p>
            ${uptimeStrip(service.uptime, hours)}
            <div class="uptime-axis"><span>−24 ч</span><span>сейчас</span></div>
        </div>`)}
        </div>
    </div>`, box);
    bindTips(box);
}

function serviceMeta(service) {
    const parts = [];
    if (!service.alive && service.last_seen) parts.push(`последний сигнал ${formatAgo(service.last_seen)}`);
    if (service.started_at) parts.push(`запущен ${formatAgo(service.started_at)}`);
    return parts.join(" · ") || "сигналов ещё не было";
}

/** Подпись под осью и заголовок подсказки для каждого интервала. */
function bucketLabels(metrics) {
    const short = (d) => d.toLocaleDateString("ru-RU", { day: "numeric", month: "short" }).replace(".", "");
    const time = (d) => d.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
    const labels = [];
    const titles = [];
    for (const value of metrics.buckets) {
        const start = new Date(value);
        if (metrics.bucket === "hour") {
            const end = new Date(start.getTime() + 3_600_000);
            labels.push(time(start));
            titles.push(`${short(start)}, ${time(start)}–${time(end)}`);
        } else if (metrics.bucket === "6h") {
            const end = new Date(start.getTime() + 6 * 3_600_000);
            labels.push(start.getHours() === 0 ? short(start) : "");
            titles.push(`${short(start)}, ${time(start)}–${time(end)}`);
        } else if (metrics.bucket === "day") {
            labels.push(short(start));
            titles.push(start.toLocaleDateString("ru-RU", { day: "numeric", month: "long", weekday: "short" }));
        } else {
            labels.push(short(start));
            titles.push(`Неделя с ${short(start)}`);
        }
    }
    return { labels, titles };
}

async function loadMetrics() {
    const box = $("#metrics");
    box.classList.add("refreshing");
    let metrics;
    let stats;
    try {
        [metrics, stats] = await Promise.all([api("GET", `/admin/metrics?range=${range}`), api("GET", "/admin/stats")]);
    } finally {
        box.classList.remove("refreshing");
    }
    if (!$("#metrics")) return;
    const axis = bucketLabels(metrics);
    const { totals, active } = metrics;
    const yearly = metrics.from_rollup;
    const byPlatform = (map) => PLATFORM_SERIES.map((s) => `${s.label} ${full(map[s.key] ?? 0)}`).join(" · ");

    render(h`
        <h2 class="section">Активность</h2>
        <div class="stats">
            ${statTile(sum(stats.users_by_platform), "всего пользователей", byPlatform(stats.users_by_platform), true)}
            ${statTile(active.day.all, "активных за сутки", byPlatform(active.day))}
            ${statTile(active.week.all, "за 7 дней", byPlatform(active.week))}
            ${statTile(active.month.all, "за 30 дней", byPlatform(active.month))}
            ${statTile(sum(totals.new_users), `новых ${RANGE_SUFFIX[range]}`, byPlatform(totals.new_users))}
            ${statTile(totals.blocked, "заблокировали бота", "")}
        </div>

        <div class="grid-main">
            <div class="card main-chart">
                <div class="chart-head">
                    <h2>Запросы к ботам</h2>
                    <div class="figure"><b>${full(sum(totals.requests))}</b><span>${RANGE_SUFFIX[range]}</span></div>
                </div>
                <div id="chart-requests"></div></div>
            <div class="card"><h2>Когда пользуются</h2>
                <p class="hint">За последние ${plural(metrics.heatmap_days, ["день", "дня", "дней"])}</p>
                <div id="chart-heatmap"></div></div>
        </div>
        <div class="grid-2">
            <div class="card"><h2>Уникальные пользователи</h2>
                ${yearly ? h`<p class="hint">В среднем за день в каждую неделю</p>` : ""}
                <div id="chart-users"></div></div>
            <div class="card"><h2>Новые пользователи</h2><div id="chart-new"></div></div>
        </div>

        <h2 class="section">Что смотрят</h2>
        ${yearly ? h`<p class="hint">За последние ${plural(metrics.heatmap_days, ["день", "дня", "дней"])}</p>` : ""}
        <div class="lists">
            ${topCard("Группы", metrics.top.group)}
            ${topCard("Преподаватели", metrics.top.teacher)}
            ${topCard("Аудитории", metrics.top.room)}
            <section><h2>На какой день</h2>
                ${barList(Object.entries(DAY_KINDS).map(([key, name]) => ({ name, count: metrics.day_kinds[key] ?? 0 })).filter((i) => i.count),
                    { total: sum(metrics.day_kinds) })}</section>
            <section><h2>Команды</h2>
                ${barList(Object.entries(metrics.commands).map(([name, count]) => ({ name: `/${name}`, count })))}</section>
        </div>

        <h2 class="section">Ошибки и скорость</h2>
        <div class="stats">
            ${ISSUES.map(([key, title, event]) => h`<a class="stat link${metrics.issues[key] ? "" : " zero"}" href="#/logs?event=${event}">
                <b>${full(metrics.issues[key] ?? 0)}</b><span>${title}</span></a>`)}
            ${statTile(sum(metrics.server_errors), "ответов бэкенда с кодом 5xx", yearly ? "за год не хранится" : "")}
        </div>
        <div class="grid-2">
            <div class="card"><h2>Ошибки по сервисам</h2><div id="chart-errors"></div></div>
            <div class="card"><h2>Время ответа бэкенда</h2>
                ${yearly
                    ? h`<p class="empty">За год не хранится — выберите месяц или меньше</p>`
                    : h`<div id="chart-latency"></div>`}</div>
        </div>
        <div class="card">
            <div class="card-head"><h2>Последние ошибки</h2><a href="#/logs?level=error">Все ошибки →</a></div>
            ${logList(metrics.recent_errors, "Ошибок нет")}
        </div>

        <h2 class="section">Журнал админки</h2>
        <div class="card">${logList(metrics.audit, "Пока ничего не меняли", true)}</div>
    `, box);

    const platformSeries = (map) => PLATFORM_SERIES.map((s) => ({ ...s, values: map[s.key] }));
    columnChart($("#chart-requests"), { series: platformSeries(metrics.requests), height: 300, ...axis });
    lineChart($("#chart-users"), { series: platformSeries(metrics.users), ...axis });
    columnChart($("#chart-new"), { series: platformSeries(metrics.new_users), ...axis });
    heatmap($("#chart-heatmap"), metrics.heatmap, "запросов");
    columnChart($("#chart-errors"), { series: SERVICE_SERIES.map((s) => ({ ...s, values: metrics.errors[s.key] })), ...axis });
    if (!yearly) {
        lineChart($("#chart-latency"), {
            series: [
                { key: "seq-light", label: "Медиана", values: metrics.latency_p50 },
                { key: "seq", label: "Худшие 5%", values: metrics.latency_p95 },
            ],
            unit: " мс",
            ...axis,
        });
    }
}

/** Полное число с разрядами: в плитках сокращения вроде 24,4K не нужны. */
const full = (value) => (value == null ? "—" : Math.round(value).toLocaleString("ru-RU"));

const sum = (values) => Object.values(values).reduce((a, b) => a + (b ?? 0), 0);

function statTile(value, label, detail, lead = false) {
    return h`<div class="stat${lead ? " lead" : ""}"><b>${full(value)}</b><span>${label}</span>${detail ? h`<small>${detail}</small>` : ""}</div>`;
}

function topCard(title, items = []) {
    return h`<section><h2>${title}</h2>${barList(items)}</section>`;
}

/** Список записей лога. readable — понятные названия событий (журнал админки). */
function logList(records, empty, readable = false) {
    if (!records.length) return h`<p class="empty">${empty}</p>`;
    return h`<ul class="log-list">${records.map((record) => h`<li>
        <span class="label" title="${new Date(record.ts).toLocaleString("ru-RU")}">${formatTime(record.ts)}</span>
        <span class="badge ${record.service}">${SERVICE_NAMES[record.service] ?? record.service}</span>
        <b>${readable ? eventName(record.event) : record.event}</b>
        <span class="summary" title="${logSummary(record)}">${logSummary(record)}</span>
    </li>`)}</ul>`;
}
