import { api } from "../../api.js";
import { $, $$, busy, h, render, toast } from "../../dom.js";
import { formatShortDate, formatSize, GROUP_TYPE_NAMES } from "../../format.js";

const FILES_URL = "/api/v1/admin/university/files/";

const IMPORTS = [
    ["university", "Университет"],
    ["college", "Колледж"],
];

let box = null;

export async function show(root) {
    box = root;
    const [stats, files] = await Promise.all([api("GET", "/admin/stats"), api("GET", "/admin/university/files")]);
    if (box !== root || root.hidden) return;
    const lessons = (kind) => stats.lessons_by_type[kind] ?? 0;

    render(h`
        <div class="two-cols">
            ${IMPORTS.map(([kind, title]) => h`<div class="card">
                <div class="card-head"><h2>${title}</h2><span class="label">${lessons(kind)} пар</span></div>
                <div class="row">
                    <button data-import="${kind}">Обновить расписание</button>
                    <span class="result" id="import-${kind}"></span>
                </div>
            </div>`)}
        </div>

        <div class="card">
            <div class="card-head"><h2>Файлы университета</h2><span class="label">${files.length} шт.</span></div>
            <label class="dropzone" id="dropzone">
                <input type="file" accept=".docx" multiple hidden>
                <span class="mouse">Перетащите docx-файлы сюда или <u>выберите на компьютере</u></span>
                <span class="touch"><u>Выбрать docx-файлы</u></span>
            </label>
            <div id="upload-banner"></div>
            ${files.length
                ? h`<div class="files">${files.map((file) => h`<div class="file">
                    <a href="${FILES_URL + encodeURIComponent(file.name)}" download="${file.name}" title="Скачать ${file.name}">
                        <b>${file.name.replace(/\.docx$/i, "")}</b><span>${formatSize(file.size)} · ${formatShortDate(file.modified)}</span>
                    </a>
                    <button class="x" data-delete="${file.name}" title="Удалить" aria-label="Удалить ${file.name}">×</button>
                </div>`)}</div>`
                : h`<p class="empty">Файлов пока нет</p>`}
        </div>
    `, root);

    $$("[data-import]", root).forEach((button) => button.addEventListener("click", () => runImport(button)));
    setupDropzone();
    $$("[data-delete]", root).forEach((button) => button.addEventListener("click", () => deleteFile(button.dataset.delete)));
}

function setupDropzone() {
    const dropzone = $("#dropzone", box);
    const input = $("input", dropzone);
    input.addEventListener("change", () => uploadFiles([...input.files]));
    dropzone.addEventListener("dragover", (event) => {
        event.preventDefault();
        dropzone.classList.add("over");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("over"));
    dropzone.addEventListener("drop", (event) => {
        event.preventDefault();
        dropzone.classList.remove("over");
        uploadFiles([...event.dataTransfer.files]);
    });
}

function showUploadBanner(text) {
    render(h`<div class="banner"><span class="grow">${text} Обновить расписание университета?</span>
        <button class="primary" id="banner-import">Обновить</button></div>`, $("#upload-banner", box));
    $("#banner-import", box).addEventListener("click", () => runImport($("[data-import='university']", box)));
}

async function runImport(button) {
    const kind = button.dataset.import;
    const result = $(`#import-${kind}`, box);
    result.className = "result";
    result.textContent = "Обновляю, это может занять пару минут…";
    $("#banner-import", box)?.setAttribute("disabled", "");

    await busy(button, async () => {
        try {
            const data = await api("POST", `/admin/imports/${kind}`);
            toast(`Расписание ${GROUP_TYPE_NAMES[kind]} обновлено`);
            await show(box);
            const fresh = $(`#import-${kind}`, box);
            if (fresh) {
                fresh.className = "result ok";
                fresh.textContent = `Готово: ${data.rows} пар`;
            }
        } catch (error) {
            result.className = "result error";
            result.textContent = error.message;
        }
    });
}

async function uploadFiles(files) {
    const docx = files.filter((file) => file.name.toLowerCase().endsWith(".docx"));
    const skipped = files.length - docx.length;
    if (!docx.length) {
        toast("Нужны файлы .docx", true);
        return;
    }

    $("#dropzone", box).textContent = `Загружаю ${docx.length} файл(ов)…`;
    const failed = [];
    for (const file of docx) {
        try {
            await api("PUT", `/admin/university/files/${encodeURIComponent(file.name)}`, file, { binary: true });
        } catch (error) {
            failed.push(`${file.name}: ${error.message}`);
        }
    }

    await show(box);
    const uploaded = docx.length - failed.length;
    if (failed.length || skipped) {
        const lines = [`Загружено: ${uploaded}`, ...failed, skipped ? `Пропущено не-docx: ${skipped}` : ""];
        toast(lines.filter(Boolean).join("\n"), true);
    }
    if (uploaded) showUploadBanner(`Загружено файлов: ${uploaded}.`);
}

async function deleteFile(name) {
    if (!confirm(`Удалить ${name}?`)) return;
    try {
        await api("DELETE", `/admin/university/files/${encodeURIComponent(name)}`);
        toast(`${name} удалён`);
        await show(box);
        showUploadBanner(`${name} удалён.`);
    } catch (error) {
        toast(error.message, true);
    }
}
