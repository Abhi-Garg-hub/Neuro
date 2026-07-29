from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import os
import uuid
import shutil
import json
import asyncio
import redis
from typing import List, Optional
from app.database import get_db
from app import models, schemas, config
from app.tasks.worker import process_analysis_task, process_optimization_task, process_comparison_task

router = APIRouter(prefix="/analysis", tags=["Analysis"])

# Globally check Redis availability at startup
REDIS_AVAILABLE = False
try:
    r = redis.Redis.from_url(config.settings.REDIS_URL, socket_connect_timeout=1.0)
    r.ping()
    REDIS_AVAILABLE = True
    print("[API] Redis is available. Celery async tasks enabled.")
except Exception as e:
    print(f"[API] Redis is not available ({e}). Falling back to local thread execution.")
    REDIS_AVAILABLE = False

def is_celery_worker_active() -> bool:
    if not REDIS_AVAILABLE:
        return False
    try:
        from app.tasks.celery_app import celery_app
        inspector = celery_app.control.inspect(timeout=1.0)
        active_workers = inspector.active()
        if active_workers and len(active_workers) > 0:
            return True
        else:
            print("[API] No active Celery workers detected.")
    except Exception as e:
        print(f"[API] Celery worker check failed ({e}).")
    return False

@router.post("/upload", response_model=schemas.UploadResponse)
async def upload_creative(
    file: UploadFile = File(...)
):
    """
    Saves an uploaded creative image (PNG, JPG, WEBP) to the storage volume.
    Returns file path, filename, and URL endpoint.
    """
    # Validate extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".avi", ".webm"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Please upload JPG, PNG, WEBP or MP4, MOV, AVI, WEBM video."
        )

    # Create a unique filename to prevent collisions
    unique_filename = f"{uuid.uuid4()}{ext}"
    file_path = os.path.join(config.settings.UPLOAD_DIR, unique_filename)
    
    # Save file contents
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to write file to disk: {str(e)}"
        )

    # Validate file size
    file_size = os.path.getsize(file_path)
    if file_size > config.settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        os.remove(file_path)
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum {config.settings.MAX_UPLOAD_SIZE_MB}MB allowed."
        )

    # Relative URL served by StaticFiles mount
    file_url = f"/media/uploads/{unique_filename}"
    
    return {
        "filename": file.filename,
        "file_path": file_path,
        "file_url": file_url
    }
