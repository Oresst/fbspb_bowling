'use strict';

const filters = document.querySelector('.archive .controls');
const search = filters.elements.q;
const year = filters.elements.year;
const results = document.querySelector('#news-results');
let timer;
let pending;

// Если обложка недоступна, оставляем фоновую фотографию из макета.
function checkCovers() {
    for (const image of results.querySelectorAll('.cover img')) {
        if (image.complete && !image.naturalWidth) {
            image.remove();
        } else {
            image.addEventListener('error', () => {
                image.remove();
            }, {once: true});
        }
    }
}

// Обновляем только карточки и навигацию, сохраняя фокус в поисковой строке.
async function updateFeed() {
    const url = new URL(filters.action);
    if (search.value.trim()) {
        url.searchParams.set('q', search.value.trim());
    }
    if (year.value) {
        url.searchParams.set('year', year.value);
    }
    const controller = new AbortController();
    pending = controller;
    results.setAttribute('aria-busy', 'true');
    try {
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) {
            throw new Error(String(response.status));
        }
        const html = await response.text();
        const page = new DOMParser().parseFromString(html, 'text/html');
        const fragment = page.querySelector('#news-results');
        if (!controller.signal.aborted) {
            results.replaceChildren(...fragment.childNodes);
            history.replaceState(null, '', url);
            checkCovers();
        }
    } catch (error) {
        if (!controller.signal.aborted) {
            window.location.assign(url);
        }
    } finally {
        if (pending === controller) {
            results.removeAttribute('aria-busy');
        }
    }
}

// Отменяем предыдущий запрос, если пользователь продолжил ввод.
function scheduleSearch(delay) {
    clearTimeout(timer);
    pending?.abort();
    timer = setTimeout(updateFeed, delay);
}

search.addEventListener('input', () => {
    scheduleSearch(250);
});
year.addEventListener('change', () => {
    scheduleSearch(0);
});
filters.addEventListener('submit', (event) => {
    event.preventDefault();
    scheduleSearch(0);
});

checkCovers();
