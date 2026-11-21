.PHONY: install db-up db-down demo test integration quality docs clean
install:
	python -m pip install -e '.[dbt,test]'
db-up:
	docker compose up -d postgres
db-down:
	docker compose down
demo:
	cloudscale generate
	cloudscale run
	cloudscale report --tenant north_store
test:
	pytest -m 'not integration' -q
integration:
	CLOUDSCALE_INTEGRATION_DISPOSABLE=yes RUN_INTEGRATION=1 pytest -m integration -s
quality:
	cloudscale validate
docs:
	python -m dbt docs generate --project-dir dbt --profiles-dir dbt
