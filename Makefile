.PHONY: help up down logs build migrate revision seed reset psql shell test backup restore

help:  
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

up:  # build + start the stack 
	docker compose up -d --build

down:  # stop the stack 
	docker compose down

reset:  # stop the stack AND wipe the database 
	docker compose down -v && docker compose up -d --build

logs:  # follow the app container logs
	docker compose logs -f app

build:  # rebuild the app image
	docker compose build

migrate:  # apply migrations
	docker compose exec app alembic upgrade head

revision:  # autogenerate a migration
	docker compose exec app alembic revision --autogenerate -m "$(m)"

seed:  # (re)run the seed script
	docker compose exec app python -m app.seed

psql:  # open a psql shell on the database
	docker compose exec db psql -U postgres -d plataforma

shell:  # open a bash shell in the app container
	docker compose exec app bash

test:  # run the backend test suite 
	docker compose run --rm --entrypoint pytest app -q

backup:  # take an immediate one-off DB dump 
	docker compose run --rm -e RUN_ONCE=1 backup

restore:  # restore a dump 
	@test -n "$(f)" || { echo "usage: make restore f=backups/<dump>.sql.gz"; exit 1; }
	docker compose exec -T db sh -c 'gunzip -c | psql -U $(or $(POSTGRES_USER),postgres) -d $(or $(POSTGRES_DB),plataforma)' < $(f)
