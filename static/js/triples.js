'use strict';

const categories = document.querySelectorAll('.tabs button');
const photo = document.querySelector('.teamphoto');

// Переключаем вкладки внутри одной группы.
function selectTab(buttons, selected) {
    for (const button of buttons) {
        const current = button === selected;
        button.setAttribute('aria-pressed', String(current));
        document.getElementById(button.getAttribute('aria-controls')).hidden = !current;
    }
}

// При смене категории оставляем тот же этап, если он есть в обоих зачётах.
for (const category of categories) {
    category.addEventListener('click', () => {
        const stage = document.querySelector('.division:not([hidden]) .stagebar [aria-pressed=true]');
        const division = document.getElementById(category.getAttribute('aria-controls'));
        const stages = division.querySelectorAll('.stagebar button');
        const target = division.querySelector('.stagebar [value="' + stage.value + '"]');
        selectTab(categories, category);
        selectTab(stages, target || stages[0]);
    });
}

for (const bar of document.querySelectorAll('.stagebar')) {
    const stages = bar.querySelectorAll('button');
    for (const button of stages) {
        button.addEventListener('click', () => {
            selectTab(stages, button);
        });
    }
}

// Синхронизируем видимость партий с состоянием кнопки.
function setTeamOpen(button, open) {
    button.setAttribute('aria-expanded', String(open));
    document.getElementById(button.getAttribute('aria-controls')).hidden = !open;
}

for (const button of document.querySelectorAll('.qtitle')) {
    button.addEventListener('click', () => {
        setTeamOpen(button, button.getAttribute('aria-expanded') !== 'true');
    });
}

function normalizePlayer(text) {
    return text.trim().toLowerCase().replaceAll('ё', 'е');
}

// Показываем целиком каждую тройку, в которой найден спортсмен.
for (const panel of document.querySelectorAll('.qualification')) {
    const input = panel.querySelector('input');
    const empty = panel.querySelector('.nothing');
    const entries = panel.querySelectorAll('.entry');

    function filterPlayers() {
        const query = normalizePlayer(input.value);
        const words = query.split(/\s+/);
        let count = 0;
        for (const entry of entries) {
            const names = entry.querySelectorAll('.qrow a');
            const found = Array.from(names).some((link) => {
                const name = normalizePlayer(link.textContent.split(' · ')[0]);
                return words.every((word) => {
                    return name.includes(word);
                });
            });
            entry.hidden = !found;
            if (found) {
                count += 1;
                setTeamOpen(entry.querySelector('.qtitle'), Boolean(query) || count === 1);
            }
        }
        empty.hidden = count > 0;
    }

    input.addEventListener('input', filterPlayers);
    empty.querySelector('button').addEventListener('click', () => {
        input.value = '';
        filterPlayers();
        input.focus();
    });
}

// Открываем снимок награждения в диалоге с поддержкой Escape.
if (photo) {
    const dialog = document.querySelector('.cover dialog');
    photo.addEventListener('click', () => {
        dialog.showModal();
    });
    dialog.querySelector('button').addEventListener('click', () => {
        dialog.close();
    });
}
