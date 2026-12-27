// Run: node backend/utils/holiday.test.cjs
// When the arenas dress up (utils/holiday.js, godot/data/holidays.json): over New Year too, and only then.
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const { current, endOf, HOLIDAYS, FILE } = require('./holiday');

const on = (day, forced = '') => current(new Date(day), forced);
for (const [day, id] of [['2026-11-30T23:59:59Z', null], ['2026-12-01T00:00:00Z', 'winter'], ['2026-12-25T12:00:00Z', 'winter'], ['2027-01-01T00:00:00Z', 'winter'],
    ['2027-01-06T23:59:00Z', 'winter'], ['2027-01-07T00:00:00Z', null], ['2026-10-16T23:00:00Z', null], ['2026-10-31T20:00:00Z', 'halloween'], ['2026-11-02T23:00:00Z', 'halloween'],
    ['2026-11-03T00:00:00Z', null], ['2026-07-01T00:00:00Z', null]]) assert.equal(on(day)?.id ?? null, id, day);
assert.equal(on('2026-12-25T00:00:00Z').until, Date.UTC(2027, 0, 7) / 1000);
assert.equal(on('2027-01-02T00:00:00Z').until, Date.UTC(2027, 0, 7) / 1000);
assert.equal(on('2026-07-01T00:00:00Z', 'halloween').id, 'halloween');
for (const [day, forced, year] of [['2026-12-25T00:00:00Z', '', 2026], ['2027-01-02T00:00:00Z', '', 2026], ['2027-01-02T00:00:00Z', 'winter', 2026], ['2027-07-02T00:00:00Z', 'winter', 2027]]) assert.equal(on(day, forced).year, year, day);
assert.equal(on('2026-12-25T00:00:00Z', 'off'), null);

assert.equal(endOf('winter', 2026), Date.UTC(2027, 0, 7));
assert.equal(endOf('halloween', '2026'), Date.UTC(2026, 10, 3));
assert.equal(endOf('spring', 2026), null);

// What the data names is there
const arenas = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/arenas.json'), 'utf8')).map(a => a.id);
const loose = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/loose.json'), 'utf8'));
for (const [id, h] of Object.entries(HOLIDAYS)) {
    assert.match(id, /^[a-z]+$/);
    assert.ok(FILE.test(`${id}_flat.pck`));
    for (const a of h.inside) assert.ok(arenas.includes(a), `${id}: no arena ${a}`);
    for (const t of h.loose) assert.ok(t === null || loose.things[t], `${id}: no loose thing ${t}`);
}
console.log('holidays: ok');
