class Raw {
    constructor(value) {
        this.value = value;
    }
}

/** Вставить строку в шаблон как есть, без экранирования. */
export const raw = (value) => new Raw(value);

const escape = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

function piece(value) {
    if (value instanceof Raw) return value.value;
    if (Array.isArray(value)) return value.map(piece).join("");
    if (value === false || value === null || value === undefined) return "";
    return escape(value);
}

/** Шаблон, в котором все подстановки экранируются, кроме вложенных шаблонов h`` и raw(). */
export function h(strings, ...values) {
    return raw(strings.reduce((out, s, i) => out + s + (i < values.length ? piece(values[i]) : ""), ""));
}

/** Атрибут без значения (disabled, checked), если условие выполняется. */
export const attr = (condition, name) => (condition ? raw(name) : "");

export const app = document.getElementById("app");

export function render(template, root = app) {
    root.innerHTML = template.value;
}

export const $ = (selector, root = app) => root.querySelector(selector);
export const $$ = (selector, root = app) => [...root.querySelectorAll(selector)];

const toastBox = document.getElementById("toast");
let toastTimer;

export function toast(message, isError = false) {
    toastBox.textContent = message;
    toastBox.className = `show${isError ? " error" : ""}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
        toastBox.className = "";
    }, isError ? 6000 : 2500);
}

/** Блокирует кнопку и показывает на ней загрузку, пока выполняется action. */
export async function busy(button, action) {
    button.disabled = true;
    button.classList.add("loading");
    try {
        return await action();
    } finally {
        button.disabled = false;
        button.classList.remove("loading");
    }
}
