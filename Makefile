# Predictive and Prescriptive Analytics Engine: common tasks
#
#   make setup        install the Python package and dev tools
#   make db           create the warehouse and apply Database/schema_creation.sql
#   make seed         load the small synthetic data set (no Kaggle download needed)
#   make queries      run every query in Database/analytical_queries.sql
#   make check        run the data-quality checks against $(DB_URL)
#   make train        train the satisfaction model on the warehouse
#   make test         unit tests (no database needed)
#   make test-db      full suite, including the PostgreSQL integration tests
#
# Connection settings use the standard libpq variables; override as needed:
#   make db PGHOST=localhost PGPORT=5432 PGUSER=postgres PGDATABASE=olist_dw

PYTHON     ?= python
PGHOST     ?= localhost
PGPORT     ?= 5432
PGUSER     ?= postgres
PGDATABASE ?= olist_dw
PSQL        = psql -v ON_ERROR_STOP=1 -q -h $(PGHOST) -p $(PGPORT) -U $(PGUSER)
DB_URL     ?= postgresql+psycopg://$(PGUSER)@$(PGHOST):$(PGPORT)/$(PGDATABASE)

export DB_URL

.PHONY: setup db seed queries check train test test-db lint format

setup:
	$(PYTHON) -m pip install -e ".[dev]"

db:
	$(PSQL) -d postgres -c "DROP DATABASE IF EXISTS $(PGDATABASE)"
	$(PSQL) -d postgres -c "CREATE DATABASE $(PGDATABASE)"
	$(PSQL) -d $(PGDATABASE) -f Database/schema_creation.sql

seed:
	$(PSQL) -d $(PGDATABASE) -f tests/fixtures/seed_synthetic.sql

queries:
	$(PSQL) -d $(PGDATABASE) -f Database/analytical_queries.sql > /dev/null && echo "All analytical queries ran"

check:
	$(PYTHON) -m analytics_engine check

train:
	$(PYTHON) -m analytics_engine train

test:
	$(PYTHON) -m pytest -m "not postgres"

test-db: db seed
	PG_TEST_URL=$(DB_URL) $(PYTHON) -m pytest

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .
