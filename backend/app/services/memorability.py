import os
import numpy as np
from PIL import Image

HAS_TORCH = None

def check_torch_availability(log_callback=None):
    global HAS_TORCH
    if HAS_TORCH is not None:
        return HAS_TORCH
    
    # Check if we should force heuristic bypass (useful for testing on systems with broken CUDA dlls)
    if os.environ.get("NEUROBRAIN_BYPASS_TORCH") == "1":
        HAS_TORCH = False
        return False
        
    try:
        if os.name == 'nt':
            import site
            # Try to add DLL directory for virtual environment
            venv_path = os.environ.get("VIRTUAL_ENV", "")
            if venv_path:
                torch_lib = os.path.join(venv_path, "Lib", "site-packages", "torch", "lib")
                if os.path.exists(torch_lib):
                    os.add_dll_directory(torch_lib)
            else:
                for sp in site.getsitepackages():
                    torch_lib = os.path.join(sp, "torch", "lib")
                    if os.path.exists(torch_lib):
                        os.add_dll_directory(torch_lib)
        import torch
        from resmem import ResMem
        HAS_TORCH = True
    except Exception as e:
        HAS_TORCH = False
        msg = f"[ResMem] Warning: PyTorch/ResMem could not be imported: {e}. ResMem local model will be disabled."
        print(msg)
        if log_callback: log_callback(msg)
    except BaseException as e:
        HAS_TORCH = False
        msg = f"[ResMem] Warning: Fatal error importing torch/resmem: {e}."
        print(msg)
        if log_callback: log_callback(msg)
    return HAS_TORCH


# --- STRICT OFFLINE ENFORCEMENT ---
# (Environment variables are managed by main.py startup authority)

_model_instance = None
_mem_disabled = False

def download_resmem_weights(log_callback=None):
    """
    Temporarily disables offline mode to download/cache ResMem weights,
    then re-enables offline mode.
    """
    msg = "[ResMem] Checking/downloading ResMem model weights..."
    print(msg)
    if log_callback: log_callback(msg)
    
    orig_hf = os.environ.get("HF_HUB_OFFLINE")
    orig_trans = os.environ.get("TRANSFORMERS_OFFLINE")
    
    os.environ["HF_HUB_OFFLINE"] = "0"
    os.environ["TRANSFORMERS_OFFLINE"] = "0"
    
    try:
        from resmem import ResMem as Loader
        model = Loader(pretrained=True)
        msg = "[ResMem] Weights successfully checked/cached."
        print(msg)
        if log_callback: log_callback(msg)
    except Exception as e:
        msg = f"[ResMem] Failed to download weights: {e}"
        print(msg)
        if log_callback: log_callback(msg)
    finally:
        if orig_hf is not None:
            os.environ["HF_HUB_OFFLINE"] = orig_hf
        else:
            os.environ.pop("HF_HUB_OFFLINE", None)
            
        if orig_trans is not None:
            os.environ["TRANSFORMERS_OFFLINE"] = orig_trans
        else:
            os.environ.pop("TRANSFORMERS_OFFLINE", None)

def get_resmem_model(log_callback=None):
    global _model_instance, _mem_disabled
    if _mem_disabled or not check_torch_availability(log_callback):
        return None
        
    # First-run check: verify if resmem weights file model.pt exists and is valid (not a Git LFS pointer)
    try:
        import resmem
        from pathlib import Path
        model_pt_path = Path(resmem.__file__).parent / "model.pt"
        if not model_pt_path.exists() or model_pt_path.stat().st_size < 1024:
            msg = "[ResMem] Weights file missing or Git LFS pointer detected. Attempting to download..."
            print(msg)
            if log_callback: log_callback(msg)
            download_resmem_weights(log_callback)
    except Exception as e:
        print(f"[ResMem] Weights file pre-check failed: {e}")
        
    if _model_instance is None:
        try:
            msg = "[ResMem] Initializing Memorability model (STRICT LOCAL MODE)..."
            print(msg)
            if log_callback: log_callback(msg)
            from resmem import ResMem
            _model_instance = ResMem(pretrained=True)
            _model_instance.eval()
            msg = "[ResMem] Model loaded successfully from cache."
            print(msg)
            if log_callback: log_callback(msg)
        except Exception as e:
            msg = f"[ResMem] Offline model load failed: {e}. Attempting weights download..."
            print(msg)
            if log_callback: log_callback(msg)
            download_resmem_weights(log_callback)
            try:
                from resmem import ResMem
                _model_instance = ResMem(pretrained=True)
                _model_instance.eval()
                msg = "[ResMem] Model loaded successfully after weights check."
                print(msg)
                if log_callback: log_callback(msg)
            except Exception as retry_e:
                msg = f"[ResMem] Model check failed: {retry_e}. Using deterministic heuristic fallback."
                print(msg)
                if log_callback: log_callback(msg)
                _mem_disabled = True
                return None
    return _model_instance

def compute_memorability_heuristic(image_path: str) -> float:
    """
    Heuristic-based memorability score approximation based on:
    - Edge density (visual complexity)
    - Face detection (social resonance)
    - Saturation (vividness)
    """
    import cv2
    img = cv2.imread(image_path)
    if img is None:
        return 0.5
        
    h, w, _ = img.shape
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # 1. Edge density
    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.count_nonzero(edges) / (w * h) if (w * h) > 0 else 0
    edge_score = min(edge_density / 0.12, 1.0)
    
    # 2. Face detection using Haar Cascade
    has_faces = False
    try:
        cascade_path = os.path.join(cv2.data.haarcascades, 'haarcascade_frontalface_default.xml')
        if os.path.exists(cascade_path):
            face_cascade = cv2.CascadeClassifier(cascade_path)
            faces = face_cascade.detectMultiScale(gray, 1.3, 5)
            if len(faces) > 0:
                has_faces = True
    except Exception as e:
        print(f"[ResMem Heuristic] Face detection failed: {e}")
        
    # 3. Saturation (vividness)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    sat_mean = np.mean(hsv[:, :, 1]) / 255.0
    
    # Combine scores
    heuristic_score = 0.4 * edge_score + 0.3 * sat_mean + (0.25 if has_faces else 0.0)
    # Clamp and center
    final_score = min(max(heuristic_score, 0.2), 0.85)
    return round(final_score, 4)

def predict_memorability(image_path: str, log_callback=None) -> float:
    """Returns memorability score between 0.0 and 1.0."""
    try:
        model = get_resmem_model(log_callback)
        
        if model is None or not check_torch_availability(log_callback):
            if log_callback: log_callback("[ResMem] Local model unavailable. Using deterministic heuristic fallback...")
            heuristic_score = compute_memorability_heuristic(image_path)
            if log_callback: log_callback(f"[ResMem] Heuristic computed: {heuristic_score}")
            return heuristic_score
            
        if log_callback: log_callback("[ResMem] Running local inference...")
        import torch
        img = Image.open(image_path).convert('RGB')
        img = img.resize((227, 227))
        img_array = np.array(img).transpose(2, 0, 1).astype(np.float32) / 255.0
        img_tensor = torch.tensor(img_array).unsqueeze(0)
        with torch.no_grad():
            score = model(img_tensor).item()
        
        final_score = round(max(0.0, min(1.0, score)), 4)
        if log_callback: log_callback(f"[ResMem] Inference complete: {final_score}")
        return final_score
    except Exception as e:
        msg = f"[ResMem] Memorability prediction failed: {e}. Falling back to heuristic."
        print(msg)
        if log_callback: log_callback(msg)
        try:
            return compute_memorability_heuristic(image_path)
        except:
            return 0.5
