import { $, $$, h, toast } from "../../dom.js";
import { alreadyHas, SEPARATOR, settings } from "./state.js";

export const LISTS = {
    groups: {
        title: "Группы",
        add: "Добавить группу",
        hint: "Enter в пустом поле добавляет пустую кнопку — перенос на следующую строку.",
    },
    rooms: {
        title: "Аудитории",
        add: "Добавить аудиторию",
    },
};

export function render(key) {
    const meta = LISTS[key];
    const items = settings.state[key];
    return h`<div class="card">
        <div class="card-head">
            <h2>${meta.title}</h2>
            <span class="label">${items.filter((item) => item !== SEPARATOR).length}</span>
        </div>
        ${meta.hint ? h`<p class="hint">${meta.hint}</p>` : ""}
        <div class="tiles">
            ${items.map((item, index) => h`<div class="tile${item === SEPARATOR ? " separator" : ""}" draggable="true"
                    data-list="${key}" data-index="${index}" title="Перетащите, чтобы переставить; двойной клик — переименовать">
                <span>${item === SEPARATOR ? "пустая кнопка" : item}</span>
                <button type="button" class="x" data-remove-item title="Удалить">×</button>
            </div>`)}
            <div class="tile add"><input data-add-list="${key}" placeholder="+ ${meta.add}"></div>
        </div>
    </div>`;
}

export function click(button) {
    if (!("removeItem" in button.dataset)) return false;
    const tile = button.closest(".tile");
    settings.state[tile.dataset.list].splice(Number(tile.dataset.index), 1);
    settings.rerender();
    return true;
}

export function keydown(event) {
    const input = event.target;
    const key = input.dataset.addList;
    if (!key || event.key !== "Enter") return false;
    event.preventDefault();

    const value = input.value.trim();
    const list = settings.state[key];
    if (!value) {
        if (key !== "groups") return true;
        list.push(SEPARATOR);
    } else {
        if (alreadyHas(list, value, toast)) return true;
        list.push(value);
    }
    settings.rerender(`[data-add-list="${key}"]`);
    return true;
}

/** Двойной клик и перетаскивание вешаются один раз на корень страницы. */
export function setup(root) {
    root.addEventListener("dblclick", rename);
    setupDragAndDrop(root);
}

function rename(event) {
    const tile = event.target.closest(".tile[data-list]");
    if (!tile || tile.classList.contains("separator") || $("input", tile)) return;

    const list = settings.state[tile.dataset.list];
    const index = Number(tile.dataset.index);
    tile.draggable = false;
    inlineEdit($("span", tile), list[index], (value) => {
        if (!alreadyHas(list, value, toast)) list[index] = value;
    });
}

/** Заменяет текст полем ввода. commit(value) вызывается, если значение изменилось; потом вкладка перерисовывается. */
export function inlineEdit(element, value, commit) {
    if (element.tagName === "INPUT") return;
    const input = document.createElement("input");
    input.value = value;
    element.replaceWith(input);
    input.focus();
    input.select();

    let done = false;
    const finish = (save) => {
        if (done) return;
        done = true;
        const next = input.value.trim();
        if (save && next && next !== value) commit(next);
        settings.rerender();
    };
    input.addEventListener("keydown", (e) => {
        e.stopPropagation();
        if (e.key === "Enter") finish(true);
        if (e.key === "Escape") finish(false);
    });
    input.addEventListener("blur", () => finish(true));
}

function setupDragAndDrop(root) {
    let drag = null;
    const tileOf = (event) => event.target.closest?.(".tile[data-list]");

    root.addEventListener("dragstart", (event) => {
        const tile = tileOf(event);
        if (!tile) return;
        drag = { list: tile.dataset.list, index: Number(tile.dataset.index) };
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", "");
        tile.classList.add("dragging");
    });
    root.addEventListener("dragover", (event) => {
        const tile = tileOf(event);
        if (!tile || tile.dataset.list !== drag?.list) return;
        event.preventDefault();
        $$(".drop-target", root).forEach((t) => t !== tile && t.classList.remove("drop-target"));
        tile.classList.add("drop-target");
    });
    root.addEventListener("dragleave", (event) => tileOf(event)?.classList.remove("drop-target"));
    root.addEventListener("drop", (event) => {
        const tile = tileOf(event);
        if (!tile || !drag || tile.dataset.list !== drag.list) return;
        event.preventDefault();
        const list = settings.state[drag.list];
        const [item] = list.splice(drag.index, 1);
        list.splice(Number(tile.dataset.index), 0, item);
        settings.rerender();
    });
    root.addEventListener("dragend", () => {
        drag = null;
        $$(".dragging, .drop-target", root).forEach((t) => t.classList.remove("dragging", "drop-target"));
    });
}
