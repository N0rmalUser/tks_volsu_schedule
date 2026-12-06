import { attr, h, toast } from "../../dom.js";
import { inlineEdit } from "./lists.js";
import { alreadyHas, settings } from "./state.js";

const byName = (a, b) => a.localeCompare(b, "ru");

/** Преподаватель колледжа без отметки в общем списке потерялся бы в интерфейсе — добавляем его в список. */
export function normalize(config) {
    for (const name of config.college_teachers) {
        if (!config.teachers.includes(name)) config.teachers.push(name);
    }
}

export function render() {
    const { teachers, college_teachers: college } = settings.state;
    return h`<div class="card">
        <div class="card-head">
            <h2>Преподаватели</h2>
            <span class="label">${teachers.length} · из них в колледже ${college.length}</span>
        </div>
        ${teachers.length ? h`<div class="people">${[...teachers].sort(byName).map((name) => {
            const inCollege = college.includes(name);
            return h`<div class="person${inCollege ? " college" : ""}" data-teacher="${name}">
                <span class="name" title="${name} — двойной клик, чтобы переименовать">${name}</span>
                <label class="college-toggle" title="Пары загружаются из API колледжа">
                    <input type="checkbox" data-college-toggle ${attr(inCollege, "checked")}>колледж</label>
                <button type="button" class="x" data-remove-teacher title="Удалить">×</button>
            </div>`;
        })}</div>` : h`<p class="empty">Пока пусто.</p>`}
        <form class="add-form" data-add-teacher style="margin-top:12px">
            <input name="name" placeholder="Иванов И.И." required>
            <label class="college-toggle" title="Пары загружаются из API колледжа"><input type="checkbox" name="college">колледж</label>
            <button>Добавить преподавателя</button>
        </form>
    </div>`;
}

const nameOf = (element) => element.closest("[data-teacher]")?.dataset.teacher;

function remove(list, value) {
    const index = list.indexOf(value);
    if (index >= 0) list.splice(index, 1);
}

export function click(button) {
    if (!("removeTeacher" in button.dataset)) return false;
    const name = nameOf(button);
    remove(settings.state.teachers, name);
    remove(settings.state.college_teachers, name);
    settings.rerender();
    return true;
}

export function change(input) {
    if (!("collegeToggle" in input.dataset)) return false;
    const name = nameOf(input);
    if (input.checked) settings.state.college_teachers.push(name);
    else remove(settings.state.college_teachers, name);
    settings.rerender();
    return true;
}

export function submit(form) {
    if (!("addTeacher" in form.dataset)) return false;
    const name = form.elements.name.value.trim();
    if (!name || alreadyHas(settings.state.teachers, name, toast)) return true;
    settings.state.teachers.push(name);
    if (form.elements.college.checked) settings.state.college_teachers.push(name);
    settings.rerender("[data-add-teacher] input[name=name]");
    return true;
}

/** Переименование меняет имя и в отметке колледжа, и в заменах колледжа. */
function rename(oldName, newName) {
    const { state } = settings;
    if (alreadyHas(state.teachers, newName, toast)) return;
    state.teachers[state.teachers.indexOf(oldName)] = newName;
    const collegeIndex = state.college_teachers.indexOf(oldName);
    if (collegeIndex >= 0) state.college_teachers[collegeIndex] = newName;
    if (oldName in state.substitute_college && !(newName in state.substitute_college)) {
        state.substitute_college[newName] = state.substitute_college[oldName];
        delete state.substitute_college[oldName];
    }
}

export function setup(root) {
    root.addEventListener("dblclick", (event) => {
        const span = event.target.closest(".person .name");
        if (!span) return;
        const name = nameOf(span);
        inlineEdit(span, name, (value) => rename(name, value));
    });
}
