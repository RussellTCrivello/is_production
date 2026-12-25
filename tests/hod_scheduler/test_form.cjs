const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function fixture() {
    const events = {}, changes = [], properties = [], buttons = {}, routes = [];
    const context = {
        __: value => value,
        frappe: {
            boot: {sitename: 'lab.example'},
            ui: {form: {on: (doctype, handlers) => {events[doctype] = handlers;}}},
            model: {set_value: async (...args) => {changes.push(args);}},
            db: {get_single_value: async () => 0},
            datetime: {
                get_today: () => '2026-12-21',
                add_days(value, days) {
                    const date = new Date(value + 'T00:00:00Z');
                    date.setUTCDate(date.getUTCDate() + days);
                    return date.toISOString().slice(0, 10);
                },
            },
            set_route: (...parts) => routes.push(parts),
            msgprint() {},
        },
    };
    const source = fs.readFileSync(path.join(__dirname,
        '../../is_production/production/doctype/hod_presentation_schedule/hod_presentation_schedule.js'), 'utf8');
    vm.runInNewContext(source, context);

    const grid = () => ({
        update_docfield_property: (...args) => properties.push(args),
    });
    const frm = {
        doc: {
            doctype: 'HOD Presentation Schedule', name: 'Schedule', enabled: 0,
            delivery_site: 'lab.example', frequency: 'Weekly', weekday: 'Monday',
            send_time: '06:00:00', presentation_type: 'All',
            summary_type: 'Average Per Machine', machine_scope: 'Include Swing/Spare',
            asset_ownership: 'All Assets', au_target_filter: 'Industry Formula',
            recipients: [{user: 'runner@example.com', hod_sites: '["Koppie"]'}],
        },
        fields_dict: {
            recipients: {grid: grid()},
            au_target_filter: {},
        },
        add_custom_button(label, callback) { buttons[label] = callback; },
        set_intro() {},
    };
    return {events, frm, changes, properties, buttons, routes, context};
}

test('refresh applies recipient grid rules to the HOD parent', async () => {
    const f = fixture();
    await f.events['HOD Presentation Schedule'].refresh(f.frm);
    await Promise.resolve();
    assert.ok(f.properties.some(p => p[0] === 'enabled' && p[1] === 'read_only' && p[2] === 1));
    assert.ok(f.properties.some(p => p[0] === 'receive_all_sites' && p[1] === 'hidden' && p[2] === 1));
    assert.ok(f.properties.some(p => p[0] === 'hod_sites' && p[1] === 'hidden' && p[2] === 1));
    assert.ok(f.properties.some(p => p[0] === 'user_email' && p[1] === 'read_only' && p[2] === 1));
    assert.ok(f.properties.some(p => p[0] === 'user' && p[1] === 'label' && p[2] === 'Recipient'));
});

test('Daily HOD is retained read-only without requiring a recipient grid', async () => {
    const f = fixture();
    const properties = [];
    let saveDisabled = false;
    f.frm.doc.name = 'Daily HOD';
    f.frm.disable_save = () => { saveDisabled = true; };
    f.frm.meta = {fields: [{fieldname: 'enabled'}, {fieldname: 'run_as'}, {}]};
    f.frm.set_df_property = (...args) => properties.push(args);
    await f.events['HOD Presentation Schedule'].refresh(f.frm);
    assert.equal(saveDisabled, true);
    assert.deepEqual(properties, [
        ['enabled', 'read_only', 1], ['run_as', 'read_only', 1],
    ]);
});

test('preview uses the recipient explicit site selection', async () => {
    const f = fixture();
    await f.events['HOD Presentation Schedule'].refresh(f.frm);
    f.buttons['Preview in HOD']();
    assert.deepEqual(Array.from(f.context.frappe.route_options.site), ['Koppie']);
    assert.equal(f.context.frappe.route_options.end_date, '2026-12-20');
    assert.equal(f.context.frappe.route_options.presentation_type, 'All');
    assert.deepEqual(f.routes.map(parts => Array.from(parts)), [['hod-presentation']]);
});

test('shared recipient behavior is scoped to the HOD parent', async () => {
    const f = fixture();
    const frm = {doctype: 'Some Other Parent', doc: {doctype: 'Some Other Parent'}};
    await f.events['Production Notification Recipient'].user(frm, 'Production Notification Recipient', 'row-1');
    assert.equal(f.changes.length, 0);
});
