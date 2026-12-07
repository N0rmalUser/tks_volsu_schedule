export const ROLE_NAMES = { student: "Студент", teacher: "Преподаватель", admin: "Админ" };
export const PLATFORM_NAMES = { telegram: "Telegram", vk: "VK" };
export const GROUP_TYPE_NAMES = { university: "университета", college: "колледжа" };
export const WEEK_NAMES = { odd: "числитель", even: "знаменатель" };

export const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

export function formatDate(value) {
    return new Date(value).toLocaleString("ru-RU", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
    });
}

export function formatShortDate(value) {
    return new Date(value).toLocaleDateString("ru-RU", { day: "numeric", month: "short" });
}

export function formatDay(value) {
    const date = new Date(value);
    const day = date.toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
    return `${day}, ${date.toLocaleDateString("ru-RU", { weekday: "short" })}`;
}

export function formatAge(value) {
    const days = Math.floor((Date.now() - new Date(value)) / 86_400_000);
    if (days < 1) return "сегодня";
    if (days === 1) return "вчера";
    if (days < 31) return `${days} дн. назад`;
    if (days < 365) return `${Math.floor(days / 30)} мес. назад`;
    return `${(days / 365).toFixed(1).replace(".", ",")} г. назад`;
}

export function formatSize(bytes) {
    return bytes < 1024 * 1024 ? `${Math.ceil(bytes / 1024)} КБ` : `${(bytes / 1024 / 1024).toFixed(1)} МБ`;
}

/** plural(3, ["преподаватель", "преподавателя", "преподавателей"]) → "3 преподавателя". */
export function plural(count, [one, few, many]) {
    const mod10 = count % 10;
    const mod100 = count % 100;
    const word = mod10 === 1 && mod100 !== 11 ? one
        : mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? few
        : many;
    return `${count} ${word}`;
}

export const SERVICE_NAMES = { backend: "Бэкенд", telegram: "Telegram-бот", vk: "VK-бот", worker: "Воркер" };

/** Понятные названия событий для журнала админки и последних действий пользователя. */
const EVENT_NAMES = {
    "admin.login": "Вход в админку",
    "admin.login_failed": "Неверный пароль от админки",
    "admin.login_rate_limited": "Вход в админку временно заблокирован",
    "schedule_config.updated": "Сохранены справочники",
    "user.updated": "Изменён пользователь",
    "schedule.file_uploaded": "Загружен файл расписания",
    "schedule.file_deleted": "Удалён файл расписания",
    "schedule.university_updated": "Обновлено расписание университета",
    "schedule.college_updated": "Обновлено расписание колледжа",
    "schedule.import_failed": "Импорт расписания не удался",
    "schedule.automatic_update_failed": "Автообновление колледжа не удалось",
    "schedule.requested": "Открыл расписание",
    "schedule.target_selected": "Выбрал расписание",
    "schedule.view": "Листал расписание",
    "settings.default_changed": "Сменил выбор по умолчанию",
    "bot.update": "Действие в боте",
    "command.start": "Команда /start",
    "command.help": "Команда /help",
    "command.default": "Команда /default",
    "command.admin": "Позвал админа",
    "user.bot_blocked": "Заблокировал бота",
    "user.topic_created": "Создан топик в админском чате",
    "backend.unavailable": "Бэкенд недоступен",
    "callback.retry_after": "Telegram ограничил частоту",
    "callback.network_error": "Сбой сети Telegram",
    "callback.bad_request": "Telegram отклонил запрос",
};

export const eventName = (event) => EVENT_NAMES[event] ?? event;

/** Когда пользовался ботом: «12 мин назад» в пределах суток, дальше «вчера», «5 дн. назад», «3 мес. назад». */
export function formatSeen(value) {
    if (!value) return "нет данных";
    return Date.now() - new Date(value) < 86_400_000 ? formatAgo(value) : formatAge(value);
}

/** «14:05:32» сегодня, «5 дек, 14:05» — в другие дни. */
export function formatTime(value) {
    const date = new Date(value);
    const today = new Date().toDateString() === date.toDateString();
    return today
        ? date.toLocaleTimeString("ru-RU")
        : date.toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** «только что», «5 мин назад», «3 ч назад», «2 дн. назад» */
export function formatAgo(value) {
    const seconds = Math.max(0, (Date.now() - new Date(value)) / 1000);
    if (seconds < 60) return "только что";
    if (seconds < 3600) return `${Math.floor(seconds / 60)} мин назад`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)} ч назад`;
    return `${Math.floor(seconds / 86400)} дн. назад`;
}

// Служебные поля записей лога, которые в кратком описании только мешают.
const HIDDEN_LOG_FIELDS = new Set(["logger", "client", "exception", "message", "stack", "detail"]);

/** Строка трейсбека с самим исключением («ValueError: …»), а не служебная приписка после неё. */
function exceptionLine(text) {
    const lines = String(text).trim().split("\n").map((line) => line.trim()).filter(Boolean);
    return lines.findLast((line) => /^[\w.]+(Error|Exception|Exit|Interrupt|Warning)\b/.test(line)) ?? lines.at(-1) ?? "";
}

/** Краткое описание записи лога в одну строку: сообщение, ошибка или поля вида ключ=значение. */
export function logSummary(record) {
    const { data } = record;
    const parts = [];
    if (data.message) parts.push(String(data.message));
    if (data.detail) parts.push(String(data.detail));
    if (data.exception) parts.push(exceptionLine(data.exception));
    for (const [key, value] of Object.entries(data)) {
        if (HIDDEN_LOG_FIELDS.has(key) || value === null || value === "") continue;
        parts.push(`${key}=${typeof value === "object" ? JSON.stringify(value) : value}`);
    }
    return parts.join(" · ");
}
