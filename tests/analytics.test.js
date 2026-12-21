'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../media/js/main.js'), 'utf8');
const GA_DISABLE = 'ga-disable-G-520567YS7Q';

function simulate({ host = 'mtic.cat', protocol = 'https:', pathname = '/', consent = null } = {}) {
    const scripts = [], cookieWrites = [], clicks = [];
    let banner = null, reloads = 0, choice = consent;
    const context = {
        location: { hostname: host, protocol, pathname, reload() { reloads++; } },
        localStorage: { getItem() { return choice; }, setItem(k, v) { choice = v; } },
        document: {
            documentElement: { lang: 'ca' },
            querySelector(sel) { return sel === '.avis-cookies' ? banner : null; },
            querySelectorAll() { return []; },
            getElementById() { return null; },
            createElement(tag) {
                return {
                    tag, handlers: {}, setAttribute() {},
                    addEventListener(type, cb) { this.handlers[type] = cb; },
                    remove() { if (banner === this) banner = null; }
                };
            },
            head: { appendChild(el) { scripts.push(el); } },
            body: { appendChild(el) { banner = el; } },
            addEventListener(type, cb) { if (type === 'click') clicks.push(cb); },
            get cookie() { return '_ga=abc; _ga_123=xyz; technical=ok'; },
            set cookie(v) { cookieWrites.push(v); }
        }
    };
    context.window = context;
    vm.runInNewContext(source, context);
    return {
        scripts, cookieWrites, context,
        get choice() { return choice; },
        get reloads() { return reloads; },
        get events() { return Array.from(context.dataLayer, item => Array.from(item)).filter(row => row[0] === 'event'); },
        openSettings() {
            for (const cb of clicks) cb({ preventDefault() {}, target: { closest(sel) { return sel === '[data-obre-cookies]' ? {} : null; } } });
        },
        choose(value) {
            if (!banner) throw new Error('No hi ha avís de galetes obert');
            banner.handlers.click({ target: { closest() { return { getAttribute() { return value; } }; } } });
        },
        clickWhatsApp() {
            const anchor = { getAttribute() { return 'https://wa.me/example'; }, closest() { return null; }, classList: { contains() { return false; } } };
            for (const cb of clicks) cb({ target: { closest(sel) { return sel === 'a[href]' ? anchor : null; } } });
        }
    };
}

test('no carrega la biblioteca ni envia conversions fins a acceptar', () => {
    const page = simulate();
    assert.equal(page.scripts.length, 0);
    assert.equal(page.context[GA_DISABLE], true);
    page.clickWhatsApp();
    assert.equal(page.events.length, 0);
    page.choose('si');
    assert.equal(page.choice, 'si');
    assert.equal(page.scripts.length, 1);
    assert.equal(page.context[GA_DISABLE], false);
    page.clickWhatsApp();
    assert.equal(page.events[0][1], 'clic_whatsapp');
    page.openSettings();
    page.choose('si');
    assert.equal(page.scripts.length, 1);
});

test('la retirada del consentiment bloqueja nous esdeveniments i elimina galetes GA', () => {
    const page = simulate({ consent: 'si' });
    page.clickWhatsApp();
    page.openSettings();
    page.choose('no');
    assert.equal(page.choice, 'no');
    assert.equal(page.context[GA_DISABLE], true);
    assert.equal(page.reloads, 1);
    assert.ok(page.cookieWrites.some(c => c.startsWith('_ga=;')));
    assert.ok(page.cookieWrites.some(c => c.startsWith('_ga_123=;')));
    assert.ok(!page.cookieWrites.some(c => c.startsWith('technical=')));
    page.clickWhatsApp();
    assert.equal(page.events.length, 1);
});

test('el rebuig existent no carrega GA; acceptar-lo més tard torna a activar-lo', () => {
    const page = simulate({ consent: 'no' });
    assert.equal(page.scripts.length, 0);
    page.openSettings();
    page.choose('si');
    assert.equal(page.scripts.length, 1);
    assert.equal(page.context[GA_DISABLE], false);
});

test('no carrega GA en local, HTTP, altres hosts ni pàgines denegades, encara que hi hagi consentiment', () => {
    for (const settings of [
        { host: '127.0.0.1' }, { host: 'localhost' }, { host: 'mtic-gnd.github.io' },
        { protocol: 'http:' }, { pathname: '/acces-denegat' },
        { pathname: '/acces-denegat.html' }, { pathname: '/acces-denegat/' }
    ]) {
        const page = simulate({ ...settings, consent: 'si' });
        assert.equal(page.context[GA_DISABLE], true);
        assert.equal(page.scripts.length, 0);
        page.clickWhatsApp();
        assert.equal(page.events.length, 0);
    }
    assert.equal(simulate({ host: 'www.mtic.cat', consent: 'si' }).scripts.length, 1);
});
