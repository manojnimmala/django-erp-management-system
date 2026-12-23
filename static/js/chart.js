// Draws the sales chart on the dashboard as an SVG picture.

const days = JSON.parse(document.getElementById('chart-data').textContent);
const box = document.querySelector('.chart');
const tip = document.querySelector('.chart-tip');
const rupees = (amount) => '₹' + amount.toLocaleString('en-IN');

function short(amount) {
    if (amount >= 100000) return '₹' + amount / 100000 + ' lakh';
    if (amount >= 10000) return '₹' + amount / 1000 + 'K';
    return rupees(amount);
}

// A round step (1, 2 or 5 with zeros) so that 4 steps reach the highest value.
function roundStep(highest) {
    for (let size = 1; ; size *= 10) {
        for (const number of [1, 2, 5]) {
            if (number * size * 4 >= highest) return number * size;
        }
    }
}

function element(name, attributes, text) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', name);
    for (const key in attributes) node.setAttribute(key, attributes[key]);
    if (text) node.textContent = text;
    return node;
}

function draw() {
    const width = box.clientWidth;
    const height = box.clientHeight;
    const left = 58, right = 12, top = 10, bottom = 26;
    const step = roundStep(Math.max(...days.flatMap((day) => [day.now, day.before])));
    const x = (n) => left + n * (width - left - right) / (days.length - 1);
    const y = (value) => height - bottom - value * (height - top - bottom) / (step * 4);
    // A soft curve through the points. It never goes above or below the real values.
    const path = (key) => days.map(function (day, n) {
        if (!n) return `M${x(0)} ${y(day[key])}`;
        const middle = (x(n - 1) + x(n)) / 2;
        return `C${middle} ${y(days[n - 1][key])} ${middle} ${y(day[key])} ${x(n)} ${y(day[key])}`;
    }).join('');

    const svg = element('svg', { viewBox: `0 0 ${width} ${height}`, 'aria-hidden': 'true' });
    for (let n = 0; n <= 4; n++) {
        svg.append(element('line', { class: 'grid', x1: left, x2: width - right, y1: y(step * n), y2: y(step * n) }));
        svg.append(element('text', { x: left - 10, y: y(step * n) + 4, 'text-anchor': 'end' }, short(step * n)));
    }
    const every = Math.ceil(days.length / Math.max(2, Math.floor((width - left) / 80)));
    days.forEach(function (day, n) {
        if ((days.length - 1 - n) % every) return;
        const last = n === days.length - 1;
        svg.append(element('text', { x: x(n) + (last ? right : 0), y: height - 4, 'text-anchor': last ? 'end' : 'middle' }, day.date));
    });
    svg.append(element('path', { class: 'before', d: path('before') }));
    svg.append(element('path', { class: 'area', d: path('now') + `L${x(days.length - 1)} ${y(0)}L${x(0)} ${y(0)}Z` }));
    svg.append(element('path', { class: 'now', d: path('now') }));

    const cursor = element('line', { class: 'cursor', y1: top, y2: height - bottom, visibility: 'hidden' });
    const dot = element('circle', { class: 'dot', r: 5, visibility: 'hidden' });
    svg.append(cursor, dot);

    svg.addEventListener('pointermove', function (event) {
        const place = event.clientX - box.getBoundingClientRect().left;
        const n = Math.max(0, Math.min(days.length - 1, Math.round((place - left) * (days.length - 1) / (width - left - right))));
        cursor.setAttribute('x1', x(n));
        cursor.setAttribute('x2', x(n));
        dot.setAttribute('cx', x(n));
        dot.setAttribute('cy', y(days[n].now));
        cursor.setAttribute('visibility', 'visible');
        dot.setAttribute('visibility', 'visible');
        tip.hidden = false;
        tip.querySelector('span').textContent = days[n].date;
        tip.querySelector('b').textContent = rupees(days[n].now);
        tip.querySelector('small').textContent = 'Earlier: ' + rupees(days[n].before);
        const space = x(n) + 14 + tip.offsetWidth > width ? -14 - tip.offsetWidth : 14;
        tip.style.left = x(n) + space + 'px';
    });
    svg.addEventListener('pointerleave', function () {
        tip.hidden = true;
        cursor.setAttribute('visibility', 'hidden');
        dot.setAttribute('visibility', 'hidden');
    });

    box.querySelector('svg')?.remove();
    box.prepend(svg);
}

new ResizeObserver(draw).observe(box);
