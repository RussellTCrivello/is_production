/*
 * Reusable floating presentation for Frappe's native Module Onboarding widget.
 *
 * The native widget remains the owner of steps, routes, validation, and completion.
 * This file only supplies a floating view and small Driver.js presentation hooks.
 */
(function (root, factory) {
    const api = factory(root);
    if (typeof module !== "undefined" && module.exports) module.exports = api;
    root.IsProductionFloatingOnboarding = api;
})(typeof window !== "undefined" ? window : globalThis, function (root) {
    "use strict";

    const PANEL_CLASS = "is-production-floating-onboarding";
    const SOURCE_CLASS = "is-production-native-onboarding-source";
    const TOUR_BODY_CLASS = "is-production-guided-tour-active";
    const components = new Set();
    let factoryInstalled = false;
    let routeObserverInstalled = false;
    let activeTour = null;
    let activeTourGeneration = 0;
    let tourGeneration = 0;
    let routeTimer = null;

    function hasDOM() {
        return typeof document !== "undefined" && !!document.body;
    }

    function __(value, args) {
        let text = typeof root.__ === "function" ? root.__(String(value)) : String(value);
        (args || []).forEach((arg, index) => {
            text = text.replace(new RegExp("\\{" + index + "\\}", "g"), String(arg));
        });
        return text;
    }

    function make(tag, className, value) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (value !== undefined && value !== null) node.textContent = String(value);
        return node;
    }

    function button(label, className, handler) {
        const node = make("button", className || "btn btn-default btn-sm", label);
        node.type = "button";
        if (handler) node.addEventListener("click", handler);
        return node;
    }

    function clear(node) {
        while (node && node.firstChild) node.removeChild(node.firstChild);
    }

    function domNode(value) {
        return value && value[0] && value[0].nodeType ? value[0] : value;
    }

    function currentUser() {
        return root.frappe && root.frappe.session && root.frappe.session.user
            ? root.frappe.session.user
            : "Guest";
    }

    function storageGet(storage, key) {
        try { return storage.getItem(key); } catch (error) { return null; }
    }

    function storageSet(storage, key, value) {
        try { storage.setItem(key, value); } catch (error) { /* storage is optional */ }
    }

    function storageRemove(storage, key) {
        try { storage.removeItem(key); } catch (error) { /* storage is optional */ }
    }

    function requiredSteps(steps) {
        const required = (steps || []).filter((step) => !step.is_optional);
        return required.length ? required : (steps || []);
    }

    /* Match Frappe: skipped required steps fill the bar, but are not done count. */
    function getProgress(steps) {
        const required = requiredSteps(steps);
        const total = required.length;
        const completed = required.filter((step) => step.is_complete).length;
        const skipped = required.filter((step) => !step.is_complete && step.is_skipped).length;
        const filled = completed + skipped;
        return {
            total,
            completed,
            skipped,
            filled,
            percentage: total ? Math.round((filled / total) * 100) : 0,
            complete: total > 0 && filled === total,
        };
    }

    function nextStep(nativeWidget, steps) {
        if (nativeWidget && Array.isArray(nativeWidget.steps) &&
            typeof nativeWidget.get_next_step === "function") {
            return nativeWidget.get_next_step() || null;
        }
        return (steps || []).find((step) => !step.is_complete && !step.is_skipped) || null;
    }

    function onboardingKey(nativeWidget, options) {
        return String((options && options.key) || nativeWidget.onboarding_name ||
            nativeWidget.label || nativeWidget.title || "onboarding");
    }

    function reportError(error) {
        console.error("Floating onboarding request failed:", error);
        if (root.frappe && typeof root.frappe.show_alert === "function") {
            root.frappe.show_alert({
                message: __("The request could not be completed. Please try again."),
                indicator: "red",
            });
        }
    }

    function closeCustomWalkthrough() {
        if (root.IsProductionOnboarding &&
            typeof root.IsProductionOnboarding.closeWalkthrough === "function") {
            root.IsProductionOnboarding.closeWalkthrough();
        }
    }

    function customWalkthroughVisible() {
        return hasDOM() && !!document.getElementById("is-production-onboarding-walkthrough");
    }

    class FloatingOnboarding {
        constructor(nativeWidget, options) {
            if (!nativeWidget) throw new Error("A native onboarding widget is required");
            this.native = nativeWidget;
            this.options = Object.assign({
                headerTitle: __("Getting Started"),
                introduction: __("Complete the required steps to get started."),
                hideSource: true,
                skipOptional: true,
                labels: {},
            }, options || {});
            this.labels = Object.assign({
                start: __("Start Step"),
                skipAll: __("Skip all"),
                hide: __("Hide for a day"),
                close: __("Close"),
                collapse: __("Collapse checklist"),
                expand: __("Expand checklist"),
                optional: __("Optional"),
                completed: __("Completed"),
                skipped: __("Skipped"),
                done: __("Done"),
                allSet: __("You're all set."),
                show: __("Show setup checklist"),
            }, this.options.labels || {});
            this.key = onboardingKey(nativeWidget, this.options);
            this.closed = hasDOM() && storageGet(sessionStorage,
                this.closedStorageKey()) === "1";
            this.hiddenForDay = false;
            this.collapsed = false;
            this.tourActive = !!activeTour;
            this.skipping = false;
            this.destroyed = false;
            this.lifecycleVersion = 0;
            this.sourceStates = new Map();
            this.blockStates = new Map();
            this.nativeInstances = new Set([nativeWidget]);
            this.build();
            wrapNativeWidget(this);
            if (this.options.hideSource !== false) this.hideSource();
            components.add(this);
            this.render();
            this.whenReady();
        }

        closedStorageKey() {
            return "is-production-floating-onboarding-closed:" + currentUser() + ":" + this.key;
        }

        build() {
            if (!hasDOM()) return;
            const panel = make("aside", PANEL_CLASS);
            panel.setAttribute("role", "complementary");
            panel.setAttribute("aria-label", __("Setup checklist"));
            panel.dataset.onboarding = this.key;

            const header = make("header", "is-production-floating-header");
            const brand = make("span", "is-production-floating-brand", "F");
            brand.setAttribute("aria-hidden", "true");
            const heading = make("h2", "is-production-floating-header-title",
                this.options.headerTitle);
            const controls = make("div", "is-production-floating-header-controls");
            this.collapseButton = button("⌄", "is-production-floating-icon-button",
                () => this.toggleCollapse());
            this.collapseButton.setAttribute("aria-label", this.labels.collapse);
            this.collapseButton.setAttribute("aria-expanded", "true");
            this.closeButton = button("×", "is-production-floating-icon-button",
                () => this.close());
            this.closeButton.setAttribute("aria-label", this.labels.close);
            this.closeButton.title = this.labels.close;
            controls.append(this.collapseButton, this.closeButton);
            header.append(brand, heading, controls);

            const body = make("div", "is-production-floating-body");
            this.bodyTitle = make("h3", "is-production-floating-title",
                this.options.title || this.native.title || this.native.label || "");
            this.introduction = make("p", "is-production-floating-introduction");
            const progress = make("div", "is-production-floating-progress");
            this.progressTrack = make("div", "is-production-floating-progress-track");
            this.progressTrack.setAttribute("role", "progressbar");
            this.progressTrack.setAttribute("aria-valuemin", "0");
            this.progressTrack.setAttribute("aria-valuemax", "100");
            this.progressFill = make("div", "is-production-floating-progress-fill");
            this.progressTrack.appendChild(this.progressFill);
            const progressMeta = make("div", "is-production-floating-progress-meta");
            this.progressCount = make("span", "is-production-floating-progress-count");
            this.progressPercent = make("span", "is-production-floating-progress-percent");
            progressMeta.append(this.progressCount, this.progressPercent);
            progress.append(this.progressTrack, progressMeta);

            this.allSet = make("div", "is-production-floating-all-set");
            this.allSet.appendChild(make("span", "", this.labels.allSet));
            this.allSet.appendChild(button(this.labels.done, "btn btn-primary btn-sm",
                () => this.close()));
            this.list = make("div", "is-production-floating-steps");
            this.list.setAttribute("role", "list");
            body.append(this.bodyTitle, this.introduction, progress, this.allSet, this.list);

            const footer = make("footer", "is-production-floating-footer");
            this.skipAllButton = button(this.labels.skipAll, "is-production-floating-skip-all",
                () => { this.skipAll().catch(() => {}); });
            this.hideButton = button(this.labels.hide, "is-production-floating-hide",
                () => this.hideForDay());
            footer.append(this.skipAllButton, this.hideButton);
            panel.append(header, body, footer);
            document.body.appendChild(panel);
            this.panel = panel;
            this.body = body;
            this.footer = footer;

            this.reopenButton = button(this.labels.show,
                "is-production-floating-onboarding-reopen", () => this.reopen());
            this.reopenButton.hidden = true;
            document.body.appendChild(this.reopenButton);
        }

        whenReady() {
            const native = this.native;
            if (this.destroyed || !hasDOM() || Array.isArray(native.steps)) return;
            if (!native.onboarding_name) return;
            // A newly-created native widget loads its steps asynchronously.  Wait for
            // that load instead of issuing a second, competing data request.
            let attempts = 0;
            const check = () => {
                this.readyTimer = null;
                if (this.destroyed || !components.has(this) || this.native !== native) return;
                if (Array.isArray(native.steps)) {
                    this.render();
                    return;
                }
                attempts += 1;
                if (attempts < 100) this.readyTimer = setTimeout(check, 100);
            };
            check();
        }

        isCurrent(nativeWidget, version) {
            return !this.destroyed && components.has(this) &&
                this.native === nativeWidget && this.lifecycleVersion === version;
        }

        hideSource(nativeWidget) {
            const native = nativeWidget || this.native;
            const node = domNode(native && native.widget);
            if (!node || !node.style) return;
            if (!this.sourceStates.has(node)) {
                this.sourceStates.set(node, {
                    display: node.style.display,
                    hadSourceClass: node.classList.contains(SOURCE_CLASS),
                });
            }
            node.classList.add(SOURCE_CLASS);
            node.style.display = "none";
            const block = node.closest ? node.closest(".ce-block") : null;
            if (block) {
                if (!this.blockStates.has(block)) {
                    this.blockStates.set(block, block.style.display);
                }
                block.style.display = "none";
            }
        }

        rebindNative(nativeWidget, options) {
            if (!nativeWidget || this.destroyed) return;
            if (nativeWidget === this.native) {
                if (this.options.hideSource !== false) this.hideSource();
                return;
            }
            if (this.readyTimer) {
                clearTimeout(this.readyTimer);
                this.readyTimer = null;
            }
            if (this.refreshTimer) {
                clearTimeout(this.refreshTimer);
                this.refreshTimer = null;
            }
            this.lifecycleVersion += 1;
            this.skipping = false;
            const previousNative = this.native;
            if (options && Object.prototype.hasOwnProperty.call(options, "title") &&
                (!this.options.title || this.options.title === previousNative.title ||
                    this.options.title === previousNative.label)) {
                // Factory options normally carry the native title.  Advance that
                // inherited value, but do not overwrite an explicit floating title.
                this.options.title = options.title;
            }
            if (this.native && this.native.__isProductionFloatingComponent === this) {
                this.native.__isProductionFloatingComponent = null;
            }
            this.native = nativeWidget;
            this.nativeInstances.add(nativeWidget);
            wrapNativeWidget(this);
            if (this.options.hideSource !== false) this.hideSource();
            this.render();
            this.whenReady();
        }

        restoreSources() {
            this.sourceStates.forEach((state, node) => {
                if (!state.hadSourceClass) node.classList.remove(SOURCE_CLASS);
                node.style.display = state.display;
            });
            this.blockStates.forEach((display, block) => {
                block.style.display = display;
            });
            this.sourceStates.clear();
            this.blockStates.clear();
        }

        resolveIntroduction() {
            const value = typeof this.options.introduction === "function"
                ? this.options.introduction(this.native)
                : this.options.introduction;
            return value === undefined || value === null ? "" : __(value);
        }

        renderStep(step, index, isNext) {
            const pending = !step.is_complete && !step.is_skipped;
            const row = make("div", "is-production-floating-step");
            row.setAttribute("role", "listitem");
            if (isNext && pending) {
                row.classList.add("is-next");
                row.setAttribute("aria-current", "step");
            }
            if (step.is_complete) row.classList.add("is-complete");
            if (step.is_skipped) row.classList.add("is-skipped");

            const statusText = step.is_complete ? "✓" : (step.is_skipped ? "–" : "○");
            const status = make("span", "is-production-floating-step-status", statusText);
            if (step.is_complete || step.is_skipped) {
                status.setAttribute("role", "img");
                status.setAttribute("aria-label",
                    step.is_complete ? this.labels.completed : this.labels.skipped);
            } else {
                status.setAttribute("aria-hidden", "true");
            }
            const content = make("div", "is-production-floating-step-content");
            const titleLine = make("div", "is-production-floating-step-title-line");
            const title = step.title || step.label || step.name || "";
            let titleNode;
            if (pending) {
                titleNode = button(title, "is-production-floating-step-title", () => {
                    this.startStep(step);
                });
                titleNode.title = title;
            } else {
                titleNode = make("span", "is-production-floating-step-title", title);
                titleNode.title = title;
            }
            titleLine.appendChild(titleNode);
            if (step.is_optional) {
                titleLine.appendChild(make("span", "is-production-floating-optional",
                    this.labels.optional));
            }
            if (step.is_skipped) {
                titleLine.appendChild(make("span", "is-production-floating-skipped-label",
                    this.labels.skipped));
            }
            if (isNext && pending) {
                titleLine.appendChild(button(this.labels.start,
                    "is-production-floating-start", () => this.startStep(step)));
            }
            content.appendChild(titleLine);
            const description = step.description || step.action_label || "";
            if (description) {
                content.appendChild(make("p", "is-production-floating-step-description",
                    description));
            }
            row.append(status, content);
            row.dataset.stepIndex = String(index);
            return row;
        }

        render() {
            if (!this.panel || this.destroyed || !this.native) return;
            const steps = Array.isArray(this.native.steps) ? this.native.steps : [];
            const progress = getProgress(steps);
            this.bodyTitle.textContent = this.options.title || this.native.title ||
                this.native.label || "";
            this.introduction.textContent = this.resolveIntroduction();
            this.progressCount.textContent = __("{0} of {1} steps completed",
                [progress.completed, progress.total]);
            this.progressPercent.textContent = progress.percentage + "%";
            this.progressFill.style.width = progress.percentage + "%";
            this.progressTrack.setAttribute("aria-valuenow", String(progress.percentage));
            this.progressTrack.setAttribute("aria-valuetext",
                __("{0} of {1} steps completed", [progress.completed, progress.total]));
            this.allSet.hidden = !progress.complete;
            clear(this.list);
            const next = nextStep(this.native, steps);
            steps.forEach((step, index) => {
                this.list.appendChild(this.renderStep(step, index, step === next));
            });
            const hasPending = steps.some((step) => !step.is_complete && !step.is_skipped);
            this.skipAllButton.hidden = !hasPending;
            this.skipAllButton.disabled = !hasPending || this.skipping;
            this.updateVisibility();
        }

        updateVisibility() {
            if (!this.panel || this.destroyed) return;
            const customWalkthroughActive = customWalkthroughVisible();
            const tourActive = this.tourActive || !!activeTour;
            const hidden = this.closed || this.hiddenForDay || tourActive || customWalkthroughActive;
            this.panel.hidden = hidden;
            this.reopenButton.hidden = !this.closed || this.hiddenForDay ||
                tourActive || customWalkthroughActive;
            if (!hidden) {
                const language = root.frappe && root.frappe.boot && root.frappe.boot.lang;
                this.panel.dir = String(language || "").toLowerCase().startsWith("ar") ? "rtl" : "ltr";
                this.panel.lang = language || "en";
            }
        }

        toggleCollapse() {
            this.collapsed = !this.collapsed;
            this.body.hidden = this.collapsed;
            this.footer.hidden = this.collapsed;
            this.panel.classList.toggle("is-collapsed", this.collapsed);
            this.collapseButton.textContent = this.collapsed ? "⌃" : "⌄";
            this.collapseButton.setAttribute("aria-expanded", String(!this.collapsed));
            this.collapseButton.setAttribute("aria-label",
                this.collapsed ? this.labels.expand : this.labels.collapse);
        }

        close() {
            this.closed = true;
            this.hiddenForDay = false;
            if (hasDOM()) storageSet(sessionStorage, this.closedStorageKey(), "1");
            this.updateVisibility();
        }

        hideForDay() {
            this.hiddenForDay = true;
            this.closed = false;
            if (hasDOM()) {
                storageRemove(sessionStorage, this.closedStorageKey());
                let dismissed = {};
                try { dismissed = JSON.parse(localStorage.getItem("dismissed-onboarding") || "{}"); }
                catch (error) { dismissed = {}; }
                const title = this.native.title || this.native.label || this.key;
                let now;
                if (root.frappe && root.frappe.datetime &&
                    typeof root.frappe.datetime.now_datetime === "function") {
                    now = root.frappe.datetime.now_datetime();
                } else {
                    now = new Date().toISOString().slice(0, 19).replace("T", " ");
                }
                dismissed[title] = now;
                storageSet(localStorage, "dismissed-onboarding", JSON.stringify(dismissed));
            }
            this.updateVisibility();
        }

        reopen() {
            if (this.destroyed) return Promise.resolve();
            if (activeTour) closeActiveTour();
            this.tourActive = false;
            this.closed = false;
            this.hiddenForDay = false;
            if (hasDOM()) {
                storageRemove(sessionStorage, this.closedStorageKey());
                let dismissed = {};
                try { dismissed = JSON.parse(localStorage.getItem("dismissed-onboarding") || "{}"); }
                catch (error) { dismissed = {}; }
                delete dismissed[this.native.title || this.native.label || this.key];
                storageSet(localStorage, "dismissed-onboarding", JSON.stringify(dismissed));
            }
            if (this.refreshTimer) {
                clearTimeout(this.refreshTimer);
                this.refreshTimer = null;
            }
            this.render();
            return this.refreshFromServer();
        }

        setTourActive(active) {
            this.tourActive = active;
            if (active && this.refreshTimer) {
                clearTimeout(this.refreshTimer);
                this.refreshTimer = null;
            }
            this.updateVisibility();
        }

        startStep(step) {
            if (!step || step.is_complete || step.is_skipped) return Promise.resolve();
            closeCustomWalkthrough();
            if (typeof this.native.run_action !== "function") {
                reportError(new Error("The native onboarding action is unavailable"));
                return Promise.resolve();
            }
            try {
                return Promise.resolve(this.native.run_action(step)).catch(reportError);
            } catch (error) {
                reportError(error);
                return Promise.resolve();
            }
        }

        skipAll() {
            if (this.skipping || this.destroyed) return Promise.resolve();
            const native = this.native;
            const version = this.lifecycleVersion;
            const steps = Array.isArray(native.steps) ? native.steps : [];
            const pending = steps.filter((step) => {
                if (step.is_complete || step.is_skipped) return false;
                return this.options.skipOptional || !step.is_optional;
            });
            if (!pending.length) return Promise.resolve();
            this.skipping = true;
            this.render();
            let chain = Promise.resolve();
            pending.forEach((step) => {
                chain = chain.then(() => {
                    if (!this.isCurrent(native, version)) return;
                    if (typeof native.skip_step === "function") {
                        return native.skip_step(step);
                    }
                    if (typeof native.update_step_status === "function") {
                        return native.update_step_status(step, "is_skipped");
                    }
                    throw new Error("The native onboarding skip action is unavailable");
                });
            });
            return chain.then(() => {
                if (!this.isCurrent(native, version)) return;
                this.skipping = false;
                this.render();
                return this.refreshFromServer();
            }).catch((error) => {
                if (this.isCurrent(native, version)) {
                    this.skipping = false;
                    this.render();
                    reportError(error);
                }
                throw error;
            });
        }

        scheduleRefresh(delay) {
            if (!hasDOM() || this.destroyed) return;
            if (this.refreshTimer) clearTimeout(this.refreshTimer);
            this.refreshTimer = setTimeout(() => {
                this.refreshTimer = null;
                if (!components.has(this) || this.destroyed || this.tourActive || activeTour) return;
                this.refreshFromServer();
            }, delay || 300);
        }

        refreshFromServer() {
            const native = this.native;
            const version = this.lifecycleVersion;
            if (this.destroyed || !components.has(this) || !hasDOM() || !root.frappe ||
                typeof root.frappe.xcall !== "function" || !native ||
                !Array.isArray(native.steps) || !native.steps.length) {
                return Promise.resolve();
            }
            if (this.hiddenForDay) return Promise.resolve();
            const oldSteps = native.steps;
            const obSteps = oldSteps.map((step) => ({
                step: step.name,
                is_optional: step.is_optional,
            }));
            return root.frappe.xcall(
                "frappe.desk.doctype.onboarding_step.onboarding_step.get_onboarding_steps",
                { ob_steps: obSteps }
            ).then((freshSteps) => {
                if (!this.isCurrent(native, version) || !Array.isArray(freshSteps)) return;
                const sameOrder = freshSteps.length === oldSteps.length && freshSteps.every(
                    (step, index) => step.name === oldSteps[index].name
                );
                if (sameOrder) {
                    freshSteps.forEach((fresh, index) => Object.assign(oldSteps[index], fresh));
                    if (typeof native.update_progress === "function") {
                        native.update_progress();
                    }
                    if (typeof native.set_open_step === "function" &&
                        typeof native.get_next_step === "function") {
                        native.set_open_step(native.get_next_step());
                    }
                } else {
                    native.steps = freshSteps;
                    if (typeof native.make_body === "function") native.make_body();
                }
                if (this.isCurrent(native, version)) this.render();
            }).catch((error) => {
                if (this.isCurrent(native, version)) reportError(error);
            });
        }

        destroy() {
            if (this.destroyed) return;
            this.destroyed = true;
            components.delete(this);
            if (this.readyTimer) {
                clearTimeout(this.readyTimer);
                this.readyTimer = null;
            }
            if (this.refreshTimer) {
                clearTimeout(this.refreshTimer);
                this.refreshTimer = null;
            }
            if (this.panel) this.panel.remove();
            if (this.reopenButton) this.reopenButton.remove();
            this.nativeInstances.forEach((native) => {
                if (native && native.__isProductionFloatingComponent === this) {
                    native.__isProductionFloatingComponent = null;
                }
            });
            this.nativeInstances.clear();
            this.restoreSources();
            this.native = null;
        }
    }

    function wrapNativeWidget(component) {
        const native = component.native;
        if (native.__isProductionFloatingWrapped) {
            native.__isProductionFloatingComponent = component;
            return;
        }
        const originals = {
            update_progress: native.update_progress,
            set_open_step: native.set_open_step,
            make_body: native.make_body,
            destroy: native.destroy,
            delete: native.delete,
        };
        ["update_progress", "set_open_step", "make_body"].forEach((method) => {
            if (typeof originals[method] !== "function") return;
            native[method] = function () {
                const result = originals[method].apply(this, arguments);
                const current = this.__isProductionFloatingComponent;
                if (current) current.render();
                return result;
            };
        });
        // Native workspace code can destroy or delete a widget without notifying
        // this component.  Clean up first, while its source nodes are still
        // available, and preserve the native method's return value.
        ["destroy", "delete"].forEach((method) => {
            if (typeof originals[method] !== "function") return;
            native[method] = function () {
                const current = this.__isProductionFloatingComponent;
                if (current) current.destroy();
                return originals[method].apply(this, arguments);
            };
        });
        native.__isProductionFloatingOriginals = originals;
        native.__isProductionFloatingWrapped = true;
        native.__isProductionFloatingComponent = component;
    }

    function attach(nativeWidget, options) {
        if (!nativeWidget) return null;
        let dismissed = false;
        try {
            dismissed = typeof nativeWidget.is_dismissed === "function" && nativeWidget.is_dismissed();
        } catch (error) {
            dismissed = false;
        }
        const key = onboardingKey(nativeWidget, options);
        const existing = Array.from(components).find((component) => component.key === key);
        if (nativeWidget.in_customize_mode || dismissed) {
            // Customize mode and native dismissal must not leave a stale floating
            // panel pointing at a widget that is no longer the visible source.
            if (existing) existing.destroy();
            return null;
        }
        if (existing) {
            // A workspace rerender can replace the native object and its DOM while
            // retaining the same onboarding key.  Keep one panel, but always bind
            // it to the new native object so actions and refreshes use that object.
            existing.rebindNative(nativeWidget, options);
            return existing;
        }
        return new FloatingOnboarding(nativeWidget, options);
    }

    function installFactory() {
        if (factoryInstalled) return true;
        if (!root.frappe || !root.frappe.widget ||
            typeof root.frappe.widget.make_widget !== "function") return false;
        const original = root.frappe.widget.make_widget;
        const wrapped = function (opts) {
            const widget = original.apply(this, arguments);
            if (opts && opts.widget_type === "onboarding" && widget) attach(widget, opts);
            return widget;
        };
        wrapped.__isProductionFloatingOnboarding = true;
        root.frappe.widget.make_widget = wrapped;
        factoryInstalled = true;
        return true;
    }

    function direction() {
        const language = root.frappe && root.frappe.boot && root.frappe.boot.lang;
        return String(language || "").toLowerCase().startsWith("ar") ? "rtl" : "ltr";
    }

    function decorateDriverPopover(driver, highlighted) {
        if (!hasDOM()) return;
        const popover = document.getElementById("driver-popover-item");
        if (!popover) return;
        popover.classList.add("is-production-guided-tour");
        popover.dir = direction();
        popover.lang = (root.frappe && root.frappe.boot && root.frappe.boot.lang) || "en";

        let close = null;
        Array.from(popover.children).forEach((child) => {
            if (child.classList.contains("is-production-tour-close")) close = child;
        });
        if (!close) {
            close = button("×", "is-production-tour-close", (event) => {
                event.preventDefault();
                event.stopPropagation();
                if (driver.__productionFormTour && activeTour === driver.__productionFormTour) {
                    closeActiveTour();
                } else {
                    driver.reset();
                }
            });
            close.setAttribute("aria-label", __("Close guided tour"));
            close.title = __("Return to checklist");
            popover.insertBefore(close, popover.firstChild);
        }

        const oldProgress = popover.querySelector(".is-production-tour-progress");
        if (oldProgress) oldProgress.remove();
        const options = highlighted && highlighted.popover && highlighted.popover.options
            ? highlighted.popover.options
            : {};
        const total = Number(options.totalCount) || (driver.steps || []).length || 1;
        const current = Math.max(0, Math.min(total - 1,
            Number.isFinite(Number(options.currentIndex))
                ? Number(options.currentIndex)
                : Math.max(0, (driver.steps || []).indexOf(highlighted))));
        const progress = make("div", "is-production-tour-progress");
        progress.setAttribute("role", "img");
        progress.setAttribute("aria-label", __("Step {0} of {1}", [current + 1, total]));
        const dots = make("span", "is-production-tour-dots");
        dots.setAttribute("aria-hidden", "true");
        for (let index = 0; index < total; index += 1) {
            const dot = make("span", "is-production-tour-dot" +
                (index === current ? " is-current" : "") +
                (index < current ? " is-past" : ""));
            dots.appendChild(dot);
        }
        progress.appendChild(dots);
        const footer = popover.querySelector(".driver-popover-footer");
        if (footer) popover.insertBefore(progress, footer);
        else popover.appendChild(progress);

        const previous = popover.querySelector(".driver-prev-btn");
        const next = popover.querySelector(".driver-next-btn");
        const closeFooter = popover.querySelector(".driver-close-btn");
        if (previous) {
            previous.textContent = __("Back");
            previous.setAttribute("aria-disabled", current === 0 ? "true" : "false");
        }
        if (next) next.textContent = __(current === total - 1 ? "Done" : "Next");
        if (closeFooter) {
            closeFooter.textContent = __("Close");
            closeFooter.style.display = "none";
        }
    }

    function beginTour(tour) {
        if (!tour) return;
        if (activeTour && activeTour !== tour) {
            const previous = activeTour;
            if (previous.endTimer) {
                clearTimeout(previous.endTimer);
                previous.endTimer = null;
            }
            if (previous.driver && previous.driver.isActivated !== false) {
                previous.driver.reset(true);
            }
            finishTour(previous, false);
        }
        activeTour = tour;
        tourGeneration += 1;
        activeTourGeneration = tourGeneration;
        if (tour.endTimer) {
            clearTimeout(tour.endTimer);
            tour.endTimer = null;
        }
        // Set the global tour state before closing the custom overlay.  Its
        // visibility callback must not briefly reveal the floating checklist.
        closeCustomWalkthrough();
        if (hasDOM()) document.body.classList.add(TOUR_BODY_CLASS);
        components.forEach((component) => component.setTourActive(true));
    }

    function finishTour(tour, refresh = true) {
        if (!tour || activeTour !== tour) return;
        if (tour.endTimer) {
            clearTimeout(tour.endTimer);
            tour.endTimer = null;
        }
        activeTour = null;
        activeTourGeneration = 0;
        if (hasDOM()) document.body.classList.remove(TOUR_BODY_CLASS);
        components.forEach((component) => {
            component.setTourActive(false);
            if (refresh) component.scheduleRefresh(400);
        });
    }

    function scheduleTourEnd(tour) {
        if (!tour || activeTour !== tour) return;
        if (tour.endTimer) clearTimeout(tour.endTimer);
        // Tab changes can reset and immediately restart a Driver tour.  Wait one
        // tick so that a real close/route change restores the checklist without
        // flashing it between those two operations.
        tour.endTimer = setTimeout(() => {
            tour.endTimer = null;
            finishTour(tour);
        }, 60);
    }

    function enhanceFormTour(FormTour) {
        if (!FormTour || !FormTour.prototype || FormTour.prototype.__isProductionFloatingEnhanced) {
            return;
        }
        const proto = FormTour.prototype;
        const originalInitDriver = proto.init_driver;
        const originalStart = proto.start;
        if (typeof originalInitDriver !== "function" || typeof originalStart !== "function") return;

        proto.init_driver = function () {
            const result = originalInitDriver.apply(this, arguments);
            const driver = this.driver;
            if (!driver || driver.__isProductionFloatingEnhanced) return result;
            driver.__isProductionFloatingEnhanced = true;
            driver.__productionFormTour = this;
            driver.options.className = [driver.options.className,
                "is-production-guided-tour"].filter(Boolean).join(" ");
            driver.options.opacity = 0.55;
            driver.options.prevBtnText = __("Back");
            driver.options.nextBtnText = __("Next");
            driver.options.startBtnText = __("Next");
            driver.options.doneBtnText = __("Done");
            driver.options.closeBtnText = __("Close");

            const originalHighlighted = driver.options.onHighlighted;
            driver.options.onHighlighted = function (highlighted) {
                // Driver.js schedules popover.show() before invoking this callback.
                // Decorate after that method attaches the actual popover DOM.
                if (highlighted && highlighted.popover &&
                    typeof highlighted.popover.show === "function" &&
                    !highlighted.popover.__isProductionFloatingDecorated) {
                    const popover = highlighted.popover;
                    const originalShow = popover.show;
                    popover.show = function () {
                        const showResult = originalShow.apply(this, arguments);
                        decorateDriverPopover(driver, highlighted);
                        return showResult;
                    };
                    popover.__isProductionFloatingDecorated = true;
                }
                if (typeof originalHighlighted === "function") {
                    originalHighlighted.call(this, highlighted);
                }
                decorateDriverPopover(driver, highlighted);
            };
            const originalReset = driver.options.onReset;
            driver.options.onReset = function (highlighted) {
                if (typeof originalReset === "function") originalReset.call(this, highlighted);
                scheduleTourEnd(driver.__productionFormTour);
            };
            return result;
        };

        proto.start = function () {
            beginTour(this);
            return originalStart.apply(this, arguments);
        };
        proto.__isProductionFloatingEnhanced = true;
    }

    function installFormTour() {
        if (!root.frappe || !root.frappe.ui || !root.frappe.ui.form ||
            !root.frappe.ui.form.FormTour) return false;
        enhanceFormTour(root.frappe.ui.form.FormTour);
        return true;
    }

    function installRouteRefresh() {
        if (routeObserverInstalled) return true;
        if (!root.frappe || !root.frappe.router ||
            typeof root.frappe.router.on !== "function") return false;
        routeObserverInstalled = true;
        root.frappe.router.on("change", () => {
            const routeTour = activeTour;
            const routeGeneration = activeTourGeneration;
            clearTimeout(routeTimer);
            routeTimer = setTimeout(() => {
                routeTimer = null;
                // FormTour registers its own route listener.  Run after all
                // listeners have had a chance to reset Driver, then finish only
                // the tour that was active for this route event.  A tour started
                // while the new form was loading must remain open.
                if (activeTour && activeTour === routeTour &&
                    activeTourGeneration === routeGeneration) closeActiveTour();
                components.forEach((component) => {
                    if (!component.closed && !component.hiddenForDay) component.scheduleRefresh(300);
                });
            }, 300);
        });
        return true;
    }

    function closeActiveTour() {
        const tour = activeTour;
        if (!tour) return;
        // Driver.reset() is synchronous for onReset.  Avoid resetting an already
        // reset native tour a second time when its own route listener ran first.
        if (tour.driver && tour.driver.isActivated !== false) tour.driver.reset(true);
        finishTour(tour);
    }

    function refreshVisibility() {
        components.forEach((component) => component.updateVisibility());
    }

    function autoInitialize() {
        if (!hasDOM() || !root.frappe || root.frappe.session?.user === "Guest") return;
        if (!installFactory()) {
            setTimeout(autoInitialize, 100);
            return;
        }
        if (!installFormTour() || !installRouteRefresh()) {
            setTimeout(autoInitialize, 100);
            return;
        }
    }

    const exported = {
        FloatingOnboarding,
        attach,
        components,
        getProgress,
        requiredSteps,
        nextStep,
        installFactory,
        installFormTour,
        installRouteRefresh,
        enhanceFormTour,
        decorateDriverPopover,
        beginTour,
        finishTour,
        closeActiveTour,
        refreshVisibility,
        autoInitialize,
        PANEL_CLASS,
        TOUR_BODY_CLASS,
    };
    root.IsProductionFloatingOnboarding = exported;
    if (hasDOM() && root.frappe) setTimeout(autoInitialize, 0);
    return exported;
});
