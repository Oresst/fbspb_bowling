(() => {
    const picker = document.querySelector('.file-picker');
    const input = picker.querySelector('input[type="file"]');
    const name = picker.querySelector('.file-name');
    const empty = name.textContent;

    function updateName() {
        name.textContent = input.files[0]?.name || empty;
    }

    input.addEventListener('change', updateName);
    window.addEventListener('pageshow', updateName);
    updateName();
    picker.classList.add('ready');
})();
