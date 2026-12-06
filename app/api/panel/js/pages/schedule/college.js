import { h, toast } from "../../dom.js";
import { settings } from "./state.js";

/** Разбирает правила на условия и «остальные пары». Правила после первого «для всех пар» никогда не срабатывали. */
function split(rules) {
    const fallbackIndex = rules.findIndex((rule) => !rule.subject_contains);
    const effective = fallbackIndex < 0 ? rules : rules.slice(0, fallbackIndex);
    return {
        conditions: effective.map((rule) => ({ subject: rule.subject_contains, teacher: rule.teacher })),
        fallback: fallbackIndex < 0 ? "" : rules[fallbackIndex].teacher,
    };
}

function join({ conditions, fallback }) {
    const rules = conditions.map(({ subject, teacher }) => ({ teacher, subject_contains: subject }));
    if (fallback) rules.push({ teacher: fallback, subject_contains: null });
    return rules;
}

/** Приводит правила к виду «условия, потом остальные» — и в сохранённой копии, чтобы не было ложных изменений. */
export function normalize(config) {
    for (const [owner, rules] of Object.entries(config.substitute_college)) {
        config.substitute_college[owner] = join(split(rules));
    }
}

function update(owner, change) {
    const parts = split(settings.state.substitute_college[owner]);
    change(parts);
    settings.state.substitute_college[owner] = join(parts);
}

export function render() {
    const blocks = Object.entries(settings.state.substitute_college);
    return h`<div class="card">
        <h2>Замены в колледже</h2>
        <p class="hint">Условия проверяются сверху вниз: срабатывает первое, чей текст есть в названии предмета.</p>
        ${blocks.length ? blocks.map(([owner, rules]) => renderBlock(owner, split(rules))) : h`<p class="empty">Пока пусто.</p>`}
        <form class="add-form" data-add-owner style="margin-top:12px">
            <input name="owner" list="dl-college" placeholder="Преподаватель колледжа" required>
            <button>Добавить преподавателя</button>
        </form>
    </div>`;
}

function renderBlock(owner, { conditions, fallback }) {
    return h`<div class="rule-block">
        <div class="rule-head">
            <span class="label">Пары преподавателя</span> <span class="chip key">${owner}</span>
            <button type="button" class="x" data-remove-owner="${owner}" title="Удалить все замены преподавателя">×</button>
        </div>
        <ol class="rules">
            ${conditions.map((rule, index) => h`<li>
                <span>если в названии предмета есть</span> <span class="chip plain">«${rule.subject}»</span>
                <span>→ ведёт</span> <span class="chip key">${rule.teacher}</span>
                <button type="button" class="x" data-remove-condition="${owner}" data-index="${index}" title="Удалить условие">×</button>
            </li>`)}
        </ol>
        <form class="add-form" data-add-condition="${owner}">
            <input name="subject" placeholder="Текст в названии предмета" required>
            <input name="teacher" list="dl-people" placeholder="Кто ведёт" required>
            <button>Добавить условие</button>
        </form>
        <label class="fallback">
            <span>${conditions.length ? "Остальные пары ведёт" : "Все пары ведёт"}</span>
            <input data-fallback="${owner}" list="dl-people" value="${fallback}" placeholder="сам(а) — ${owner}">
        </label>
    </div>`;
}

export function click(button) {
    const data = button.dataset;
    if (data.removeOwner) {
        delete settings.state.substitute_college[data.removeOwner];
    } else if (data.removeCondition) {
        update(data.removeCondition, (parts) => parts.conditions.splice(Number(data.index), 1));
    } else {
        return false;
    }
    settings.rerender();
    return true;
}

export function submit(form) {
    const field = (name) => form.elements[name].value.trim();

    if ("addOwner" in form.dataset) {
        const owner = field("owner");
        if (!owner) return true;
        if (owner in settings.state.substitute_college) {
            toast(`«${owner}» уже есть`, true);
            return true;
        }
        settings.state.substitute_college[owner] = [];
        settings.rerender(`[data-add-condition="${CSS.escape(owner)}"] input`);
        return true;
    }

    const owner = form.dataset.addCondition;
    if (!owner) return false;
    const [subject, teacher] = [field("subject"), field("teacher")];
    if (!subject || !teacher) return true;
    update(owner, (parts) => parts.conditions.push({ subject, teacher }));
    settings.rerender(`[data-add-condition="${CSS.escape(owner)}"] input`);
    return true;
}

/** Поле «Остальные пары ведёт»: сохраняется при уходе из поля или по Enter. */
export function change(input) {
    const owner = input.dataset.fallback;
    if (!owner) return false;
    const value = input.value.trim();
    update(owner, (parts) => {
        parts.fallback = value === owner ? "" : value;
    });
    settings.rerender();
    return true;
}

export function keydown(event) {
    if (!event.target.dataset.fallback || event.key !== "Enter") return false;
    event.preventDefault();
    event.target.blur();
    return true;
}

/** Перед сохранением: преподаватели без единого правила не нужны. */
export function cleanup(payload) {
    for (const [owner, rules] of Object.entries(payload.substitute_college)) {
        if (!rules.length) delete payload.substitute_college[owner];
    }
}
