// The Ask AI page. It sends the question to Django, and Django talks to the AI.
// The secret key stays on the server and never reaches the browser.

const messages = document.querySelector('.messages');
const form = document.querySelector('.ask');
const input = form.elements.question;
const button = form.querySelector('button');
const suggestions = document.querySelector('.suggestions');

function add(parent, name, className, text) {
    const node = document.createElement(name);
    if (className) node.className = className;
    // textContent shows the text as it is, so an answer can never run as HTML.
    if (text !== undefined) node.textContent = text;
    parent.append(node);
    return node;
}

function addText(parent, text) {
    let list = null;
    text.split('\n').map((line) => line.trim()).filter(Boolean).forEach(function (line) {
        line = line.replaceAll('**', '');
        const item = line.match(/^(?:[-*•]|\d+\.)\s+(.*)/);
        if (item) {
            list = list || add(parent, 'ul');
            add(list, 'li', '', item[1]);
        } else {
            list = null;
            add(parent, 'p', '', line);
        }
    });
}

function addTable(parent, table) {
    const details = add(parent, 'details', 'data');
    add(details, 'summary', '', 'Data used: ' + table.title);
    const grid = add(add(details, 'div', 'table-box'), 'table', 'list');
    const isNumber = table.columns.map((name, n) => table.rows.some((row) => typeof row[n] === 'number'));
    const head = add(add(grid, 'thead'), 'tr');
    table.columns.forEach((name, n) => add(head, 'th', isNumber[n] ? 'number' : '', name));
    const body = add(grid, 'tbody');
    table.rows.forEach(function (row) {
        const line = add(body, 'tr');
        row.forEach((value, n) => add(line, 'td', isNumber[n] ? 'number' : '',
            typeof value === 'number' ? value.toLocaleString('en-IN') : value));
    });
    if (!table.rows.length) add(details, 'p', 'soft', 'Nothing found.');
}

function addMessage(message) {
    const box = add(messages, 'div', 'message ' + message.role);
    if (message.role === 'user') {
        box.textContent = message.text;
    } else {
        add(box, 'div', 'ai-label', message.ai ? 'Godown AI' : 'Shop Summary');
        addText(box, message.text);
        (message.tables || []).forEach((table) => addTable(box, table));
        if (!message.ai) add(box, 'span', 'note', 'Basic answer, written without AI.');
    }
    return box;
}

function showEnd() {
    form.scrollIntoView({ block: 'end', behavior: 'smooth' });
}

async function ask(question) {
    addMessage({ role: 'user', text: question });
    suggestions.hidden = true;
    const waiting = add(messages, 'div', 'message assistant waiting');
    const dots = add(waiting, 'span', 'dots');
    dots.append(add(dots, 'span'), add(dots, 'span'), add(dots, 'span'));
    add(waiting, 'span', '', 'Checking shop data...');
    input.value = '';
    button.disabled = true;
    showEnd();

    let result;
    try {
        const params = new URLSearchParams({ question });
        if (form.dataset.conversationId) {
            params.set('conversation_id', form.dataset.conversationId);
        }
        const response = await fetch(form.action, {
            method: 'POST',
            headers: { 'X-CSRFToken': form.elements.csrfmiddlewaretoken.value },
            body: params,
        });
        result = await response.json();
    } catch (error) {
        result = { error: 'No answer came back. Check your internet, or log in again.' };
    }

    waiting.remove();
    if (result.error) {
        add(messages, 'div', 'notice error', result.error);
        input.value = question;
    } else {
        addMessage({ role: 'assistant', text: result.answer, tables: result.tables, ai: result.ai });
        if (result.conversation_id) {
            form.dataset.conversationId = result.conversation_id;
            if (result.is_new) {
                const list = document.getElementById('history-list');
                const empty = document.getElementById('history-empty');
                if (empty) empty.remove();
                if (list) {
                    list.querySelectorAll('li.active').forEach((el) => el.classList.remove('active'));
                    const li = document.createElement('li');
                    li.className = 'active';
                    li.dataset.id = result.conversation_id;
                    const link = add(li, 'a', '', result.conversation_title || question);
                    link.href = `/assistant/${result.conversation_id}/`;
                    link.title = result.conversation_title || question;
                    const delForm = add(li, 'form');
                    delForm.method = 'post';
                    delForm.action = `/assistant/${result.conversation_id}/delete/`;
                    const csrf = add(delForm, 'input');
                    csrf.type = 'hidden';
                    csrf.name = 'csrfmiddlewaretoken';
                    csrf.value = form.elements.csrfmiddlewaretoken.value;
                    const delBtn = add(delForm, 'button', 'icon-button', '×');
                    delBtn.title = 'Delete chat';
                    delBtn.setAttribute('aria-label', `Delete ${link.title}`);
                    list.prepend(li);
                }
            }
        }
    }
    button.disabled = false;
    input.focus({ preventScroll: true });
    showEnd();
}

form.addEventListener('submit', function (event) {
    event.preventDefault();
    const question = input.value.trim();
    if (question && !button.disabled) ask(question);
});
suggestions.querySelectorAll('button').forEach(function (suggestion) {
    suggestion.addEventListener('click', () => ask(suggestion.textContent));
});

const saved = JSON.parse(document.getElementById('saved-chat').textContent);
saved.forEach(addMessage);
if (saved.length) showEnd();

// A question that was chosen on the dashboard
try {
    const question = sessionStorage.getItem('question');
    sessionStorage.removeItem('question');
    if (question) ask(question);
} catch (error) { /* storage is blocked */ }
