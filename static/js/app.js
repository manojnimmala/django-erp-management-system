// Small things that every page uses.

// Light and dark colours. The choice is remembered in this browser.
document.querySelectorAll('[data-theme-switch]').forEach(function (button) {
    button.addEventListener('click', function () {
        const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        document.documentElement.dataset.theme = theme;
        try { localStorage.setItem('theme', theme); } catch (error) { /* storage is blocked */ }
    });
});

// A question chosen on the dashboard is asked on the Ask AI page.
document.querySelectorAll('[data-ask]').forEach(function (button) {
    button.addEventListener('click', function () {
        try { sessionStorage.setItem('question', button.textContent); } catch (error) { /* storage is blocked */ }
        location.href = button.dataset.ask;
    });
});

// The small pictures on the orange card show one product at a time.
const switches = document.querySelectorAll('[data-show]');
switches.forEach(function (button) {
    button.addEventListener('click', function () {
        switches.forEach(function (other) {
            other.setAttribute('aria-pressed', other === button);
            document.getElementById(other.dataset.show).hidden = other !== button;
        });
    });
});

// Stop a double click from saving the same form twice.
document.addEventListener('submit', function (event) {
    if (event.defaultPrevented) return;
    event.target.querySelectorAll('button').forEach(function (button) { button.disabled = true; });
});
window.addEventListener('pageshow', function (event) {
    if (event.persisted) location.reload();
});
