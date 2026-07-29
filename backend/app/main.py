import os

# --- STRICT OFFLINE MODE FOR LOCAL MODELS ---
# Prevent HuggingFace and Transformers from attempting network calls during startup/loading
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, Base
from app.api import projects, analysis

# Automatically initialize database tables on startup (simple SQLite/Postgres auto-migration)
try:
    Base.metadata.create_all(bind=engine)
except Exception as e:
    print(f"[Database] Table creation failed: {e}")

# Dynamically add any missing columns from models to existing tables if missing
try:
    from sqlalchemy import inspect, text
    from app import models
    
    inspector = inspect(engine)
    for model in [models.Project, models.Analysis, models.ComparisonAnalysis]:
        table_name = model.__tablename__
        if inspector.has_table(table_name):
            existing_cols = {col['name'] for col in inspector.get_columns(table_name)}
            with engine.begin() as conn:
                for column in model.__table__.columns:
                    if column.name not in existing_cols:
                        type_str = str(column.type.compile(dialect=engine.dialect))
                        alter_query = f"ALTER TABLE {table_name} ADD COLUMN {column.name} {type_str};"
                        try:
                            conn.execute(text(alter_query))
                            print(f"[Database] Added column {table_name}.{column.name} ({type_str})")
                        except Exception as alter_err:
                            print(f"[Database] Failed to alter table {table_name} for column {column.name}: {alter_err}")
    print("[Database] v3/v4 columns verified/added successfully.")
except Exception as e:
    print(f"[Database] Dynamic column migration check failed: {e}")

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # We use a thread to preload heavy models to avoid blocking the event loop
    import threading
    import gc
    import time
    
    def preload_models():
        t_all_start = time.time()
        print("[Startup] === Background Model Preloading Started ===")
        
        try:
            from app.services.saliency import get_saliency_model
            t_sub = time.time()
            print("[Startup] [1/4] Preloading NeuroBrain Saliency Engine model...")
            get_saliency_model()
            print(f"[Startup] -> Saliency Engine preloaded in {time.time()-t_sub:.2f}s.")
        except Exception as e:
            print(f"[Startup] -> Failed to preload Saliency Engine model: {e}")

        gc.collect() # Free memory before next heavy model

        try:
            from app.services.ocr import get_ocr_model
            t_sub = time.time()
            print("[Startup] [2/4] Preloading PaddleOCR model...")
            get_ocr_model()
            print(f"[Startup] -> PaddleOCR preloaded in {time.time()-t_sub:.2f}s.")
        except Exception as e:
            print(f"[Startup] -> Failed to preload PaddleOCR model: {e}")

        gc.collect()

        try:
            from app.services.memorability import get_resmem_model
            t_sub = time.time()
            print("[Startup] [3/4] Preloading ResMem model...")
            get_resmem_model()
            print(f"[Startup] -> ResMem model preloaded in {time.time()-t_sub:.2f}s.")
        except Exception as e:
            print(f"[Startup] -> Failed to preload ResMem model: {e}")

        print(f"[Startup] === Preloading Complete. Total Time: {time.time()-t_all_start:.2f}s ===")
        gc.collect()

    # Start preloading in background
    threading.Thread(target=preload_models, daemon=True).start()
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI Creative Intelligence Platform backend containing DeepGaze heatmaps, OCR parsing, and Gemini visual auditing.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Policy configuration (Allows frontend to interact with API)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Verify local directories exist before mounting static folder
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.HEATMAP_DIR, exist_ok=True)

# Mount the media folder to expose uploads and generated heatmaps statically
# This makes them accessible via: http://localhost:8000/media/uploads/...
# We derive MEDIA_DIR explicitly (parent directory of UPLOAD_DIR) (Issue 21)
MEDIA_DIR = os.path.dirname(os.path.abspath(settings.UPLOAD_DIR))
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

# Register API Routers
app.include_router(projects.router, prefix=settings.API_V1_STR)
app.include_router(analysis.router, prefix=settings.API_V1_STR)

@app.get("/")
def read_root():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "api_version": "v1"
    }
