"use strict";
const ticket = location.hash.slice(1);
history.replaceState(null, "", "/");
const main = document.querySelector("main");
const statusLine = document.querySelector("p");
const button = document.querySelector("button");
const grid = document.querySelector("#grid");
const cursor = document.createElement("i");
const english = navigator.language.startsWith("en");
document.documentElement.lang = english ? "en" : "es";
button.textContent = english ? "Request access" : "Solicitar acceso";
let size = [0, 0], ws, view, rows;
button.disabled = true;
function send(data) {
    if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(data));
}
function start(auth) {
    button.hidden = true;
    ws = new WebSocket("ws://" + location.host + "/view");
    ws.onopen = () => send(auth);
    ws.onclose = () => {
        main.hidden = button.hidden = false;
        grid.hidden = true;
        grid.replaceChildren();
        view.start(false, false);
        size = [0, 0];
        sessionStorage.removeItem("resume");
        statusLine.textContent = english ? "Disconnected" : "Sin conexión";
    };
    ws.onmessage = event => {
        const frame = JSON.parse(event.data);
        if (frame.request) {
            statusLine.textContent = (english ? "Confirm in Trama · " : "Confirma en Trama · ") + frame.request;
        } else if (frame.resume) {
            view.authorize();
            sessionStorage.setItem("resume", frame.resume);
        } else {
            main.hidden = true;
            grid.hidden = false;
            draw(frame);
        }
    };
}
button.onclick = () => start({request:true});
const dom = {
    resize(width, height) {
        size = [width, height];
        grid.style.width = width + "ch";
        grid.replaceChildren(...Array.from({length:height}, () => document.createElement("div")), cursor);
    },
    cells(y) {
        if (!rows[y]) return 0;
        grid.children[y].replaceChildren();
        return rows[y].length;
    },
    draw(y, i) {
        const [text, length, fg, bg, flags] = rows[y][i];
        const span = document.createElement("span");
        span.textContent = text;
        span.style.width = length + "ch";
        if (fg) span.style.color = fg;
        if (bg) span.style.background = bg;
        if (flags & 1) span.style.fontWeight = "bold";
        if (flags & 2) span.style.fontStyle = "italic";
        if (flags & 4) span.style.textDecoration = "underline";
        if (flags & 8) span.style.opacity = ".65";
        grid.children[y].append(span);
    },
    cursor(x, y) {
        cursor.style.left = x + "ch";
        cursor.style.top = y * 20 + "px";
    }
};
WebAssembly.instantiateStreaming(fetch("/client.wasm"), {dom}).then(({instance}) => {
    view = instance.exports;
    button.disabled = false;
    switch (view.start(Boolean(ticket), Boolean(sessionStorage.resume))) {
        case 1: start({ticket}); break;
        case 2: start({resume:sessionStorage.resume}); break;
    }
}).catch(() => {
    statusLine.textContent = english ? "WebAssembly unavailable" : "WebAssembly no disponible";
});
function draw(frame) {
    rows = frame.rows;
    if (!view.frame(...frame.size, ...frame.cursor)) ws.close();
    rows = null;
}
const mods = e => ({ctrl:e.ctrlKey, alt:e.altKey, shift:e.shiftKey});
document.addEventListener("keydown", e => {
    const modifier = ["Control","Shift","Alt","AltGraph"].includes(e.key);
    if (grid.hidden || !view.accept_key(e.key.length === 1 ? e.key.codePointAt(0) : 0, e.ctrlKey, e.metaKey, modifier)) return;
    e.preventDefault();
    const key = e.key.length === 1 ? e.key : e.key.toLowerCase().replace(/^arrow/, "");
    send({key, ...mods(e)});
});
function pointer(e, mouse) {
    const rect = grid.getBoundingClientRect();
    const x = view.position(e.clientX - rect.left, rect.width, false);
    const y = view.position(e.clientY - rect.top, rect.height, true);
    if (x < 0 || y < 0) return;
    send({mouse, x, y, size, held:Boolean(e.buttons & 1), ...mods(e)});
}
grid.onmousedown = e => { if (!e.button) pointer(e, "down"); };
grid.onmouseup = e => { if (!e.button) pointer(e, "up"); };
grid.onmousemove = e => pointer(e, "move");
grid.onwheel = e => {
    if (!e.shiftKey && !e.ctrlKey) {
        e.preventDefault();
        pointer(e, e.deltaY < 0 ? "wheelUp" : "wheelDown");
    }
};
