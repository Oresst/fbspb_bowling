'use strict';

const categories = document.querySelectorAll('.tabs button');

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
        const current = document.querySelector('.division:not([hidden])');
        const stage = current.querySelector('.stagebar [aria-pressed=true]');
        const division = document.getElementById(category.getAttribute('aria-controls'));
        const stages = division.querySelectorAll('.stagebar button');
        let target = division.querySelector('.stagebar [value="' + stage.value + '"]');
        // В сетке без первого раунда переходим сразу к полуфиналам.
        if (!target && stage.value === 'first') {
            target = division.querySelector('.stagebar [value="semi"]');
        }
        // При переходе к личным результатам сохраняем пол участников.
        const personal = Array.from(stages).find((button) => {
            return button.value === current.dataset.gender;
        });
        if (!target && division.querySelector('.qualification')) {
            for (const input of division.querySelectorAll('.qualification input')) {
                input.value = '';
                input.dispatchEvent(new Event('input'));
            }
        }
        selectTab(categories, category);
        selectTab(stages, target || personal || stages[0]);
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

// Показываем целиком каждую команду, в которой найден спортсмен.
for (const panel of document.querySelectorAll('.qualification')) {
    const input = panel.querySelector('input');
    const empty = panel.querySelector('.nothing');
    const entries = panel.querySelectorAll('.entry');
    const initiallyOpen = panel.querySelector('.qtitle[aria-expanded="true"]');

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
                const button = entry.querySelector('.qtitle');
                setTeamOpen(button, Boolean(query) || button === initiallyOpen);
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
