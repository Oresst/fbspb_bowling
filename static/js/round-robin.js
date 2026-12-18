'use strict';

const divisions = document.querySelectorAll('.tabs button');
const stages = document.querySelectorAll('.stages button');
const search = document.querySelector('.query input');
const empty = document.querySelector('.nothing');
const counter = document.querySelector('.bottom [role="status"]');
let division = document.getElementById(divisions[0].getAttribute('aria-controls'));
let stage = 'final';

// Синхронизируем видимость партий и состояние кнопки в строке.
function toggleGames(row, open) {
    const button = row.querySelector('.person button');
    row.nextElementSibling.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
    button.textContent = open ? '−' : '+';
}

function normalizeName(value) {
    return value.trim().toLowerCase().replaceAll('ё', 'е');
}

// Ищем все слова запроса в имени, сохраняя официальное место спортсмена.
function filterPlayers() {
    const table = division.querySelector('[data-stage="' + stage + '"]');
    const rows = table.querySelectorAll('.line');
    const words = normalizeName(search.value).split(/\s+/);
    let visibleCount = 0;
    for (const row of rows) {
        const name = normalizeName(row.querySelector('.person a').textContent);
        row.hidden = !words.every((word) => {
            return name.includes(word);
        });
        if (row.hidden) {
            toggleGames(row, false);
        } else {
            visibleCount += 1;
        }
    }
    empty.hidden = visibleCount > 0;
    counter.textContent = 'Показано ' + visibleCount + ' из ' + rows.length;
}

// Если финал ещё не внесён, открываем квалификацию.
function selectStage(value) {
    const hasFinal = Boolean(division.querySelector('[data-stage="final"]'));
    stage = hasFinal ? value : 'qual';
    for (const button of stages) {
        button.hidden = button.value === 'final' && !hasFinal;
        button.setAttribute('aria-pressed', String(button.value === stage));
    }
    for (const panel of division.querySelectorAll('[data-stage]')) {
        panel.hidden = panel.dataset.stage !== stage;
    }
    filterPlayers();
}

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
