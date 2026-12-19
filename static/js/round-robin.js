'use strict';

const divisions = document.querySelectorAll('.tabs button');
const stages = document.querySelectorAll('.stages button');
const search = document.querySelector('.query input');
const empty = document.querySelector('.nothing');
const counter = document.querySelector('.bottom [role="status"]');
let division = document.getElementById(divisions[0].getAttribute('aria-controls'));
let stage = stages[0]?.value;

// Раскрытые партии должны занимать только видимые столбцы текущей таблицы.
function updateDetailColumns() {
    const details = division.querySelectorAll('[data-stage]:not([hidden]) .detail:not([hidden])');
    if (!details.length) {
        return;
    }
    const row = details[0].previousElementSibling;
    const columns = Array.from(row.cells).filter((cell) => {
        return cell.getClientRects().length > 0;
    }).length;
    for (const detail of details) {
        if (detail.cells[0].colSpan !== columns) {
            detail.cells[0].colSpan = columns;
        }
    }
}

// Синхронизируем видимость партий и состояние кнопки в строке.
function toggleGames(row, open) {
    const button = row.querySelector('.person button');
    row.nextElementSibling.hidden = !open;
    if (open) {
        updateDetailColumns();
    }
    button.setAttribute('aria-expanded', String(open));
    button.textContent = open ? '−' : '+';
}

function normalizeName(value) {
    return value.trim().toLowerCase().replaceAll('ё', 'е');
}

// Ищем все слова запроса в имени, сохраняя официальное место спортсмена.
function filterPlayers() {
    const table = division.querySelector('[data-stage="' + stage + '"]');
    const rows = table.querySelectorAll('.line, [data-entry]');
    const words = normalizeName(search.value).split(/\s+/);
    let visibleCount = 0;
    for (const row of rows) {
        const players = row.querySelectorAll('.person a, [data-player]');
        row.hidden = !Array.from(players).some((player) => {
            const name = normalizeName(player.textContent);
            return words.every((word) => {
                return name.includes(word);
            });
        });
        if (row.hidden && row.matches('.line')) {
            toggleGames(row, false);
        }
        if (!row.hidden) {
            visibleCount += 1;
        }
    }
    empty.hidden = visibleCount > 0;
    if (counter) {
        counter.textContent = 'Показано ' + visibleCount + ' из ' + rows.length;
    }
}

// При смене категории сохраняем этап, если он есть в новом зачёте.
function selectStage(value) {
    const panels = division.querySelectorAll('[data-stage]');
    const available = Array.from(panels, (panel) => {
        return panel.dataset.stage;
    });
    stage = available.includes(value) ? value : available[0];
    for (const button of stages) {
        const owner = button.dataset.division;
        button.hidden = !available.includes(button.value) || Boolean(owner && owner !== division.id);
        button.setAttribute('aria-pressed', String(!button.hidden && button.value === stage));
    }
    for (const panel of panels) {
        panel.hidden = panel.dataset.stage !== stage;
    }
    filterPlayers();
    updateDetailColumns();
}

window.addEventListener('resize', updateDetailColumns);

for (const button of divisions) {
    button.addEventListener('click', () => {
        division.hidden = true;
        division = document.getElementById(button.getAttribute('aria-controls'));
        division.hidden = false;
        for (const tab of divisions) {
            tab.setAttribute('aria-pressed', String(tab === button));
        }
        search.value = '';
        selectStage(stage);
    });
}
for (const button of stages) {
    button.addEventListener('click', () => {
        if (division.querySelector('[data-entry]')) {
            search.value = '';
        }
        selectStage(button.value);
    });
}
for (const button of document.querySelectorAll('.person button')) {
    button.addEventListener('click', () => {
        const row = button.closest('tr');
        toggleGames(row, row.nextElementSibling.hidden);
    });
}
search.addEventListener('input', filterPlayers);
empty.querySelector('button').addEventListener('click', () => {
    search.value = '';
    search.focus();
    filterPlayers();
});

selectStage(stage);
