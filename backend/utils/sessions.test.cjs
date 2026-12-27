'use strict';

/**
 * Logins (utils/sessions.js, routes/auth.js) against a real Postgres: a login is renewed while it's good, runs out when it
 * should, and a new password ends the ones from before it, after a restart of the server too. Builds a scratch database
 * like economy/progression.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/utils/sessions.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_sessions_test';
process.env.JWT_SECRET = 'a test secret';
process.env.JWT_EXPIRES = '7d';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { Client } = require('pg');
const jwt = require('jsonwebtoken');
const bcrypt = require('bcrypt');

const DB = path.join(__dirname, '../db');
const conn = (database) => new Client({
    host: process.env.DB_HOST || 'localhost', port: Number(process.env.DB_PORT || 5432),
    user: process.env.DB_USER || 'turf_admin', password: process.env.DB_PASS || undefined, database,
});

(async () => {
    const admin = conn('postgres');
    await admin.connect();
    await admin.query(`DROP DATABASE IF EXISTS ${process.env.DB_NAME}`);
    await admin.query(`CREATE DATABASE ${process.env.DB_NAME}`);
    await admin.end();
    const c = conn(process.env.DB_NAME);
    await c.connect();
    await c.query(fs.readFileSync(path.join(DB, 'schema.sql'), 'utf8'));
    await c.end();

    const { pool } = require('../db/pool');
    await require('../db/migrate').migrate(pool);
    const sessions = require('./sessions');
    const express = require('express');
    const app = express();
    app.use(express.json());
    app.use('/api/auth', require('../routes/auth'));
    app.get('/who', require('../routes/middleware').requireAuth, (req, res) => res.json({ id: req.playerId, name: req.username }));
    const server = app.listen(0);
    const base = `http://127.0.0.1:${server.address().port}`;
    const call = async (method, url, body, token) => {
        const r = await fetch(base + url, { method, headers: { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) }, body: body && JSON.stringify(body) });
        return { status: r.status, body: await r.json() };
    };
    const refused = async (token, why) => {
        const r = await call('GET', '/who', null, token);
        assert.equal(r.status, 401, why);
        assert.equal(r.body.code, 'signed_out', why + ' (and says so)');
    };

    const add = async (name) => (await pool.query(`INSERT INTO players (username, email, password_hash, email_verified) VALUES ($1, $2, $3, true) RETURNING id`,
        [name, `${name}@x.test`, await bcrypt.hash('first password', 4)])).rows[0].id;
    const id = await add('mara'), other = await add('nils');
    const old = (secs, who = id) => jwt.sign({ sub: who, username: 'mara', iat: sessions.now() - secs }, process.env.JWT_SECRET, { expiresIn: '7d' });

    // A login, and one that isn't
    let r = await call('POST', '/api/auth/login', { email: 'mara@x.test', password: 'first password' });
    assert.equal(r.status, 200);
    const token = r.body.token;
    assert.deepEqual((await call('GET', '/who', null, token)).body, { id, name: 'mara' });
    r = await call('POST', '/api/auth/login', { email: 'mara@x.test', password: 'wrong' });
    assert.equal(r.status, 401);
    assert.equal(r.body.code, undefined, "a wrong password isn't a login that ran out");
    await refused('', 'no login');
    await refused(old(8 * 86400), 'one from eight days ago');
    await refused(token.slice(0, -4) + 'aaaa', 'one with another signature');
    await refused(jwt.sign({ sub: id, username: 'mara' }, 'another secret'), "one somebody else made");
    await refused(`${Buffer.from('{"alg":"none","typ":"JWT"}').toString('base64url')}.${Buffer.from(JSON.stringify({ sub: id })).toString('base64url')}.`, 'one with no signature');

    // Renewed on its last day: good for seven more
    const last = old(6.9 * 86400);
    r = await call('POST', '/api/auth/renew', {}, last);
    assert.equal(r.status, 200);
    assert.ok(jwt.decode(r.body.token).exp - sessions.now() > 6.99 * 86400, 'seven days from now');
    assert.equal((await call('GET', '/who', null, r.body.token)).body.id, id);
    assert.equal((await call('POST', '/api/auth/renew', {}, old(8 * 86400))).status, 401, 'one that ran out is not renewed');

    // A new password: every login from before it is over, the other player's isn't
    const cut = [];
    sessions.onEnd((p) => cut.push(p));
    const before = old(5), nils = old(5, other);
    const link = '3f0c0c1e-8a51-4b0e-9d0a-1f2e3d4c5b6a';
    await pool.query(`UPDATE players SET reset_token = $1, reset_token_expires = NOW() + INTERVAL '1 hour' WHERE id = $2`, [link, id]);
    assert.equal((await call('POST', '/api/auth/reset-password', { token: link, password: 'short' })).status, 400);
    assert.equal((await call('GET', '/who', null, before)).status, 200, 'nothing ended by a password that was refused');
    assert.equal((await call('POST', '/api/auth/reset-password', { token: link, password: 'second password' })).status, 200);
    await refused(before, 'from before the new password');
    assert.equal((await call('POST', '/api/auth/renew', {}, before)).status, 401, "and it can't be renewed");
    assert.deepEqual(cut, [id], 'their open connections are cut');
    assert.equal((await call('GET', '/who', null, nils)).status, 200, "nobody else's");
    assert.equal((await call('POST', '/api/auth/reset-password', { token: link, password: 'third password' })).status, 400, 'the link works once');
    r = await call('POST', '/api/auth/login', { email: 'mara@x.test', password: 'second password' });
    assert.equal((await call('GET', '/who', null, r.body.token)).status, 200, 'logging in again, the same second');

    // The server starts again: still over
    delete require.cache[require.resolve('./sessions')];
    const again = require('./sessions');
    assert.equal(again.check(before).sub, id, '(it knows nothing yet)');
    assert.equal(await again.load(pool), 1);
    assert.throws(() => again.check(before));
    assert.equal(again.check(r.body.token).sub, id);

    // An account that's gone
    await pool.query('DELETE FROM players WHERE id = $1', [other]);
    r = await call('POST', '/api/auth/renew', {}, nils);
    assert.deepEqual([r.status, r.body.code], [401, 'signed_out']);

    server.close();
    await pool.end();
    console.log('sessions: ok');
})().catch((err) => {
    console.error(err);
    process.exit(1);
});
