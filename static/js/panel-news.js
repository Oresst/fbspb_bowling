(() => {
    const form = document.querySelector('.news-form');
    const fields = form.elements;
    const modes = form.querySelector('.editor-switch');
    const preview = document.getElementById('news-preview');
    let request;

    modes.hidden = false;
    modes.addEventListener('click', async event => {
        const button = event.target.closest('button');
        if (!button) return;
        request?.abort();
        const writing = button.dataset.mode === 'write';
        for (const item of modes.children) item.setAttribute('aria-pressed', item === button);
        fields.description.hidden = !writing;
        preview.hidden = writing;
        if (writing) {
            fields.description.focus();
            return;
        }
        preview.textContent = 'Загрузка…';
        request = new AbortController();
        try {
            const response = await fetch(form.dataset.preview, {
                method: 'POST',
                signal: request.signal,
                body: new URLSearchParams({
                    csrfmiddlewaretoken: fields.csrfmiddlewaretoken.value,
                    description: fields.description.value,
                    short_description: fields.short_description.value,
                }),
            });
            if (!response.ok) throw new Error();
            const {html} = await response.json();
            if (html) preview.innerHTML = html;
            else preview.textContent = fields.description.value.trim()
                ? 'Текст совпадает с анонсом и не будет повторяться.'
                : 'Введите текст новости для предпросмотра.';
        } catch (error) {
            if (error.name !== 'AbortError') preview.textContent = 'Не удалось загрузить предпросмотр. Попробуйте ещё раз.';
        }
    });

    const upload = fields.cover_key;
    const editor = document.getElementById('cover-editor');
    const current = document.getElementById('current-cover');
    const frame = editor.querySelector('.crop-frame');
    const image = frame.querySelector('img');
    const scale = document.getElementById('cover-scale');
    const clearUpload = document.getElementById('clear-upload');
    let drag;
    let source;

    // x и y обозначают долю изображения за левым и верхним краями рамки
    // относительно полного запаса для перемещения по соответствующей оси.
    function position(x, y) {
        const ratio = image.naturalWidth / image.naturalHeight / parseFloat(getComputedStyle(frame).aspectRatio);
        const width = Math.max(1, ratio) * scale.value;
        const height = Math.max(1, 1 / ratio) * scale.value;
        fields.crop_x.value = Math.max(0, Math.min(1, x));
        fields.crop_y.value = Math.max(0, Math.min(1, y));
        fields.zoom.value = scale.value;
        image.style.width = width * 100 + '%';
        image.style.height = height * 100 + '%';
        image.style.left = (1 - width) * fields.crop_x.value * 100 + '%';
        image.style.top = (1 - height) * fields.crop_y.value * 100 + '%';
    }

    function loadCover() {
        if (source) URL.revokeObjectURL(source);
        image.removeAttribute('src');
        editor.hidden = true;
        if (current) current.hidden = false;
        upload.setCustomValidity('');
        fields.crop_x.value = fields.crop_y.value = fields.zoom.value = '';
        const file = upload.files[0];
        clearUpload.hidden = !file;
        if (!file) return;
        if (file.size > 20 * 1024 * 1024) {
            return invalidCover('Выберите изображение до 20 МБ.');
        }
        upload.setCustomValidity('Дождитесь загрузки изображения.');
        source = URL.createObjectURL(file);
        image.src = source;
    }

    function invalidCover(message) {
        upload.setCustomValidity(message);
        upload.reportValidity();
    }

    upload.addEventListener('change', loadCover);
    image.addEventListener('error', () => {
        if (image.hasAttribute('src')) invalidCover('Не удалось прочитать изображение.');
    });
    image.addEventListener('load', () => {
        if (!upload.files.length) return;
        if (image.naturalWidth * image.naturalHeight > 32000000) {
            return invalidCover('Выберите изображение до 32 мегапикселей.');
        }
        upload.setCustomValidity('');
        editor.hidden = false;
        if (current) current.hidden = true;
        scale.value = 1;
        position(.5, .5);
    });
    loadCover();

    scale.addEventListener('input', () => position(fields.crop_x.value, fields.crop_y.value));
    frame.addEventListener('pointerdown', event => {
        if (!event.isPrimary || event.button !== 0) return;
        frame.setPointerCapture(event.pointerId);
        drag = {left: event.clientX, top: event.clientY, x: +fields.crop_x.value, y: +fields.crop_y.value};
    });
    frame.addEventListener('pointermove', event => {
        if (!drag || !frame.hasPointerCapture(event.pointerId)) return;
        const dx = image.offsetWidth - frame.clientWidth;
        const dy = image.offsetHeight - frame.clientHeight;
        position(
            dx ? drag.x - (event.clientX - drag.left) / dx : drag.x,
            dy ? drag.y - (event.clientY - drag.top) / dy : drag.y,
        );
    });
    frame.addEventListener('lostpointercapture', () => { drag = null; });
    frame.addEventListener('keydown', event => {
        const steps = {ArrowUp: [0, .025], ArrowDown: [0, -.025], ArrowLeft: [.025, 0], ArrowRight: [-.025, 0]};
        const step = steps[event.key];
        if (!step) return;
        event.preventDefault();
        position(+fields.crop_x.value + step[0], +fields.crop_y.value + step[1]);
    });
    clearUpload.addEventListener('click', () => {
        upload.value = '';
        upload.dispatchEvent(new Event('change'));
        upload.focus();
    });
})();
