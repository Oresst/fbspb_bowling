'use strict';

const seasons = document.querySelectorAll('.seasons a');
const groups = document.querySelectorAll('.block');
const search = document.querySelector('.lookup input');
const empty = document.querySelector('.empty');
const plural = new Intl.PluralRules('ru');
const forms = {one: 'документ', few: 'документа', many: 'документов'};

// Нормализуем названия для поиска по словам в любом порядке.
function normalizeTitle(value) {
    return value.toLowerCase().replaceAll('ё', 'е').replace(/[^а-яa-z0-9]+/g, ' ').trim();
}

// Показываем совпадения в выбранном сезоне и пересчитываем документы.
function filterRegulations() {
    const year = new URLSearchParams(location.search).get('year');
    const active = Array.from(seasons).find((link) => {
        return link.dataset.year === year;
    }) || seasons[0];
    const terms = normalizeTitle(search.value).split(' ');
    let total = 0;

    for (const link of seasons) {
        if (link === active) {
            link.setAttribute('aria-current', 'page');
        } else {
            link.removeAttribute('aria-current');
        }
    }

    for (const group of groups) {
        const matchesYear = !active.dataset.year || group.dataset.year === active.dataset.year;
        let count = 0;
        for (const entry of group.querySelectorAll('.entry')) {
            const title = normalizeTitle(entry.querySelector('.event').textContent + ' ' + group.dataset.year);
            entry.hidden = !terms.every((term) => {
                return title.includes(term);
            });
            if (!entry.hidden) {
                count += 1;
            }
        }
        group.hidden = !matchesYear || count === 0;
        group.querySelector('.month span').textContent = count + ' ' + forms[plural.select(count)];
        if (matchesYear) {
            total += count;
        }
    }
    empty.hidden = total > 0;
}

// Сохраняем выбранный год в адресе для прямых ссылок и переходов назад.
function changeSeason(link) {
    if (location.href !== link.href) {
        history.pushState(null, '', link.href);
    }
    filterRegulations();
}

for (const link of seasons) {
    link.addEventListener('click', (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
            return;
        }
        event.preventDefault();
        changeSeason(link);
    });
}

empty.querySelector('button').addEventListener('click', () => {
    search.value = '';
    changeSeason(seasons[0]);
    search.focus();
});

search.addEventListener('input', filterRegulations);
window.addEventListener('popstate', filterRegulations);
filterRegulations();
