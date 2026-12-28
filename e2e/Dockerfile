FROM node:22-bookworm-slim

WORKDIR /e2e
COPY package*.json .npmrc ./
RUN npm install --no-audit --no-fund \
    && npx playwright install --with-deps chromium
COPY . .
CMD ["npm", "test"]
