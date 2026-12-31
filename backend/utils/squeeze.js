/**
 * Long JSON answers go out gzipped (a whole collection, the card catalogue, the manifest: a tenth of the size, which a phone on
 * mobile data notices). Pictures, sounds and downloads are left alone; so is anything short, where it wouldn't pay. The website's
 * pages are compressed by Apache, which leaves JSON as it is. The game unpacks it by itself (Godot's HTTPRequest asks for gzip).
 */
const zlib = require('zlib');

const LEAST = 2048;   // characters

/** Express middleware: res.json and res.send(text) of type JSON. */
function squeeze(req, res, next) {
    const send = res.send;
    let packing = false;   // (answered already, only not sent yet: what comes after is dropped, as it would be after any answer)
    res.send = function (body) {
        if (packing) return res;
        if (typeof body !== 'string' || body.length < LEAST || res.get('Content-Encoding') || !/^application\/json/.test(res.get('Content-Type') || '')) return send.call(res, body);
        res.vary('Accept-Encoding');
        if (!/\bgzip\b(?!\s*;\s*q=0(\.0*)?\s*(,|$))/i.test(req.headers['accept-encoding'] || '')) return send.call(res, body);
        packing = true;
        zlib.gzip(body, { level: 5 }, (err, small) => {
            packing = false;
            if (res.headersSent || res.destroyed) return;
            if (err) return send.call(res, body);
            res.set('Content-Encoding', 'gzip');
            send.call(res, small);
        });
        return res;
    };
    next();
}

module.exports = { squeeze, LEAST };
