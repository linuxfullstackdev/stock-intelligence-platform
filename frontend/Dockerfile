FROM node:22-alpine

WORKDIR /app

COPY package.json /app/

RUN npm install

COPY tsconfig.json vite.config.ts index.html README.md /app/
COPY src /app/src

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
