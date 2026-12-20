'use strict';

const teamSearch = document.querySelector('.filters4 input');
const teamCards = document.querySelectorAll('.team4');
const noTeams = document.querySelector('.nothing');

// Поиск не зависит от регистра, пробелов и написания «ё».
function normalizeTeam(value) {
    return value.toLowerCase().replaceAll('ё', 'е').replaceAll('№', ' ').trim();
}

// Ищем по номеру команды и полным именам участников, раскрываем единственное совпадение.
function filterTeams() {
    const query = normalizeTeam(teamSearch.value);
    const words = query.split(/\s+/);
    const matches = [];
    for (const card of teamCards) {
        const title = card.querySelector('summary strong').textContent;
        const names = card.querySelector('.roster')?.textContent || '';
        const text = normalizeTeam(title + ' ' + names);
        card.hidden = !words.every((word) => {
            return text.includes(word);
        });
        card.open = false;
        if (!card.hidden) {
            matches.push(card);
        }
    }
    noTeams.hidden = matches.length > 0;
    if (query && matches.length === 1) {
        matches[0].open = true;
    }
}

if (teamSearch) {
    teamSearch.addEventListener('input', filterTeams);
    noTeams.querySelector('button').addEventListener('click', () => {
        teamSearch.value = '';
        filterTeams();
        teamSearch.focus();
    });
}
