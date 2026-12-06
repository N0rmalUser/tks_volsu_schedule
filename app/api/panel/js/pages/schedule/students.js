import { h, toast } from "../../dom.js";
import { settings } from "./state.js";

function splitGroup(value) {
    const match = value.match(/^(.*)\.(\d+)$/);
    return match ? { group: match[1], subgroup: match[2] } : { group: value, subgroup: "" };
}

export function render() {
    const entries = Object.entries(settings.state.students);
    return h`<div class="card">
        <h2>Сотрудники-студенты</h2>
        <p class="hint">В расписании сотрудника показываются и пары указанной группы.</p>
        <div class="entries">
            ${entries.length ? entries.map(([name, value]) => {
                const { group, subgroup } = splitGroup(value);
                return h`<div class="entry">
                    <span class="chip key">${name}</span><span class="arrow">учится в</span>
                    <span class="chip plain">${group}</span>
                    ${subgroup ? h`<span class="chip plain">${subgroup} подгруппа</span>` : ""}
                    <button type="button" class="x" data-remove-student="${name}" title="Удалить строку">×</button>
                </div>`;
            }) : h`<p class="empty">Пока пусто.</p>`}
        </div>
        <form class="add-form" data-add-student>
            <input name="name" list="dl-people" placeholder="ФИО сотрудника" required>
            <input name="group" list="dl-groups" placeholder="Группа" required>
            <input name="subgroup" class="narrow" type="number" min="1" max="9" placeholder="Подгруппа">
            <button>Добавить</button>
        </form>
    </div>`;
}

export function click(button) {
    const name = button.dataset.removeStudent;
    if (name === undefined) return false;
    delete settings.state.students[name];
    settings.rerender();
    return true;
}

export function submit(form) {
    if (!("addStudent" in form.dataset)) return false;
    const field = (name) => form.elements[name].value.trim();
    const [name, group, subgroup] = [field("name"), field("group"), field("subgroup")];
    if (!name || !group) return true;

    const { students } = settings.state;
    if (name in students) toast(`Для «${name}» группа заменена`);
    students[name] = subgroup ? `${group}.${subgroup}` : group;
    settings.rerender("[data-add-student] input");
    return true;
}
