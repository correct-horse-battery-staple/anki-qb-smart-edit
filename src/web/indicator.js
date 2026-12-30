// The QB Smart Edit badge. Python calls smartEditIndicator(state, label, tooltip)
// from ui/indicator.py whenever the note changes; everything here is display.

(function () {
    function element() {
        let badge = document.getElementById("smart-edit-indicator");
        if (!badge) {
            badge = document.createElement("div");
            badge.id = "smart-edit-indicator";
            badge.appendChild(document.createElement("span"));
            document.body.appendChild(badge);
        }
        return badge;
    }

    // state: "ready" when at least one change applies, "idle" when none.
    globalThis.smartEditIndicator = function (state, label, tooltip) {
        const badge = element();
        badge.dataset.state = state;
        badge.firstChild.textContent = label;
        badge.title = tooltip;
    };
})();
