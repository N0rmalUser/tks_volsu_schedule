import { api } from "./api.js";
import { capitalize, formatDay, WEEK_NAMES } from "./format.js";
import { h, render } from "./dom.js";

const box = document.getElementById("week");

export async function refreshWeek() {
    let today;
    try {
        today = await api("GET", "/calendar/today");
    } catch {
        box.textContent = "";
        return;
    }

    // В воскресенье бот уже показывает понедельник следующей недели.
    const now = new Date();
    const sunday = now.getDay() === 0;
    render(h`<a href="#/schedule?tab=main" title="Какую неделю показывает бот">
        <i class="frac ${today.week_type}" aria-hidden="true"></i>
        <span class="week-name">${sunday ? "Завтра " + WEEK_NAMES[today.week_type] : capitalize(WEEK_NAMES[today.week_type])}</span>
        <span class="date">${formatDay(now)}</span></a>`, box);
}
