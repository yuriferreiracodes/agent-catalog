FROM node:22-alpine

WORKDIR /app
# run as the image's non-root "node" user; it must own /app so Vite can write its cache
RUN chown node:node /app
USER node

COPY --chown=node:node package.json package-lock.json ./
RUN npm ci

COPY --chown=node:node . .
EXPOSE 5173

HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=5 \
  CMD wget -qO- http://localhost:5173/ >/dev/null || exit 1

CMD ["npm", "run", "dev"]
