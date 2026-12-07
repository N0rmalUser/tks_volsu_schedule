import { h } from "./dom.js";

const HEIGHT = 180;
const PAD = { top: 14, right: 12, bottom: 24, left: 40 };
const BAR_MAX = 24;
const GAP = 2;

const tip = document.createElement("div");
tip.className = "chart-tip";
tip.hidden = true;
document.body.append(tip);

/** rows: [{ color, value, label, line }] — значение главное, название серии второстепенно. */
export function showTip(event, title, rows) {
    tip.replaceChildren();
    const head = document.createElement("div");
    head.className = "tip-title";
    head.textContent = title;
    tip.append(head);
    for (const row of rows) {
        const line = document.createElement("div");
        line.className = "tip-row";
        if (row.color) {
            const key = document.createElement("i");
            key.className = row.line ? "key line" : "key";
            key.style.background = row.color;
            line.append(key);
        }
        const value = document.createElement("b");
        value.textContent = row.value;
        const label = document.createElement("span");
        label.textContent = row.label ?? "";
        line.append(value, label);
        tip.append(line);
    }
    tip.hidden = false;
    const { innerWidth, innerHeight } = window;
    const rect = tip.getBoundingClientRect();
    const x = Math.min(event.clientX + 14, innerWidth - rect.width - 8);
    const y = event.clientY + 14 + rect.height > innerHeight ? event.clientY - rect.height - 10 : event.clientY + 14;
    tip.style.left = `${Math.max(8, x)}px`;
    tip.style.top = `${Math.max(8, y)}px`;
}

export function hideTip() {
    tip.hidden = true;
}

const color = (name) => `var(--s-${name})`;

export function formatNumber(value) {
    if (value == null) return "—";
    if (Math.abs(value) >= 10000) return `${(value / 1000).toFixed(value >= 100000 ? 0 : 1).replace(".", ",")}K`;
    return Math.round(value).toLocaleString("ru-RU");
}

/** Круглый верх шкалы и шаг делений: 0, 5, 10, 15 — не больше 4 делений. */
function scale(max) {
    if (max <= 0) return { top: 4, step: 1 };
    const raw = max / 3;
    const power = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw);
    const niceStep = step < 1 ? 1 : step;
    return { top: Math.ceil(max / niceStep) * niceStep, step: niceStep };
}

function frame(width, count, height = HEIGHT) {
    const plotWidth = width - PAD.left - PAD.right;
    const band = plotWidth / count;
    return {
        width,
        height,
        band,
        x: (index) => PAD.left + band * (index + 0.5),
        plotBottom: height - PAD.bottom,
        plotHeight: height - PAD.top - PAD.bottom,
    };
}

function axes(f, { top, step }, labels) {
    const y = (value) => f.plotBottom - (value / top) * f.plotHeight;
    const grid = [];
    for (let value = 0; value <= top + 1e-9; value += step) {
        grid.push(h`<line class="grid${value === 0 ? " base" : ""}" x1="${PAD.left}" x2="${f.width - PAD.right}" y1="${y(value)}" y2="${y(value)}"/>
            <text class="tick" x="${PAD.left - 6}" y="${y(value) + 4}" text-anchor="end">${formatNumber(value)}</text>`);
    }
    // Подписи прореживаются так, чтобы между ними было не меньше 64px; пустые подписи не в счёт.
    const filled = labels.map((label, index) => (label ? index : -1)).filter((index) => index >= 0);
    const fit = Math.max(2, Math.floor((f.width - PAD.left) / 64));
    const every = Math.max(1, Math.ceil(filled.length / fit));
    const xLabels = filled.filter((_, position) => position % every === 0).map((index) =>
        h`<text class="tick" x="${f.x(index)}" y="${f.height - 6}" text-anchor="middle">${labels[index]}</text>`);
    return h`${grid}${xLabels}`;
}

function responsive(container, draw) {
    let lastWidth = 0;
    const redraw = () => {
        const width = Math.floor(container.clientWidth);
        if (!width || width === lastWidth) return;
        lastWidth = width;
        draw(width);
    };
    new ResizeObserver(redraw).observe(container);
    redraw();
}

function legend(series) {
    return h`<div class="legend">${series.map((s) => h`<span><i class="key${s.line ? " line" : ""}" style="background:${color(s.key)}"></i>${s.label}${s.total != null ? h` <b>${formatNumber(s.total)}</b>` : ""}</span>`)}</div>`;
}

/** Прямоугольник с закруглённым верхом: к данным — скругление, у основания — прямой угол. */
function roundedTop(x, y, width, height, radius) {
    const r = Math.min(radius, height, width / 2);
    return `M${x},${y + height}V${y + r}Q${x},${y} ${x + r},${y}H${x + width - r}Q${x + width},${y} ${x + width},${y + r}V${y + height}Z`;
}

