FROM node:20-alpine

WORKDIR /app

# Copy package descriptors first to leverage Docker layer caching
COPY package.json package-lock.json* ./

# Install packages
RUN npm install

# Copy configuration files and source code
COPY . .

# Expose port
EXPOSE 3000

# Set environment to dev
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

CMD ["npm", "run", "dev"]
