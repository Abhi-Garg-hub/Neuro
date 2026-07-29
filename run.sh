#!/bin/bash

# =====================================================================
#                NeuroBrain Stack Startup Script (Unix/Linux/macOS)
# =====================================================================

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}=====================================================================${NC}"
echo -e "${GREEN}                NeuroBrain Stack Startup Script                      ${NC}"
echo -e "${GREEN}=====================================================================${NC}"
echo

# Check if .env file exists; if not, copy from .env.example
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}[INFO] .env file not found. Creating default .env from .env.example...${NC}"
    cp .env.example .env
fi

# Detect if Docker is running
DOCKER_RUNNING=0
if command -v docker &> /dev/null && docker info &> /dev/null; then
    DOCKER_RUNNING=1
fi

# Function to open browser
open_browser() {
    sleep 3
    if command -v xdg-open &> /dev/null; then
        xdg-open http://localhost:3000
    elif command -v open &> /dev/null; then
        open http://localhost:3000
    fi
}

if [ "$DOCKER_RUNNING" -eq 1 ]; then
    echo -e "${GREEN}[INFO] Docker daemon detected. Starting stack in Docker mode...${NC}"
    open_browser &
    if docker compose version &> /dev/null; then
        docker compose up --build
    else
        docker-compose up --build
    fi
else
    echo -e "${YELLOW}[WARNING] Docker is not running or not installed.${NC}"
    echo -e "${GREEN}[INFO] Switching to Local Host mode (no Docker needed)...${NC}"
    echo
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}[ERROR] Python3 is not installed or not in PATH.${NC}"
        exit 1
    fi

    # Check Node/NPM
    if ! command -v npm &> /dev/null; then
        echo -e "${RED}[ERROR] Node.js/NPM is not installed or not in PATH.${NC}"
        exit 1
    fi

    # Create venv
    if [ ! -d "venv" ]; then
        echo -e "${GREEN}[INFO] Creating Python virtual environment...${NC}"
        python3 -m venv venv
    fi

    # Install requirements
    echo -e "${GREEN}[INFO] Verifying Python package dependencies...${NC}"
    ./venv/bin/pip install -r backend/requirements.txt

    # Install frontend dependencies
    if [ ! -d "frontend/node_modules" ]; then
        echo -e "${GREEN}[INFO] Installing frontend node packages (this may take a minute)...${NC}"
        cd frontend && npm install && cd ..
    fi

    # Start Backend in background
    # Load GEMINI_API_KEY from .env if present
    if [ -f .env ]; then
        export $(grep -v '^#' .env | xargs)
    fi
    export DATABASE_URL="sqlite:///test_neurobrain.db"
    ./venv/bin/python backend/run.py &
    BACKEND_PID=$!

    # Start Frontend in background
    echo -e "${GREEN}[INFO] Starting Next.js Frontend server...${NC}"
    cd frontend
    export PORT=3000
    npm run dev &
    FRONTEND_PID=$!
    cd ..

    # Open browser
    echo -e "${GREEN}[INFO] Opening dashboard in browser: http://localhost:3000${NC}"
    open_browser &

    echo -e "${GREEN}=====================================================================${NC}"
    echo -e "${GREEN} NeuroBrain Stack is running!${NC}"
    echo -e "${GREEN} Press Ctrl+C to stop the servers.${NC}"
    echo -e "${GREEN}=====================================================================${NC}"
    
    # Handle shutdown gracefully
    cleanup() {
        echo -e "\n${YELLOW}[INFO] Shutting down local servers...${NC}"
        kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
        exit
    }
    trap cleanup INT TERM

    # Keep script alive
    wait
fi
