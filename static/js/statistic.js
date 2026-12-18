'use strict';

const board = document.querySelector('[data-statistics]');
const statistics = JSON.parse(board.dataset.statistics);
const categories = board.querySelectorAll('.gender button');
const metrics = board.querySelectorAll('.metrics b');
const search = board.querySelector('.search input');
const ordering = board.querySelector('.ordering select');
const headings = Array.from(board.querySelectorAll('th button'));
const body = board.querySelector('tbody');
const empty = board.querySelector('.no');
const pages = board.querySelector('.pager div');
const pageSize = 15;
const decimal = new Intl.NumberFormat('ru-RU', {minimumFractionDigits: 2, maximumFractionDigits: 2});
let gender = 'male';
let sortKey = 'place';
let direction = 1;
let page = 1;

// Золотой значок отмечает идеальную партию, даже если в других колонках тоже есть число 300.
function showResult(element, key, value) {
    element.textContent = value ?? '—';
    if (key === 'best' && value === 300) {
        const badge = document.createElement('span');
        badge.className = 'perfect-game';
        badge.title = 'Идеальная игра — 300 кеглей';
        badge.textContent = value;
        element.replaceChildren(badge);
    }
}

// Сводка учитывает каждую игру категории независимо от поискового запроса.
function updateMetrics() {
    const players = statistics[gender];
    let games = 0;
    let pins = 0;
    let best = 0;
    for (const player of players) {
        games += player.games;
        pins += player.total;
        best = Math.max(best, player.best);
    }
    board.querySelector('.metrics span').textContent = gender === 'male' ? 'Спортсменов' : 'Спортсменок';
    metrics[0].textContent = players.length;
    metrics[1].textContent = games.toLocaleString('ru-RU');
    metrics[2].textContent = games ? decimal.format(pins / games) : '—';
    showResult(metrics[3], 'best', games ? best : null);
}

// На узком экране показываем скрытые колонки под строкой спортсмена.
function toggleDetails(button, row, player) {
    const open = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', String(!open));
    button.textContent = open ? '+' : '−';
    if (open) {
        row.nextElementSibling.remove();
        return;
    }
    const details = document.createElement('tr');
    details.className = 'detail';
    const cell = details.insertCell();
    cell.colSpan = headings.length;
    for (const heading of headings.slice(2, -1)) {
        const item = document.createElement('div');
        const value = document.createElement('b');
        const key = heading.dataset.key;
        showResult(value, key, player[key]);
        item.append(heading.textContent, value);
        cell.append(item);
    }
    row.after(details);
}

// Ссылки на старые профили доступны только в архиве.
function addPlayer(player) {
    const row = body.insertRow();
    row.dataset.place = player.place;
    row.insertCell().textContent = player.place;
    const wrapper = document.createElement('div');
    wrapper.className = 'player';
    const name = document.createElement(player.profile_url ? 'a' : 'span');
    name.textContent = player.name;
    if (player.profile_url) {
        name.href = player.profile_url;
    }
    const button = document.createElement('button');
    button.className = 'expand';
    button.textContent = '+';
    button.setAttribute('aria-label', 'Подробности — ' + player.name);
    button.setAttribute('aria-expanded', 'false');
    button.addEventListener('click', () => {
        toggleDetails(button, row, player);
    });
    wrapper.append(name, button);
    row.insertCell().append(wrapper);
    for (const heading of headings.slice(2, -1)) {
        const key = heading.dataset.key;
        showResult(row.insertCell(), key, player[key]);
    }
    const average = row.insertCell();
    const bar = document.createElement('span');
    const fill = document.createElement('i');
    bar.className = 'score';
    fill.style.width = player.average / 3 + '%';
    bar.append(fill);
    average.append(decimal.format(player.average), bar);
}

// При равных значениях сохраняем порядок мест в сезоне.
function comparePlayers(left, right) {
    const a = left[sortKey] ?? '';
    const b = right[sortKey] ?? '';
    const difference = typeof a === 'string' ? a.localeCompare(b, 'ru') : a - b;
    return difference * direction || left.place - right.place;
}

function normalizeName(name) {
    return name.toLowerCase().replaceAll('ё', 'е');
}

// Поиск по словам не зависит от порядка имени и фамилии.
function render() {
    const words = normalizeName(search.value.trim()).split(/\s+/);
    const rows = statistics[gender].filter((player) => {
        const name = normalizeName(player.name);
        return words.every((word) => {
            return name.includes(word);
        });
    });
    rows.sort(comparePlayers);
    const start = (page - 1) * pageSize;
    const end = Math.min(start + pageSize, rows.length);
    body.replaceChildren();
    for (const player of rows.slice(start, end)) {
        addPlayer(player);
    }
    const hasPlayers = statistics[gender].length > 0;
    empty.hidden = rows.length > 0;
    empty.querySelector('span').textContent = hasPlayers
        ? 'По этому запросу никого не нашли.'
        : 'В этом сезоне у выбранной категории ещё нет игр.';
    empty.querySelector('button').hidden = !hasPlayers;
    board.querySelector('.pager span').textContent = rows.length ? (start + 1) + '–' + end + ' из ' + rows.length : '0 из 0';
    pages.replaceChildren();
    for (let number = 1; number <= Math.ceil(rows.length / pageSize); number++) {
        const button = document.createElement('button');
        button.textContent = number;
        if (number === page) {
            button.setAttribute('aria-current', 'page');
        }
        button.addEventListener('click', () => {
            page = number;
            render();
            board.querySelector('.heading').scrollIntoView();
        });
        pages.append(button);
    }
}

// Синхронизируем заголовки таблицы и мобильный список сортировки.
function sortBy(key, order) {
    sortKey = key;
    direction = order;
    page = 1;
    ordering.value = key + ':' + order;
    for (const heading of headings) {
        heading.parentElement.removeAttribute('aria-sort');
        if (heading.dataset.key === key) {
            heading.parentElement.setAttribute('aria-sort', order === 1 ? 'ascending' : 'descending');
        }
    }
    render();
}

function selectCategory(value) {
    gender = value;
    search.value = '';
    for (const button of categories) {
        button.setAttribute('aria-pressed', String(button.value === gender));
    }
    headings[1].textContent = gender === 'male' ? 'Спортсмен' : 'Спортсменка';
    ordering.replaceChildren();
    for (const heading of headings) {
        ordering.add(new Option(heading.textContent + ' ↑', heading.dataset.key + ':1'));
        ordering.add(new Option(heading.textContent + ' ↓', heading.dataset.key + ':-1'));
    }
    updateMetrics();
    sortBy('place', 1);
}

for (const heading of headings) {
    heading.addEventListener('click', () => {
        const key = heading.dataset.key;
        const initial = ['place', 'name', 'grade'].includes(key) ? 1 : -1;
        sortBy(key, key === sortKey ? -direction : initial);
    });
}
for (const button of categories) {
    button.addEventListener('click', () => {
        selectCategory(button.value);
    });
}
ordering.addEventListener('change', () => {
    const key = ordering.value.split(':')[0];
    const order = ordering.value.split(':')[1];
    sortBy(key, Number(order));
});
search.addEventListener('input', () => {
    page = 1;
    render();
});
empty.querySelector('button').addEventListener('click', () => {
    search.value = '';
    search.focus();
    render();
});
board.querySelector('.year select').addEventListener('change', (event) => {
    event.target.form.requestSubmit();
});

selectCategory(gender);
