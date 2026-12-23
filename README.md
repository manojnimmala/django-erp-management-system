# Godown ERP

[![Tests](https://github.com/manojnimmala/godown-ai-erp/actions/workflows/tests.yml/badge.svg)](https://github.com/manojnimmala/godown-ai-erp/actions/workflows/tests.yml)

ERP means Enterprise Resource Planning. This is a web application where a shop manages its products, purchases, sales and employees in one place. "Godown" is the Indian English word for a storeroom.

**Live demo:** https://godown-ai-erp.onrender.com

Choose a demo account on the login page. The site sleeps when nobody uses it, so the first visit can take about a minute.

![The dashboard with sales, a stock warning and the latest bills](docs/dashboard.webp)

| Billing | Ask AI |
|---|---|
| ![The billing screen with product pictures](docs/billing.webp) | ![An AI answer about which products to buy](docs/ask-ai.webp) |

## Features

- **Login:** every page needs a login. There are two types of user:

  | | Staff | Admin |
  |---|---|---|
  | See the dashboard and products | Yes | Yes |
  | Add purchases and sales | Yes | Yes |
  | Add and edit products | No | Yes |
  | Employees, attendance and salaries | No | Yes |
  | Profit, loss and expenses | No | Yes |
  | Delete records | No | Yes |

- **Ask AI:** ask a question such as "What should I buy this week?". The AI picks a read-only tool, Django runs it on the shop's data, and the AI writes the answer. The data used is shown below each answer. Old chats are saved and can be opened again.
- **Buy soon:** works out when each product will run out from the last 30 days of sales, and suggests how many to buy.
- **Dashboard:** sales, bills and average bill for the last 7, 14 or 30 days, compared with the period before. Also top products.
- **Billing screen:** choose products by picture, change quantities, choose cash, UPI or card, and complete the sale. Selling more than the available stock is not allowed.
- **Bills:** each sale has a bill that can be printed. It shows which user made the sale.
- **Purchases:** buying products from a supplier increases the stock and saves the buying price.
- **Inventory:** add, edit, delete and search products, with pictures and categories.
- **Accounts:** profit and loss for each month (sales, buying price of the products sold, salaries, expenses and net profit), and a list of expenses.
- **Employees:** a profile for each person, with a calendar of attendance and all paid salaries.
- **Attendance and salaries:** mark present, half day, paid leave or absent. The salary of the month is worked out from it, and every payment has a payslip.
- **Correct stock:** deleting a purchase or sale changes the stock back.
- **Light and dark colours.** All pages also work on a phone.

## Technologies

- Python and Django
- HTML, CSS, JavaScript and Bootstrap
- SQLite, or PostgreSQL if `DATABASE_URL` is set
- Groq API for the AI assistant
- Gunicorn and WhiteNoise for the live site
- GitHub Actions runs the tests after every push

## How it works

```mermaid
flowchart LR
    B[Browser] --> D[Django views]
    D --> DB[(SQLite or PostgreSQL)]
    D -->|question| G[Groq AI]
    G -->|asks for a tool| T[Read-only tools]
    T --> DB
    T -->|numbers| G
```

- **The stock is always right.** A sale and its stock change are saved together or not at all (`transaction.atomic`). The product rows are locked with `select_for_update`, so on PostgreSQL two people cannot sell the last item at the same time.
- **The AI cannot change anything.** It never writes SQL. It can only ask for a few fixed, read-only Python functions, and Django runs them.
- **The buying price is saved with each sale**, so old profit figures do not change when a price changes later.

## Security

- Every page needs a login by default (`LoginRequiredMiddleware`). Pages with salaries, accounts and deleting are for admins only, and tests check this.
- Django's protection against forged forms (CSRF), SQL injection and script injection (XSS) is in use. AI answers are shown as plain text, never as HTML.
- Secret keys come from environment variables and are not in the code.
- On the live site, login cookies are sent only over HTTPS.
- Each user sees only their own AI chats and can ask at most 30 questions an hour.

## Run it on your computer

You need Python 3.12 or newer.

```bash
git clone https://github.com/manojnimmala/godown-ai-erp.git
cd godown-ai-erp
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py add_demo_data
python manage.py createsuperuser
python manage.py runserver
```

On Mac or Linux, use `source venv/bin/activate` and `cp .env.example .env`.

Open http://127.0.0.1:8000 and choose a demo account, or log in with the user you created.

- `add_demo_data` fills an empty database with made-up products, purchases and sales. Leave it out to start empty.
- The demo accounts are shown because `.env` has `DEMO_LOGIN=True`.
- To add your own users, log in with the user from `createsuperuser` and open **Users and settings > Users**. Tick **Staff status** to make a user an admin of the ERP.

## Turn on the AI

1. Create a free key at https://console.groq.com/keys.
2. Write it in the `.env` file: `GROQ_API_KEY=your-key`. Never put the key on GitHub.
3. Restart the server.

Without a key, **Ask AI** still gives basic answers and says that they are written without AI. The AI never gets salaries, email addresses or customer names, and it cannot change anything.

## Run the tests

```bash
python manage.py test
```

The tests cover stock changes, access rules, bills, salaries, profit and the AI tools. GitHub Actions also runs them on SQLite and PostgreSQL after every push: see [`tests.yml`](.github/workflows/tests.yml).

## Put it on Render

1. Log in to [Render](https://render.com) with GitHub.
2. Choose **New > Blueprint** and pick this repository. Render reads [`render.yaml`](render.yaml).
3. Enter the `GROQ_API_KEY` when Render asks for it.

The demo needs no database. It uses SQLite, so it starts again with fresh demo data after each restart. The free plan sleeps when nobody visits, and the first visit then takes about a minute.

For a real shop, set these environment variables yourself:

| Name | Value |
|---|---|
| `SECRET_KEY` | A long random value. The site does not start without it. |
| `DATABASE_URL` | The address of a PostgreSQL database, so that the data is kept. |
| `DEMO_LOGIN` | Leave it out. `True` shows the demo accounts to everybody. |
| `GROQ_API_KEY` | The key for the AI assistant. |
| `GROQ_MODEL` | Only needed to use another AI model. |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` | The first admin user |

## Project structure

```text
erp_project/   settings, main URLs, dashboard, admin-only rule
employees/     employees, attendance and salaries
accounts/      expenses, profit and loss
inventory/     products and stock
purchase/      suppliers and purchases
sales/         sales and bills
assistant/     the AI assistant and its tools
templates/     shared pages
static/        CSS, JavaScript, pictures, font and Bootstrap
docs/          screenshots
```

## Made by

Manoj Nimmala

## Credits

- Product pictures: [Fluent Emoji](https://github.com/microsoft/fluentui-emoji) by Microsoft (MIT License)
- Icons: [Bootstrap Icons](https://icons.getbootstrap.com) (MIT License)
- Font: Schibsted Grotesk (SIL Open Font License)
