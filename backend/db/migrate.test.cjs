'use strict';

// node backend/db/migrate.test.cjs: the server waits for a database that's still starting, and doesn't for one that's wrong
const assert = require('node:assert');
const { migrate, migrateWhenUp } = require('./migrate');

const quiet = { said: [], log(m) { this.said.push(m); }, error(m) { this.said.push(m); } };
const fail = (code, message = 'no') => Object.assign(new Error(message), { code });

(async () => {
    let asked = 0;
    await migrate({ query: async () => { asked++; } });
    const files = asked;
    assert(files > 30, 'every file is run');

    // Down three times (stopping, gone, starting), then up: every file is run, and it's said once each way
    const answers = [fail('57P03', 'the database system is shutting down'), fail('ECONNREFUSED'), fail(undefined, 'Connection terminated unexpectedly')];
    asked = 0;
    await migrateWhenUp({ query: async () => { if (answers.length) throw answers.shift(); asked++; } }, { every: 5, log: quiet });
    assert.strictEqual(asked, files);
    assert.strictEqual(quiet.said.length, 2, quiet.said.join(' | '));

    // It goes down halfway: from the top again
    asked = 0;
    await migrateWhenUp({ query: async () => { asked++; if (asked === 10) throw fail('57P01'); } }, { every: 5, log: quiet });
    assert.strictEqual(asked, 10 + files);

    // Something else is wrong (a mistake in a file): no waiting for that
    let tries = 0;
    await assert.rejects(migrateWhenUp({ query: async () => { tries++; throw fail('42601', 'syntax error'); } }, { every: 5, log: quiet }), /syntax error/);
    assert.strictEqual(tries, 1);
    // ... nor for a file that isn't there (the same code as a socket that isn't)
    await assert.rejects(migrateWhenUp({ query: async () => { throw Object.assign(fail('ENOENT'), { syscall: 'open' }); } }, { every: 5, log: quiet }));
    console.log('database start-up: all good');
})().catch((err) => { console.error(err); process.exit(1); });
