import { api } from "./api.js";
import { h, render } from "./dom.js";
import { formatDay, WEEK_NAMES } from "./format.js";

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
    render(h`<a href="#/schedule?tab=main">
        ${formatDay(now)} · ${sunday ? "завтра " : ""}<b>${WEEK_NAMES[today.week_type]}</b></a>`, box);
}
