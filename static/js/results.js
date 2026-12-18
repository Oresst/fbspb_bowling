const results = JSON.parse(document.querySelector('.collection').dataset.results);
const search = document.querySelector('.lookup input');
const order = document.getElementById('order');
const list = document.getElementById('list');
const count = document.getElementById('count');
const empty = document.querySelector('.empty');
const reset = empty.querySelector('button');
const entryTemplate = document.getElementById('result-entry');
const plural = new Intl.PluralRules('ru');
const forms = {one: 'турнир', few: 'турнира', many: 'турниров'};
const monthFormat = new Intl.DateTimeFormat('ru', {month: 'long', timeZone: 'UTC'});
let ascending = false;

// Ищем слова в любом порядке без учёта регистра, пунктуации и различий между «е» и «ё».
function normalizeName(value) {
    return value.toLowerCase().replaceAll('ё', 'е').replace(/[^а-яa-z0-9]+/g, ' ').trim();
}

// Группируем турниры по месяцу окончания без пересчёта в местное время браузера.
function addMonth(date) {
    const block = document.createElement('section');
    block.className = 'block';
    const heading = document.createElement('h2');
    heading.className = 'month';
    const month = monthFormat.format(new Date(date));
    heading.textContent = month[0].toUpperCase() + month.slice(1) + ' ' + date.slice(0, 4);
    block.append(heading);
    list.append(block);
    return block;
}

// Заполняем разметку протокола и показываем ссылку на публикацию при наличии.
function addResult(block, result) {
    const entry = entryTemplate.content.firstElementChild.cloneNode(true);
    entry.querySelector('.no').textContent = result.number;
    entry.querySelector('.event').textContent = result.name;
    const date = entry.querySelector('time');
    date.dateTime = result.ends_on;
    date.textContent = result.ends_on.split('-').reverse().join('.');

    const file = entry.querySelector('.file');
    file.href = result.file_url;
    const extension = file.pathname.split('.').pop().toLowerCase();
    file.classList.add(extension);
    file.querySelector('span').textContent = extension.toUpperCase();
    file.setAttribute('aria-label', result.name + ' — ' + extension.toUpperCase());

    if (result.news_url) {
        const more = entry.querySelector('.more');
        more.href = result.news_url;
        more.hidden = false;
        more.setAttribute('aria-label', 'Подробнее о турнире «' + result.name + '»');
    }
    block.append(entry);
}

// Применяем поиск и сортировку только к загруженному году.
function renderResults() {
    const words = normalizeName(search.value).split(' ');
    const matches = results.filter((result) => {
        const name = normalizeName(result.name);
        return words.every((word) => {
            return name.includes(word);
        });
    });
    matches.sort((left, right) => {
        const direction = ascending ? 1 : -1;
        return direction * left.ends_on.localeCompare(right.ends_on);
    });

    list.replaceChildren();
    count.textContent = matches.length + ' ' + forms[plural.select(matches.length)];
    empty.hidden = matches.length > 0;
    let previousMonth = null;
    let block;
    for (const result of matches) {
        const month = result.ends_on.slice(0, 7);
        if (month !== previousMonth) {
            block = addMonth(result.ends_on);
            previousMonth = month;
        }
        addResult(block, result);
    }
}

search.addEventListener('input', renderResults);
order.addEventListener('click', () => {
    ascending = !ascending;
    order.setAttribute('aria-pressed', ascending);
    order.querySelector('span').textContent = ascending ? 'Сначала старые' : 'Сначала новые';
    renderResults();
});

if (reset) {
    reset.addEventListener('click', () => {
        search.value = '';
        renderResults();
        search.focus();
    });
}
renderResults();
