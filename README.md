# Data Structure Management Service

A REST API that functions as a **metadata catalog** — it tracks *what* data you store,
not the data itself. Clients can define datasets (e.g. `Customer`, `Order`) and the data
elements that belong to them (e.g. `email`, `date_of_birth`), including type, validation
rules, PII classification, and retention policy.

---

## Data Model

```
Dataset
├── id            UUID (PK)
├── name          string, unique, not null
├── description   text, optional
├── created_at    timestamptz
└── updated_at    timestamptz

DataElement
├── id             UUID (PK)
├── dataset_id     FK → Dataset (CASCADE DELETE)
├── name           string, not null
├── data_type      enum (string, integer, float, boolean, date, datetime, email, phone)
├── description    text, optional
├── is_required    boolean, default false
├── is_pii         boolean, default false
├── retention_days integer, optional
├── created_at     timestamptz
└── updated_at     timestamptz

Constraint: UNIQUE (dataset_id, name)
```

### Key design decisions

**UUIDs as primary keys.** Safe to expose in URLs, portable across environments, and
avoids leaking record counts.

**Dataset name uniqueness enforced at the DB level.** A unique index on `datasets.name`
means the constraint is guaranteed regardless of how the data is written (ORM, migration,
direct SQL). The API maps IntegrityError to a 409 response.

**Element name uniqueness is scoped per dataset, not globally.** A composite unique
constraint `(dataset_id, name)` means `Customer.email` and `Order.email` are two
different elements, which matches real-world semantics. Two different teams can independently
model their datasets without naming collisions.

**DataType as a native Python enum stored as VARCHAR.** The DB column stays human-readable
without a lookup table, and adding new types only requires an Alembic migration and an enum
member — no schema joins required.

**Cascade delete from Dataset to DataElement.** Deleting a dataset wipes all its elements.
This reflects ownership semantics (elements don't exist independently) and keeps referential
integrity clean. SQLite's FK pragma is enabled explicitly so `ON DELETE CASCADE` actually
fires.

**`selectin` eager loading on `data_elements`.** The relationship uses `lazy="selectin"`
which issues one additional `SELECT ... WHERE dataset_id IN (...)` query instead of N+1
individual lookups. This makes the `GET /datasets/{id}` endpoint efficient without
switching to a raw join.

**Separate `DatasetResponse` and `DatasetDetailResponse` schemas.** List endpoints return
lightweight dataset objects (no nested elements) while the detail endpoint returns the full
nested structure. This keeps list payloads small.

**`is_pii` and `retention_days` as first-class fields.** Data compliance is a core concern
in any data platform, especially at a bank. Surfacing PII classification and retention policy
at the schema level enables downstream tooling (data governance, GDPR workflows) to query
these attributes without parsing raw records.

---

## Assumptions & trade-offs

- **SQLite over PostgreSQL.** The assignment permits SQLite and it keeps the setup
  zero-dependency. All constraints (unique index, FK cascade, enum validation) behave
  identically in PostgreSQL. Switching databases requires only changing `DATABASE_URL`.
- **`create_all` on startup instead of running Alembic automatically.** The service calls
  `Base.metadata.create_all()` in the FastAPI `lifespan` hook, which makes `uvicorn app.main:app`
  work with no extra steps. In a production pipeline you would replace this with `alembic upgrade head`
  in the CI/CD deployment step. The `alembic/` directory is included in the project to show
  the migration path.
- **No authentication.** Out of scope for a metadata catalog prototype. Would add OAuth2 /
  API key middleware in production.
- **No pagination on list endpoints.** Added `search` and filter query params instead.
  Cursor-based pagination would be the next step for large catalogs.
- **No partial update (PATCH).** Only full replacement semantics were needed for the
  assignment scope. A PATCH endpoint on both resources would be straightforward to add.

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/datasets/` | Create a dataset |
| `GET` | `/datasets/` | List all datasets (optional `?search=`) |
| `GET` | `/datasets/{id}` | Retrieve a dataset with its data elements |
| `DELETE` | `/datasets/{id}` | Delete a dataset (cascades to elements) |
| `POST` | `/datasets/{id}/elements/` | Add a data element to a dataset |
| `GET` | `/datasets/{id}/elements/` | List elements (filterable by `data_type`, `is_pii`, `is_required`, `search`) |
| `GET` | `/datasets/{id}/elements/{element_id}` | Retrieve a single element |
| `DELETE` | `/datasets/{id}/elements/{element_id}` | Remove an element |

Interactive OpenAPI docs are available at **`http://localhost:8000/docs`** when running locally.

---

## Running locally

### Without Docker

```bash
# 1. Create a virtual environment
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server (tables are created automatically on first run)
uvicorn app.main:app --reload

# The API is now live at http://localhost:8000
# Interactive docs: http://localhost:8000/docs
```

### With Docker

```bash
docker compose up --build
```

The API will be available at `http://localhost:8000`.

---

## Running tests

```bash
# From the project root (with the venv active)
pytest tests/ -v
```

Tests use an **in-memory SQLite database with `StaticPool`** so all connections share the
same underlying DB connection. This makes tests fully isolated, repeatable, and leaves no
files on disk. The schema is recreated before every test and dropped afterward.

```
36 passed in ~1s
```

---

## What I would add next

- **Alembic migrations wired into CI/CD** (`alembic upgrade head` on deploy instead of `create_all`)
- **Pagination** on list endpoints (cursor-based, using `created_at` as the cursor)
- **PATCH endpoints** for partial updates to both datasets and elements
- **Soft delete** — mark datasets as archived rather than hard-deleting them
- **Audit log** — track who changed what and when (useful in a compliance-heavy environment like a bank)
- **PostgreSQL** as the production database (swap `DATABASE_URL` in `.env`)
- **Authentication** — API key or OAuth2 token middleware
- **Rate limiting** and request ID propagation for observability
