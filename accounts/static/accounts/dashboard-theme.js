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


function renderSpendingTrend(plot) {
    const values = plot.nextElementSibling;
    const entries = [...values.children].map((entry) => {
        const [year, month] = entry.dataset.month.split("-").map(Number);
        return {
            month: year * 12 + month,
            amount: Number(entry.dataset.amount),
            label: entry.querySelector("time").textContent,
            title: entry.textContent.trim().replace(/\s+/g, " "),
        };
    });
    const width = 520;
    const height = 200;
    const divisions = 4;
    const idealStep = Math.max(...entries.map(({ amount }) => amount), 0.04) / divisions;
    const magnitude = 10 ** Math.floor(Math.log10(idealStep));
    const step = magnitude * [1, 2, 2.5, 5, 10].find((factor) => factor * magnitude >= idealStep);
    const axis = document.createElement("div");
    axis.className = "chart-axis";
    const months = document.createElement("div");
    months.className = "month-axis";
    months.style.gridTemplateColumns = `repeat(${entries.length}, minmax(0, 1fr))`;
    const peso = new Intl.NumberFormat("en-PH", {
        style: "currency",
        currency: "PHP",
        notation: "compact",
        maximumFractionDigits: 2,
    });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("preserveAspectRatio", "none");

    function element(parent, tag, attributes) {
        const node = document.createElementNS(svg.namespaceURI, tag);
        for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
        parent.append(node);
        return node;
    }

    const gradient = element(svg, "linearGradient", { id: "trend-area", gradientUnits: "userSpaceOnUse", x2: 0, y2: height });
    element(gradient, "stop", { offset: "0%", class: "chart-fill-top" });
    element(gradient, "stop", { offset: "100%", class: "chart-fill-bottom" });

    for (let index = 0; index <= divisions; index++) {
        const y = height * index / divisions;
        element(svg, "line", { x1: 0, x2: width, y1: y, y2: y, class: "chart-gridline" });
        const label = document.createElement("span");
        label.textContent = peso.format((divisions - index) * step);
        axis.append(label);
    }

    const points = entries.map((entry, index) => ({
        ...entry,
        x: width * (index + 0.5) / entries.length,
        y: height * (1 - entry.amount / (divisions * step)),
    }));

    for (let index = 1; index < points.length; index++) {
        const start = points[index - 1];
        const end = points[index];
        const gap = end.month - start.month > 1;
        if (!gap) {
            element(svg, "path", {
                d: `M ${start.x} ${start.y} L ${end.x} ${end.y} V ${height} H ${start.x} Z`,
                fill: "url(#trend-area)",
            });
        }
        const segment = element(svg, "path", {
            d: `M ${start.x} ${start.y} L ${end.x} ${end.y}`,
            class: "chart-curve",
        });
        if (gap) segment.setAttribute("stroke-dasharray", "4 4");
    }

    for (const point of points) {
        const dot = element(svg, "circle", { cx: point.x, cy: point.y, r: 4, class: "chart-point" });
        element(dot, "title", {}).textContent = point.title;
        const label = document.createElement("span");
        label.textContent = point.label;
        months.append(label);
    }

    plot.append(axis, svg, months);
    plot.hidden = false;
    values.classList.add("visually-hidden");
}

function renderSpendingComposition(donut) {
    const entries = [...donut.parentElement.querySelectorAll("[data-amount]")];
    const total = entries.reduce((sum, entry) => sum + Number(entry.dataset.amount), 0);
    if (total <= 0) return;

    const formatShare = new Intl.NumberFormat(document.documentElement.lang, {
        style: "percent",
        maximumFractionDigits: 1,
    });
    let cumulative = 0;
    const stops = entries.map((entry, index) => {
        const amount = Number(entry.dataset.amount);
        const fraction = amount / total;
        const start = cumulative / total * 100;
        cumulative += amount;
        const end = index === entries.length - 1 ? 100 : cumulative / total * 100;
        const share = document.createElement("span");
        share.className = "share";
        share.textContent = fraction > 0 && fraction < 0.001 ? "<0.1%" : formatShare.format(fraction);
        entry.querySelector(".amount").append(share);
        return `var(--series-${index + 1}) ${start}% ${end}%`;
    });

    donut.style.background = `conic-gradient(${stops.join(", ")})`;
    donut.querySelector(".donut-center strong").textContent = new Intl.NumberFormat("en-PH", {
        style: "currency",
        currency: "PHP",
    }).format(total);
    donut.hidden = false;
}

document.addEventListener("DOMContentLoaded", () => {
    const plot = document.querySelector(".line-plot");
    if (plot) renderSpendingTrend(plot);
    const donut = document.querySelector(".donut");
    if (donut) renderSpendingComposition(donut);
});
