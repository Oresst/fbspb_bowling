const season = document.querySelector('.season');
const year = Number(season.dataset.year);
const strip = season.querySelector('.strip');
const monthButtons = Array.from(strip.children);
const previous = document.getElementById('prev');
const next = document.getElementById('next');
const grid = season.querySelector('.grid');
const agenda = season.querySelector('.agenda');
const cardTemplate = document.getElementById('event-card');
const modal = document.querySelector('dialog');
const compact = window.matchMedia('(max-width: 680px)');
const dayLength = 86400000;
const plural = new Intl.PluralRules('ru');
const dayNames = {one: 'день', few: 'дня', many: 'дней'};
const dateFormat = new Intl.DateTimeFormat('ru', {
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
});
const palette = [
    ['#0754bf', '#dfecff'],
    ['#a51b3e', '#ffe4eb'],
    ['#006960', '#d7f6ef'],
    ['#6043ae', '#ede7ff'],
];

// Считаем дни в UTC, чтобы часовой пояс браузера не менял дату турнира.
const tournaments = JSON.parse(season.dataset.tournaments).map((item, index) => {
    return {
        ...item,
        start: Date.parse(item.starts_on) / dayLength,
        end: Date.parse(item.ends_on) / dayLength,
        colors: palette[index % palette.length],
    };
});

let month = monthButtons.findIndex((button) => {
    return button.getAttribute('aria-pressed') === 'true';
});

// Сохраняем один цвет для полосы, карточки и окна турнира.
function paint(element, tournament) {
    element.style.setProperty('--ink', tournament.colors[0]);
    element.style.setProperty('--tint', tournament.colors[1]);
}

// Показываем полное название, даты и регламент при наличии файла.
function showTournament(tournament) {
    paint(modal, tournament);
    modal.querySelector('.dates').textContent = dateRange(tournament) + ' ' + year;
    modal.querySelector('h3').textContent = tournament.name;
    modal.querySelector('.city').textContent = tournament.venue;
    const link = modal.querySelector('a');
    link.hidden = !tournament.regulation_url;
    if (tournament.regulation_url) {
        link.href = tournament.regulation_url;
    } else {
        link.removeAttribute('href');
    }
    modal.showModal();
}

// Для однодневных турниров выводим дату один раз.
function dateRange(tournament) {
    return dateFormat.formatRange(tournament.start * dayLength, tournament.end * dayLength);
}

// Добавляем карточку в список выбранного месяца.
function addCard(tournament) {
    const card = cardTemplate.content.firstElementChild.cloneNode(true);
    const duration = tournament.end - tournament.start + 1;
    paint(card, tournament);
    card.querySelector('.dates span').textContent = dateRange(tournament);
    card.querySelector('.duration').textContent = `${duration} ${dayNames[plural.select(duration)]}`;
    card.querySelector('strong').textContent = tournament.name;
    card.querySelector('.city span').textContent = tournament.venue;
    card.addEventListener('click', () => {
        showTournament(tournament);
    });
    agenda.append(card);
}

// На узких экранах сокращаем название в сетке. В списке оно остаётся полным.
function ribbonLabel(name) {
    const label = name.replace(/^(?:РС )?«?Пулковский меридиан»?/, 'ПМ').replace('команды 3 человека', 'тройки');
    if (compact.matches) {
        return label.replace(/^ПМ (\d+) тур.*/, 'ПМ-$1').replace(/^ЧСПб[, ].*/i, 'ЧСПб');
    }
    return label;
}

