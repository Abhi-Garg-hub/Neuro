import os
import json
import base64
import requests
import google.generativeai as genai
from PIL import Image
from typing import Dict, Any, List

def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def get_mime_type(image_path: str) -> str:
    ext = os.path.splitext(image_path)[1].lower()
    if ext in ['.png']:
        return 'image/png'
    elif ext in ['.webp']:
        return 'image/webp'
    return 'image/jpeg'

import time
import hashlib
import redis
from app.config import settings

STATE_FILE_PATH = os.path.join(os.path.dirname(__file__), "vlm_state.json")

def _get_redis_client():
    try:
        r = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1.0)
        r.ping()
        return r
    except Exception:
        return None

def _get_key_hash(api_key: str) -> str:
    return hashlib.md5(api_key.encode('utf-8')).hexdigest()

def _load_vlm_state() -> dict:
    """Load VLM state (current key index and exhausted keys) from Redis or local file."""
    state = {"current_index": 0, "exhausted_keys": {}}
    
    # 1. Try Redis first
    r = _get_redis_client()
    if r:
        try:
            curr_idx = r.get("vlm_current_index")
            if curr_idx is not None:
                state["current_index"] = int(curr_idx)
            
            exh_keys = r.hgetall("vlm_exhausted_keys")
            if exh_keys:
                for k, v in exh_keys.items():
                    state["exhausted_keys"][k.decode('utf-8')] = float(v.decode('utf-8'))
            return state
        except Exception as e:
            print(f"[VLM] Redis state load failed: {e}")
            
    # 2. Fall back to local file
    if os.path.exists(STATE_FILE_PATH):
        try:
            with open(STATE_FILE_PATH, "r") as f:
                data = json.load(f)
                state["current_index"] = data.get("current_index", 0)
                state["exhausted_keys"] = data.get("exhausted_keys", {})
        except Exception as e:
            print(f"[VLM] Local state file load failed: {e}")
            
    return state

def _save_vlm_state(state: dict):
    """Save VLM state to Redis and local file."""
    # 1. Try Redis
    r = _get_redis_client()
    if r:
        try:
            r.set("vlm_current_index", state["current_index"])
            r.delete("vlm_exhausted_keys")
            if state["exhausted_keys"]:
                r.hset("vlm_exhausted_keys", mapping={k: str(v) for k, v in state["exhausted_keys"].items()})
        except Exception as e:
            print(f"[VLM] Redis state save failed: {e}")
            
    # 2. Always write to local file as backup/primary
    try:
        with open(STATE_FILE_PATH, "w") as f:
            json.dump(state, f, indent=2)
    except Exception as e:
        print(f"[VLM] Local state file save failed: {e}")

