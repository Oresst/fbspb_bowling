const months = document.querySelector('#calendar .months');
const buttons = months.querySelectorAll('button');
const results = document.getElementById('calendar-results');
const tournaments = JSON.parse(results.dataset.tournaments);
const tableBody = results.querySelector('tbody');
const emptyMessage = results.querySelector('.empty');

// Сравниваем год и месяц в формате YYYY-MM, включая оба края интервала.
function overlapsMonth(tournament, month) {
    const startMonth = tournament.starts_on.slice(0, 7);
    const endMonth = tournament.ends_on.slice(0, 7);

    return startMonth <= month && month <= endMonth;
}

// Даты из PostgreSQL приходят без времени. Сохраняем исходный календарный день.
function formatDate(date) {
    const day = date.slice(8, 10);
    const month = date.slice(5, 7);

    return `${day}.${month}`;
}

// Заполняет строку таблицы текстом, включая название и площадку из базы.
function addTournament(tournament, number) {
    const row = tableBody.insertRow();

    if (tournament.starts_on === tournament.ends_on) {
        row.classList.add('single-day');
    }

    row.insertCell().textContent = number;
    row.insertCell().textContent = tournament.name;
    row.insertCell().textContent = tournament.venue;
    row.insertCell().textContent = formatDate(tournament.starts_on);
    row.insertCell().textContent = formatDate(tournament.ends_on);
    const regulationCell = row.insertCell();

    if (tournament.regulation_url) {
        const link = document.createElement('a');
        link.href = tournament.regulation_url;
        link.className = 'regulation-link';
        link.title = 'Открыть регламент';
        link.setAttribute('aria-label', `Регламент соревнования «${tournament.name}»`);
        regulationCell.append(link);
    } else {
        regulationCell.textContent = '—';
    }
}

// Обновляет таблицу из данных страницы без дополнительных запросов.
function selectMonth(selected) {
    for (const button of buttons) {
        button.setAttribute('aria-pressed', button === selected);
    }

    tableBody.replaceChildren();
    for (const tournament of tournaments) {
        if (overlapsMonth(tournament, selected.dataset.month)) {
            addTournament(tournament, tableBody.rows.length + 1);
        }
    }

    emptyMessage.hidden = tableBody.rows.length > 0;
    emptyMessage.textContent = `${selected.textContent} · В календаре пока нет соревнований`;
    results.scrollLeft = 0;
}

for (const button of buttons) {
    button.addEventListener('click', () => {
        selectMonth(button);
    });
}

const currentMonth = months.querySelector('[aria-pressed="true"]');
selectMonth(currentMonth);
months.scrollLeft = currentMonth.offsetLeft - months.offsetLeft - (months.clientWidth - currentMonth.clientWidth) / 2;