// Размещаем пересекающиеся турниры на отдельных строках одной недели.
function addRibbons(week, monday, first, last, selected) {
    const lanes = [];
    for (const tournament of selected) {
        const start = Math.max(tournament.start, monday, first);
        const end = Math.min(tournament.end, monday + 6, last);
        if (start > end) {
            continue;
        }
        let lane = lanes.findIndex((occupiedUntil) => {
            return occupiedUntil < start;
        });
        if (lane === -1) {
            lane = lanes.length;
        }
        lanes[lane] = end;

        const bar = document.createElement('button');
        bar.className = 'ribbon';
        bar.style.gridColumn = `${start - monday + 1} / span ${end - start + 1}`;
        bar.style.gridRow = lane + 2;
        bar.classList.toggle('left', start > tournament.start);
        bar.classList.toggle('right', end < tournament.end);
        bar.title = `${tournament.name} · ${dateRange(tournament)}`;
        bar.setAttribute('aria-label', bar.title);
        const label = document.createElement('span');
        label.textContent = ribbonLabel(tournament.name);
        bar.append(label);
        paint(bar, tournament);
        bar.addEventListener('click', () => {
            showTournament(tournament);
        });
        week.append(bar);
    }
}

// Начинаем неделю с понедельника и приглушаем дни соседних месяцев.
function drawGrid(first, last, selected) {
    grid.replaceChildren();
    const weekday = new Date(first * dayLength).getUTCDay();
    const firstMonday = first - (weekday + 6) % 7;
    for (let monday = firstMonday; monday <= last; monday += 7) {
        const week = document.createElement('div');
        week.className = 'week';
        for (let day = monday; day < monday + 7; day++) {
            const cell = document.createElement('div');
            cell.className = 'day';
            cell.textContent = new Date(day * dayLength).getUTCDate();
            if (day < first || day > last) {
                cell.classList.add('off');
            } else {
                const tournament = selected.find((item) => {
                    return item.start <= day && day <= item.end;
                });
                if (tournament) {
                    cell.classList.add('busy');
                    paint(cell, tournament);
                }
            }
            week.append(cell);
        }
        addRibbons(week, monday, first, last, selected);
        grid.append(week);
    }
}

// Обновляем сетку и список из одного набора событий без запросов к серверу.
function selectMonth(index) {
    month = index;
    const active = monthButtons[month];
    season.querySelector('h2').textContent = `${active.textContent} ${year}`;
    previous.disabled = month === 0;
    next.disabled = month === 11;
    for (const button of monthButtons) {
        button.setAttribute('aria-pressed', button === active);
    }
    strip.scrollLeft = active.offsetLeft - strip.offsetLeft - (strip.clientWidth - active.clientWidth) / 2;
    const first = Date.UTC(year, month, 1) / dayLength;
    const last = Date.UTC(year, month + 1, 0) / dayLength;
    const selected = tournaments.filter((item) => {
        return item.start <= last && item.end >= first;
    });
    drawGrid(first, last, selected);
    season.querySelector('aside h3 span').textContent = selected.length;
    season.querySelector('.none').hidden = selected.length > 0;
    agenda.replaceChildren();
    for (const tournament of selected) {
        addCard(tournament);
    }
}

monthButtons.forEach((button, index) => {
    button.addEventListener('click', () => {
        selectMonth(index);
    });
});
previous.addEventListener('click', () => {
    selectMonth(month - 1);
});
next.addEventListener('click', () => {
    selectMonth(month + 1);
});

const switches = season.querySelectorAll('.switch button');
switches.forEach((button, index) => {
    button.addEventListener('click', () => {
        for (const option of switches) {
            option.setAttribute('aria-pressed', option === button);
        }
        season.querySelector('.layout').classList.toggle('list', index === 1);
    });
});

modal.querySelector('.close').addEventListener('click', () => {
    modal.close();
});
modal.addEventListener('click', (event) => {
    const bounds = modal.getBoundingClientRect();
    const outsideX = event.clientX < bounds.left || event.clientX > bounds.right;
    const outsideY = event.clientY < bounds.top || event.clientY > bounds.bottom;
    if (event.target === modal && (outsideX || outsideY)) {
        modal.close();
    }
});
compact.addEventListener('change', () => {
    selectMonth(month);
});
selectMonth(month);
