const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const floating = require('../is_production/public/js/floating_onboarding.js');

function makeNative(steps) {
    return {
        label: 'Production Onboarding',
        title: 'Set up Production',
        steps,
        started: [],
        skipped: [],
        run_action(step) { this.started.push(step.name); },
        skip_step(step) {
            step.is_skipped = 1;
            this.skipped.push(step.name);
            return Promise.resolve();
        },
        update_progress() { this.progressUpdated = true; },
        set_open_step() {},
        get_next_step() {
            return this.steps.find((step) => !step.is_complete && !step.is_skipped) || null;
        },
    };
}

function steps() {
    return [
        { name: 'one', title: 'One', is_complete: 1, is_optional: 0 },
        { name: 'two', title: 'Two', is_complete: 0, is_skipped: 1, is_optional: 0 },
        { name: 'three', title: 'Three', is_complete: 0, is_optional: 0 },
        { name: 'optional', title: 'Optional', is_complete: 0, is_optional: 1 },
    ];
}

test('floating progress keeps native required, optional, and skipped semantics', () => {
    const progress = floating.getProgress(steps());
    assert.deepEqual(progress, {
        total: 3,
        completed: 1,
        skipped: 1,
        filled: 2,
        percentage: 67,
        complete: false,
    });
    const allSkipped = floating.getProgress([
        { is_complete: 0, is_skipped: 1, is_optional: 0 },
        { is_complete: 0, is_skipped: 1, is_optional: 0 },
    ]);
    assert.equal(allSkipped.complete, true);
    assert.equal(allSkipped.completed, 0);
    assert.equal(allSkipped.percentage, 100);
    assert.equal(floating.getProgress([]).percentage, 0);
});

test('floating Start Step delegates to the existing native action', async () => {
    const native = makeNative(steps());
    const component = new floating.FloatingOnboarding(native);
    let customClosed = 0;
    const previous = global.IsProductionOnboarding;
    global.IsProductionOnboarding = { closeWalkthrough() { customClosed += 1; } };
    try {
        await component.startStep(native.steps[2]);
        assert.deepEqual(native.started, ['three']);
        assert.equal(customClosed, 1);
        await component.startStep(native.steps[0]);
        assert.deepEqual(native.started, ['three']);
    } finally {
        if (previous) global.IsProductionOnboarding = previous;
        else delete global.IsProductionOnboarding;
        component.destroy();
    }
});

test('skip all uses native skip methods and can preserve optional tasks', async () => {
    const native = makeNative(steps());
    const component = new floating.FloatingOnboarding(native, { skipOptional: false });
    try {
        await component.skipAll();
        assert.deepEqual(native.skipped, ['three']);
        assert.equal(native.steps[3].is_skipped, undefined);
    } finally {
        component.destroy();
    }

    const allNative = makeNative(steps());
    const allComponent = new floating.FloatingOnboarding(allNative);
    try {
        await allComponent.skipAll();
        assert.deepEqual(allNative.skipped, ['three', 'optional']);
    } finally {
        allComponent.destroy();
    }
});

test('native progress updates refresh the floating view without replacing state', () => {
    const native = makeNative(steps());
    const component = new floating.FloatingOnboarding(native);
    let renders = 0;
    component.render = () => { renders += 1; };
    try {
        native.update_progress();
        assert.equal(native.progressUpdated, true);
        assert.equal(renders, 1);
        assert.equal(native.steps.length, 4);
    } finally {
        component.destroy();
    }
});

test('Form Tour enhancement retains native callbacks and adds Back/Next tour options', async () => {
    class FakeFormTour {
        init_driver() {
            this.driver = {
                options: { className: 'frappe-driver' },
                steps: [],
                resetCount: 0,
                reset() { this.resetCount += 1; },
            };
        }
        start(index) { this.started = index; }
    }
    floating.enhanceFormTour(FakeFormTour);
    const tour = new FakeFormTour();
    tour.init_driver();
    assert.equal(tour.driver.options.opacity, 0.55);
    assert.equal(tour.driver.options.prevBtnText, 'Back');
    assert.equal(tour.driver.options.nextBtnText, 'Next');
    assert.match(tour.driver.options.className, /is-production-guided-tour/);
    tour.start(2);
    assert.equal(tour.started, 2);
    tour.driver.options.onReset();
    await new Promise((resolve) => setTimeout(resolve, 90));
    floating.closeActiveTour();
    assert.equal(tour.driver.resetCount, 0);
});

test('floating client uses safe text rendering and registers its Desk assets', () => {
    const source = fs.readFileSync(path.join(__dirname,
        '../is_production/public/js/floating_onboarding.js'), 'utf8');
    assert.equal(source.includes('innerHTML'), false);
    assert.equal(source.includes('insertAdjacentHTML'), false);
    assert.match(source, /textContent/);
    const hooks = fs.readFileSync(path.join(__dirname, '../is_production/hooks.py'), 'utf8');
    assert.match(hooks, /floating_onboarding\.js/);
    assert.match(hooks, /floating_onboarding\.css/);
});

