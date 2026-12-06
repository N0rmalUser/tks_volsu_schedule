import { api } from "../../api.js";
import { $, busy, h, render, toast } from "../../dom.js";
import { refreshWeek } from "../../header.js";
import { routeParams, setLeaveGuard } from "../../router.js";
import * as college from "./college.js";
import * as files from "./files.js";
import * as lists from "./lists.js";
import * as maps from "./maps.js";
import { clone, isDirty, people, SEPARATOR, settings } from "./state.js";
import * as students from "./students.js";
import * as teachers from "./teachers.js";
import * as week from "./week.js";

const FILES_TAB = "files";

const TABS = {
    [FILES_TAB]: { title: "Файлы и обновление", sections: [] },
    main: { title: "Основное", sections: ["week", "groups", "teachers", "rooms"] },
    special: { title: "Особые случаи", sections: ["students", "substitute", "substitute_college", "aliases", "parent_rooms"] },
};

const MODULES = [week, lists, teachers, students, maps, college];

function renderSection(key) {
    if (key === "week") return week.render();
    if (key === "teachers") return teachers.render();
    if (key === "students") return students.render();
    if (key === "substitute_college") return college.render();
    if (key in lists.LISTS) return lists.render(key);
    return maps.render(key);
}

async function load() {
    const [config, today] = await Promise.all([api("GET", "/admin/settings/schedule"), api("GET", "/calendar/today")]);
    college.normalize(config);
    teachers.normalize(config);
    settings.saved = config;
    settings.state = clone(config);
    settings.today = today;
}

export async function schedulePage() {
    await load();
    settings.rerender = renderSettings;
    const tab = routeParams().get("tab");
    settings.tab = tab in TABS ? tab : FILES_TAB;
    setLeaveGuard((silent) => !isDirty() || (!silent && confirm("Есть несохранённые изменения. Уйти со страницы?")));

    render(h`
        <h1>Расписание</h1>
        <div class="tabs" id="tabs"></div>
        <div id="files" hidden></div>
        <div id="settings"></div>
        <div id="datalists"></div>
        <div class="save-bar" id="save-bar" hidden>
            <span>Есть несохранённые изменения</span>
            <button class="ghost" id="discard">Отменить</button>
            <button class="primary" id="save">Сохранить</button>
        </div>
    `);

    const root = $("#settings");
    const dispatch = (handler, argument) => MODULES.some((module) => module[handler]?.(argument));
    root.addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (button) dispatch("click", button);
    });
    root.addEventListener("keydown", (event) => dispatch("keydown", event));
    root.addEventListener("change", (event) => dispatch("change", event.target));
    root.addEventListener("submit", (event) => {
        event.preventDefault();
        dispatch("submit", event.target);
    });
    lists.setup(root);
    teachers.setup(root);

    $("#tabs").addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;
        settings.tab = button.dataset.tab;
        renderSettings();
    });
    $("#discard").addEventListener("click", () => {
        settings.state = clone(settings.saved);
        renderSettings();
    });
    $("#save").addEventListener("click", (event) => save(event.currentTarget));

    renderSettings();
}

function renderDatalists() {
    const { groups, rooms, college_teachers: collegeTeachers } = settings.state;
    const list = (id, values) => h`<datalist id="dl-${id}">${values.map((v) => h`<option value="${v}">`)}</datalist>`;
    render(h`
        ${list("people", people())}
        ${list("college", collegeTeachers)}
        ${list("groups", groups.filter((group) => group !== SEPARATOR))}
        ${list("rooms", rooms)}
    `, $("#datalists"));
}

/** Перерисовывает вкладку. focus — селектор поля, в которое вернуть курсор после добавления. */
function renderSettings(focus) {
    render(h`${Object.entries(TABS).map(([key, tab]) =>
        h`<button type="button" data-tab="${key}" class="${settings.tab === key ? "on" : ""}">${tab.title}</button>`)}`, $("#tabs"));
    const filesTab = settings.tab === FILES_TAB;
    $("#files").hidden = !filesTab;
    $("#settings").hidden = filesTab;
    if (filesTab) {
        files.show($("#files")).catch((error) => {
            if (error.status !== 401) render(h`<div class="card"><p class="result error">${error.message}</p></div>`, $("#files"));
        });
    } else {
        render(h`${TABS[settings.tab].sections.map(renderSection)}`, $("#settings"));
    }
    renderDatalists();
    $("#save-bar").hidden = !isDirty();
    if (focus) $(focus)?.focus();
}

async function save(button) {
    const payload = clone(settings.state);
    maps.cleanup(payload);
    college.cleanup(payload);

    await busy(button, async () => {
        try {
            await api("PUT", "/admin/settings/schedule", payload);
            await load();
            renderSettings();
            refreshWeek();
            toast("Сохранено. Боты подхватят изменения в течение 5 минут");
        } catch (error) {
            toast(error.message, true);
        }
    });
}
