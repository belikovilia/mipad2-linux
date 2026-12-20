(() => {
    let lastToggle = -Infinity;
    window.addEventListener("hass-toggle-menu", event => {
        if (typeof event.detail?.open === "boolean") return;
        const now = performance.now();
        if (now - lastToggle < 450) {
            event.stopImmediatePropagation();
            return;
        }
        lastToggle = now;
    }, true);
})();
