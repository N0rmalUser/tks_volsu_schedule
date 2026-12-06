export const SEPARATOR = "-";

export const settings = {
    saved: null,
    state: null,
    today: null,
    tab: "files",
    rerender: (_focus) => {},
};

export const clone = (value) => JSON.parse(JSON.stringify(value));

export const isDirty = () => JSON.stringify(settings.state) !== JSON.stringify(settings.saved);

/** Все ФИО из справочников — для подсказок в полях ввода. */
export function people() {
    const { teachers, students, college_teachers: college } = settings.state;
    return [...new Set([...teachers, ...Object.keys(students), ...college])].sort((a, b) => a.localeCompare(b, "ru"));
}

/** Повтор не добавляется: возвращает true, если значение уже есть (и показывает это). */
export function alreadyHas(values, value, toast) {
    if (!values.includes(value)) return false;
    toast(`«${value}» уже есть`, true);
    return true;
}
