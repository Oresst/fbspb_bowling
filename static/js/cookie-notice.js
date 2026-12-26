(() => {
    const notice = document.querySelector('.cookie-notice');
    const button = notice.querySelector('button');
    const key = 'fbspb.cookieNotice';

    // При изменении текста уведомления можно обновить версию.
    const version = '1';

    function showNotice() {
        try {
            notice.hidden = localStorage.getItem(key) === version;
        } catch {
            // Даже при запрете хранилища уведомление можно закрыть на этой странице.
            notice.hidden = false;
        }
    }

    button.addEventListener('click', () => {
        notice.hidden = true;
        try {
            localStorage.setItem(key, version);
        } catch {
            // Браузер не разрешил сохранить отметку.
        }
    });

    showNotice();
    button.hidden = false;
    window.addEventListener('pageshow', showNotice);
    window.addEventListener('storage', (event) => {
        if (event.key === key || event.key === null) showNotice();
    });
})();