test('same-key attach rebinds actions and progress to the replacement native widget', () => {
    const first = makeNative(steps());
    const second = makeNative(steps());
    second.title = 'Replacement onboarding';
    const component = floating.attach(first, { key: 'lifecycle-rebind' });
    try {
        const attached = floating.attach(second, { key: 'lifecycle-rebind' });
        assert.equal(attached, component);
        assert.equal(component.native, second);
        assert.equal(first.__isProductionFloatingComponent, null);
        assert.equal(second.__isProductionFloatingComponent, component);
        let renders = 0;
        component.render = () => { renders += 1; };
        second.update_progress();
        assert.equal(second.progressUpdated, true);
        assert.equal(renders, 1);
    } finally {
        component.destroy();
    }
});

test('native destroy cleans up the floating component and preserves native cleanup', () => {
    const native = makeNative(steps());
    let nativeDestroyed = 0;
    native.destroy = function () { nativeDestroyed += 1; };
    const component = new floating.FloatingOnboarding(native);
    native.destroy();
    assert.equal(nativeDestroyed, 1);
    assert.equal(component.destroyed, true);
    assert.equal(floating.components.has(component), false);
    assert.equal(native.__isProductionFloatingComponent, null);
    native.destroy();
    assert.equal(nativeDestroyed, 2, 'the native method remains callable after floating cleanup');
});

test('a refresh response from a replaced native widget cannot overwrite new state', async () => {
    const first = makeNative(steps());
    const second = makeNative(steps());
    second.steps[2].title = 'New native title';
    const component = new floating.FloatingOnboarding(first);
    component.render = () => {};
    const previousDocument = global.document;
    const previousFrappe = global.frappe;
    let resolveRequest;
    try {
        global.document = { body: {} };
        global.frappe = {
            xcall() {
                return new Promise((resolve) => { resolveRequest = resolve; });
            },
        };
        const request = component.refreshFromServer();
        component.rebindNative(second);
        const staleSteps = steps().map((step) => ({ ...step, title: 'Stale response' }));
        resolveRequest(staleSteps);
        await request;
        assert.equal(first.steps[2].title, 'Three');
        assert.equal(second.steps[2].title, 'New native title');
    } finally {
        component.destroy();
        if (previousDocument === undefined) delete global.document;
        else global.document = previousDocument;
        if (previousFrappe === undefined) delete global.frappe;
        else global.frappe = previousFrappe;
    }
});

test('reopen closes an active tour before restoring the checklist state', async () => {
    const native = makeNative(steps());
    const component = new floating.FloatingOnboarding(native);
    let resets = 0;
    const tour = {
        driver: {
            isActivated: true,
            reset() { resets += 1; this.isActivated = false; },
        },
    };
    try {
        floating.beginTour(tour);
        assert.equal(component.tourActive, true);
        await component.reopen();
        assert.equal(resets, 1);
        assert.equal(component.tourActive, false);
        assert.equal(component.closed, false);
    } finally {
        floating.closeActiveTour();
        component.destroy();
    }
});

test('route cleanup finishes a tour after the native route reset', async () => {
    const previousFrappe = global.frappe;
    const listeners = [];
    global.frappe = {
        router: { on(event, callback) { if (event === 'change') listeners.push(callback); } },
    };
    const native = makeNative(steps());
    const component = new floating.FloatingOnboarding(native);
    let resets = 0;
    const tour = {
        driver: {
            isActivated: true,
            reset() { resets += 1; this.isActivated = false; },
        },
    };
    try {
        assert.equal(floating.installRouteRefresh(), true);
        floating.beginTour(tour);
        // Simulate FormTour's own route listener having reset Driver already.
        tour.driver.isActivated = false;
        listeners.forEach((listener) => listener());
        await new Promise((resolve) => setTimeout(resolve, 350));
        assert.equal(component.tourActive, false);
        assert.equal(resets, 0, 'route cleanup does not reset an inactive Driver twice');

        // A route event can precede the asynchronous form load that starts a
        // tour.  The old route timer must not close that new tour.
        listeners.forEach((listener) => listener());
        tour.driver.isActivated = true;
        floating.beginTour(tour);
        await new Promise((resolve) => setTimeout(resolve, 350));
        assert.equal(component.tourActive, true);
        floating.closeActiveTour();
        assert.equal(component.tourActive, false);
    } finally {
        floating.closeActiveTour();
        component.destroy();
        if (previousFrappe === undefined) delete global.frappe;
        else global.frappe = previousFrappe;
    }
});