@router.post("/", response_model=schemas.AnalysisResponse, status_code=status.HTTP_201_CREATED)
def trigger_analysis(
    original_filename: str = Form(...),
    original_path: str = Form(...),
    original_url: str = Form(...),
    project_id: Optional[int] = Form(None),
    campaign_objective: Optional[str] = Form(None),
    target_platform: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Creates an analysis database entry and schedules the background pipeline.
    """
    # Verify project exists if provided
    if project_id:
        project_exists = db.query(models.Project).filter(models.Project.id == project_id).first()
        if not project_exists:
            raise HTTPException(status_code=404, detail="Parent project not found")

    # Create model object with initial progress state
    analysis = models.Analysis(
        project_id=project_id,
        status="PENDING",
        original_filename=original_filename,
        original_path=original_path,
        original_url=original_url,
        campaign_objective=campaign_objective,
        target_platform=target_platform,
        progress={"logs": ["[SYSTEM] Initializing lab environment..."], "neurobrain": {"status": "PENDING", "step": "Queuing..."}}
    )
    
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    # Trigger Celery task asynchronously if Redis is active AND a worker is online; otherwise fallback to local thread.
    def dispatch_analysis_task():
        use_celery = is_celery_worker_active()
        if use_celery:
            try:
                process_analysis_task.delay(analysis.id)
                return
            except Exception as e:
                print(f"Failed to submit task to Redis queue: {str(e)}. Attempting local fallback...")
        
        import threading
        # Ensure we are using a fresh session inside the thread
        t = threading.Thread(target=process_analysis_task, args=(analysis.id,))
        t.daemon = False
        t.start()

    dispatch_analysis_task()

    return analysis

# --- Pairwise Comparison Endpoints ---

@router.post("/compare", response_model=schemas.ComparisonResponse, status_code=status.HTTP_201_CREATED)
def trigger_comparison(
    payload: schemas.ComparisonCreate,
    db: Session = Depends(get_db)
):
    """
    Creates a comparison database entry and schedules the pairwise comparison pipeline.
    """
    if payload.project_id:
        project_exists = db.query(models.Project).filter(models.Project.id == payload.project_id).first()
        if not project_exists:
            raise HTTPException(status_code=404, detail="Parent project not found")

    comparison = models.ComparisonAnalysis(
        project_id=payload.project_id,
        status="PENDING",
        user_original_filename=payload.user_original_filename,
        user_original_path=payload.user_original_path,
        user_original_url=payload.user_original_url,
        benchmark_original_filename=payload.benchmark_original_filename,
        benchmark_original_path=payload.benchmark_original_path,
        benchmark_original_url=payload.benchmark_original_url,
        campaign_objective=payload.campaign_objective,
        target_platform=payload.target_platform,
        progress={"logs": ["Comparison queued."], "neurobrain": {"status": "PENDING", "step": "Queued..."}}
    )

    db.add(comparison)
    db.commit()
    db.refresh(comparison)

    # Dispatch Celery task
    use_celery = is_celery_worker_active()
    if use_celery:
        try:
            process_comparison_task.delay(comparison.id)
        except Exception as e:
            print(f"Failed to submit task to Redis queue: {str(e)}. Attempting fallback thread...")
            import threading
            t = threading.Thread(target=process_comparison_task, args=(comparison.id,))
            t.daemon = False
            t.start()
    else:
        import threading
        t = threading.Thread(target=process_comparison_task, args=(comparison.id,))
        t.daemon = False
        t.start()

    return comparison


@router.get("/compare", response_model=List[schemas.ComparisonResponse])
def list_comparisons(limit: int = 10, db: Session = Depends(get_db)):
    """Lists recent pairwise comparisons."""
    comparisons = db.query(models.ComparisonAnalysis).order_by(models.ComparisonAnalysis.created_at.desc()).limit(limit).all()
    return comparisons


@router.get("/compare/{id}", response_model=schemas.ComparisonResponse)
def get_comparison_results(id: int, db: Session = Depends(get_db)):
    """Retrieves pairwise comparison results."""
    comparison = db.query(models.ComparisonAnalysis).filter(models.ComparisonAnalysis.id == id).first()
    if not comparison:
        raise HTTPException(status_code=404, detail="Comparison record not found")
    return comparison


@router.get("/compare/{id}/stream")
async def stream_comparison_progress(id: int):
    """
    Streams pairwise comparison progress and logs to the client using Server-Sent Events (SSE).
    """
    async def event_generator():
        while True:
            from app.database import SessionLocal
            session = SessionLocal()
            try:
                comparison = session.query(models.ComparisonAnalysis).filter(models.ComparisonAnalysis.id == id).first()
                if not comparison:
                    yield f"data: {json.dumps({'error': 'Record not found'})}\n\n"
                    break
                
                progress_data = {
                    "status": comparison.status,
                    "progress": comparison.progress,
                    "error_message": comparison.error_message
                }
                yield f"data: {json.dumps(progress_data)}\n\n"
                
                if comparison.status in ["SUCCESS", "FAILURE"]:
                    break
            except Exception as err:
                yield f"data: {json.dumps({'error': str(err)})}\n\n"
                break
            finally:
                session.close()
                
            await asyncio.sleep(1)
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.delete("/compare/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comparison(id: int, db: Session = Depends(get_db)):
    """Deletes comparison analysis record and associated local files."""
    comparison = db.query(models.ComparisonAnalysis).filter(models.ComparisonAnalysis.id == id).first()
    if not comparison:
        raise HTTPException(status_code=404, detail="Comparison record not found")

    paths_to_delete = [
        comparison.user_original_path,
        comparison.benchmark_original_path
    ]
    
    # Heatmap files from pipeline signals
    if comparison.user_pipeline_signals:
        paths_to_delete.append(comparison.user_pipeline_signals.get("heatmap_path"))
        paths_to_delete.append(comparison.user_pipeline_signals.get("density_map_path"))
    if comparison.benchmark_pipeline_signals:
        paths_to_delete.append(comparison.benchmark_pipeline_signals.get("heatmap_path"))
        paths_to_delete.append(comparison.benchmark_pipeline_signals.get("density_map_path"))

    for path in paths_to_delete:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception as e:
                print(f"Failed to delete comparison file {path}: {str(e)}")

    db.delete(comparison)
    db.commit()
    return None


@router.get("/{id}", response_model=schemas.AnalysisResponse)
def get_analysis_results(id: int, db: Session = Depends(get_db)):
    """Retrieves status and computed results for a specific analysis."""
    analysis = db.query(models.Analysis).filter(models.Analysis.id == id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis record not found")
    return analysis

@router.get("/", response_model=List[schemas.AnalysisResponse])
def list_analyses(limit: int = 10, db: Session = Depends(get_db)):
    """Retrieves the latest creative analyses across all projects."""
    return db.query(models.Analysis).order_by(models.Analysis.created_at.desc()).limit(limit).all()


@router.get("/project/{project_id}", response_model=List[schemas.AnalysisResponse])
def get_project_analyses(project_id: int, db: Session = Depends(get_db)):
    """Retrieves all analyses associated with a specific project."""
    return db.query(models.Analysis).filter(models.Analysis.project_id == project_id).order_by(models.Analysis.created_at.desc()).all()

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(id: int, db: Session = Depends(get_db)):
    """Deletes an analysis and associated local image/heatmap storage files."""
    analysis = db.query(models.Analysis).filter(models.Analysis.id == id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis record not found")

    # Delete local files if they exist
    paths_to_delete = [analysis.original_path, analysis.heatmap_path, analysis.density_map_path]
    for path in paths_to_delete:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception as e:
                print(f"Failed to delete file {path}: {str(e)}")

    db.delete(analysis)
    db.commit()
    return None

@router.post("/{id}/optimize", response_model=schemas.AnalysisResponse)
def trigger_optimization(
    id: int,
    db: Session = Depends(get_db)
):
    """
    Triggers the creative visual optimization pipeline on an existing analysis.
    Generates 3 physical layout variants, runs NeuroBrain Saliency Engine on them, and calculates deltas.
    """
    analysis = db.query(models.Analysis).filter(models.Analysis.id == id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis record not found")
        
    if not analysis.ocr_content or not analysis.layout_metrics:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Original analysis results are required. Execute core analysis first."
        )

    # Set state back to PENDING before background task execution
    analysis.status = "PENDING"
    db.commit()
    db.refresh(analysis)

    # Dispatch to Celery queue asynchronously if Redis active; otherwise fallback to local thread.
    def dispatch_opt_task():
        use_celery = is_celery_worker_active()
        if use_celery:
            try:
                process_optimization_task.delay(analysis.id)
                return
            except Exception as e:
                print(f"Failed to submit task to Redis queue: {str(e)}. Attempting synchronous fallback thread...")
        
        import threading
        t = threading.Thread(target=process_optimization_task, args=(analysis.id,))
        t.daemon = False
        t.start()

    dispatch_opt_task()

    return analysis


@router.get("/{id}/stream")
async def stream_analysis_progress(id: int):
    """
    Streams analysis progress and logs to the client using Server-Sent Events (SSE).
    """
    async def event_generator():
        # 1. Fetch initial state from database
        from app.database import SessionLocal
        session = SessionLocal()
        try:
            analysis = session.query(models.Analysis).filter(models.Analysis.id == id).first()
            if not analysis:
                yield f"data: {json.dumps({'error': 'Record not found'})}\n\n"
                return
            
            progress_data = {
                "status": analysis.status,
                "progress": analysis.progress,
                "error_message": analysis.error_message
            }
            yield f"data: {json.dumps(progress_data)}\n\n"
            
            if analysis.status in ["SUCCESS", "FAILURE"]:
                return
        except Exception as err:
            yield f"data: {json.dumps({'error': f'DB init error: {str(err)}'})}\n\n"
            return
        finally:
            session.close()

        # 2. Redis Pub/Sub subscription loop
        if REDIS_AVAILABLE:
            try:
                r_client = redis.Redis.from_url(config.settings.REDIS_URL)
                pubsub = r_client.pubsub()
                channel_name = f"analysis:progress:{id}"
                pubsub.subscribe(channel_name)
                
                # Check status periodically to prevent hanging if worker fails silently
                while True:
                    # Non-blocking check for pubsub message
                    message = pubsub.get_message(ignore_subscribe_messages=True, timeout=0.1)
                    if message:
                        try:
                            data_str = message['data'].decode('utf-8')
                            event_data = json.loads(data_str)
                            yield f"data: {data_str}\n\n"
                            if event_data.get("status") in ["SUCCESS", "FAILURE"]:
                                break
                        except Exception:
                            pass
                    
                    # Periodic backup check of DB status
                    session = SessionLocal()
                    try:
                        analysis = session.query(models.Analysis).filter(models.Analysis.id == id).first()
                        if analysis:
                            if analysis.status in ["SUCCESS", "FAILURE"]:
                                progress_data = {
                                    "status": analysis.status,
                                    "progress": analysis.progress,
                                    "error_message": analysis.error_message
                                }
                                yield f"data: {json.dumps(progress_data)}\n\n"
                                break
                    except Exception:
                        pass
                    finally:
                        session.close()
                    
                    await asyncio.sleep(0.5)
                return
            except Exception as redis_err:
                print(f"[SSE] Redis pubsub failed, falling back to database polling: {redis_err}")

        # 3. Fallback: Database polling loop
        while True:
            session = SessionLocal()
            try:
                analysis = session.query(models.Analysis).filter(models.Analysis.id == id).first()
                if not analysis:
                    break
                
                progress_data = {
                    "status": analysis.status,
                    "progress": analysis.progress,
                    "error_message": analysis.error_message
                }
                yield f"data: {json.dumps(progress_data)}\n\n"
                
                if analysis.status in ["SUCCESS", "FAILURE"]:
                    break
            except Exception as err:
                yield f"data: {json.dumps({'error': str(err)})}\n\n"
                break
            finally:
                session.close()
                
            await asyncio.sleep(1)
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/batch", response_model=List[schemas.BatchAnalysisResponse])
async def upload_batch_creatives(
    files: List[UploadFile] = File(...),
    project_id: Optional[int] = Form(None),
    campaign_objective: Optional[str] = Form(None),
    target_platform: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Phase 2: Batch processing API for bulk creative analysis.
    """
    responses = []
    for file in files:
        if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.mp4', '.mov', '.avi', '.webm')):
            continue
            
        file_ext = os.path.splitext(file.filename)[1]
        unique_name = f"{uuid.uuid4().hex}{file_ext}"
        file_path = os.path.join(config.settings.UPLOAD_DIR, unique_name)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Validate file size
        file_size = os.path.getsize(file_path)
        if file_size > config.settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            os.remove(file_path)
            continue
            
        file_url = f"/media/uploads/{unique_name}"
        
        new_analysis = models.Analysis(
            project_id=project_id,
            status="PENDING",
            original_filename=file.filename,
            original_path=file_path,
            original_url=file_url,
            campaign_objective=campaign_objective,
            target_platform=target_platform
        )
        db.add(new_analysis)
        db.commit()
        db.refresh(new_analysis)
        
        use_celery = is_celery_worker_active()
        if use_celery:
            try:
                process_analysis_task.delay(new_analysis.id)
            except Exception as e:
                print(f"Failed to submit task to Redis queue: {str(e)}. Falling back to local thread...")
                import threading
                from app.tasks.worker import process_analysis_task as run_local
                t = threading.Thread(target=run_local, args=(new_analysis.id,))
                t.daemon = False
                t.start()
        else:
            import threading
            from app.tasks.worker import process_analysis_task as run_local
            t = threading.Thread(target=run_local, args=(new_analysis.id,))
            t.daemon = False
            t.start()
            
        responses.append({
            "analysis_id": new_analysis.id,
            "status": new_analysis.status,
            "message": f"Analysis queued for {file.filename}"
        })
        
    if not responses:
        raise HTTPException(status_code=400, detail="No valid images provided.")
        
    return responses




