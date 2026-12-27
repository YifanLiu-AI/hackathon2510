.PHONY: sync lint format test check run doctor practice preview smoke docker-build docker-run release-bundle

UV_TEST = uv run --no-project --python 3.11 --with pytest==8.4.2 --with Flask==3.1.2 --with Flask-SocketIO==5.5.1 --with Flask-Cors==6.0.1

sync:
	uv sync --locked --python 3.11

lint:
	uvx ruff@0.17.8 check app.py src tests scripts

format:
	uvx ruff@0.17.8 format app.py src tests scripts

test:
	$(UV_TEST) python -B -m pytest -p no:cacheprovider -q
	node --test tests/practice.test.cjs

check: lint test
	python3 -B scripts/build_practice.py --check
	node scripts/preview.cjs --check

smoke:
	python3 -B scripts/test.py

practice:
	python3 -B scripts/build_practice.py

preview:
	node scripts/preview.cjs

run:
	uv run --locked --python 3.11 python app.py

doctor:
	python3 -B app.py doctor

docker-build:
	docker build -t waytoagi-gesture:latest .

docker-run:
	docker compose up --build

release-bundle:
	python3 -B scripts/release_bundle.py
