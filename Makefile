.PHONY: up down build logs ps stats tools scale-worker clean

up:
	docker compose up --build

down:
	docker compose down

build:
	docker compose build --no-cache

logs:
	docker compose logs -f

ps:
	docker compose ps

stats:
	docker stats

tools:
	docker compose --profile tools up -d adminer

scale-worker:
	docker compose up -d --scale worker=3

clean:
	docker compose down -v --rmi local
