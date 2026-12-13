FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY build.mjs tsconfig.json ./
COPY src ./src
COPY public ./public
RUN npm run build

FROM node:24-alpine
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY constants.mjs server.mjs ./
RUN chmod -R a+rX /app
ENV UI_HOST=0.0.0.0 UI_PORT=3000
USER 1001
EXPOSE 3000
CMD ["node","server.mjs"]
