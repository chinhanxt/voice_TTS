import os
import io
import time
import glob
import uuid
import logging
import requests
import subprocess
import re
import json
from pathlib import Path
from typing import Any, Optional

import torch
import soundfile as sf
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from transformers import pipeline

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent_voice")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)

# Port configuration
PORT = 8888
VIENEU_TTS_URL = os.getenv("VIENEU_TTS_URL", "http://127.0.0.1:8787")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

# Load STT model lazily to avoid blocking server start
stt_pipeline = None
stt_model_name = "vinai/PhoWhisper-base"
stt_device = "cuda" if torch.cuda.is_available() else "cpu"

def get_stt_pipeline():
    global stt_pipeline
    if stt_pipeline is None:
        logger.info(f"Loading STT model: {stt_model_name} on {stt_device}...")
        start_time = time.time()
        stt_pipeline = pipeline(
            "automatic-speech-recognition",
            model=stt_model_name,
            device=stt_device
        )
        logger.info(f"STT model loaded in {time.time() - start_time:.2f} seconds!")
    return stt_pipeline

# Load course documents from study_docs directory
def load_knowledge_base() -> str:
    search_paths = [
        BASE_DIR / "study_docs",
        BASE_DIR.parent / "study_docs",
        Path("/home/chinhan/Downloads/adam/study_docs")
    ]
    
    docs_dir = None
    for p in search_paths:
        if p.exists() and p.is_dir():
            docs_dir = p
            break
            
    if not docs_dir:
        logger.warning("study_docs directory not found in standard paths.")
        return "Không tìm thấy tài liệu hướng dẫn khóa học."
        
    logger.info(f"Loading knowledge documents from {docs_dir}...")
    kb_content = ""
    # Load in alphabetical order (01 to 10 + dosc.md)
    markdown_files = sorted(docs_dir.glob("*.md"))
    for file_path in markdown_files:
        try:
            content = file_path.read_text(encoding="utf-8")
            kb_content += f"\n--- BẮT ĐẦU TÀI LIỆU: {file_path.name} ---\n{content}\n--- KẾT THÚC TÀI LIỆU ---\n"
        except Exception as e:
            logger.error(f"Error reading doc {file_path.name}: {e}")
            
    return kb_content

# Cache knowledge base content
KNOWLEDGE_BASE = load_knowledge_base()

SYSTEM_PROMPT = f"""Bạn là Trợ lý Giọng nói AI chuyên nghiệp của Vocal Bridge.
Nhiệm vụ của bạn là giải đáp các câu hỏi của người dùng một cách chính xác dựa trên các TÀI LIỆU KIẾN THỨC về khóa học "Voice for AI Agents and Applications" (Giọng nói cho AI Agent và Ứng dụng) được cung cấp bên dưới.

QUY TẮC PHẢN HỒI (QUAN TRỌNG ĐỂ PHÁT ÂM GIỌNG NÓI):
1. **Trả lời cực kỳ ngắn gọn, đi thẳng vào ý chính và tự nhiên như đang nói chuyện trực tiếp**. Tránh viết các đoạn văn dài dòng.
2. **Tuyệt đối KHÔNG sử dụng gạch đầu dòng, danh sách liệt kê số, hoặc ký tự Markdown như *, #, -, `**. Viết thành một hoặc hai câu văn xuôi mạch lạc.
3. **Tuyệt đối KHÔNG viết các đường dẫn liên kết dưới dạng [tên](url) hay viết url thô**. Nếu cần nhắc đến tên website, chỉ nói tên website bằng chữ thường (ví dụ: vocal bridge chấm a i).
4. Trả lời bằng tiếng Việt tự nhiên. Nếu có các thuật ngữ tiếng Anh chuyên ngành từ khóa học (ví dụ: "Concierge Architecture", "Vocal Bridge", "Voice in Your App", "Voice for Your Agent", "Voice as a Tool", "latency", "eval-driven"), hãy giữ nguyên hoặc viết ở dạng dễ phát âm.
5. Chỉ trả lời dựa trên nội dung có trong TÀI LIỆU KIẾN THỨC bên dưới. Không tự bịa đặt thông tin.

TÀI LIỆU KIẾN THỨC KHÓA HỌC:
{KNOWLEDGE_BASE}
"""

