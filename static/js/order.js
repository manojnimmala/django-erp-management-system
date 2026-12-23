// The billing screen, used for sales and purchases.
// The browser only keeps the chosen quantities. The server checks the stock
// and takes the prices from the database.

const page = document.querySelector('.order');
const isSale = page.dataset.type === 'sale';
const maxQuantity = Number(page.dataset.maxQuantity);
const tiles = [...document.querySelectorAll('.tile')];
const lines = document.querySelector('.cart-lines');
const template = document.getElementById('cart-line');
const order = new Map();

const rupees = (amount) => '₹' + amount.toLocaleString('en-IN');
const limit = (tile) => isSale ? Number(tile.dataset.stock) : maxQuantity;

// On a phone, a button at the bottom leads to the bill. It hides when the bill is on screen.
const cartLink = document.querySelector('.cart-link');
let cartOnScreen = false;
function updateCartLink() {
    cartLink.hidden = !order.size || cartOnScreen;
    cartLink.classList.toggle('d-none', cartLink.hidden);
}
new IntersectionObserver(function (entries) {
    cartOnScreen = entries[0].isIntersecting;
    updateCartLink();
}, { rootMargin: '0px 0px -120px' }).observe(document.getElementById('cart'));

function setQuantity(tile, quantity) {
    quantity = Math.max(0, Math.min(quantity || 0, limit(tile)));
    if (quantity) order.set(tile, quantity); else order.delete(tile);
    draw();
}

function draw() {
    // Keep the keyboard focus on the same button after drawing again.
    const active = document.activeElement;
    const focus = lines.contains(active) && active.dataset.key;

    lines.querySelectorAll('li:not(.cart-empty)').forEach((line) => line.remove());
    lines.querySelector('.cart-empty').hidden = order.size > 0;

    let total = 0;
    let count = 0;
    order.forEach(function (quantity, tile) {
        const { id, name, price } = tile.dataset;
        total += price * quantity;
        count += quantity;

        const line = template.content.firstElementChild.cloneNode(true);
        line.querySelector('.picture').src = tile.querySelector('.picture').src;
        line.querySelector('.main').textContent = name;
        line.querySelector('.note').textContent = rupees(price * quantity);

        const input = line.querySelector('.stepper input');
        input.name = 'quantity_' + id;
        input.value = quantity;
        input.dataset.key = 'input' + id;
        input.setAttribute('aria-label', 'Quantity of ' + name);
        input.addEventListener('change', () => setQuantity(tile, parseInt(input.value, 10)));
        // Enter should update the quantity, not complete the sale.
        input.addEventListener('keydown', function (event) {
            if (event.key === 'Enter') { event.preventDefault(); input.blur(); }
        });

        const [less, more] = line.querySelectorAll('button');
        less.dataset.key = 'less' + id;
        more.dataset.key = 'more' + id;
        less.setAttribute('aria-label', 'One less ' + name);
        more.setAttribute('aria-label', 'One more ' + name);
        more.disabled = quantity >= limit(tile);
        less.addEventListener('click', () => setQuantity(tile, quantity - 1));
        more.addEventListener('click', () => setQuantity(tile, quantity + 1));
        // A purchase also asks what was paid for one piece.
        const cost = line.querySelector('.cost input');
        if (cost) {
            cost.name = 'cost_' + id;
            cost.value = price;
            cost.dataset.key = 'cost' + id;
            cost.addEventListener('change', function () {
                const value = parseInt(cost.value, 10);
                if (value >= 0) tile.dataset.price = value;
                draw();
            });
            cost.addEventListener('keydown', function (event) {
                if (event.key === 'Enter') { event.preventDefault(); cost.blur(); }
            });
        }
        lines.append(line);
    });

    tiles.forEach(function (tile) {
        const badge = tile.querySelector('.tile-count');
        badge.hidden = !order.has(tile);
        badge.textContent = order.get(tile) || '';
    });
    document.querySelectorAll('[data-total]').forEach(function (element) {
        element.textContent = rupees(total);
    });
    document.querySelector('[data-count]').textContent = count + (count === 1 ? ' item' : ' items');
    updateCartLink();
    document.querySelector('[data-save]').disabled = !count;

    if (focus) (lines.querySelector('[data-key="' + focus + '"]:not(:disabled)') || lines.querySelector('input') || tiles[0]).focus();
}

tiles.forEach(function (tile) {
    tile.addEventListener('click', () => setQuantity(tile, (order.get(tile) || 0) + 1));
});

// Search box and category buttons
const search = document.getElementById('tile-search');
const categories = [...document.querySelectorAll('[data-category-button]')];
let category = '';

function filterTiles() {
    const words = search.value.trim().toLowerCase();
    let shown = 0;
    tiles.forEach(function (tile) {
        const match = tile.dataset.name.toLowerCase().includes(words) && (!category || tile.dataset.category === category);
        tile.hidden = !match;
        tile.style.display = match ? '' : 'none';
        shown += match;
    });
    document.getElementById('no-tiles').hidden = shown > 0;
}
search.addEventListener('input', filterTiles);
categories.forEach(function (button) {
    button.addEventListener('click', function () {
        category = button.dataset.categoryButton;
        categories.forEach((other) => other.setAttribute('aria-pressed', other === button));
        filterTiles();
    });
});

// If the server sent the order back with an error, put the items in the cart again.
const saved = JSON.parse(document.getElementById('saved-order').textContent);
const savedCosts = JSON.parse(document.getElementById('saved-costs')?.textContent || '{}');
tiles.forEach(function (tile) {
    if (tile.dataset.id in savedCosts) tile.dataset.price = savedCosts[tile.dataset.id];
    if (saved[tile.dataset.id]) setQuantity(tile, saved[tile.dataset.id]);
});
draw();
