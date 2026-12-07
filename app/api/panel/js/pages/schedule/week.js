import { h } from "../../dom.js";
import { capitalize, WEEK_NAMES } from "../../format.js";
import { settings } from "./state.js";

const flip = (week) => (week === "odd" ? "even" : "odd");

/** Неделя, которую бот покажет сегодня при настройке на экране (ещё не сохранённой). */
function currentWeek() {
    const { saved, state, today } = settings;
    return state.numerator === saved.numerator ? today.week_type : flip(today.week_type);
}

export function render() {
    const week = currentWeek();
    const sunday = new Date().getDay() === 0;
    return h`<div class="card">
        <h2>Какая сейчас неделя</h2>
        ${sunday ? h`<p class="hint">Сегодня воскресенье — бот уже показывает следующую неделю</p>` : ""}
        <div class="segmented big">${["odd", "even"].map((value) =>
            h`<button type="button" data-week="${value}" class="${week === value ? "on" : ""}"><i class="frac ${value}" aria-hidden="true"></i>${capitalize(WEEK_NAMES[value])}</button>`)}</div>
    </div>`;
}

export function click(button) {
    const week = button.dataset.week;
    if (!week) return false;
    const { saved, today } = settings;
    settings.state.numerator = week === today.week_type ? saved.numerator : 1 - saved.numerator;
    settings.rerender();
    return true;
}