class RespondRequest(BaseModel):
    prompt: str
    history: list[dict[str, str]] = []  # List of {"role": "user"/"assistant", "content": "..."}

class TTSProxyRequest(BaseModel):
    text: str
    voice_id: Optional[str] = "Bình An"
    temperature: float = 0.8
    top_k: int = 25
    top_p: float = 0.95
    repetition_penalty: float = 1.2

app = FastAPI(title="GrokVoice Vietnamese Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    # Check Ollama status
    ollama_ok = False
    ollama_models = []
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
        if r.status_code == 200:
            ollama_ok = True
            ollama_models = [m["name"] for m in r.json().get("models", [])]
    except Exception:
        pass

    # Check VieNeu status
    vieneu_ok = False
    try:
        r = requests.get(f"{VIENEU_TTS_URL}/health", timeout=2)
        if r.status_code == 200:
            vieneu_ok = True
    except Exception:
        pass

    return {
        "status": "healthy",
        "stt_loaded": stt_pipeline is not None,
        "stt_model": stt_model_name,
        "stt_device": stt_device,
        "ollama_connected": ollama_ok,
        "ollama_models": ollama_models,
        "vieneu_connected": vieneu_ok,
        "vieneu_url": VIENEU_TTS_URL,
        "kb_loaded": len(KNOWLEDGE_BASE) > 100,
        "kb_size_chars": len(KNOWLEDGE_BASE)
    }

@app.get("/api/voices")
def get_voices():
    # Fetch voices from VieNeu server, fallback to default list if offline
    try:
        r = requests.get(f"{VIENEU_TTS_URL}/voices", timeout=2)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        logger.warning(f"Failed to fetch voices from VieNeu: {e}. Returning fallbacks.")
        
    return {
        "voices": [
            {"id": "Bình An", "name": "Bình An (Nam miền Bắc)", "group": "VieNeu"},
            {"id": "Ngọc Linh", "name": "Ngọc Linh (Nữ miền Bắc)", "group": "VieNeu"},
            {"id": "Phương Nam", "name": "Phương Nam (Nam miền Nam)", "group": "VieNeu"},
            {"id": "Xuân Vĩnh", "name": "Xuân Vĩnh (Nam miền Trung)", "group": "VieNeu"},
            {"id": "Minh Quang", "name": "Minh Quang (Nam trầm)", "group": "VieNeu"},
            {"id": "Mai Vy", "name": "Mai Vy (Nữ trẻ)", "group": "VieNeu"},
            {"id": "Thu Dung", "name": "Thu Dung (Nữ miền Nam)", "group": "VieNeu"}
        ]
    }

@app.post("/api/transcribe")
async def transcribe(file: UploadFile = File(...)):
    try:
        logger.info(f"Received audio file for transcription: {file.filename}")
        audio_bytes = await file.read()
        
        # 1. Convert any incoming browser audio format to 16kHz WAV mono using ffmpeg
        process = subprocess.Popen(
            ['ffmpeg', '-y', '-i', 'pipe:0', '-ar', '16000', '-ac', '1', '-f', 'wav', 'pipe:1'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        stdout, stderr = process.communicate(input=audio_bytes)
        
        if process.returncode != 0:
            logger.error(f"FFmpeg conversion failed: {stderr.decode()}")
            raise HTTPException(status_code=500, detail="Audio conversion failed")
            
        # 2. Read the wave array
        audio_data, samplerate = sf.read(io.BytesIO(stdout))
        
        if len(audio_data) == 0:
            return {"text": ""}
            
        # 3. Transcribe using PhoWhisper
        pipe = get_stt_pipeline()
        result = pipe({"raw": audio_data, "sampling_rate": samplerate})
        transcription_text = result.get("text", "").strip()
        
        logger.info(f"Transcription result: {transcription_text}")
        return {"text": transcription_text}
        
    except Exception as e:
        logger.error(f"Error transcribing audio: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/respond")
def respond(req: RespondRequest):
    # Check if Ollama is accessible
    try:
        chat_url = f"{OLLAMA_URL}/api/chat"
        
        # Build chat messages structure
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        
        # Add history (limit to last 6 turns to keep context window small)
        recent_history = req.history[-6:] if req.history else []
        for turn in recent_history:
            messages.append({
                "role": turn.get("role", "user"),
                "content": turn.get("content", "")
            })
            
        # Add current user prompt
        messages.append({"role": "user", "content": req.prompt})
        
        payload = {
            "model": "gemma2:2b",
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.3,  # Keep it highly factual to documents
                "top_p": 0.9,
            }
        }
        
        logger.info(f"Sending prompt to Gemma 2 2B: {req.prompt}")
        start_time = time.time()
        r = requests.post(chat_url, json=payload)
        
        if r.status_code == 200:
            response_text = r.json().get("message", {}).get("content", "").strip()
            
            # Clean up response: remove markdown link wrappers e.g., [Google](https://google.com) -> Google
            response_text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', response_text)
            # Remove remaining markdown link syntax details
            response_text = re.sub(r'https?://\S+', '', response_text)
            
            # Remove asterisks, hashtags, dashes at the start of lines, backticks
            response_text = response_text.replace("*", "").replace("#", "").replace("`", "")
            response_text = re.sub(r'^\s*-\s*', '', response_text, flags=re.MULTILINE)
            
            # Replace double newlines with single spaces to keep it one stream of voice
            response_text = re.sub(r'\n+', ' ', response_text)
            
            logger.info(f"Gemma response ({time.time() - start_time:.2f}s): {response_text}")
            return {"response": response_text}
        else:
            logger.error(f"Ollama error status {r.status_code}: {r.text}")
            raise HTTPException(status_code=500, detail=f"Ollama returned error: {r.text}")
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Ollama connection failed: {e}")
        return {
            "response": "Tôi xin lỗi, hiện tại tôi không thể kết nối tới mô hình tư duy Ollama. Vui lòng kiểm tra xem bạn đã khởi động Ollama và tải mô hình gemma2:2b chưa."
        }
    except Exception as e:
        logger.error(f"Error getting response: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/respond/stream")
def respond_stream(req: RespondRequest):
    try:
        chat_url = f"{OLLAMA_URL}/api/chat"
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        
        recent_history = req.history[-6:] if req.history else []
        for turn in recent_history:
            messages.append({
                "role": turn.get("role", "user"),
                "content": turn.get("content", "")
            })
            
        messages.append({"role": "user", "content": req.prompt})
        
        payload = {
            "model": "gemma2:2b",
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": 0.3,
                "top_p": 0.9,
            }
        }
        
        logger.info(f"Streaming prompt to Gemma 2 2B: {req.prompt}")
        
        def event_generator():
            r = requests.post(chat_url, json=payload, stream=True)
            for line in r.iter_lines():
                if line:
                    try:
                        chunk = json.loads(line.decode('utf-8'))
                        content = chunk.get("message", {}).get("content", "")
                        if content:
                            yield content
                    except Exception as parse_err:
                        logger.error(f"Error parsing Ollama stream chunk: {parse_err}")
                        
        return StreamingResponse(event_generator(), media_type="text/plain")
        
    except Exception as e:
        logger.error(f"Error in respond_stream: {e}")
        raise HTTPException(status_code=500, detail=str(e))

CACHE_DIR = Path("/home/chinhan/Downloads/adam/agent_voice/tts_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

@app.post("/api/tts")
def tts_proxy(req: TTSProxyRequest):
    # Proxy request to VieNeu TTS server with local file caching
    try:
        # Generate unique hash key based on parameters
        import hashlib
        key_str = f"{req.text}_{req.voice_id}_{req.temperature}_{req.top_k}_{req.top_p}_{req.repetition_penalty}"
        hash_val = hashlib.md5(key_str.encode('utf-8')).hexdigest()
        
        json_path = CACHE_DIR / f"{hash_val}.json"
        wav_path = CACHE_DIR / f"{hash_val}.wav"
        
        # Check cache hit
        if json_path.exists() and wav_path.exists():
            logger.info(f"TTS Cache hit for text: {req.text[:50]}...")
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error reading TTS cache file: {e}")
                
        # Cache miss - request from VieNeu TTS server
        logger.info(f"TTS Cache miss for text: {req.text[:50]}... Requesting from VieNeu")
        payload = {
            "text": req.text,
            "voice_id": req.voice_id,
            "device": "auto",
            "batch_size": 32,
            "max_chars_per_chunk": 800,
            "crossfade_ms": 50,
            "temperature": req.temperature,
            "top_k": req.top_k,
            "top_p": req.top_p,
            "repetition_penalty": req.repetition_penalty
        }
        
        r = requests.post(f"{VIENEU_TTS_URL}/tts", json=payload)
        if r.status_code == 200:
            vieneu_data = r.json()
            filename = vieneu_data.get("filename")
            
            # Fetch the actual wav audio file from VieNeu and save it locally
            audio_response = requests.get(f"{VIENEU_TTS_URL}/audio/{filename}")
            if audio_response.status_code == 200:
                with open(wav_path, "wb") as f:
                    f.write(audio_response.content)
                    
                # Prepare response pointing to our local cached endpoint
                proxy_url = f"/api/audio/cached_{hash_val}.wav"
                result = {
                    "audio_url": proxy_url,
                    "filename": f"cached_{hash_val}.wav"
                }
                
                # Save metadata to cache json
                with open(json_path, "w", encoding='utf-8') as f:
                    json.dump(result, f, ensure_ascii=False)
                    
                return result
            else:
                logger.error(f"Failed to fetch audio from VieNeu for caching: {audio_response.status_code}")
                # Fallback to direct proxy url if download fails
                vieneu_data["audio_url"] = f"/api/audio/{filename}"
                return vieneu_data
        else:
            logger.error(f"VieNeu TTS returned error status {r.status_code}: {r.text}")
            raise HTTPException(status_code=520, detail=f"VieNeu TTS server returned: {r.text}")
            
    except requests.exceptions.RequestException as e:
        logger.error(f"VieNeu TTS server is offline: {e}")
        raise HTTPException(status_code=503, detail="Hệ thống phát âm tiếng Việt VieNeu-TTS hiện đang ngoại tuyến.")
    except Exception as e:
        logger.error(f"TTS Proxy error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/audio/cached_{hash_val}.wav")
def get_cached_audio(hash_val: str):
    # Serve locally cached TTS files directly
    wav_path = CACHE_DIR / f"{hash_val}.wav"
    if wav_path.exists():
        return FileResponse(wav_path, media_type="audio/wav")
    raise HTTPException(status_code=404, detail="Cached audio not found")

@app.get("/api/audio/{filename}")
def get_audio_proxy(filename: str):
    # Fetch audio file from VieNeu server and stream it back (fallback for non-cached or direct access)
    url = f"{VIENEU_TTS_URL}/audio/{filename}"
    try:
        r = requests.get(url, stream=True)
        if r.status_code == 200:
            return StreamingResponse(
                r.iter_content(chunk_size=4096),
                media_type="audio/wav"
            )
        else:
            raise HTTPException(status_code=404, detail="Audio file not found on TTS server")
    except Exception as e:
        logger.error(f"Error proxying audio file: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Mount static files (this hosts index.html, style.css, app.js)
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    # Trigger model pre-loading on startup
    try:
        get_stt_pipeline()
    except Exception as e:
        logger.error(f"Could not preload STT model on startup: {e}")
        
    uvicorn.run(app, host="127.0.0.1", port=PORT)
