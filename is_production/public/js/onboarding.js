/* Isambane Production onboarding, contextual help, and accessible walkthroughs. */
(function (root) {
    "use strict";

    const API = "is_production.production.onboarding.api.";
    const STORAGE_KEY = "is-production-onboarding-walkthrough";
    const FIRST_TIME_KEY = "is-production-onboarding-first-time-checked";
    const state = {
        dashboard: null,
        language: "en",
        page: null,
        currentLesson: null,
        walkthrough: null,
        helpObserver: null,
        searchTimer: null,
    };

    function translate(value) {
        return typeof root.__ === "function" ? root.__(value) : value;
    }

    function hasDOM() {
        return typeof document !== "undefined" && !!document.body;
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

    function call(method, args) {
        if (!root.frappe || typeof root.frappe.call !== "function") {
            return Promise.reject(new Error("Frappe is unavailable"));
        }
        return root.frappe.call({ method: API + method, args: args || {} });
    }

    function message(response) {
        return response && Object.prototype.hasOwnProperty.call(response, "message")
            ? response.message
            : response;
    }

    function reportError(error) {
        console.error("Onboarding request failed:", error);
        if (state.page && state.page.status) {
            state.page.status.textContent = translate("The request could not be completed. Please try again.");
        }
    }

    function normalizeLanguage(value) {
        return String(value || "en").replace("_", "-").toLowerCase().startsWith("ar") ? "ar" : "en";
    }

    function progressPercent(lesson) {
        return lesson && lesson.progress && Number.isFinite(Number(lesson.progress.percentage))
            ? Number(lesson.progress.percentage)
            : 0;
    }

    function findStep(lesson, key) {
        return (lesson.steps || []).find((step) => step.key === key) || null;
    }

    function nextWalkthroughStep(lesson, currentKey, progress) {
        const nextKey = progress && progress.current_step;
        return nextKey && nextKey !== currentKey ? findStep(lesson, nextKey) : null;
    }

    function routeParts(route) {
        return String(route || "").split("/").filter(Boolean);
    }

    function setDirection(language) {
        state.language = normalizeLanguage(language);
        if (state.page && state.page.container) {
            state.page.container.dir = state.language === "ar" ? "rtl" : "ltr";
            state.page.container.lang = state.language;
        }
    }

    function notify(textValue, indicator) {
        if (root.frappe && typeof root.frappe.show_alert === "function") {
            root.frappe.show_alert({ message: textValue, indicator: indicator || "green" });
        }
    }

    function openRoute(route) {
        if (route && root.frappe && typeof root.frappe.set_route === "function") {
            return root.frappe.set_route(route);
        }
        return Promise.resolve();
    }

    function currentUser() {
        return root.frappe && root.frappe.session && root.frappe.session.user
            ? root.frappe.session.user
            : "Guest";
    }

    function storageKeyForUser(user) {
        return STORAGE_KEY + ":" + (user || "Guest");
    }

    function walkthroughStorageKey() {
        // A browser session can contain more than one Frappe user.  Never let
        // one user's walkthrough content or step state be resumed by another.
        return storageKeyForUser(currentUser());
    }

    function firstTimeStorageKey(user) {
        return FIRST_TIME_KEY + ":" + (user || currentUser() || "Guest");
    }

    function saveWalkthrough() {
        if (!hasDOM() || !state.walkthrough) return;
        try {
            sessionStorage.setItem(walkthroughStorageKey(), JSON.stringify(state.walkthrough));
        } catch (error) {
            // Storage can be disabled; the in-memory walkthrough still works.
        }
    }

    function storedWalkthrough() {
        if (!hasDOM()) return null;
        try {
            const value = sessionStorage.getItem(walkthroughStorageKey());
            return value ? JSON.parse(value) : null;
        } catch (error) {
            return null;
        }
    }

    function clearWalkthroughStorage() {
        if (!hasDOM()) return;
        try { sessionStorage.removeItem(walkthroughStorageKey()); } catch (error) { /* ignore */ }
    }

    function removeHighlight() {
        if (!hasDOM()) return;
        document.querySelectorAll(".is-production-onboarding-highlight").forEach((node) => {
            node.classList.remove("is-production-onboarding-highlight");
        });
    }

    function refreshFloatingVisibility() {
        if (root.IsProductionFloatingOnboarding &&
            typeof root.IsProductionFloatingOnboarding.refreshVisibility === "function") {
            root.IsProductionFloatingOnboarding.refreshVisibility();
        }
    }

    function closeWalkthrough() {
        removeHighlight();
        if (hasDOM()) {
            const overlay = document.getElementById("is-production-onboarding-walkthrough");
            if (overlay) overlay.remove();
        }
        state.walkthrough = null;
        clearWalkthroughStorage();
        refreshFloatingVisibility();
    }

    function ensureOverlay() {
        let overlay = document.getElementById("is-production-onboarding-walkthrough");
        if (overlay) return overlay;
        overlay = make("div", "is-production-onboarding-walkthrough");
        overlay.id = "is-production-onboarding-walkthrough";
        overlay.setAttribute("aria-live", "polite");
        overlay.appendChild(make("div", "is-production-onboarding-backdrop"));
        const tooltip = make("section", "is-production-onboarding-tooltip");
        tooltip.setAttribute("role", "dialog");
        tooltip.setAttribute("aria-modal", "false");
        tooltip.setAttribute("aria-label", translate("Guided walkthrough"));
        tooltip.id = "is-production-onboarding-tooltip";
        overlay.appendChild(tooltip);
        document.body.appendChild(overlay);
        return overlay;
    }

    function positionTooltip(target, tooltip) {
        if (!tooltip) return;
        const width = Math.min(380, Math.max(280, window.innerWidth - 32));
        const height = tooltip.offsetHeight || 260;
        let left = Math.max(16, (window.innerWidth - width) / 2);
        let top = 16;
        if (target) {
            const rect = target.getBoundingClientRect();
            left = rect.right + 16;
            if (left + width > window.innerWidth - 16) left = rect.left - width - 16;
            if (left < 16) left = Math.max(16, (window.innerWidth - width) / 2);
            top = rect.top;
            if (top + height > window.innerHeight - 16) top = Math.max(16, window.innerHeight - height - 16);
        }
        tooltip.style.width = width + "px";
        tooltip.style.left = left + "px";
        tooltip.style.top = top + "px";
    }

    function walkthroughStep() {
        if (!state.walkthrough) return null;
        return findStep(state.walkthrough.lesson, state.walkthrough.stepKey);
    }

    function renderWalkthrough() {
        if (!hasDOM() || !state.walkthrough) return;
        const step = walkthroughStep();
        if (!step) { closeWalkthrough(); return; }
        const overlay = ensureOverlay();
        const tooltip = overlay.querySelector("#is-production-onboarding-tooltip");
        clear(tooltip);
        removeHighlight();
        tooltip.dir = state.language === "ar" ? "rtl" : "ltr";
        tooltip.lang = state.language;
        tooltip.appendChild(make("div", "is-production-onboarding-step-count",
            translate("Step") + " " + (state.walkthrough.lesson.steps.indexOf(step) + 1) + " / " + state.walkthrough.lesson.steps.length));
        tooltip.appendChild(make("h3", "", step.title));
        tooltip.appendChild(make("p", "", step.body));
        if (step.example) tooltip.appendChild(make("p", "is-production-onboarding-example", step.example));

        let target = null;
        if (step.target_selector) {
            try { target = document.querySelector(step.target_selector); } catch (error) { target = null; }
        }
        if (target) {
            target.classList.add("is-production-onboarding-highlight");
            target.scrollIntoView({ behavior: "smooth", block: "center" });
        }

        const actions = make("div", "is-production-onboarding-tooltip-actions");
        actions.appendChild(button(translate("Close"), "btn btn-default btn-sm", closeWalkthrough));
        if (step.action_route) {
            actions.appendChild(button(step.action_label || translate("Open module"), "btn btn-primary btn-sm", () => {
                saveWalkthrough();
                openRoute(step.action_route).then(() => setTimeout(resumeStoredWalkthrough, 500));
            }));
        }
        actions.appendChild(button(translate("Skip step"), "btn btn-default btn-sm", () => progressAction("skip")));
        actions.appendChild(button(translate("Mark complete and next"), "btn btn-primary btn-sm", () => progressAction("complete")));
        tooltip.appendChild(actions);
        if (!target) {
            tooltip.appendChild(make("p", "text-muted", translate("Open the module if the highlighted element is not visible yet.")));
        }
        positionTooltip(target, tooltip);
        refreshFloatingVisibility();
    }

    function startWalkthrough(lesson, stepKey) {
        if (state.dashboard && (Number(state.dashboard.settings?.enabled) === 0 || Number(state.dashboard.preferences?.guidance_enabled) === 0)) {
            notify(translate("Guided learning is disabled. Enable it in preferences to start a walkthrough."), "orange");
            return;
        }
        const step = findStep(lesson, stepKey || (lesson.steps[0] && lesson.steps[0].key));
        if (!step) return;
        if (root.IsProductionFloatingOnboarding &&
            typeof root.IsProductionFloatingOnboarding.closeActiveTour === "function") {
            root.IsProductionFloatingOnboarding.closeActiveTour();
        }
        state.walkthrough = { lesson, stepKey: step.key };
        setDirection(state.language);
        saveWalkthrough();
        renderWalkthrough();
    }

    function resumeStoredWalkthrough() {
        if (state.walkthrough || !hasDOM()) return;
        const stored = storedWalkthrough();
        if (!stored || !stored.lesson || !stored.stepKey || !findStep(stored.lesson, stored.stepKey)) return;
        state.walkthrough = stored;
        setDirection(state.language);
        renderWalkthrough();
    }

    function progressAction(action) {
        if (!state.walkthrough) return;
        const current = state.walkthrough;
        const step = walkthroughStep();
        if (!step) return;
        call("record_progress", { lesson: current.lesson.name, step_key: step.key, action }).then((response) => {
            const progress = message(response);
            current.lesson.progress = progress;
            // The server owns progress ordering and filters stale step keys.
            // In particular, it can wrap to an earlier outstanding step when
            // steps were completed out of order.
            const next = nextWalkthroughStep(current.lesson, step.key, progress);
            if (next && next.key !== step.key && (action === "complete" || action === "skip")) {
                current.stepKey = next.key;
                saveWalkthrough();
                renderWalkthrough();
            } else {
                closeWalkthrough();
            }
            if (state.page) loadDashboard();
        }).catch(reportError);
    }

    function renderProgress(lesson) {
        const wrapper = make("div", "is-production-onboarding-progress");
        const summary = lesson.progress || { percentage: 0, completed_steps: 0, total_steps: (lesson.steps || []).length, outstanding_steps: (lesson.steps || []).length };
        wrapper.appendChild(make("div", "is-production-onboarding-progress-label",
            translate("Progress") + ": " + (summary.percentage || 0) + "% · " +
            (summary.completed_steps || 0) + " / " + (summary.total_steps || 0) + " " + translate("completed")));
        const bar = make("div", "is-production-onboarding-progress-track");
        const fill = make("div", "is-production-onboarding-progress-fill");
        fill.style.width = Math.max(0, Math.min(100, summary.percentage || 0)) + "%";
        fill.setAttribute("role", "progressbar");
        fill.setAttribute("aria-valuemin", "0");
        fill.setAttribute("aria-valuemax", "100");
        fill.setAttribute("aria-valuenow", String(summary.percentage || 0));
        bar.appendChild(fill);
        wrapper.appendChild(bar);
        wrapper.appendChild(make("div", "text-muted",
            (summary.outstanding_steps || 0) + " " + translate("outstanding") +
            ((summary.skipped_steps || 0) ? " · " + summary.skipped_steps + " " + translate("skipped") : "")));
        return wrapper;
    }

    function renderLessonDetail(lesson) {
        const container = state.page.detail;
        clear(container);
        state.currentLesson = lesson;
        container.appendChild(make("div", "is-production-onboarding-content-type", translate(lesson.content_type || "Lesson")));
        container.appendChild(make("h2", "", lesson.title));
        container.appendChild(renderProgress(lesson));
        const actions = make("div", "is-production-onboarding-detail-actions");
        actions.appendChild(button(translate("Start walkthrough"), "btn btn-primary", () => startWalkthrough(lesson, lesson.steps[0] && lesson.steps[0].key)));
        actions.appendChild(button(translate("Skip lesson"), "btn btn-default", () => {
            call("skip_lesson", { lesson: lesson.name }).then(() => loadDashboard()).catch(reportError);
        }));
        actions.appendChild(button(translate("Reset progress"), "btn btn-default", () => {
            call("reset_progress", { lesson: lesson.name }).then(() => loadDashboard()).catch(reportError);
        }));
        if (lesson.route) actions.appendChild(button(translate("Open module"), "btn btn-default", () => openRoute(lesson.route)));
        container.appendChild(actions);
        const steps = make("ol", "is-production-onboarding-steps");
        (lesson.steps || []).forEach((step, index) => {
            const item = make("li", "is-production-onboarding-step");
            const completed = (lesson.progress && lesson.progress.completed_keys || []).includes(step.key);
            const skipped = (lesson.progress && lesson.progress.skipped_keys || []).includes(step.key);
            item.appendChild(make("span", "is-production-onboarding-step-number", String(index + 1)));
            const content = make("div", "is-production-onboarding-step-content");
            content.appendChild(make("h3", "", step.title));
            content.appendChild(make("p", "", step.body));
            if (step.example) content.appendChild(make("p", "is-production-onboarding-example", step.example));
            if (completed) content.appendChild(make("span", "indicator green", translate("Completed")));
            if (skipped) content.appendChild(make("span", "indicator orange", translate("Skipped")));
            item.appendChild(content);
            item.appendChild(button(completed ? translate("Review") : translate("Start"), "btn btn-default btn-sm", () => startWalkthrough(lesson, step.key)));
            steps.appendChild(item);
        });
        container.appendChild(steps);
    }

    function renderLessonList(items) {
        const list = state.page.list;
        clear(list);
        if (!items.length) {
            list.appendChild(make("p", "text-muted", translate("No lessons match this view.")));
            return;
        }
        items.forEach((lesson) => {
            const card = make("button", "is-production-onboarding-lesson-card");
            card.type = "button";
            card.appendChild(make("span", "is-production-onboarding-lesson-title", lesson.title));
            card.appendChild(make("span", "is-production-onboarding-lesson-meta",
                translate(lesson.content_type || "Lesson") + " · " + progressPercent(lesson) + "%"));
            card.addEventListener("click", () => renderLessonDetail(lesson));
            list.appendChild(card);
        });
    }

    function renderDashboard() {
        if (!state.page || !state.dashboard) return;
        const dashboard = state.dashboard;
        setDirection(dashboard.user.language);
        const preferences = dashboard.preferences || {};
        state.page.guidance.checked = Number(preferences.guidance_enabled) === 1;
        state.page.contextualHelp.checked = Number(preferences.contextual_help_enabled) === 1;
        const total = dashboard.lessons.reduce((sum, lesson) => sum + (lesson.step_count || 0), 0);
        const completed = dashboard.lessons.reduce((sum, lesson) => sum + ((lesson.progress && lesson.progress.completed_steps) || 0), 0);
        state.page.overview.textContent = translate("Lessons") + ": " + dashboard.lessons.length + " · " +
            translate("Completed steps") + ": " + completed + " / " + total;
        const query = state.page.search.value.trim().toLowerCase();
        const type = state.page.type.value;
        let items = dashboard.lessons.filter((lesson) => !type || lesson.content_type === type);
        if (query) items = items.filter((lesson) => (lesson.title + " " + (lesson.keywords || "")).toLowerCase().includes(query));
        renderLessonList(items);
        if (state.currentLesson) {
            const current = dashboard.lessons.find((lesson) => lesson.name === state.currentLesson.name);
            if (current) renderLessonDetail(current);
        } else if (!state.page.detail.firstChild) {
            state.page.detail.appendChild(make("h2", "", translate("Welcome to Production")));
            state.page.detail.appendChild(make("p", "", translate("Choose a lesson to begin. You can revisit, skip, or reset your progress at any time.")));
        }
    }

    function loadDashboard() {
        if (!state.page) return Promise.resolve();
        state.page.status.textContent = translate("Loading…");
        return call("dashboard", { language: state.language }).then((response) => {
            state.dashboard = message(response) || { lessons: [], preferences: {}, user: { language: state.language } };
            state.page.status.textContent = "";
            renderDashboard();
        }).catch((error) => { reportError(error); });
    }

    function searchServer() {
        const query = state.page.search.value.trim();
        if (!query) { loadDashboard(); return; }
        state.page.status.textContent = translate("Searching…");
        call("search", { query, language: state.language }).then((response) => {
            state.page.status.textContent = "";
            renderLessonList(message(response) || []);
        }).catch(reportError);
    }

    function updatePreference(field, value) {
        const args = {};
        args[field] = value;
        call("update_preferences", args).then(() => {
            if (state.dashboard && state.dashboard.preferences) {
                state.dashboard.preferences[field] = value;
            }
            if (field === "guidance_enabled" && !value) closeWalkthrough();
            notify(translate("Preference saved"));
        }).catch(reportError);
    }

    function initPage(wrapper) {
        if (!hasDOM() || !root.frappe || !root.frappe.ui) return;
        if (root.frappe.boot && root.frappe.boot.lang) setDirection(root.frappe.boot.lang);
        const page = root.frappe.ui.make_app_page({
            parent: wrapper,
            title: translate("Onboarding & Knowledge Center"),
            single_column: true,
        });
        const main = page.main && page.main[0] ? page.main[0] : page.main;
        clear(main);
        const container = make("div", "is-production-onboarding");
        main.appendChild(container);
        const header = make("header", "is-production-onboarding-header");
        const heading = make("div", "is-production-onboarding-heading");
        heading.appendChild(make("h1", "", translate("Onboarding & Knowledge Center")));
        heading.appendChild(make("p", "text-muted", translate("Guided lessons, practical examples, and answers for your role.")));
        header.appendChild(heading);
        const language = make("div", "is-production-onboarding-language");
        const languageButton = button(state.language === "ar" ? "English" : "العربية", "btn btn-default btn-sm", () => {
            closeWalkthrough();
            setDirection(state.language === "ar" ? "en" : "ar");
            languageButton.textContent = state.language === "ar" ? "English" : "العربية";
            loadDashboard();
        });
        language.appendChild(languageButton);
        header.appendChild(language);
        container.appendChild(header);

        const preferences = make("div", "is-production-onboarding-preferences");
        const guidanceLabel = make("label", "is-production-onboarding-preference");
        const guidance = make("input"); guidance.type = "checkbox";
        guidance.addEventListener("change", () => updatePreference("guidance_enabled", guidance.checked ? 1 : 0));
        guidanceLabel.appendChild(guidance);
        guidanceLabel.appendChild(make("span", "", translate("Enable guided learning")));
        preferences.appendChild(guidanceLabel);
        const helpLabel = make("label", "is-production-onboarding-preference");
        const contextualHelp = make("input"); contextualHelp.type = "checkbox";
        contextualHelp.addEventListener("change", () => updatePreference("contextual_help_enabled", contextualHelp.checked ? 1 : 0));
        helpLabel.appendChild(contextualHelp);
        helpLabel.appendChild(make("span", "", translate("Enable contextual help")));
        preferences.appendChild(helpLabel);
        preferences.appendChild(button(translate("Dismiss first-time introduction"), "btn btn-default btn-sm", () => {
            call("dismiss_first_time", {}).then(() => loadDashboard()).catch(reportError);
        }));
        container.appendChild(preferences);

        const toolbar = make("div", "is-production-onboarding-toolbar");
        const search = make("input", "form-control"); search.type = "search";
        search.placeholder = translate("Search lessons and answers");
        search.setAttribute("aria-label", translate("Search lessons and answers"));
        search.addEventListener("input", () => {
            clearTimeout(state.searchTimer);
            state.searchTimer = setTimeout(searchServer, 350);
        });
        toolbar.appendChild(search);
        const type = make("select", "form-control"); type.setAttribute("aria-label", translate("Content type"));
        [["", translate("All content")], ["Lesson", translate("Lessons")], ["Guide", translate("Guides")], ["FAQ", translate("FAQs")], ["Troubleshooting", translate("Troubleshooting")]].forEach(([value, label]) => {
            const option = make("option", "", label); option.value = value; type.appendChild(option);
        });
        type.addEventListener("change", renderDashboard);
        toolbar.appendChild(type);
        toolbar.appendChild(button(translate("Refresh"), "btn btn-default", loadDashboard));
        container.appendChild(toolbar);
        const status = make("div", "is-production-onboarding-status text-muted"); status.setAttribute("aria-live", "polite");
        container.appendChild(status);
        const overview = make("div", "is-production-onboarding-overview"); container.appendChild(overview);
        const layout = make("div", "is-production-onboarding-layout");
        const list = make("nav", "is-production-onboarding-list"); list.setAttribute("aria-label", translate("Lessons"));
        const detail = make("main", "is-production-onboarding-detail");
        layout.appendChild(list); layout.appendChild(detail); container.appendChild(layout);
        state.page = { page, container, status, overview, search, type, list, detail, guidance, contextualHelp };
        setDirection(state.language);
        loadDashboard();
    }

    function currentDoctype() {
        if (!root.frappe) return "";
        try {
            if (root.frappe.container && root.frappe.container.page && root.frappe.container.page.frm) {
                return root.frappe.container.page.frm.doctype || "";
            }
            if (root.frappe.router && root.frappe.router.doctype_layout) return root.frappe.router.doctype_layout;
        } catch (error) { /* use route-only help */ }
        return "";
    }

    function showContextHelp() {
        if (!root.frappe || !root.frappe.session || root.frappe.session.user === "Guest") return;
        const route = typeof root.frappe.get_route_str === "function" ? root.frappe.get_route_str() : "";
        const contextRoute = route ? (route.startsWith("/") ? route : "/desk/" + route) : "";
        call("context_help", { doctype: currentDoctype(), route: contextRoute, language: state.language }).then((response) => {
            const items = message(response) || [];
            if (!root.frappe.ui || !root.frappe.ui.Dialog) { openRoute("onboarding"); return; }
            const dialog = new root.frappe.ui.Dialog({ title: translate("Contextual help"), fields: [] });
            dialog.show();
            const body = dialog.body && dialog.body[0] ? dialog.body[0] : dialog.body;
            clear(body);
            if (!items.length) body.appendChild(make("p", "text-muted", translate("No specific guide is available for this screen. Open the Knowledge Center to browse all lessons.")));
            items.forEach((item) => {
                const section = make("section", "is-production-onboarding-context-item");
                section.appendChild(make("h4", "", item.title));
                (item.steps || []).forEach((step) => {
                    section.appendChild(make("h5", "", step.title));
                    section.appendChild(make("p", "", step.body));
                });
                body.appendChild(section);
            });
        }).catch(reportError);
    }

    function installHelpButton() {
        if (!hasDOM() || !root.frappe || !root.frappe.session || root.frappe.session.user === "Guest") return;
        const old = document.querySelector(".is-production-context-help-button");
        const host = document.querySelector(".page-form .form-toolbar, .page-head, .report-view .report-toolbar");
        if (old && old.isConnected && host && old.parentNode === host) return;
        if (old) old.remove();
        if (!host) return;
        const help = button(translate("Help"), "btn btn-default btn-sm is-production-context-help-button", showContextHelp);
        host.appendChild(help);
    }

    function dismissFirstTime() {
        return call("dismiss_first_time", {});
    }

    function shouldShowFirstTime(dashboard) {
        return Boolean(dashboard && dashboard.first_time && !dashboard.native_onboarding_pending);
    }

    function maybeShowFirstTime() {
        if (!hasDOM() || !root.frappe || !root.frappe.session || root.frappe.session.user === "Guest") return;
        const firstTimeKey = firstTimeStorageKey();
        try { if (sessionStorage.getItem(firstTimeKey)) return; sessionStorage.setItem(firstTimeKey, "1"); } catch (error) { return; }
        call("dashboard", { language: state.language }).then((response) => {
            const dashboard = message(response) || {};
            if (!shouldShowFirstTime(dashboard) || !root.frappe.ui || !root.frappe.ui.Dialog) return;
            const introduction = (dashboard.lessons || []).find((lesson) => lesson.first_time);
            const dialog = new root.frappe.ui.Dialog({ title: translate("Welcome to Production"), fields: [] });
            dialog.show();
            const body = dialog.body && dialog.body[0] ? dialog.body[0] : dialog.body;
            clear(body);
            body.appendChild(make("p", "", translate("Take a short guided introduction to the Production workspace, your role-based lessons, and progress tracking.")));
            const actions = make("div", "is-production-onboarding-welcome-actions");
            actions.appendChild(button(translate("Start guided introduction"), "btn btn-primary", () => {
                dismissFirstTime().then(() => {
                    dialog.hide();
                    const firstStep = introduction && introduction.steps && introduction.steps[0];
                    if (introduction && firstStep) {
                        startWalkthrough(introduction, firstStep.key);
                    } else {
                        openRoute("onboarding");
                    }
                }).catch(reportError);
            }));
            actions.appendChild(button(translate("Skip for now"), "btn btn-default", () => {
                dismissFirstTime().then(() => dialog.hide()).catch(reportError);
            }));
            body.appendChild(actions);
        }).catch(reportError);
    }

    function initializeGlobal() {
        if (!hasDOM() || !root.frappe || !root.frappe.session || root.frappe.session.user === "Guest") return;
        if (state.language === "en" && root.frappe.boot && root.frappe.boot.lang) setDirection(root.frappe.boot.lang);
        installHelpButton();
        if (!state.helpObserver && typeof MutationObserver !== "undefined") {
            let timer = null;
            state.helpObserver = new MutationObserver(() => {
                clearTimeout(timer);
                timer = setTimeout(installHelpButton, 250);
            });
            state.helpObserver.observe(document.body, { childList: true, subtree: true });
        }
        if (root.frappe.router && typeof root.frappe.router.on === "function") {
            root.frappe.router.on("change", () => {
                setTimeout(() => { installHelpButton(); resumeStoredWalkthrough(); }, 250);
            });
        }
        setTimeout(maybeShowFirstTime, 800);
        setTimeout(resumeStoredWalkthrough, 500);
    }

    const exported = {
        initPage,
        showContextHelp,
        closeWalkthrough,
        resumeStoredWalkthrough,
        normalizeLanguage,
        progressPercent,
        findStep,
        nextWalkthroughStep,
        routeParts,
        storageKeyForUser,
        firstTimeStorageKey,
        shouldShowFirstTime,
        state,
    };
    root.IsProductionOnboarding = exported;
    if (typeof module !== "undefined" && module.exports) module.exports = exported;
    if (hasDOM() && root.frappe) setTimeout(initializeGlobal, 0);
})(typeof window !== "undefined" ? window : globalThis);
