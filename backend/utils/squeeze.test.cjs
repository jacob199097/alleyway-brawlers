// Run: node backend/utils/squeeze.test.cjs
// Long JSON answers go out gzipped to those who ask for it, and come out the same (utils/squeeze.js).
const assert = require('assert');
const express = require('express');
const http = require('http');
const zlib = require('zlib');
const { squeeze } = require('./squeeze');

const many = Array.from({ length: 900 }, (_, i) => ({ id: `card_${i}`, name: 'Café “Ñandú” ' + i, effect_text: 'When deployed: Draw 1 card. '.repeat(4) }));
const app = express();
app.use(squeeze);
app.get('/many', (_q, res) => res.json(many));
app.get('/few', (_q, res) => res.json({ ok: true }));
app.get('/text', (_q, res) => res.type('application/json').send(JSON.stringify(many)));
app.get('/page', (_q, res) => res.type('html').send('<p>' + 'x'.repeat(9000)));
app.get('/bad', (_q, res) => res.status(400).json({ error: 'no '.repeat(2000) }));
app.get('/twice', (_q, res) => { res.json(many); res.status(500).json({ error: 'after it was answered' }); });
app.get('/file', (_q, res) => res.sendFile(__filename));

const get = (port, path, headers = {}) => new Promise((ok, no) => http.get({ port, path, headers }, res => {
    const parts = []; res.on('data', d => parts.push(d)); res.on('end', () => ok({ status: res.statusCode, headers: res.headers, body: Buffer.concat(parts) }));
}).on('error', no));

const server = app.listen(0, async () => {
    const { port } = server.address(), gz = { 'accept-encoding': 'gzip, deflate' }, plain = JSON.stringify(many);
    const packed = await get(port, '/many', gz), bare = await get(port, '/many');
    assert.equal(packed.headers['content-encoding'], 'gzip');
    assert.equal(Number(packed.headers['content-length']), packed.body.length);
    assert.ok(packed.body.length * 5 < plain.length, 'far smaller');
    assert.equal(zlib.gunzipSync(packed.body).toString(), plain, 'the same once unpacked');
    assert.ok(/json/.test(packed.headers['content-type']) && /accept-encoding/i.test(packed.headers.vary));
    assert.equal(bare.headers['content-encoding'], undefined, 'only for those who ask');
    assert.equal(bare.body.toString(), plain);
    assert.equal((await get(port, '/many', { 'accept-encoding': 'gzip;q=0, identity' })).headers['content-encoding'], undefined, 'nor for those who refuse');
    assert.equal((await get(port, '/few', gz)).headers['content-encoding'], undefined, 'short ones as they are');
    assert.equal(zlib.gunzipSync((await get(port, '/text', gz)).body).toString(), plain, 'JSON sent as text too');
    assert.equal((await get(port, '/page', gz)).headers['content-encoding'], undefined, 'pages are Apache\'s');
    assert.equal((await get(port, '/file', gz)).headers['content-encoding'], undefined, 'files as they are');
    const bad = await get(port, '/bad', gz);
    assert.ok(bad.status === 400 && JSON.parse(zlib.gunzipSync(bad.body)).error.startsWith('no '), 'the status stays');
    const again = await get(port, '/many', { ...gz, 'if-none-match': packed.headers.etag });
    assert.equal(again.status, 304, 'unchanged: not sent again');
    const twice = await get(port, '/twice', gz);
    assert.equal(zlib.gunzipSync(twice.body).toString(), plain, 'the first answer counts');
    server.close();
    console.log('squeeze: all good');
});
