import { api, AUTH_REQUIRED } from "./api.js";
import { $, busy, h, render } from "./dom.js";
import { refreshWeek } from "./header.js";
import { logsPage } from "./pages/logs.js";
import { metricsPage } from "./pages/metrics.js";
import { schedulePage } from "./pages/schedule/index.js";
import { usersPage } from "./pages/users.js";
import { addRoute, canLeave, route, setLeaveGuard } from "./router.js";
import { setupChrome } from "./theme.js";

const topbar = document.querySelector(".sidebar");
setupChrome();

addRoute("/metrics", "metrics", metricsPage);
addRoute("/logs", "logs", logsPage);
addRoute("/users", "users", usersPage);
addRoute("/schedule", "schedule", schedulePage);

async function start() {
    const status = await api("GET", "/auth/me");
    if (!status.enabled) {
        topbar.hidden = true;
        render(h`<div class="card login"><h1>Админка отключена</h1>
            <p>Задайте <code>ADMIN_PASSWORD</code> в <code>.env</code> и перезапустите бэкенд.</p></div>`);
        return;
    }
    if (!status.authenticated) {
        showLogin();
        return;
    }

    topbar.hidden = false;
    refreshWeek();
    await route();
}

function showLogin() {
    topbar.hidden = true;
    setLeaveGuard(null);
    render(h`<div class="card login">
        <h1>Вход в админку</h1>
        <form>
            <input type="password" name="password" placeholder="Пароль" autocomplete="current-password" required autofocus>
            <button class="primary">Войти</button>
            <p class="result error" id="login-error"></p>
        </form>
    </div>`);

    const form = $("form");
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        await busy($("button", form), async () => {
            try {
                await api("POST", "/auth/login", { password: form.elements.password.value });
                await start();
            } catch (error) {
                $("#login-error").textContent = error.message;
                form.elements.password.select();
            }
        });
    });
}

window.addEventListener(AUTH_REQUIRED, showLogin);

document.getElementById("logout").addEventListener("click", async () => {
    if (!canLeave()) return;
    await api("POST", "/auth/logout");
    showLogin();
});

start().catch((error) => render(h`<div class="card"><p class="result error">${error.message}</p></div>`));
