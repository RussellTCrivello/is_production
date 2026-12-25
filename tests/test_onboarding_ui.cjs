const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ui = require('../is_production/public/js/onboarding.js');

test('onboarding pure client helpers preserve language and progress semantics', () => {
    assert.equal(ui.normalizeLanguage('ar_SA'), 'ar');
    assert.equal(ui.normalizeLanguage('en-GB'), 'en');
    assert.equal(ui.progressPercent({ progress: { percentage: 42 } }), 42);
    assert.equal(ui.progressPercent({}), 0);
    const lesson = { steps: [{ key: 'one' }, { key: 'two' }] };
    assert.equal(ui.findStep(lesson, 'two').key, 'two');
    assert.equal(ui.findStep(lesson, 'missing'), null);
    assert.equal(ui.nextWalkthroughStep(lesson, 'two', { current_step: 'one' }).key, 'one');
    assert.equal(ui.nextWalkthroughStep(lesson, 'two', { current_step: '' }), null);
    assert.deepEqual(ui.routeParts('/desk/hourly-production'), ['desk', 'hourly-production']);
    assert.notEqual(ui.storageKeyForUser('one@example.com'), ui.storageKeyForUser('two@example.com'));
    assert.equal(ui.storageKeyForUser(''), ui.storageKeyForUser('Guest'));
    assert.notEqual(ui.firstTimeStorageKey('one@example.com'), ui.firstTimeStorageKey('two@example.com'));
});

test('native pending onboarding suppresses only the duplicate custom introduction', () => {
    assert.equal(ui.shouldShowFirstTime({ first_time: true }), true);
    assert.equal(ui.shouldShowFirstTime({ first_time: true, native_onboarding_pending: true }), false);
    assert.equal(ui.shouldShowFirstTime({ first_time: false, native_onboarding_pending: false }), false);
    assert.equal(ui.shouldShowFirstTime(null), false);
});

test('onboarding client does not inject instructional HTML', () => {
    const source = fs.readFileSync(path.join(__dirname, '../is_production/public/js/onboarding.js'), 'utf8');
    assert.equal(source.includes('innerHTML'), false);
    assert.equal(source.includes('insertAdjacentHTML'), false);
    assert.match(source, /textContent/);
});

test('the legacy global onboarding wrapper is absent', () => {
    const source = fs.readFileSync(path.join(__dirname,
        '../is_production/production/doctype/hourly_production/hourly_production.js'), 'utf8');
    assert.equal(source.includes('init_onboarding_tour'), false);
    assert.equal(source.includes('onboarding tour stub'), false);
});

test('RTL enhancements do not rewrite existing Desk layouts globally', () => {
    const source = fs.readFileSync(path.join(__dirname, '../is_production/public/css/onboarding.css'), 'utf8');
    assert.equal(source.includes('html[dir="rtl"] .pull-left'), false);
    assert.equal(source.includes('html[dir="rtl"] .text-left'), false);
    assert.match(source, /\.is-production-onboarding\[dir="rtl"\]/);
});
