// Run with the extracted ascii.rest@0.4.0 package as the first argument.
// The source scenes by bas3line are MIT licensed. No JS is needed at runtime.
import { readFileSync, writeFileSync, copyFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const source = resolve(process.argv[2]);
const dest = new URL('../panel/scenes/', import.meta.url);
const { version, name } = JSON.parse(readFileSync(resolve(source, 'package.json')));
if (name !== 'ascii.rest' || version !== '0.4.0') throw new Error('Expected ascii.rest@0.4.0');
copyFileSync(resolve(source, 'LICENSE'), new URL('LICENSE', dest));
const scenes = ['night-coast','tokyo-rain','alpine-dawn','aurora-fjord','desert-night','deep-reef',
    'kyoto-dusk','earthrise','misty-forest','lantern-lake','storm-plains','ocean-sunset',
    'marine-drive','taj-dawn','varanasi-ghats'];
const coverage = {' ':0, '·':0.3, '•':0.6, '●':1};
const rgb = hex => [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16));
for (const scene of scenes) {
    const {meta, default: make} = await import(pathToFileURL(resolve(source, 'dist/pieces', scene+'.js')));
    const {cols:w,rows:h} = meta;
    const frame = make(), color = new Uint8Array(w*h), palette = meta.palette.map(rgb);
    const bg = rgb(meta.ground);
    const frames = [];
    // Keep the original dot coverage and color at each source coordinate.
    // Neighbour averaging erases the small stars, windows and reflections.
    const colors = Object.values(coverage).flatMap(amount => palette.map(rgb =>
        rgb.map((c,k) => Math.round(bg[k] + (c-bg[k]) * amount))));
    const offsets = Object.fromEntries(Object.keys(coverage).map((g,i) => [g, i * palette.length]));
    for(let n=0;n<40;n++) {
        const glyphs = frame(n/4,{color}).replaceAll('\n','');
        const values = Uint16Array.from(color, (idx,i) => {
            const offset = offsets[glyphs[i]];
            if(offset === undefined) throw new Error('Unknown glyph in ' + scene);
            return offset ? offset + idx : 0;
        });
        const data = Buffer.alloc(values.length*2);
        values.forEach((v,i)=>data.writeUInt16LE(v,i*2));
        frames.push(data);
    }
    const header = JSON.stringify({w,h,colors,frames:frames.length})+'\n';
    writeFileSync(new URL(scene+'.gz', dest),gzipSync(Buffer.concat([Buffer.from(header),...frames]),{level:9}));
}
