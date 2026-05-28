FROM node:20-alpine

WORKDIR /app

# Install dependencies before copying source (layer cache optimisation)
COPY package*.json ./
RUN npm install

# Copy application source
COPY . .

EXPOSE 5173

# Vite must bind to 0.0.0.0 to be reachable from the Docker host
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
