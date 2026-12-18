'use strict';

const rows = document.querySelectorAll('button.row');
const graph = document.querySelector('#graph');
const points = Array.from(document.querySelectorAll('.point'));
const focusPanel = document.querySelector('.focus');

// Показываем партии выбранного турнира.
function setExpanded(row, open) {
    row.setAttribute('aria-expanded', String(open));
    row.querySelector('i').textContent = open ? '−' : '+';
    row.nextElementSibling.hidden = !open;
}

// Связываем точку с результатом того же турнира в обратном порядке таблицы.
function selectPoint(point) {
    const row = document.getElementById(point.getAttribute('aria-controls'));
    const value = point.querySelector('em').textContent;
    for (const other of points) {
        other.setAttribute('aria-pressed', String(other === point));
    }
    focusPanel.querySelector('strong').textContent = row.firstElementChild.textContent;
    if (row.classList.contains('points')) {
        focusPanel.querySelector('span').textContent = 'Очки — ' + value;
    } else {
        const place = row.children[1].lastChild.textContent;
        const prefix = place === '—' ? '' : place + ' место · ';
        focusPanel.querySelector('span').textContent = prefix + 'Средний ' + value;
    }
}

// Добавляем элементы графика без вставки HTML из данных спортсмена.
function draw(tag, attributes) {
    const element = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const key of Object.keys(attributes)) {
        element.setAttribute(key, attributes[key]);
    }
    graph.append(element);
    return element;
}

// Масштаб подбирается по результатам сезона, включая случай одного турнира.
function buildChart() {
    const averages = document.querySelector('.legend b');
    const values = points.map((point) => {
        return Number(point.querySelector('em').textContent.replace(',', '.'));
    });
    const minimum = Math.min(...values);
    const maximum = Math.max(...values);
    const step = Math.max(averages ? 10 : 1, Math.ceil((maximum - minimum) / 3));
    const bottom = Math.max(0, Math.floor(minimum - (3 * step - maximum + minimum) / 2));

    function height(value) {
        return 134 - (value - bottom) * 108 / (3 * step);
    }

    for (let index = 0; index < 4; index++) {
        const value = bottom + index * step;
        const y = height(value);
        draw('text', {x: 0, y: y + 4}).textContent = value;
        draw('line', {x1: 40, x2: 1000, y1: y, y2: y, stroke: '#e5ecf6'});
    }
    const coordinates = [];
    for (const [index, point] of points.entries()) {
        const x = 40 + (index + 0.5) * 960 / points.length;
        const y = height(values[index]);
        coordinates.push(x + ',' + y);
        point.style.setProperty('--y', y + 'px');
        const row = document.getElementById(point.getAttribute('aria-controls'));
        point.title = row.firstElementChild.textContent + ' — ' + point.querySelector('em').textContent;
        point.setAttribute('aria-label', point.title);
        point.addEventListener('click', () => {
            selectPoint(point);
        });
    }
    const line = coordinates.join(' ');
    const inset = 480 / points.length;
    draw('polygon', {points: (40 + inset) + ',145 ' + line + ' ' + (1000 - inset) + ',145', fill: 'url(#fill)'});
    draw('polyline', {points: line, fill: 'none', stroke: '#0755c9', 'stroke-width': 2.5});
    if (averages) {
        const mid = height(Number(averages.textContent.replace(',', '.')));
        draw('line', {x1: 40, x2: 1000, y1: mid, y2: mid, stroke: '#ef4254', 'stroke-dasharray': '6 5'});
    }
    const observer = new ResizeObserver(() => {
        graph.parentElement.classList.toggle('crowded', graph.clientWidth / points.length < 68);
    });
    observer.observe(graph);
    selectPoint(points.at(-1));
}

document.querySelector('.year select').addEventListener('change', (event) => {
    event.target.form.requestSubmit();
});

for (const row of rows) {
    row.addEventListener('click', () => {
        setExpanded(row, row.nextElementSibling.hidden);
    });
}

if (points.length) {
    buildChart();
    focusPanel.querySelector('button').addEventListener('click', () => {
        const active = document.querySelector('.point[aria-pressed=true]');
        const row = document.getElementById(active.getAttribute('aria-controls'));
        if (row.matches('button.row')) {
            setExpanded(row, true);
            row.focus({preventScroll: true});
        } else {
            document.querySelector('.points.selected')?.classList.remove('selected');
            row.classList.add('selected');
        }
        row.scrollIntoView({block: 'center'});
    });
}