/**
 * series: [{ key, label, values }], складываются друг на друга.
 * labels — подписи интервалов под осью, titles — заголовки подсказок.
 */
export function columnChart(container, { series, labels, titles, unit = "", height = HEIGHT }) {
    const totals = labels.map((_, index) => series.reduce((sum, s) => sum + (s.values[index] ?? 0), 0));
    const max = Math.max(...totals);
    const peak = max > 0 ? totals.indexOf(max) : -1;

    responsive(container, (width) => {
        const f = frame(width, labels.length, height);
        const sc = scale(max);
        const y = (value) => (value / sc.top) * f.plotHeight;
        const barWidth = Math.max(2, Math.min(BAR_MAX, f.band - GAP * 2));

        const columns = labels.map((_, index) => {
            let base = f.plotBottom;
            const visible = series.filter((s) => (s.values[index] ?? 0) > 0);
            const marks = visible.map((s, position) => {
                const height = y(s.values[index]);
                const isTop = position === visible.length - 1;
                // Зазор цвета фона между сегментами, без обводок.
                const drawn = position > 0 ? Math.max(0.5, height - GAP) : height;
                const top = base - drawn;
                base -= height;
                const x = f.x(index) - barWidth / 2;
                return isTop
                    ? h`<path d="${roundedTop(x, top, barWidth, drawn, 4)}" fill="${color(s.key)}"/>`
                    : h`<rect x="${x}" y="${top}" width="${barWidth}" height="${drawn}" fill="${color(s.key)}"/>`;
            });
            const label = index === peak
                ? h`<text class="value" x="${f.x(index)}" y="${f.plotBottom - y(max) - 5}" text-anchor="middle">${formatNumber(max)}</text>`
                : "";
            return h`<g class="column" data-index="${index}">${marks}${label}
                <rect class="hit" x="${f.x(index) - f.band / 2}" y="${PAD.top}" width="${f.band}" height="${f.plotHeight}"/></g>`;
        });

        container.innerHTML = h`<svg class="chart" width="${width}" height="${height}" role="img">
            ${axes(f, sc, labels)}${columns}</svg>
            ${series.length > 1 ? legend(series.map((s) => ({ ...s, total: s.values.reduce((a, b) => a + (b ?? 0), 0) }))) : ""}`.value;

        container.querySelectorAll(".column").forEach((group) => {
            const index = Number(group.dataset.index);
            group.addEventListener("pointermove", (event) => showTip(event, titles[index], [
                ...series.map((s) => ({ color: color(s.key), value: `${formatNumber(s.values[index] ?? 0)}${unit}`, label: s.label })),
                ...(series.length > 1 ? [{ value: formatNumber(totals[index]), label: "всего" }] : []),
            ]));
            group.addEventListener("pointerleave", hideTip);
        });
    });
}

/** series: [{ key, label, values }], null — нет данных (линия прерывается). */
export function lineChart(container, { series, labels, titles, unit = "" }) {
    const max = Math.max(0, ...series.flatMap((s) => s.values.filter((v) => v != null)));

    responsive(container, (width) => {
        const f = frame(width, labels.length);
        const sc = scale(max);
        const y = (value) => f.plotBottom - (value / sc.top) * f.plotHeight;

        const lines = series.map((s) => {
            let d = "";
            let pen = false;
            s.values.forEach((value, index) => {
                if (value == null) {
                    pen = false;
                    return;
                }
                d += `${pen ? "L" : "M"}${f.x(index).toFixed(1)},${y(value).toFixed(1)}`;
                pen = true;
            });
            return h`<path class="line" d="${d}" stroke="${color(s.key)}"/>`;
        });

        // Подпись у конца линии — только если концы не налезают друг на друга.
        const ends = series.map((s) => {
            const index = s.values.findLastIndex((v) => v != null);
            return index < 0 ? null : { s, index, y: y(s.values[index]) };
        }).filter(Boolean);
        // Подписывается только верхний конец: нижние подписи ложатся на соседние линии.
        const top = ends.reduce((best, end) => (best && best.y <= end.y ? best : end), null);
        const endMarks = ends.map(({ s, index, y: endY }) => h`<circle class="dot" cx="${f.x(index)}" cy="${endY}" r="4" fill="${color(s.key)}"/>
            ${top?.s !== s ? "" : h`<text class="value" x="${f.x(index) - 8}" y="${endY - 8}" text-anchor="end">${formatNumber(s.values[index])}${unit}</text>`}`);

        container.innerHTML = h`<svg class="chart" width="${width}" height="${HEIGHT}" role="img">
            ${axes(f, sc, labels)}${lines}${endMarks}
            <line class="crosshair" y1="${PAD.top}" y2="${f.plotBottom}" visibility="hidden"/>
            <g class="hover-dots"></g>
            <rect class="hit" x="${PAD.left}" y="${PAD.top}" width="${width - PAD.left - PAD.right}" height="${f.plotHeight}"/></svg>
            ${series.length > 1 ? legend(series.map((s) => ({ ...s, line: true }))) : ""}`.value;

        const svg = container.querySelector("svg");
        const crosshair = svg.querySelector(".crosshair");
        const dots = svg.querySelector(".hover-dots");
        const hit = svg.querySelector(".hit");
        hit.addEventListener("pointermove", (event) => {
            const box = svg.getBoundingClientRect();
            const index = Math.max(0, Math.min(labels.length - 1, Math.floor((event.clientX - box.left - PAD.left) / f.band)));
            const x = f.x(index);
            crosshair.setAttribute("x1", x);
            crosshair.setAttribute("x2", x);
            crosshair.setAttribute("visibility", "visible");
            dots.innerHTML = h`${series.filter((s) => s.values[index] != null).map((s) => h`<circle class="dot" cx="${x}" cy="${y(s.values[index])}" r="4" fill="${color(s.key)}"/>`)}`.value;
            showTip(event, titles[index], series.map((s) => ({
                color: color(s.key),
                line: true,
                value: s.values[index] == null ? "нет данных" : `${formatNumber(s.values[index])}${unit}`,
                label: s.label,
            })));
        });
        hit.addEventListener("pointerleave", () => {
            crosshair.setAttribute("visibility", "hidden");
            dots.innerHTML = "";
            hideTip();
        });
    });
}

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];

