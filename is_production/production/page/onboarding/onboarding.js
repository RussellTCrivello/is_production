frappe.pages["onboarding"].on_page_load = function (wrapper) {
    if (window.IsProductionOnboarding) {
        window.IsProductionOnboarding.initPage(wrapper);
    } else {
        console.error("Onboarding assets were not loaded.");
    }
};
