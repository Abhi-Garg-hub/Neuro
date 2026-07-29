# NeuroBrain: AI Creative Intelligence Platform

NeuroBrain is an AI-powered visual attention prediction and conversion rate optimization (CRO) auditing platform. By integrating computer vision feature extraction, optical character mapping, and multimodal Large Language Models, NeuroBrain allows marketing designers and growth engineers to upload creatives, predict user fixations, and receive actionable layout modifications.

---

## Technical Stack & Architecture

- **Backend**: FastAPI (Python 3.12), SQLite (Local Dev) / PostgreSQL (Docker Dev/Prod)
- **Task Queue**: Celery with Redis for asynchronous visual processing pipelines
- **Frontend**: Next.js 15 (App Router), TypeScript, Tailwind CSS, React Query v5, Recharts, Framer Motion
- **AI/CV Models**: PyTorch (MobileNetV3 backbone feature extractor), OpenCV, Tesseract OCR, Google Gemini 2.5 / 1.5 API

---

## Quick Start (Docker Development Stack)

The easiest way to boot the complete stack (Database, Cache, Backend API, Celery Worker, Frontend UI) is using Docker Compose.

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (ensure it is running)
- An internet connection (to download base Docker images and pretrained MobileNetV3 weights on first run)
- A Google Gemini API key (optional, for visual audit summaries)

### Startup Commands

#### Using Scripts (Recommended)

We have provided wrapper scripts that handle environment setup, dependency installations, and stack booting automatically. The scripts detect if Docker is running:
- **Docker Mode**: If Docker is online, they build and launch the container stack.
- **Local Fallback Mode**: If Docker is offline, they automatically install missing Python/Node dependencies, start the backend (configured to use SQLite locally and process tasks in background threads), boot the frontend, and open the default browser.

- **Windows**:
  ```cmd
  run.bat
  ```
- **macOS / Linux**:
  ```bash
  chmod +x run.sh
  ./run.sh
  ```

Once the stack boots, the scripts will automatically open your default browser to the frontend dashboard.

#### Manual Commands

If you prefer to start the services manually, execute:

1. **Copy the Environment Variables**:
   ```bash
   cp .env.example .env
   ```
   *(Optional)* Open `.env` and set your `GEMINI_API_KEY` to enable the Gemini audit summaries.

2. **Spin Up the Containers**:
   ```bash
   docker compose up --build
   ```

Once the build and startup are complete, access the services:
- **Frontend Dashboard**: [http://localhost:3000](http://localhost:3000)
- **Backend Swagger API docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Redis CLI (inside container)**: `docker exec -it neurobrain_redis redis-cli`
- **PostgreSQL CLI (inside container)**: `docker exec -it neurobrain_db psql -U postgres -d neurobrain`

---

## Local Development Startup (Without Docker)

To run the services outside containers for faster hot-reloading:

### 1. Prerequisites & Dependencies

- **Python 3.12**
- **Node.js 20+ & npm**
- **Redis Server** (running locally on port `6379`)
- **Tesseract-OCR Binary**:
  - **macOS**: `brew install tesseract`
  - **Linux**: `sudo apt-get install tesseract-ocr`
  - **Windows**: Download the installer from UB Mannheim and add the installation folder to your System PATH variables.

### 2. Backend Setup
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Or 'venv\Scripts\activate' on Windows
pip install -r requirements.txt
python run.py
```

### 3. Celery Worker Setup
Ensure Redis is running locally, then inside the virtual environment:
```bash
cd backend
celery -A app.tasks.celery_app worker --loglevel=info
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## Codebase Audit Summary

| Feature | Implementation Status | Technical Evidence | Missing Work |
| :--- | :--- | :--- | :--- |
| **Project CRUD** | **Functional MVP** | `backend/app/api/projects.py` DB schema in `models.py` | UI search, pagination, archiving, user permissions |
| **Pipeline Runner** | **Production Ready** | `backend/app/tasks/worker.py` Celery queue with fallback thread runner | WebSockets/SSE for real-time progress instead of polling |
| **Gaze Emulation** | **Mock / Heuristic** | `backend/app/services/deepgaze.py` using MobileNetV3 + Center Bias | Replace MobileNet fallback with actual DeepGaze III weights |
| **OCR Copy Extraction** | **Functional MVP** | `backend/app/services/ocr.py` using local `pytesseract` binary | Integrate Cloud Vision OCR for better rotated/styled text |
| **Design Metrics** | **Functional MVP** | `backend/app/services/metrics.py` dynamic Canny/RMS/Pearson math | Calibrate mathematical constants with human gaze datasets |
| **Gemini Audit** | **Functional MVP** | `backend/app/services/gemini.py` using PIL + Generative SDK | Update model string to `gemini-1.5-pro` (currently `gemini-2.5-pro`) |
| **Dashboard UI** | **Production Ready** | Next.js 15 app router, radar chart, opacity blending slider | Vector overlay coordinates, custom boundary boxes |

*For a detailed audit, refer to the developer report.*