/** matrix: 7 дней × 24 часа. Один оттенок: чем больше запросов, тем насыщеннее. */
export function heatmap(container, matrix, noun) {
    const max = Math.max(...matrix.flat());
    render();

    function render() {
        container.innerHTML = h`<div class="heatmap">
            <span></span>${Array.from({ length: 24 }, (_, hour) => h`<span class="hm-hour">${hour % 3 === 0 ? hour : ""}</span>`)}
            ${matrix.map((row, day) => h`<span class="hm-day">${WEEKDAYS[day]}</span>${row.map((value, hour) => {
                const share = max ? value / max : 0;
                const style = value ? `background:color-mix(in oklch, var(--s-seq) ${Math.round(12 + share * 88)}%, var(--surface))` : "";
                return h`<span class="hm-cell" data-day="${day}" data-hour="${hour}" style="${style}"></span>`;
            })}`)}
        </div>
        <div class="legend"><span>меньше</span><i class="hm-scale"></i><span>больше</span></div>`.value;
        container.querySelectorAll(".hm-cell").forEach((cell) => {
            const day = Number(cell.dataset.day);
            const hour = Number(cell.dataset.hour);
            cell.addEventListener("pointermove", (event) => showTip(event, `${WEEKDAYS[day]}, ${hour}:00–${hour + 1}:00`, [
                { value: formatNumber(matrix[day][hour]), label: noun },
            ]));
            cell.addEventListener("pointerleave", hideTip);
        });
    }
}

/** values: доля времени на связи по часам (null — данных нет), hours — подписи часов. */
export function uptimeStrip(values, hours) {
    return h`<div class="uptime">${values.map((value, index) => {
        const state = value == null ? "none" : value >= 0.98 ? "good" : value >= 0.5 ? "warn" : "bad";
        const text = value == null ? "нет данных" : `на связи ${Math.round(value * 100)}% часа`;
        return h`<span class="${state}" data-tip="${hours[index]} — ${text}"></span>`;
    })}</div>`;
}

/** Подсказки для элементов с data-tip внутри root. */
export function bindTips(root) {
    root.querySelectorAll("[data-tip]").forEach((element) => {
        element.addEventListener("pointermove", (event) => {
            const [title, ...rest] = element.dataset.tip.split(" — ");
            showTip(event, title, [{ value: rest.join(" — "), label: "" }]);
        });
        element.addEventListener("pointerleave", hideTip);
    });
}

/** items: [{ name, count }] — полоска показывает долю от самого большого. */
export function barList(items, { empty = "Пока нет данных", total } = {}) {
    if (!items.length) return h`<p class="empty">${empty}</p>`;
    const max = Math.max(...items.map((item) => item.count));
    return h`<ol class="bar-list">${items.map((item) => h`<li>
        <span class="name" title="${item.name}">${item.name}</span>
        <span class="count">${formatNumber(item.count)}${total ? h` <small>${Math.round((item.count / total) * 100)}%</small>` : ""}</span>
        <span class="track"><span style="width:${Math.max(2, (item.count / max) * 100)}%"></span></span>
    </li>`)}</ol>`;
}
