'use strict';

const matchTabs = document.querySelectorAll('.tabs button');

// Показываем выбранные матчи вместе с их описанием.
function selectMatches(selected) {
    for (const button of matchTabs) {
        const active = button === selected;
        const panel = document.getElementById(button.getAttribute('aria-controls'));
        button.setAttribute('aria-pressed', String(active));
        panel.hidden = !active;
    }
}

for (const button of matchTabs) {
    button.addEventListener('click', () => {
        selectMatches(button);
    });
}
