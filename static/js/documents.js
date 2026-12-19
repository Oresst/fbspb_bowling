'use strict';

const sectionLinks = document.querySelectorAll('.sections a');
const sectionSelect = document.querySelector('.section-select');
const yearSelect = document.querySelector('.year-select');
const searchInput = document.querySelector('.search input');
const filterState = document.querySelector('.filter-state');
const statusText = filterState.querySelector('[role="status"]');
const resetFilters = filterState.querySelector('button');
const groups = document.querySelectorAll('[data-group]');

// Ищем слова в любом порядке, независимо от регистра, «ё» и знаков препинания.
function searchWords(value) {
    return value.toLowerCase().replaceAll('ё', 'е').match(/[а-яa-z0-9]+/g) || [];
}

// Скрываем пустые разделы и обновляем активный пункт меню.
function filterDocuments() {
    const section = sectionSelect.value;
    const year = yearSelect.value;
    const terms = searchWords(searchInput.value);
    let count = 0;

    for (const link of sectionLinks) {
        if (link.dataset.section === section) {
            link.setAttribute('aria-current', 'true');
        } else {
            link.removeAttribute('aria-current');
        }
    }

    for (const group of groups) {
        const heading = group.querySelector('h2').textContent;
        const inSection = !section || group.dataset.group === section;
        let found = false;
        for (const row of group.querySelectorAll('li')) {
            const title = row.querySelector('.file-title').textContent;
            const text = searchWords(heading + ' ' + title + ' ' + row.dataset.year).join(' ');
            const matches = terms.every((term) => {
                return text.includes(term);
            });
            row.hidden = !inSection || Boolean(year && row.dataset.year !== year) || !matches;
            if (!row.hidden) {
                found = true;
                count += 1;
            }
        }
        group.hidden = !found;
    }

    filterState.hidden = !section && !year && !searchInput.value;
    statusText.textContent = count ? 'Найдено документов — ' + count : 'Документы не найдены';
}

// Обновляем ссылку на выборку без перезагрузки страницы.
function updateFilters(addHistory = false) {
    const url = new URL(window.location.href);
    const values = {section: sectionSelect.value, year: yearSelect.value, q: searchInput.value.trim()};
    for (const [name, value] of Object.entries(values)) {
        if (value) {
            url.searchParams.set(name, value);
        } else {
            url.searchParams.delete(name);
        }
    }
    if (addHistory && url.href !== window.location.href) {
        history.pushState(null, '', url);
    } else {
        history.replaceState(null, '', url);
    }
    filterDocuments();
}

// Восстанавливаем фильтры по прямой ссылке и при переходах назад и вперёд.
function restoreFilters() {
    const params = new URLSearchParams(location.search);
    sectionSelect.value = params.get('section') || '';
    yearSelect.value = params.get('year') || '';
    searchInput.value = params.get('q') || '';
    for (const select of [sectionSelect, yearSelect]) {
        if (select.selectedIndex < 0) {
            select.selectedIndex = 0;
        }
    }
    filterDocuments();
}

for (const link of sectionLinks) {
    link.addEventListener('click', (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) {
            return;
        }
        event.preventDefault();
        sectionSelect.value = link.dataset.section;
        updateFilters(true);
        document.querySelector('.filters').scrollIntoView({block: 'nearest'});
    });
}

for (const select of [sectionSelect, yearSelect]) {
    select.addEventListener('change', () => {
        updateFilters(true);
    });
}

searchInput.addEventListener('input', () => {
    updateFilters();
});

resetFilters.addEventListener('click', () => {
    sectionSelect.value = '';
    yearSelect.value = '';
    searchInput.value = '';
    updateFilters(true);
    searchInput.focus();
});

window.addEventListener('popstate', restoreFilters);
restoreFilters();
