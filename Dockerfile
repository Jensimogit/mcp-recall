FROM node:22-slim

WORKDIR /app

# Current Debian security fixes (the base image lags behind)
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Install dependencies first (cache layer); npm itself is not needed at runtime
# and brings its own vulnerable packages
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-fund --no-audit \
 && rm -rf /usr/local/lib/node_modules /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack /root/.npm

# Models are mounted via Docker volume — not baked into image
# Mount point: /app/models/

# Copy source, migrations, and scripts
COPY src/ src/
COPY migrations/ migrations/
COPY scripts/ scripts/

EXPOSE 3000

CMD ["node", "src/index.js"]
