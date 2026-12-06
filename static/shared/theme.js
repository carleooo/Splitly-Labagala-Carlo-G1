(() => {
    const key = "splitly.theme";
    const root = document.documentElement;

    function apply(theme) {
        if (theme === "light" || theme === "dark") {
            root.dataset.theme = theme;
        } else {
            delete root.dataset.theme;
        }
    }

    try {
        apply(localStorage.getItem(key));
    } catch {
        // CSS follows the system preference when browser storage is unavailable.
    }

    document.addEventListener("DOMContentLoaded", () => {
        const select = document.getElementById("dashboard-theme");
        select.value = root.dataset.theme || "system";
        select.closest("label").hidden = false;
        select.addEventListener("change", () => {
            apply(select.value);
            try {
                localStorage.setItem(key, select.value);
            } catch {
                // The selection still applies to the current page.
            }
        });
        window.addEventListener("storage", (event) => {
            if (event.key === key || event.key === null) {
                apply(event.newValue);
                select.value = root.dataset.theme || "system";
            }
        });
    });
})();
