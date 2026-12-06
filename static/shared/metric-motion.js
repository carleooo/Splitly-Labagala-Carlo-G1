document.addEventListener("DOMContentLoaded", () => {
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (motion.matches) return;

    const counters = [...document.querySelectorAll(".app-shell [data-count-up]")].flatMap((element) => {
        const original = element.textContent;
        const parts = original.match(/^([-−]?₱|₱[-−]?|[-−]?)(\d[\d,]*)(?:\.(\d+))?$/u);
        if (!parts) return [];
        const [, prefix, whole, fraction = ""] = parts;
        const units = BigInt(whole.replaceAll(",", "") + fraction);
        if (units === 0n) return [];

        const final = document.createElement("span");
        final.className = "count-final";
        final.textContent = original;
        const display = document.createElement("span");
        display.className = "count-display";
        display.setAttribute("aria-hidden", "true");
        element.replaceChildren(final, display);
        element.classList.add("count-running");

        const formatWhole = whole.includes(",")
            ? (value) => value.toLocaleString("en-PH")
            : String;
        const divisor = 10n ** BigInt(fraction.length);

        return [{
            update(progress) {
                const current = units * progress / 1000n;
                const decimals = fraction && "." + String(current % divisor).padStart(fraction.length, "0");
                display.textContent = (current === 0n ? prefix.replace(/[-−]/u, "") : prefix) + formatWhole(current / divisor) + decimals;
            },
            finish() {
                element.textContent = original;
                element.classList.remove("count-running");
            },
        }];
    });

    if (!counters.length) return;

    counters.forEach((counter) => counter.update(0n));
    const start = performance.now();
    function frame(now) {
        const time = Math.min(Math.max((now - start) / 880, 0), 1);
        if (time === 1 || motion.matches) {
            counters.forEach((counter) => counter.finish());
            return;
        }
        const progress = BigInt(Math.round((1 - (1 - time) ** 3) * 1000));
        counters.forEach((counter) => counter.update(progress));
        requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
});
