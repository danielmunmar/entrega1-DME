// Pure map-link checks against the function used by the browser, without a DOM dependency.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const code = fs.readFileSync(path.join(__dirname, '../web/app.js'), 'utf8');
const start = code.indexOf('function mapsUrl(');
const end = code.indexOf('function appendLink(', start);
const context = vm.createContext({});
vm.runInContext(code.slice(start, end), context);
for (const [lat, lon] of [['',''], [null,0], [undefined,0], ['NaN',0], ['Infinity',0], [91,0], [0,-181], ['40.402.191','-3.695.649'], ['0x28',0], [' ',0], [false,0]]) {
  assert.equal(context.mapsUrl(lat,lon), null, `Unexpected maps link: ${lat},${lon}`);
}
assert.match(context.mapsUrl('40.4','-3.7'), /query=40.4%2C-3.7$/);
assert.match(context.mapsUrl(0,0), /query=0%2C0$/);
assert.match(context.mapsUrl(-90,180), /query=-90%2C180$/);
console.log('Map link checks passed (invalid values, boundaries and valid coordinates).');

const affinityStart = code.indexOf('function affinityGrade(');
vm.runInContext(code.slice(affinityStart, code.indexOf('function archivedEvents(')), context);
for (const [points, expected] of [[0,'E'],[19,'E'],[20,'D'],[39,'D'],[40,'C'],[59,'C'],[60,'B'],[79,'B'],[80,'A'],[100,'A']]) {
  assert.equal(context.affinityGrade(points).grade, expected);
}
for (const value of [null, undefined, '', '80', NaN, Infinity, -1, 101]) {
  assert.equal(context.affinityGrade(value).points, null);
}
console.log('Affinity checks passed (all grade boundaries and missing/invalid scores).');

assert.equal(context.mapEmbedUrl('40.402.191', '-3.6'), null);
assert.equal(context.mapEmbedUrl(null, null), null);
assert.match(context.mapEmbedUrl('40.4', '-3.7'), /marker=40.4%2C-3.7$/);
const previewUrl = new URL(context.mapEmbedUrl(90,180));
assert.equal(previewUrl.searchParams.get('bbox'), '179.994,89.997,180,90');
console.log('Map preview checks passed (invalid coordinates, marker and bounded extent).');

vm.runInContext(code.slice(code.indexOf('function archivedEvents('), code.indexOf('async function loadPastEvents(')), context);
const archive = context.archivedEvents([
  {fecha:'2026-10-18', nombre:'yesterday'}, {fecha:'2026-10-19'},
  {fecha:'2026-10-20'}, {fecha:'2026-10-17', nombre:'older'},
  {fecha:'2026-10-16', demo:true}, {fecha:'2026-02-30'}, {fecha:'invalid'}
], '2026-10-19');
assert.equal(archive.length, 2);
assert.equal(archive[0].nombre, 'yesterday');
assert.equal(archive[1].nombre, 'older');
console.log('Archive checks passed (past only, recent first, no demo or invalid dates).');