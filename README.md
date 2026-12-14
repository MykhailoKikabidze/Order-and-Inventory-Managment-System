# Order and Inventory Management System

An internal system for managing products, warehouse stock, and customer orders—from reserving items to preparing and shipping orders.

## Project goals

- Keep stock information accurate across warehouses.
- Prevent the same products from being reserved for multiple orders.
- Help employees track and process orders.
- Provide a practical backend project built in manageable stages.

## MVP scope

The first version will allow employees to:

- Manage products, warehouses, and stock.
- Create draft orders and confirm them when stock is available.
- Reserve stock and release it when an unshipped order is cancelled.
- Track orders through preparation and shipment.
- Access features according to their role.

Payments, returns, external integrations, and advanced reporting are outside the initial scope.

## Planned technology

- Python and Django
- Django REST Framework
- PostgreSQL
- Docker
- GitHub Actions

Redis and other technologies may be added later when needed.

## Project status

Product, warehouse, and stock models and their workflows are implemented,
including stock movement recording. Draft order and order item models are
implemented, and staff can create and view draft orders through the API.
Staff can also edit draft orders through the API.
Order confirmation, stock reservation, and fulfilment are not implemented yet.

Stock and order item model validation require whole quantities for products
measured in `each`. Product model validation prevents changing a product's base
unit while stock records (including zero-quantity records) or order items exist.
Django Admin forms run model validation. The draft-order API validates requests
through DRF serializers; other workflows that rely on model validation must
call `full_clean()` before saving.
Ordinary ORM saves, bulk updates, and direct SQL can bypass these checks.
Stock movement recording uses an atomic service and row locks to protect
quantity changes from concurrent updates. Other workflows that change stock
or create order items must use appropriate concurrency control, including when
products' base units can change concurrently.

## Draft order API

All endpoints require an authenticated staff session and the corresponding
Django Order permission. Session-authenticated POST and PATCH requests must
include a CSRF token.

- `POST /api/orders/` creates a draft order (`orders.add_order`).
- `GET /api/orders/<id>/` returns an order and its items (`orders.view_order`).
- `PATCH /api/orders/<id>/` updates a draft order (`orders.change_order`).

The Order permission for each action also covers its nested items; separate
OrderItem permissions are not checked by these API endpoints.

`customer_name` is required. Customer contact and delivery fields, `warehouse`,
and `items` are optional; an order can be created without items. Currency
defaults to USD. The API sets the order creator from the authenticated user,
and new orders always start as drafts.

When editing, omitted order fields stay unchanged. Omitting `items` also leaves
existing items unchanged; supplying `items` replaces the complete list, and
`"items": []` removes all items. Each supplied item must include a product ID,
quantity, and unit price.

Products must be active when added, though an existing item may retain a product
that has since become inactive. Each product may appear only once per order,
quantities must be positive (and whole numbers for products measured in `each`),
and unit prices cannot be negative. Invalid input returns field-specific `400`
errors.

### Create and edit a draft locally

Start the application as described in [Local setup](#local-setup). In a browser,
sign in at http://127.0.0.1:8000/admin/ with a staff account that has all three
Order permissions above. A local superuser has these permissions; see
[First inventory workflow](#first-inventory-workflow) for account creation.
Add an active product in the admin. Its ID is the number in its change-page
URL, `/admin/catalogue/product/<id>/change/`.

1. In the same browser session, open http://127.0.0.1:8000/api/orders/.
   The initial GET returns `405 Method Not Allowed` because this URL only
   supports POST, but the browsable API displays a POST form.
2. Use the **Raw data** form (select its tab if shown), choose
   `application/json`, replace `1` below with the active product's ID, and
   submit with **POST**:

```json
{
  "customer_name": "Example Company",
  "items": [
    {
      "product": 1,
      "quantity": "2.000",
      "unit_price": "12.50"
    }
  ]
}
```

3. The `201 Created` response contains the new order's `id`. Open
   `http://127.0.0.1:8000/api/orders/<id>/`, replacing `<id>` with that value.
4. In the detail page's **Raw data** form, select `application/json` and
   submit the following with **PATCH**:

```json
{
  "customer_name": "Updated Company"
}
```

The `200 OK` response shows the updated name and the original item. To change
items instead, provide the complete replacement `items` list as described
above. The browsable API sends the CSRF token for these requests. Other clients
must send the authenticated session cookie and the `csrftoken` cookie value
in the `X-CSRFToken` header themselves; keep both private.

## Local setup

### Prerequisites

- Python 3.11.2, as specified in `.python-version`
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Docker with Docker Compose, with the Docker engine running

From the repository root, create a local configuration file if you don't
already have one:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` with a database name, user, and password for local
development. Set `POSTGRES_HOST=127.0.0.1` and `POSTGRES_PORT=5433` so Django
running on your computer connects to the Compose database. The `.env` file is
ignored by Git; do not commit it or share its contents. The `.env.example`
file documents the required variables without containing real credentials.

Build and start Django and PostgreSQL from the repository root:

```bash
docker compose --env-file backend/.env up -d --build
docker compose --env-file backend/.env ps
```

Compose waits for PostgreSQL to be healthy before starting Django. Docker
stores database data in a named volume, so it persists when the container is
recreated. PostgreSQL uses the database, user, and password in `.env` only
when initializing an empty volume; changing those values later does not
update an existing database.

Apply migrations separately to create Django's tables; they do not run
automatically when the app starts:

```bash
docker compose --env-file backend/.env exec app .venv/bin/python manage.py migrate
```

### First inventory workflow

On a new database, create an administrator account:

```bash
docker compose --env-file backend/.env exec app .venv/bin/python manage.py createsuperuser
```

Open http://127.0.0.1:8000/admin/ and sign in. A superuser has the permissions
needed for this walkthrough.

1. Under **Catalogue > Products**, add a product with a unique SKU, name, and
   base unit. The description is optional. Products measured in `each` require
   whole-number stock quantities.
2. Under **Inventory > Warehouses**, add a warehouse with a unique code, name,
   street, city, and postal code.
3. Under **Inventory > Stock movements**, choose **Record stock movement**.
   Select the product and an active warehouse, choose **Receipt**, enter a
   positive quantity, and provide a reason. For starting stock, a reason such
   as `Opening balance` makes the purpose clear. The first successful movement
   creates the stock record and records the balance and movement history.
4. Under **Inventory > Stocks**, confirm the product, warehouse, and current
   quantity. This page is read-only; use another stock movement to change a
   balance. Use **Correction** for adjustments. A negative correction cannot
   reduce stock below zero.

The movement form accepts inactive products as well as active products, but
only offers active warehouses.

Open http://127.0.0.1:8000/ in your browser. After changing application code,
rebuild the image with `docker compose --env-file backend/.env up -d --build`.
To stop the services without removing their data:

```bash
docker compose --env-file backend/.env stop
```

The development server and default settings are not intended for production.

### Running tests

With the Compose database running, install the development dependencies and
run the tests from `backend/`:

```bash
cd backend
uv sync
uv run pytest
```

The PostgreSQL user needs permission to create databases. Django creates and
removes a separate test database; it does not run tests against the configured
development database. The application image does not include test dependencies.

### Running Django outside Docker

Alternatively, start only PostgreSQL with
`docker compose --env-file backend/.env up -d db`, then run Django locally:

```bash
cd backend
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Press Ctrl+C to stop the local development server.
