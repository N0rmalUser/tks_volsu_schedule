const API = "/api/v1";

export const AUTH_REQUIRED = "auth-required";

export class ApiError extends Error {
    constructor(status, message) {
        super(message);
        this.status = status;
    }
}

async function errorText(response) {
    try {
        const data = await response.json();
        if (typeof data.detail === "string") return data.detail;
        if (Array.isArray(data.detail)) {
            return data.detail.map((e) => `${e.loc.slice(1).join(" → ")}: ${e.msg}`).join("\n");
        }
    } catch {
    }
    return `Ошибка сервера (${response.status})`;
}

export async function api(method, path, body, { binary = false } = {}) {
    const init = { method, headers: {}, credentials: "same-origin" };
    if (body !== undefined) {
        init.body = binary ? body : JSON.stringify(body);
        init.headers["Content-Type"] = binary ? "application/octet-stream" : "application/json";
    }

    let response;
    try {
        response = await fetch(API + path, init);
    } catch {
        throw new ApiError(0, "Бэкенд недоступен");
    }

    if (response.status === 401 && path !== "/auth/login") {
        window.dispatchEvent(new Event(AUTH_REQUIRED));
        throw new ApiError(401, "Нужно войти заново");
    }
    if (!response.ok) throw new ApiError(response.status, await errorText(response));
    return response.status === 204 ? null : response.json();
}
