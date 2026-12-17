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
let size = [0, 0], ws;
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
        size = [0, 0];
        sessionStorage.removeItem("resume");
        statusLine.textContent = english ? "Disconnected" : "Sin conexión";
    };
    ws.onmessage = event => {
        const frame = JSON.parse(event.data);
        if (frame.request) {
            statusLine.textContent = (english ? "Confirm in the terminal · " : "Confirma en la terminal · ") + frame.request;
        } else if (frame.resume) {
            sessionStorage.setItem("resume", frame.resume);
        } else {
            main.hidden = true;
            grid.hidden = false;
            draw(frame);
        }
    };
}
button.onclick = () => start({request:true});
if (ticket) start({ticket});
else if (sessionStorage.resume) start({resume:sessionStorage.resume});

function draw(frame) {
    const [width, height] = frame.size;
    if (width !== size[0] || height !== size[1]) {
        size = frame.size;
        grid.style.width = width + "ch";
        grid.replaceChildren(...Array.from({length:height}, () => document.createElement("div")), cursor);
    }
    for (const [y, cells] of Object.entries(frame.rows)) {
        grid.children[y].replaceChildren(...cells.map(([text, length, fg, bg, flags]) => {
            const span = document.createElement("span");
            span.textContent = text;
            span.style.width = length + "ch";
            if (fg) span.style.color = fg;
            if (bg) span.style.background = bg;
            if (flags & 1) span.style.fontWeight = "bold";
            if (flags & 2) span.style.fontStyle = "italic";
            if (flags & 4) span.style.textDecoration = "underline";
            if (flags & 8) span.style.opacity = ".65";
            return span;
        }));
    }
    cursor.style.left = frame.cursor[0] + "ch";
    cursor.style.top = frame.cursor[1] * 20 + "px";
}
const mods = e => ({ctrl:e.ctrlKey, alt:e.altKey, shift:e.shiftKey});
document.addEventListener("keydown", e => {
    if (grid.hidden || e.metaKey || (e.ctrlKey && ["r","w","t","l"].includes(e.key))) return;
    if (["Control","Shift","Alt","AltGraph"].includes(e.key)) return;
    e.preventDefault();
    const key = e.key.length === 1 ? e.key : e.key.toLowerCase().replace(/^arrow/, "");
    send({key, ...mods(e)});
});
function pointer(e, mouse) {
    const rect = grid.getBoundingClientRect();
    const x = Math.floor((e.clientX - rect.left) * size[0] / rect.width);
    const y = Math.floor((e.clientY - rect.top) * size[1] / rect.height);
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
