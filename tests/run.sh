#!/bin/bash
# Build the image from the working tree and test it against a throwaway database.
# Usage (host with docker and the models directory): tests/run.sh
# After raising npm versions (`npm update`), run this before `docker compose up -d --build`.
set -eu
cd "$(dirname "$0")/.."
MODEL=${EMBEDDINGS_MODEL:-$(sed -n 's/^EMBEDDINGS_MODEL=//p' .env 2>/dev/null)}
N=mcp-recall-e2e
cleanup() { docker rm -f $N $N-db >/dev/null 2>&1; docker network rm $N >/dev/null 2>&1; docker rmi $N >/dev/null 2>&1; } 
trap 'cleanup || true' EXIT
docker build -q -t $N . >/dev/null
docker network create $N >/dev/null
docker run -d --name $N-db --network $N -e POSTGRES_DB=t -e POSTGRES_USER=t -e POSTGRES_PASSWORD=t \
  --tmpfs /var/lib/postgresql/data pgvector/pgvector:pg16 >/dev/null
for _ in $(seq 30); do docker exec $N-db pg_isready -U t -d t -h 127.0.0.1 >/dev/null 2>&1 && break; sleep 1; done
docker run -d --name $N --network $N -p 127.0.0.1:3999:3000 -m 3g -v "$PWD/models:/app/models:ro" \
  -e DATABASE_URL=postgresql://t:t@$N-db:5432/t -e EMBEDDINGS_MODEL="${MODEL:-multilingual-e5-large}" \
  -e MCP_API_KEY=testkey -e MCP_AUTH_PIN=4711 -e MCP_BASE_URL=http://127.0.0.1:3999 $N >/dev/null
python3 tests/e2e.py
