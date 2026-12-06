import { h, raw, toast } from "../../dom.js";
import { alreadyHas, settings } from "./state.js";

export const MAPS = {
    substitute: {
        title: "Замены",
        multi: true,
        keyList: "people",
        valueList: "people",
        keyLabel: "Преподаватель",
        valueLabel: "Чьи пары показывать",
    },
    aliases: {
        title: "Ошибки в ФИО",
        multi: false,
        keyList: "people",
        valueList: null,
        keyLabel: "Правильное ФИО",
        valueLabel: "Как написано в docx",
    },
    parent_rooms: {
        title: "Объединённые аудитории",
        multi: true,
        keyList: "rooms",
        valueList: "rooms",
        keyLabel: "Аудитория",
        valueLabel: "Какие аудитории показывать вместе с ней",
    },
};

const listAttr = (name) => (name ? raw(`list="dl-${name}"`) : "");

export function render(key) {
    const meta = MAPS[key];
    const entries = Object.entries(settings.state[key]);

    return h`<div class="card">
        <h2>${meta.title}</h2>
        <div class="entries">
            ${entries.length ? entries.map(([name, value]) => h`<div class="entry">
                <span class="chip key">${name}</span><span class="arrow">→</span>
                ${meta.multi
                    ? h`${value.map((item, index) => h`<span class="chip">${item}
                            <button type="button" class="x" data-remove-value="${key}" data-key="${name}" data-index="${index}" title="Убрать">×</button></span>`)}
                        <input class="chip-input" data-add-value="${key}" data-key="${name}" ${listAttr(meta.valueList)} placeholder="+ добавить">`
                    : h`<span class="chip plain">${value}</span>`}
                <button type="button" class="x" data-remove-entry="${key}" data-key="${name}" title="Удалить строку">×</button>
            </div>`) : h`<p class="empty">Пока пусто.</p>`}
        </div>
        <form class="add-form" data-add-entry="${key}">
            <input name="key" ${listAttr(meta.keyList)} placeholder="${meta.keyLabel}" required>
            <input name="value" ${listAttr(meta.valueList)} placeholder="${meta.valueLabel}" required>
            <button>Добавить</button>
        </form>
    </div>`;
}

export function click(button) {
    const data = button.dataset;
    if (data.removeValue) {
        settings.state[data.removeValue][data.key].splice(Number(data.index), 1);
    } else if (data.removeEntry) {
        delete settings.state[data.removeEntry][data.key];
    } else {
        return false;
    }
    settings.rerender();
    return true;
}

export function keydown(event) {
    const input = event.target;
    const field = input.dataset.addValue;
    if (!field || event.key !== "Enter") return false;
    event.preventDefault();

    const { key } = input.dataset;
    const value = input.value.trim();
    const values = settings.state[field][key];
    if (!value || alreadyHas(values, value, toast)) return true;
    values.push(value);
    settings.rerender(`[data-add-value="${field}"][data-key="${CSS.escape(key)}"]`);
    return true;
}

export function submit(form) {
    const name = form.dataset.addEntry;
    if (!name) return false;
    const key = form.elements.key.value.trim();
    const value = form.elements.value.value.trim();
    if (!key || !value) return true;

    const map = settings.state[name];
    if (MAPS[name].multi) {
        const values = map[key] ?? [];
        if (!values.includes(value)) values.push(value);
        map[key] = values;
    } else {
        if (key in map) toast(`Для «${key}» значение заменено`);
        map[key] = value;
    }
    settings.rerender(`[data-add-entry="${name}"] input`);
    return true;
}

/** Перед сохранением: строки, в которых не осталось значений, не нужны. */
export function cleanup(payload) {
    for (const [name, meta] of Object.entries(MAPS)) {
        if (!meta.multi) continue;
        for (const [key, values] of Object.entries(payload[name])) if (!values.length) delete payload[name][key];
    }
}
