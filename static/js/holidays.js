(() => {
    const preview = document.querySelector('.holiday-preview');
    const target = preview || document.body;
    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    let stopSnow;

    function startSnow() {
        const canvas = document.createElement('canvas');
        canvas.className = 'holiday-snow';
        canvas.setAttribute('aria-hidden', 'true');
        const context = canvas.getContext('2d');
        if (!context) return;
        target.append(canvas);

        const crystal = new Path2D();
        for (let i = 0; i < 6; i++) {
            const x = Math.cos(i * Math.PI / 3);
            const y = Math.sin(i * Math.PI / 3);
            crystal.moveTo(0, 0);
            crystal.lineTo(6 * x, 6 * y);
            crystal.moveTo(5 * x - 2 * y, 5 * y + 2 * x);
            crystal.lineTo(3 * x, 3 * y);
            crystal.lineTo(5 * x + 2 * y, 5 * y - 2 * x);
        }

        let width, height, flakes, frame;
        let last = 0;
        function resize() {
            width = canvas.clientWidth;
            height = canvas.clientHeight;
            const ratio = Math.min(devicePixelRatio, 1.5);
            canvas.width = width * ratio;
            canvas.height = height * ratio;
            context.setTransform(ratio, 0, 0, ratio, 0, 0);
            const count = Math.min(150, Math.max(36, Math.round(width * height / 9300)));
            flakes = Array.from({length: count}, () => {
                const depth = Math.random();
                return {
                    x: Math.random() * width,
                    y: Math.random() * height,
                    radius: .8 + depth * 1.9,
                    crystal: depth > .91,
                    speed: 24 + depth * 49,
                    phase: Math.random() * Math.PI * 2,
                    opacity: .42 + depth * .46,
                };
            });
        }

        function draw(time) {
            frame = requestAnimationFrame(draw);
            if (time - last < 32) return;
            const dt = Math.min((time - last) / 1000, .08);
            last = time;
            context.clearRect(0, 0, width, height);
            context.fillStyle = '#e0efff';
            context.strokeStyle = '#c0ddff';
            for (const flake of flakes) {
                flake.y += flake.speed * dt;
                flake.x += (9 + 16 * Math.sin(time / 1600 + flake.phase)) * dt;
                if (flake.y > height + 7) flake.y = -7;
                if (flake.x > width + 7) flake.x = -7;
                if (flake.x < -7) flake.x = width + 7;
                context.globalAlpha = flake.opacity;
                if (flake.crystal) {
                    context.save();
                    context.translate(flake.x, flake.y);
                    context.rotate(time / 3500 + flake.phase);
                    context.stroke(crystal);
                    context.restore();
                    continue;
                }
                context.beginPath();
                context.arc(flake.x, flake.y, flake.radius, 0, Math.PI * 2);
                context.fill();
            }
        }

        const observer = new ResizeObserver(resize);
        observer.observe(canvas);
        resize();
        frame = requestAnimationFrame(draw);
        return () => {
            cancelAnimationFrame(frame);
            observer.disconnect();
            canvas.remove();
        };
    }

    function updateSnow() {
        if (target.classList.contains('new-year') && !reducedMotion.matches && !document.hidden) {
            if (!stopSnow) stopSnow = startSnow();
        } else if (stopSnow) {
            stopSnow();
            stopSnow = null;
        }
    }

    function apply(enabled) {
        target.classList.toggle('new-year', enabled);
        updateSnow();
    }

    reducedMotion.addEventListener('change', updateSnow);
    document.addEventListener('visibilitychange', updateSnow);

    if (preview) {
        const form = preview.closest('form');
        preview.parentElement.hidden = false;
        const refresh = () => apply(form.elements.enabled.checked);
        form.addEventListener('change', refresh);
        refresh();
    } else {
        const url = document.currentScript.dataset.settings;
        async function loadSettings() {
            try {
                const response = await fetch(url);
                if (response.ok) apply((await response.json()).new_year);
            } catch {
                // Сайт остаётся доступным без праздничного оформления.
            }
        }
        loadSettings();
        window.addEventListener('pageshow', event => {
            if (event.persisted) loadSettings();
        });
    }
})();
