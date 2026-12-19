const ratings = JSON.parse(document.getElementById('rating').dataset.ratings);
const season = document.querySelector('.filters select');
const categories = document.querySelectorAll('.gender button');
const sortButtons = document.querySelectorAll('thead button');
const search = document.querySelector('.search input');
const header = document.querySelector('.board thead tr');
const tableBody = document.querySelector('.board tbody');
const leaders = document.querySelector('.leaders');
const leaderTemplate = document.getElementById('leader-card');
const participantTemplate = document.getElementById('participant-row');
const pageSize = 15;
const numberFormat = new Intl.NumberFormat('ru', {maximumFractionDigits: 2});
let gender = 'male';
let sort = 'total';
let participants = [];

// Сравниваем имена без учёта регистра и различий между «е» и «ё».
function normalizeName(value) {
    return value.toLowerCase().replaceAll('ё', 'е').trim();
}

// Учитываем только видимые столбцы, чтобы раскрытая строка не растягивала таблицу.
function visibleColumnCount() {
    return Array.from(header.cells).filter((cell) => {
        return cell.getClientRects().length > 0;
    }).length;
}

// При смене ширины сохраняем открытые результаты и подгоняем их под шапку.
window.addEventListener('resize', () => {
    const details = tableBody.querySelectorAll('.detail td');
    if (!details.length) {
        return;
    }
    const columns = visibleColumnCount();
    for (const cell of details) {
        if (cell.colSpan !== columns) {
            cell.colSpan = columns;
        }
    }
});

// На телефоне расшифровка заменяет широкую часть таблицы.
function toggleDetails(button) {
    const row = button.closest('tr');
    const profile = row.querySelector('.profile[href]');
    const expanded = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', !expanded);
    if (profile) {
        profile.hidden = expanded;
    }
    if (expanded) {
        row.nextElementSibling.remove();
        return;
    }

    const details = document.createElement('tr');
    details.className = 'detail';
    const cell = details.insertCell();
    cell.colSpan = visibleColumnCount();
    const breakdown = document.createElement('div');
    breakdown.className = 'breakdown';
    const scores = row.querySelectorAll('.round span');
    for (let index = 0; index < scores.length; index++) {
        const item = document.createElement('div');
        const label = document.createElement('span');
        const tournament = ratings.events[index];
        label.textContent = tournament.label;
        label.title = tournament.name;
        const score = scores[index].cloneNode(true);
        if (score.classList.contains('excluded')) {
            item.classList.add('removed');
            label.append(' · вычет');
        }
        item.append(label, score);
        breakdown.append(item);
    }
    cell.append(breakdown);
    row.after(details);
}

// Показываем тройку лидеров независимо от сортировки таблицы.
function drawLeaders(rows) {
    leaders.replaceChildren();
    for (const row of rows.slice(0, 3)) {
        const card = leaderTemplate.content.firstElementChild.cloneNode(true);
        const medal = card.querySelector('.medal');
        medal.textContent = row.rating_rank;
        medal.setAttribute('aria-label', row.rating_rank + ' место');
        card.querySelector('h3').textContent = row.name;
        card.querySelector('.score').textContent = numberFormat.format(row.adjusted);
        leaders.append(card);
    }
}

// Создаём только строки текущей страницы. Названия и очки вставляем как текст.
function addParticipant(athlete, rank) {
    const row = participantTemplate.content.firstElementChild.cloneNode(true);
    const button = row.querySelector('.sport');
    const total = row.querySelector('.total');
    row.querySelector('.position').textContent = rank;
    button.textContent = athlete.name;
    button.addEventListener('click', () => {
        toggleDetails(button);
    });
    if (athlete.profile_url) {
        row.querySelector('.profile').href = athlete.profile_url;
    }
    for (const [points, excluded] of athlete.scores) {
        const cell = document.createElement('td');
        const score = document.createElement('span');
        cell.className = 'round';
        score.textContent = numberFormat.format(points);
        if (excluded) {
            score.className = 'excluded';
            score.title = 'Исключено из рейтинга';
        } else if (Number(points) === 0) {
            score.className = 'zero';
        }
        cell.append(score);
        total.before(cell);
    }
    total.textContent = numberFormat.format(athlete.total);
    const adjusted = row.querySelector('.adjusted');
    if (adjusted) {
        adjusted.textContent = numberFormat.format(athlete.adjusted);
    }
    tableBody.append(row);
}

// Фильтруем по имени, сохраняя место спортсмена в полной таблице.
function showPage(page) {
    const words = normalizeName(search.value).split(/\s+/);
    const start = (page - 1) * pageSize;
    let count = 0;
    tableBody.replaceChildren();
    participants.forEach((athlete, index) => {
        const name = normalizeName(athlete.name);
        const matches = words.every((word) => {
            return name.includes(word);
        });
        if (!matches) {
            return;
        }
        if (count >= start && count < start + pageSize) {
            addParticipant(athlete, index + 1);
        }
        count++;
    });

    document.querySelector('.no').hidden = count > 0;
    const status = document.querySelector('.pager span');
    status.textContent = count ? `${start + 1}–${Math.min(start + pageSize, count)} из ${count}` : 'Найдено 0';
    const pages = document.querySelector('.pager div');
    pages.replaceChildren();
    for (let index = 1; index <= Math.ceil(count / pageSize); index++) {
        const button = document.createElement('button');
        button.textContent = index;
        button.setAttribute('aria-label', `Страница ${index}`);
        if (page === index) {
            button.setAttribute('aria-current', 'page');
        }
        button.addEventListener('click', () => {
            showPage(index);
            document.querySelector('.heading').scrollIntoView();
        });
        pages.append(button);
    }
}

// Обновляем категорию и порядок строк без изменения исходных данных сезона.
function drawStandings() {
    const rows = ratings[gender];
    const byRating = [...rows].sort((left, right) => {
        return left.rating_rank - right.rating_rank;
    });
    participants = sort === 'adjusted' ? byRating : rows;
    document.querySelector('.standings').hidden = !rows.length;
    document.querySelector('.empty-category').hidden = rows.length > 0;
    header.querySelector('.name').textContent = gender === 'female' ? 'Спортсменка' : 'Спортсмен';
    for (const button of categories) {
        button.setAttribute('aria-pressed', button.value === gender);
    }
    for (const button of sortButtons) {
        if (button.value === sort) {
            button.parentElement.setAttribute('aria-sort', 'descending');
        } else {
            button.parentElement.removeAttribute('aria-sort');
        }
    }
    drawLeaders(byRating);
    showPage(1);
}

for (const button of categories) {
    button.addEventListener('click', () => {
        gender = button.value;
        search.value = '';
        drawStandings();
    });
}
for (const button of sortButtons) {
    button.addEventListener('click', () => {
        sort = button.value;
        drawStandings();
    });
}
// Только смена сезона запрашивает у Django новые начисления.
season.addEventListener('change', () => {
    season.form.requestSubmit();
});
search.addEventListener('input', () => {
    showPage(1);
});
document.querySelector('.no button').addEventListener('click', () => {
    search.value = '';
    showPage(1);
    search.focus();
});
drawStandings();
