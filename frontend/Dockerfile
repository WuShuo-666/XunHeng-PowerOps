FROM node:24-alpine AS build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --ignore-scripts --no-audit --no-fund --prefer-offline --maxsockets=3 --fetch-retries=3
COPY frontend/ ./
RUN npm run build
FROM nginx:1.28-alpine
COPY --from=build /frontend/dist /usr/share/nginx/html
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
