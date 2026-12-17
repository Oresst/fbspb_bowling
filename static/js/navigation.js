const nav = document.querySelector('nav');
const toggle = document.querySelector('.toggle');

// Открывает или закрывает мобильное меню и обновляет состояние кнопки.
function setMenuOpen(isOpen) {
    nav.classList.toggle('open', isOpen);
    toggle.setAttribute('aria-expanded', isOpen);
}

// Повторное нажатие на кнопку закрывает меню.
toggle.onclick = () => {
    setMenuOpen(!nav.classList.contains('open'));
};

// Закрывает подменю при клике вне него, а мобильное меню — вне шапки или по ссылке.
document.onclick = (event) => {
    for (const details of document.querySelectorAll('details')) {
        if (!details.contains(event.target)) {
            details.open = false;
        }
    }

    if (!event.target.closest('header') || event.target.closest('a')) {
        setMenuOpen(false);
    }
};

// По Escape закрывает меню и все раскрытые разделы.
document.onkeydown = (event) => {
    if (event.key === 'Escape') {
        setMenuOpen(false);

        for (const details of document.querySelectorAll('details')) {
            details.open = false;
        }
    }
};
