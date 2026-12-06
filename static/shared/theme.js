(() => {
    const key = "splitly.theme";
    const root = document.documentElement;

    function resolve(theme) {
        if (theme === "light" || theme === "dark") return theme;
        return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }

    function apply(theme) {
        root.dataset.theme = resolve(theme);
    }

    apply(null);
    try {
        const savedTheme = localStorage.getItem(key);
        apply(savedTheme);
        if (savedTheme === "system") localStorage.setItem(key, root.dataset.theme);
    } catch {
        // The selected appearance still works without browser storage.
    }

    document.addEventListener("DOMContentLoaded", () => {
        const segments = document.querySelector(".theme-segments");
        if (!segments) return;
        const radios = segments.querySelectorAll('input[type="radio"]');

        function sync() {
            const theme = root.dataset.theme;
            for (const radio of radios) radio.checked = radio.value === theme;
        }

        function selectTheme(theme) {
            apply(theme);
            sync();
            try {
                localStorage.setItem(key, theme);
            } catch {
                // The selection still applies to the current page.
            }
        }

        sync();
        segments.hidden = false;
        segments.addEventListener("change", (event) => selectTheme(event.target.value));
        window.addEventListener("storage", (event) => {
            if (event.key === key || event.key === null) {
                apply(event.newValue);
                sync();
            }
        });
    });
})();
