// Ejecuta el módulo empaquetado con un DOM de prueba sin conexiones externas.
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
const calls = [];
const dom = {
    resize: (...args) => calls.push(['resize', ...args]),
    cells: y => [2, 0, 1][y],
    draw: (...args) => calls.push(['draw', ...args]),
    cursor: (...args) => calls.push(['cursor', ...args]),
};
const { instance } = await WebAssembly.instantiate(readFileSync(process.argv[2] ?? 0), { dom });
const view = instance.exports;
assert.equal(view.start(0, 0), 0);
assert.equal(view.frame(80, 3, 0, 0), 0);
assert.equal(view.accept_key(65, 0, 0, 0), 0);
assert.equal(view.start(1, 1), 1);
view.authorize();
assert.equal(view.frame(80, 3, 100, 8), 1);
assert.deepEqual(calls, [
    ['resize', 80, 3], ['draw', 0, 0], ['draw', 0, 1], ['draw', 2, 0], ['cursor', 79, 3],
]);
calls.length = 0;
view.frame(80, 3, 0, 0);
assert.equal(calls[0][0], 'draw');
assert.equal(view.position(99, 100, 1), 2);
assert.equal(view.position(50, 100, 0), 40);
assert.equal(view.position(100, 100, 0), -1);
assert.equal(view.accept_key(114, 1, 0, 0), 0);
assert.equal(view.accept_key(114, 0, 0, 0), 1);
assert.equal(view.start(0, 1), 2);
assert.equal(view.position(50, 100, 0), -1);
assert.equal(view.frame(80, 3, 0, 0), 0);