def call_vlm(prompt: str, image_paths: List[str] = None, json_schema: Dict[str, Any] = None, model_name: str = "gemini-2.5-flash-lite", log_callback=None, temperature: float = 0.1, top_p: float = 0.9, timeout: int = 60) -> Dict[str, Any]:
    """
    Abstractions for calling a VLM API. Supports GEMINI_API_KEY and OPENROUTER_API_KEY.
    Defaults to Gemini if both are present.
    Returns parsed JSON.
    
    Args:
        temperature: Temperature for generation (0.0-1.0). Default 0.1 for deterministic output.
        top_p: Top-p sampling parameter. Default 0.9.
        timeout: Request timeout in seconds. Default 60.
    """
    gemini_key = os.getenv("GEMINI_API_KEY") or settings.GEMINI_API_KEY
    openrouter_key = os.getenv("OPENROUTER_API_KEY")

    # Collect backup keys
    backup_keys_str = os.getenv("GEMINI_BACKUP_KEYS") or settings.GEMINI_BACKUP_KEYS
    backup_keys = []
    if backup_keys_str:
        for k in backup_keys_str.split(","):
            k_strip = k.strip()
            # Validate key format: must be at least 20 chars, and start with AIza or AQ (OAuth tokens, etc.)
            if k_strip and len(k_strip) >= 20 and (k_strip.startswith("AIza") or k_strip.startswith("AQ")):
                backup_keys.append(k_strip)
    
    # Create a priority list of unique keys to try
    seen_keys = set()
    all_gemini_keys = []
    
    # Add primary key first
    if gemini_key and len(gemini_key) >= 20 and (gemini_key.startswith("AIza") or gemini_key.startswith("AQ")) and gemini_key not in seen_keys:
        all_gemini_keys.append(gemini_key)
        seen_keys.add(gemini_key)
        
    # Add backup keys
    for k in backup_keys:
        if k and k not in seen_keys:
            all_gemini_keys.append(k)
            seen_keys.add(k)

    # 1. Load VLM State
    state = _load_vlm_state()
    current_time = time.time()

    # 2. Prune expired exhausted keys
    exhausted_keys_map = state.get("exhausted_keys", {})
    active_exhausted_keys = {}
    for khash, expire_time in list(exhausted_keys_map.items()):
        if expire_time > current_time:
            active_exhausted_keys[khash] = expire_time

    # Save pruned state if changed
    if len(active_exhausted_keys) != len(exhausted_keys_map):
        state["exhausted_keys"] = active_exhausted_keys
        _save_vlm_state(state)

    # 3. Apply rolling index offset to get cycled key list
    offset = state.get("current_index", 0)
    num_keys = len(all_gemini_keys)
    if num_keys > 0:
        offset = offset % num_keys
    else:
        offset = 0

    cycled_keys_with_indices = []
    if all_gemini_keys:
        for idx in range(num_keys):
            actual_idx = (offset + idx) % num_keys
            cycled_keys_with_indices.append((actual_idx, all_gemini_keys[actual_idx]))

    # 4. Filter out keys that are currently exhausted
    active_gemini_keys_with_indices = []
    for idx, key in cycled_keys_with_indices:
        khash = _get_key_hash(key)
        if khash not in active_exhausted_keys:
            active_gemini_keys_with_indices.append((idx, key))

    if not active_gemini_keys_with_indices and cycled_keys_with_indices:
        # If all keys are exhausted, fallback to trying them all (in cycled order)
        active_gemini_keys_with_indices = cycled_keys_with_indices

    if not active_gemini_keys_with_indices and not openrouter_key:
        msg = "[VLM] No active API keys found. Returning error."
        print(msg)
        if log_callback: log_callback(msg)
        return {"error": "No API keys configured or all keys exhausted."}

    # Map legacy/unsupported 2.0 models to 2.5 equivalents
    if model_name == "gemini-2.0-flash-lite":
        model_name = "gemini-2.5-flash-lite"
    elif model_name == "gemini-2.0-flash":
        model_name = "gemini-2.5-flash"

    # Attempt Gemini keys with fallback
    last_error = None
    fallback_models = list(dict.fromkeys([model_name, "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]))
    
    MAX_TOTAL_ATTEMPTS = 6
    attempts = 0
    
    for idx, key in active_gemini_keys_with_indices:
        for m_name in fallback_models:
            if attempts >= MAX_TOTAL_ATTEMPTS:
                msg = f"[VLM] Reached MAX_TOTAL_ATTEMPTS ({MAX_TOTAL_ATTEMPTS}). Aborting Gemini fallback."
                print(msg)
                if log_callback: log_callback(msg)
                break
            attempts += 1
            try:
                msg = f"[VLM] Attempting Gemini with key {idx+1}/{num_keys} and model {m_name}..."
                print(msg)
                if log_callback: log_callback(msg)
                result = _call_gemini(key, prompt, image_paths, json_schema, m_name, temperature, top_p, timeout)
                
                if isinstance(result, dict) and "error" in result:
                    err_msg = str(result["error"])
                    last_error = result
                    if "404" in err_msg:
                        msg = f"  -> Model {m_name} not found. Trying next model..."
                        print(msg)
                        if log_callback: log_callback(msg)
                        time.sleep(1)
                        continue
                    if "429" in err_msg or "quota" in err_msg.lower() or "limit" in err_msg.lower():
                        # Determine retry delay from error message, or default to 60s
                        import re
                        retry_seconds = 60.0
                        match = re.search(r"Please retry in (\d+(?:\.\d+)?)s", err_msg)
                        if match:
                            try:
                                retry_seconds = float(match.group(1)) + 2.0
                            except ValueError:
                                pass
                        elif "generaterequestsperday" in err_msg.lower() or "daily" in err_msg.lower():
                            retry_seconds = 3600.0 * 12  # Block key for 12 hours for daily limits
                        elif "minute" in err_msg.lower() or "min" in err_msg.lower():
                            retry_seconds = 60.0

                        # Mark this key as exhausted
                        khash = _get_key_hash(key)
                        state["exhausted_keys"][khash] = time.time() + retry_seconds
                        _save_vlm_state(state)

                        msg = f"  -> Key {idx+1} hit quota on {m_name}. Marking as exhausted for {retry_seconds}s and trying next model/key..."
                        print(msg)
                        if log_callback: log_callback(msg)
                        time.sleep(1)
                        continue
                    if "401" in err_msg or "403" in err_msg or "auth" in err_msg.lower() or "api key not valid" in err_msg.lower() or "invalid api key" in err_msg.lower():
                        # Permanent authentication failure for key
                        khash = _get_key_hash(key)
                        state["exhausted_keys"][khash] = time.time() + 3600.0 * 24  # Block for 24 hours
                        _save_vlm_state(state)
                        
                        msg = f"  -> Key {idx+1} authentication failed. Disabling for 24h and trying next key..."
                        print(msg)
                        if log_callback: log_callback(msg)
                        time.sleep(1)
                        break # Break inner loop to try next key
                    
                    # Any other error, continue to next model/key
                    msg = f"  -> Key {idx+1} failed on {m_name}: {err_msg}. Trying next..."
                    print(msg)
                    if log_callback: log_callback(msg)
                    time.sleep(1)
                    continue
                
                # Success: update current_index to this working key
                state["current_index"] = idx
                _save_vlm_state(state)
                
                if log_callback: log_callback(f"[VLM] Success with {m_name}")
                return result
            except Exception as e:
                msg = f"[VLM] Unexpected exception with key {idx+1} and model {m_name}: {e}"
                print(msg)
                if log_callback: log_callback(msg)
                last_error = {"error": str(e)}
                time.sleep(1)
                continue

    # If all Gemini keys/models fail and OpenRouter is available, try OpenRouter
    if openrouter_key:
        msg = "[VLM] All Gemini keys failed. Falling back to OpenRouter..."
        print(msg)
        if log_callback: log_callback(msg)
        return _call_openrouter(openrouter_key, prompt, image_paths, json_schema, model_name, temperature, top_p, timeout)
    
    return last_error or {"error": "All VLM providers and keys failed."}

def _call_gemini(api_key: str, prompt: str, image_paths: List[str], json_schema: Dict[str, Any], model_name: str, temperature: float = 0.1, top_p: float = 0.9, timeout: int = 60) -> Dict[str, Any]:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    images = []
    contents = []
    response = None
    try:
        if image_paths:
            for p in image_paths:
                if os.path.exists(p):
                    img = Image.open(p)
                    images.append(img)
                    contents.append(img)
        
        contents.append(prompt)

        generation_config = genai.types.GenerationConfig(
            response_mime_type="application/json",
            temperature=temperature,
            top_p=top_p
        )

        response = model.generate_content(
            contents,
            generation_config=generation_config,
            request_options={"timeout": timeout}
        )
        # Log model version info
        try:
            # Prefix model_name with models/ to avoid 404 from get_model()
            model_info = genai.get_model(f"models/{model_name}")
            print(f"[VLM] Model: {model_info.name}, Version: {model_info.version}")
        except:
            pass
        return json.loads(response.text)
    except Exception as e:
        print(f"[Gemini] Error: {e}")
        if response:
            try:
                return json.loads(response.text.strip('`').replace('json\n', ''))
            except:
                return {"error": "Failed to parse Gemini response", "raw": getattr(response, 'text', '')}
        return {"error": str(e)}
    finally:
        for img in images:
            try:
                img.close()
            except Exception as e:
                print(f"[Gemini] Failed to close image: {e}")

def _call_openrouter(api_key: str, prompt: str, image_paths: List[str], json_schema: Dict[str, Any], model_name: str, temperature: float = 0.1, top_p: float = 0.9, timeout: int = 30) -> Dict[str, Any]:
    # Map Gemini models to OpenRouter identifiers
    openrouter_model_map = {
        "gemini-2.5-flash-lite": "google/gemini-2.5-flash-lite",
        "gemini-2.5-flash": "google/gemini-2.5-flash",
        "gemini-2.0-flash": "google/gemini-2.0-flash",
    }
    or_model = openrouter_model_map.get(model_name, f"google/{model_name}")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://neurobrain.local", 
        "X-Title": "NeuroBrain"
    }

    content_list = []
    if image_paths:
        for p in image_paths:
            if os.path.exists(p):
                base64_img = encode_image(p)
                mime = get_mime_type(p)
                content_list.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime};base64,{base64_img}"
                    }
                })
    
    content_list.append({
        "type": "text",
        "text": prompt
    })

    payload = {
        "model": or_model,
        "messages": [
            {
                "role": "user",
                "content": content_list
            }
        ],
        "response_format": {"type": "json_object"},
        "temperature": temperature,
        "top_p": top_p
    }

    result_text = None
    try:
        response = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=timeout)
        response.raise_for_status()
        result_text = response.json()["choices"][0]["message"]["content"]
        return json.loads(result_text)
    except Exception as e:
        print(f"[OpenRouter] Request/Parsing failed: {e}")
        if result_text is not None:
            try:
                return json.loads(result_text.strip('`').replace('json\n', ''))
            except:
                pass
        return {"error": f"Failed to parse OpenRouter response: {str(e)}"}
