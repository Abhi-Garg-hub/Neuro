import os
import cv2
import numpy as np
import urllib.request
from typing import Tuple

_session_instance = None

def ensure_u2netp_model(log_callback=None) -> str:
    """Returns local path for u2netp ONNX model, downloading if not present."""
    local_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "models")
    os.makedirs(local_dir, exist_ok=True)
    model_path = os.path.join(local_dir, "u2netp.onnx")
    if not os.path.exists(model_path):
        msg = "[Saliency] Downloading lightweight u2netp ONNX model (~4.6MB)..."
        print(msg)
        if log_callback: log_callback(msg)
        url = "https://huggingface.co/facefusion/models-3.5.0/resolve/main/u2netp.onnx"
        try:
            # We use urllib to download the file directly without requiring external packages
            urllib.request.urlretrieve(url, model_path)
            msg = "[Saliency] Download complete."
            print(msg)
            if log_callback: log_callback(msg)
        except Exception as e:
            msg = f"[Saliency] Failed to download model: {e}"
            print(msg)
            if log_callback: log_callback(msg)
            if os.path.exists(model_path):
                try:
                    os.remove(model_path)
                except:
                    pass
            return None
    return model_path

def get_saliency_model(log_callback=None):
    """Lazily instantiates and returns the ONNX Runtime inference session."""
    global _session_instance
    if _session_instance is None:
        try:
            msg = "[Saliency] Initializing ONNX saliency model (u2netp.onnx)..."
            print(msg)
            if log_callback: log_callback(msg)
            
            model_path = ensure_u2netp_model(log_callback)
            if not model_path:
                raise RuntimeError("u2netp.onnx model could not be downloaded/found.")
                
            import onnxruntime as ort
            _session_instance = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])
            
            msg = "[Saliency] ONNX model loaded successfully."
            print(msg)
            if log_callback: log_callback(msg)
        except Exception as e:
            msg = f"[Saliency] Failed to load ONNX model: {str(e)}"
            print(msg)
            if log_callback: log_callback(msg)
            _session_instance = None
    return _session_instance

def compute_attention_maps(image_path: str, output_heatmap_path: str, output_density_path: str, log_callback=None) -> Tuple[str, str]:
    """
    Runs visual attention prediction on the input image using a lightweight ONNX model.
    Saves:
       1. Grayscale attention fixation map.
       2. Colored JET opacity-blended overlay heatmap.
    """
    try:
        # Load image via OpenCV
        img_cv = cv2.imread(image_path)
        if img_cv is None:
            raise ValueError(f"Could not read image at path: {image_path}")
            
        h, w, _ = img_cv.shape
        
        # Instantiate ONNX session
        session = get_saliency_model(log_callback)
        if session is None:
            raise RuntimeError("Saliency ONNX model unavailable.")

        msg = "[Saliency] Running ONNX inference (<1s)..."
        print(msg)
        if log_callback: log_callback(msg)
        
        # 1. Resize to 320x320 for U2Netp
        img_resized = cv2.resize(img_cv, (320, 320), interpolation=cv2.INTER_LINEAR)
        # Convert BGR to RGB
        img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)
        # Convert to float32 and normalize
        img_data = img_rgb.astype(np.float32) / 255.0
        
        # Standard normalization:
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        img_data = (img_data - mean) / std
        
        # Transpose to (C, H, W) and expand batch dim
        img_data = img_data.transpose((2, 0, 1))
        img_data = np.expand_dims(img_data, axis=0) # shape: (1, 3, 320, 320)
        
        # Run model
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: img_data})
        
        # First output is the primary saliency map
        d1 = outputs[0][0, 0, :, :]
        
        # Min-max scale
        d1 = (d1 - d1.min()) / (d1.max() - d1.min() + 1e-8)
        
        # Resize back to original H, W
        density_map = cv2.resize(d1, (w, h), interpolation=cv2.INTER_LINEAR)
        density_map = (density_map - density_map.min()) / (density_map.max() - density_map.min() + 1e-8)
        
        # Apply Gaussian smoothing (eye fixation simulation)
        blur_ksize = int(max(w, h) * 0.04)
        if blur_ksize % 2 == 0:
            blur_ksize += 1
        density_map = cv2.GaussianBlur(density_map, (blur_ksize, blur_ksize), 0)
        density_map = (density_map - density_map.min()) / (density_map.max() - density_map.min() + 1e-8)
        
        # Scale to uint8 grayscale range
        density_uint8 = (density_map * 255).astype(np.uint8)

        # Generate colored heatmap overlay
        heatmap_color = cv2.applyColorMap(density_uint8, cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(img_cv, 0.5, heatmap_color, 0.5, 0)

        # Save outputs
        cv2.imwrite(output_density_path, density_uint8)
        cv2.imwrite(output_heatmap_path, overlay)
        
        msg = f"[Saliency] Inference succeeded. Heatmaps written to: {output_heatmap_path}"
        print(msg)
        if log_callback: log_callback(msg)
        return output_heatmap_path, output_density_path

    except Exception as e:
        msg = f"[Saliency] ONNX inference failed: {str(e)}. Falling back to OpenCV fine-grained static saliency..."
        print(msg)
        if log_callback: log_callback(msg)
        try:
            # Load image
            img_cv = cv2.imread(image_path)
            h, w, _ = img_cv.shape
            
            saliency = cv2.saliency.StaticSaliencyFineGrained_create()
            success, saliency_map = saliency.computeSaliency(img_cv)
            
            saliency_map = (saliency_map - saliency_map.min()) / (saliency_map.max() - saliency_map.min() + 1e-8)
            
            # Simple fallback center bias prior
            x = np.linspace(-2, 2, w)
            y = np.linspace(-2, 2, h)
            x_grid, y_grid = np.meshgrid(x, y)
            z = np.exp(-0.5 * (x_grid**2 + y_grid**2))
            center_bias = (z - z.min()) / (z.max() - z.min() + 1e-8)
            
            combined_saliency = (saliency_map * 0.7) + (center_bias * 0.3)
            
            blur_ksize = int(max(w, h) * 0.04) | 1
            density_map = cv2.GaussianBlur(combined_saliency, (blur_ksize, blur_ksize), 0)
            density_map = (density_map - density_map.min()) / (density_map.max() - density_map.min() + 1e-8)
            density_uint8 = (density_map * 255).astype(np.uint8)
            
            heatmap_color = cv2.applyColorMap(density_uint8, cv2.COLORMAP_JET)
            overlay = cv2.addWeighted(img_cv, 0.5, heatmap_color, 0.5, 0)
            
            cv2.imwrite(output_density_path, density_uint8)
            cv2.imwrite(output_heatmap_path, overlay)
            return output_heatmap_path, output_density_path
        except Exception as fallback_err:
            raise RuntimeError(f"Fallback OpenCV saliency also failed: {str(fallback_err)}")
