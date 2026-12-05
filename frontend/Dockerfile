FROM node:24-alpine AS builder
WORKDIR /srv
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build && npm prune --omit=dev
FROM node:24-alpine
WORKDIR /srv
COPY --from=builder /srv/.next .next
COPY --from=builder /srv/node_modules node_modules
COPY package.json .
USER node
CMD ["npm","start"]
