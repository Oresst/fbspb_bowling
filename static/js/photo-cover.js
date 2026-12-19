'use strict';

const photo = document.querySelector('.teamphoto');

// Открываем снимок награждения в диалоге с поддержкой Escape.
if (photo) {
    const dialog = document.querySelector('.cover dialog');
    photo.addEventListener('click', () => {
        dialog.showModal();
    });
    dialog.querySelector('button').addEventListener('click', () => {
        dialog.close();
    });
}
