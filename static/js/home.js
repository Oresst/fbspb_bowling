const months = document.querySelector('#calendar .months');
const buttons = months.querySelectorAll('button');

// Показывает календарь выбранного месяца и отмечает активную кнопку.
function selectMonth(selected) {
    for (const button of buttons) {
        const active = button === selected;
        const panelId = button.getAttribute('aria-controls');
        const panel = document.getElementById(panelId);

        button.setAttribute('aria-pressed', active);
        panel.hidden = !active;
    }
}

// Переключает месяц по нажатию на соответствующую кнопку.
for (const button of buttons) {
    button.addEventListener('click', () => {
        selectMonth(button);
    });
}

const selectedMonth = months.querySelector('[aria-pressed="true"]');
selectMonth(selectedMonth);
