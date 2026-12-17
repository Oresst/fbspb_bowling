const notification = document.querySelector('.toast');
const copyButtons = document.querySelectorAll('.method button[data-value]');
let notificationTimer;

// Копирует контакт через выделение текста, если Clipboard API недоступен.
function copySelection(value) {
    const field = document.createElement('textarea');
    const focused = document.activeElement;

    field.value = value;
    field.className = 'clipboard-source';
    document.body.append(field);
    field.select();

    try {
        return document.execCommand('copy');
    } catch {
        return false;
    } finally {
        field.remove();
        focused?.focus();
    }
}

// Копирует телефон или почту и показывает подтверждение на две секунды.
async function copyContact(value) {
    clearTimeout(notificationTimer);
    notification.textContent = '';

    try {
        await navigator.clipboard.writeText(value);
    } catch {
        if (!copySelection(value)) {
            window.prompt('Скопируйте контакт', value);
            return;
        }
    }

    notification.textContent = value.includes('@') ? 'Адрес скопирован' : 'Номер скопирован';
    notificationTimer = setTimeout(() => {
        notification.textContent = '';
    }, 2000);
}

for (const button of copyButtons) {
    button.addEventListener('click', () => {
        copyContact(button.dataset.value);
    });
}
