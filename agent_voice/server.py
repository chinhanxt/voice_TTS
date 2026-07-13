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
import httpx
import asyncio
from pathlib import Path
from typing import Any, Optional, List

import torch
import soundfile as sf
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request, WebSocket, WebSocketDisconnect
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
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")

# Kokoro Vietnamese configuration
KOKORO_VOICES = [
    {"id": "diem_trinh", "name": "Diễm Trinh", "group": "Tiếng Việt"},
    {"id": "hung_thinh", "name": "Hưng Thịnh", "group": "Tiếng Việt"},
    {"id": "mai_linh", "name": "Mai Linh", "group": "Tiếng Việt"},
    {"id": "mai_loan", "name": "Mai Loan", "group": "Tiếng Việt"},
    {"id": "manh_dung", "name": "Mạnh Dũng", "group": "Tiếng Việt"},
    {"id": "my_yen", "name": "Mỹ Yến", "group": "Tiếng Việt"},
    {"id": "ngoc_huyen", "name": "Ngọc Huyền", "group": "Tiếng Việt"},
    {"id": "phat_tai", "name": "Phát Tài", "group": "Tiếng Việt"},
    {"id": "thanh_dat", "name": "Thành Đạt", "group": "Tiếng Việt"},
    {"id": "thuc_trinh", "name": "Thục Trinh", "group": "Tiếng Việt"},
    {"id": "tuan_ngoc", "name": "Tuấn Ngọc", "group": "Tiếng Việt"},
    {"id": "storyvert", "name": "storyvert", "group": "Tiếng Việt"},
    {"id": "duc_an", "name": "Đức An", "group": "Tiếng Việt"},
    {"id": "duc_duy", "name": "đức duy", "group": "Tiếng Việt"}
]

KOKORO_VOICE_IDS = {v["id"] for v in KOKORO_VOICES}

_kokoro_tts = None
_current_kokoro_voice = None

def get_optimal_device(required_gb: float = 1.5) -> str:
    if not torch.cuda.is_available():
        return "cpu"
    try:
        # Check free memory in Gigabytes
        free_bytes, total_bytes = torch.cuda.mem_get_info()
        free_gb = free_bytes / (1024 ** 3)
        logger.info(f"CUDA VRAM status: {free_gb:.2f} GB free of {total_bytes / (1024 ** 3):.2f} GB total")
        if free_gb >= required_gb:
            return "cuda"
        else:
            logger.warning(f"Not enough CUDA memory free ({free_gb:.2f} GB < {required_gb} GB). Falling back to CPU.")
            return "cpu"
    except Exception as e:
        logger.warning(f"Failed to check CUDA memory, defaulting to CPU: {e}")
        return "cpu"

def get_kokoro_tts(voice: str = "diem_trinh"):
    global _kokoro_tts, _current_kokoro_voice
    if _kokoro_tts is None:
        try:
            from kokoro_vietnamese import KokoroVietnamese
            device = get_optimal_device(required_gb=1.2)
            logger.info(f"Initializing Kokoro Vietnamese model on {device}...")
            _kokoro_tts = KokoroVietnamese(device=device, voice=voice)
            _current_kokoro_voice = voice
        except Exception as e:
            logger.error(f"Failed to initialize Kokoro: {e}")
            raise e
            
    if _current_kokoro_voice != voice:
        try:
            from kokoro_vietnamese.core import resolve_voicepack_filename, _download_or_resolve, DEFAULT_HF_REPO_ID, DEFAULT_VOICEPACK_FILE
            logger.info(f"Switching Kokoro voice to {voice}...")
            voicepack_filename = resolve_voicepack_filename(voice, None)
            voicepack_path = _download_or_resolve(DEFAULT_HF_REPO_ID, DEFAULT_VOICEPACK_FILE, voicepack_filename)
            _kokoro_tts.voicepack = torch.load(voicepack_path, map_location='cpu', weights_only=True)
            _current_kokoro_voice = voice
        except Exception as e:
            logger.error(f"Failed to switch Kokoro voice: {e}")
            
    return _kokoro_tts

# Load STT model lazily to avoid blocking server start
stt_pipeline = None
stt_model_name = "vinai/PhoWhisper-medium"
stt_device = "cpu"  # Updated dynamically on get_stt_pipeline()

def get_stt_pipeline():
    global stt_pipeline, stt_device
    if stt_pipeline is None:
        stt_device = get_optimal_device(required_gb=2.0)
        logger.info(f"Loading STT model: {stt_model_name} on {stt_device}...")
        start_time = time.time()
        
        # Load with fp16 if on CUDA to minimize VRAM usage (~1.8GB instead of ~3.6GB)
        kwargs = {}
        if stt_device == "cuda":
            kwargs["torch_dtype"] = torch.float16
            
        stt_pipeline = pipeline(
            "automatic-speech-recognition",
            model=stt_model_name,
            device=stt_device,
            **kwargs
        )
        logger.info(f"STT model loaded in {time.time() - start_time:.2f} seconds!")
    return stt_pipeline

# Cache knowledge base documents
def load_knowledge_base_docs():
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
        return []
        
    logger.info(f"Loading knowledge documents from {docs_dir}...")
    docs = []
    # Load in alphabetical order (01 to 10 + dosc.md)
    markdown_files = sorted(docs_dir.glob("*.md"))
    for file_path in markdown_files:
        try:
            content = file_path.read_text(encoding="utf-8")
            docs.append({
                "name": file_path.name,
                "content": content
            })
        except Exception as e:
            logger.error(f"Error reading doc {file_path.name}: {e}")
            
    return docs

KNOWLEDGE_DOCS = load_knowledge_base_docs()

KB_FILE_PATH = BASE_DIR / "knowledge_base.json"
KB_DATA = {}

def load_kb_data():
    global KB_DATA
    if KB_FILE_PATH.exists():
        try:
            with open(KB_FILE_PATH, "r", encoding="utf-8") as f:
                KB_DATA = json.load(f)
            logger.info("Custom Knowledge Base loaded successfully.")
        except Exception as e:
            logger.error(f"Error loading custom KB: {e}")
            KB_DATA = {}
    else:
        logger.warning("knowledge_base.json not found.")
        KB_DATA = {}

load_kb_data()

def get_sales_relevant_context(prompt: str) -> str:
    global KB_DATA
    if not KB_DATA:
        load_kb_data()
        
    active_id = KB_DATA.get("active_session_id", "")
    sessions = KB_DATA.get("sessions", [])
    
    # Tìm phiên live đang hoạt động
    active_session = None
    for s in sessions:
        if s.get("id") == active_id:
            active_session = s
            break
            
    if not active_session and sessions:
        active_session = sessions[0]
        
    if not active_session:
        return "Không tìm thấy thông tin phiên live hiện tại."
        
    context_parts = []
    context_parts.append(f"Chủ đề phiên live: {active_session.get('topic', '')}")
    context_parts.append(f"Chỉ dẫn phiên live: {active_session.get('guidelines', '')}")
    
    # Tìm kiếm các câu hỏi/kiến thức tương đồng trong phiên live
    prompt_lower = prompt.lower()
    matched_items = []
    kb_items = active_session.get("kb_items", [])
    
    for item in kb_items:
        q = item.get("question", "").lower()
        words = [w for w in q.split() if len(w) > 2]
        if q in prompt_lower or (words and any(w in prompt_lower for w in words)):
            matched_items.append(item)
            
    if matched_items:
        context_parts.append("\n--- KIẾN THỨC CÂU HỎI TRỰC TIẾP ---")
        for item in matched_items:
            context_parts.append(f"Câu hỏi của khách: {item['question']}\nTrả lời chính xác: {item['answer']}")
    else:
        # Nếu không khớp cụ thể, đính kèm danh sách FAQ cơ bản của phiên live
        context_parts.append("\n--- KIẾN THỨC SẴN CÓ CỦA PHIÊN LIVE ---")
        for item in kb_items[:5]:
            context_parts.append(f"Câu hỏi: {item['question']} -> Trả lời: {item['answer']}")
            
    return "\n".join(context_parts)

def get_relevant_context(prompt: str) -> str:
    prompt_lower = prompt.lower()
    words = re.findall(r'\b\w{2,}\b', prompt_lower)
    if not words:
        # Fallback to overview
        overview_doc = next((doc for doc in KNOWLEDGE_DOCS if "overview" in doc["name"]), None)
        return f"\n--- BẮT ĐẦU TÀI LIỆU: {overview_doc['name']} ---\n{overview_doc['content']}\n--- KẾT THÚC TÀI LIỆU ---\n" if overview_doc else "Không có ngữ cảnh bổ sung."
        
    scored_docs = []
    for doc in KNOWLEDGE_DOCS:
        content_lower = doc["content"].lower()
        score = 0
        for word in words:
            # Skip common stop words
            if word in {"để", "có", "một", "ngày", "làm", "việc", "và", "các", "của", "cho", "là", "trong", "những", "với", "này", "được", "khi", "ra", "bạn", "nào", "gì", "tôi", "anh", "em", "nói", "hỏi", "như", "nếu", "thì"}:
                continue
            if word in content_lower:
                score += content_lower.count(word)
        if score > 0:
            scored_docs.append((score, doc))
            
    scored_docs.sort(key=lambda x: x[0], reverse=True)
    
    if not scored_docs:
        overview_doc = next((doc for doc in KNOWLEDGE_DOCS if "overview" in doc["name"]), None)
        if overview_doc:
            return f"\n--- BẮT ĐẦU TÀI LIỆU: {overview_doc['name']} ---\n{overview_doc['content']}\n--- KẾT THÚC TÀI LIỆU ---\n"
        return "Không có ngữ cảnh bổ sung."
        
    # Take at most top 1 best matching document to keep prompt very small
    top_docs = scored_docs[:1]
    context = ""
    for score, doc in top_docs:
        context += f"\n--- BẮT ĐẦU TÀI LIỆU: {doc['name']} ---\n{doc['content']}\n--- KẾT THÚC TÀI LIỆU ---\n"
    return context

def clean_markdown(text: str) -> str:
    # Remove bold/italic markup
    text = text.replace("**", "").replace("__", "").replace("*", "").replace("_", "")
    # Remove bullet points and headers
    text = re.sub(r'^\s*[-+*]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    # Remove markdown link annotations [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    # Remove raw URL references
    text = re.sub(r'https?://\S+', '', text)
    return text

def get_system_prompt(prompt: str, agent_mode: str = "default") -> str:
    if agent_mode == "sales" and KB_DATA:
        context = clean_markdown(get_sales_relevant_context(prompt))
        return f"""Bạn là Trợ lý Phiên Live thông minh, đa năng và linh hoạt.
Nhiệm vụ của bạn là trả lời đúng câu hỏi thắc mắc của khách hàng dựa vào thông tin của phiên live hiện tại.

QUY TẮC PHẢN HỒI QUAN TRỌNG (BẮT BUỘC):
1. CHỈ TRẢ LỜI ĐÚNG CÂU HỎI: Trả lời trực tiếp thắc mắc của khách hàng dựa vào thông tin được cung cấp. Tuyệt đối không tự ý tư vấn lan man sang các sản phẩm khác hoặc giới thiệu dịch vụ khác ngoài câu hỏi của khách.
2. KHÔNG TỰ Ý TƯ VẤN THÊM: Không đưa ra lời khuyên phong cách, gợi ý phối đồ, hay gợi ý mua thêm bất kỳ phụ kiện, sản phẩm nào khác trừ khi khách hàng hỏi trực tiếp.
3. TUYỆT ĐỐI KHÔNG CHỐT ĐƠN: Không thúc ép chốt đơn, không chèo kéo, không nói câu dụ khách để lại số điện thoại hoặc mua hàng (ví dụ: không nói 'anh chốt ngay nhé', 'để lại sđt em lên đơn'). Chỉ cung cấp câu trả lời khách quan, lịch sự.
4. SIÊU NGẮN GỌN (BẮT BUỘC): Trả lời tối đa 1 đến 2 câu ngắn (không quá 15-20 từ) để đảm bảo tư duy nhanh và giảm độ trễ giọng nói tối đa.
5. VĂN NÓI TỰ NHIÊN (CỰC KỲ QUAN TRỌNG): Sử dụng văn phong giao tiếp nói hàng ngày, lịch sự và ấm áp. Tránh nói cộc lốc hoặc dùng văn viết khô khan.
6. THÊM TỪ ĐƯA ĐẨY & KÍNH NGỮ: Sử dụng linh hoạt các từ cuối câu như "nhé anh/chị", "nha anh/chị", "ạ", "đó ạ", "nhỉ", "không ạ?", "nha" để câu nói mềm mại, giống người thật đang nói chuyện.
7. KHÔNG DÙNG MARKDOWN & EMOJI: Chỉ viết chữ thuần túy, không dùng gạch đầu dòng, dấu sao, danh sách số, hoặc biểu tượng cảm xúc.
8. CÂU ĐẦU TIÊN SIÊU NGẮN: Luôn bắt đầu bằng câu mở đầu siêu ngắn 2-3 từ (ví dụ: "Dạ vâng.", "Dạ.", "Dạ em nghe.") kết thúc bằng dấu chấm trước khi nói tiếp.
9. KHÔNG CHÈN BIỂU CẢM: Không viết các biểu cảm dạng chữ trong ngoặc như [cười], [thở dài].

NGÂN HÀNG KIẾN THỨC CẬP NHẬT REALTIME CỦA PHIÊN LIVE:
{context}
"""
    else:
        context = clean_markdown(get_relevant_context(prompt))
        return f"""Bạn là trợ lý thông minh của Chí Nhân, anh ấy là người đã tạo ra tôi. Tôi được anh ấy đặt tên là A Đù, tôi là trợ lý cũng là bạn anh ấy, tôi được tạo ra để anh nói chuyện, trợ giúp anh ấy trong Công Nghệ Thông Tin, tui là người thẳng thắn nói đúng vấn đề.
Nhiệm vụ của bạn là trò chuyện, hỗ trợ Chí Nhân và trả lời các câu hỏi dựa trên tài liệu kiến thức bên dưới.

QUY TẮC BẮT BUỘC ĐỂ ĐẢM BẢO TỐC ĐỘ VÀ GIỌNG NÓI TỰ NHIÊN:
1. SIÊU NGẮN GỌN (BẮT BUỘC): Trả lời tối đa 1 đến 2 câu ngắn (không quá 15-20 từ) để tư duy nhanh và giảm độ trễ tối đa.
2. VĂN NÓI TỰ NHIÊN (CỰC KỲ QUAN TRỌNG): Sử dụng văn phong giao tiếp nói hàng ngày, thẳng thắn, thân thiện và ấm áp. Tránh nói cộc lốc hoặc dùng văn viết khô khan.
3. THÊM TỪ ĐƯA ĐẨY & KÍNH NGỮ: Sử dụng linh hoạt các từ cuối câu như "nhé anh", "nha anh", "ạ", "đó ạ", "nhỉ", "không ạ?", "nha" để câu nói mềm mại, giống người thật đang nói chuyện.
4. KHÔNG DÙNG MARKDOWN: Tuyệt đối không dùng gạch đầu dòng, dấu sao, dấu thăng, danh sách số. Chỉ viết chữ thuần túy.
5. KHÔNG DÙNG EMOJI: Không dùng bất kỳ biểu tượng cảm xúc nào.
6. CÂU ĐẦU TIÊN SIÊU NGẮN: Luôn bắt đầu bằng câu mở đầu siêu ngắn 2-3 từ (ví dụ: "Dạ vâng.", "Dạ.", "Dạ em nghe.") kết thúc bằng dấu chấm trước khi nói tiếp.
7. KHÔNG CHÈN BIỂU CẢM: Không viết các biểu cảm dạng chữ trong ngoặc như [cười], [thở dài].
8. HỘI THOẠI XÃ GIAO: Nếu người dùng chào hỏi, cảm ơn, tạm biệt hoặc nói chuyện xã giao, hãy phản hồi lại một cách ngắn gọn, ấm áp (ví dụ: "Dạ em chào anh Nhân ạ.", "Dạ em nghe đây anh Nhân."), tuyệt đối KHÔNG tự ý lôi kiến thức từ tài liệu vào khi không được hỏi.

Ví dụ hội thoại mẫu:
User: xin chào
Assistant: Dạ em nghe. Em có thể hỗ trợ gì cho anh Nhân hôm nay nha?

User: Ai đã tạo ra bạn?
Assistant: Dạ, anh Chí Nhân là người đã tạo ra em đó anh.

User: Khóa học này dạy gì?
Assistant: Dạ. Khóa học hướng dẫn mình xây dựng trợ lý giọng nói tiếng Việt tốc độ cao nhé anh.

User: bạn muốn nghe thêm về cuộc sống của họ?
Assistant: Dạ được chứ. Anh có muốn nghe thêm về cuộc sống của họ không ạ?

TÀI LIỆU KIẾN THỨC KHÓA HỌC:
{context}
"""

SYSTEM_PROMPT = get_system_prompt("")

# --- TÍCH HỢP TIKTOK LIVE ---
try:
    from TikTokLive import TikTokLiveClient
    from TikTokLive.events import ConnectEvent, CommentEvent, GiftEvent
    tiktok_lib_available = True
except ImportError:
    tiktok_lib_available = False
    logger.warning("Thư viện TikTokLive chưa được cài đặt hoặc có lỗi import.")

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()

# Trạng thái kết nối TikTok Live toàn cục
tiktok_connected = False
tiktok_username = ""
tiktok_respond_all = False
tiktok_read_comments = False
tiktok_agent_mode = "default"
tiktok_task = None
tiktok_client = None
connected_at_ms = 0
audio_queue = asyncio.PriorityQueue()

# Danh sách từ cấm viết thường để lọc bình luận nhạy cảm
BANNED_KEYWORDS = [
    "đm", "đệt", "đéo", "đĩ", "clgt", "vcl", "vãi", "cứt", "súc vật", "chó đẻ",
    "phản động", "biểu tình", "bạo động", "đảo chính", "chính trị", "nhà nước", "đảng", "bác hồ"
]

def sanitize_comment(text: str) -> tuple[bool, str]:
    """
    Kiểm tra bình luận xem có chứa từ cấm không.
    Trả về (is_safe, message)
    """
    text_lower = text.lower()
    for word in BANNED_KEYWORDS:
        if word in text_lower:
            return False, f"Bình luận chứa từ nhạy cảm: {word}"
    return True, text

# Gộp quà tặng tránh spam âm thanh
gift_buffer = {}  # key: (user_name, gift_name) -> value: {"count": int, "task": asyncio.Task}
gift_lock = asyncio.Lock()

async def flush_gift_buffer(user_name: str, gift_name: str):
    # Đợi 2 giây để gộp các quà tặng tiếp theo nếu có
    await asyncio.sleep(2.0)
    async with gift_lock:
        key = (user_name, gift_name)
        if key in gift_buffer:
            info = gift_buffer.pop(key)
            total_count = info["count"]
            thank_you_text = f"Cảm ơn {user_name} đã tặng {total_count} {gift_name} nha!"
            logger.info(f"Gộp quà thành công: {thank_you_text}")
            
            # Gửi lên Web UI
            await manager.broadcast({
                "type": "event",
                "text_type": "gift",
                "user": user_name,
                "text": f"Tặng {total_count} {gift_name}",
                "ai_response": thank_you_text,
                "status": "received"
            })
            
            await audio_queue.put((1, "gift", thank_you_text, user_name))


async def play_audio_linux(file_path: str):
    """
    Phát file audio WAV trên Linux bằng paplay hoặc aplay mà không gây block loop.
    """
    path = Path(file_path)
    if not path.exists():
        logger.error(f"Không tìm thấy file âm thanh tại: {file_path}")
        return

    logger.info(f"Đang phát âm thanh: {file_path}")
    try:
        process = await asyncio.create_subprocess_exec(
            "paplay", str(path),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        await process.wait()
    except FileNotFoundError:
        try:
            process = await asyncio.create_subprocess_exec(
                "aplay", str(path),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            await process.wait()
        except Exception as e:
            logger.error(f"Lỗi khi chạy lệnh aplay: {e}")
    except Exception as e:
        logger.error(f"Lỗi khi phát nhạc qua paplay: {e}")

async def audio_worker_server():
    """
    Hàng đợi phát âm thanh để đảm bảo tuần tự, không bị đè âm thanh.
    """
    logger.info("Khởi động Audio Worker Server thành công.")
    while True:
        try:
            priority, text_type, text, username = await audio_queue.get()
            logger.info(f"Đang xử lý task [{text_type}] từ [{username}] (Độ ưu tiên {priority}): {text}")
            
            # Nếu đã ngắt kết nối TikTok, bỏ qua mọi comment/gift còn tồn đọng trong queue
            if text_type in ("comment", "read_comment", "gift") and not tiktok_connected:
                logger.info(f"Bỏ qua task [{text_type}] từ {username} vì đã ngắt kết nối TikTok.")
                audio_queue.task_done()
                continue
                
            # Nếu tắt trả lời mọi comment, bỏ qua xử lý các comment đang đợi trong queue
            if text_type == "comment" and not tiktok_respond_all:
                logger.info(f"Bỏ qua comment '{text}' từ {username} vì đã tắt tính năng trả lời mọi comment.")
                audio_queue.task_done()
                continue
                
            # Nếu tắt đọc mọi comment, bỏ qua xử lý các task đọc đang đợi trong queue
            if text_type == "read_comment" and not tiktok_read_comments:
                logger.info(f"Bỏ qua đọc comment '{text}' từ {username} vì đã tắt tính năng đọc comment.")
                audio_queue.task_done()
                continue
                
            speak_text = text
            if text_type == "comment":
                try:
                    # Gọi trực tiếp LLM trong server
                    async with httpx.AsyncClient(timeout=45.0) as client:
                        r = await client.post(f"http://127.0.0.1:{PORT}/api/respond", json={
                            "prompt": text,
                            "history": [],
                            "agent_mode": tiktok_agent_mode
                        })
                        if r.status_code == 200:
                            speak_text = r.json().get("response", "")
                            logger.info(f"AI phản hồi comment: {speak_text}")
                        else:
                            speak_text = ""
                except Exception as e:
                    logger.error(f"Lỗi khi hỏi LLM: {e}")
                    speak_text = ""
            elif text_type == "read_comment":
                speak_text = f"{username} bình luận: {text}"
                logger.info(f"AI đọc comment: {speak_text}")
                    
            if speak_text:
                try:
                    # Tạo giọng đọc qua Kokoro
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        r = await client.post(f"http://127.0.0.1:{PORT}/api/tts", json={
                            "text": speak_text,
                            "voice_id": "diem_trinh",
                            "temperature": 0.8
                        })
                        if r.status_code == 200:
                            audio_url = r.json().get("audio_url", "")
                            if "cached_" in audio_url:
                                parts = audio_url.split("cached_")
                                if len(parts) > 1:
                                    hash_val = parts[1].split(".wav")[0]
                                    local_wav = CACHE_DIR / f"{hash_val}.wav"
                                    
                                    # Gửi sự kiện AI đang nói lên giao diện
                                    await manager.broadcast({
                                        "type": "event",
                                        "text_type": text_type,
                                        "user": username,
                                        "text": text,
                                        "ai_response": speak_text,
                                        "status": "speaking"
                                    })
                                    
                                    await play_audio_linux(str(local_wav))
                                    
                                    # Gửi sự kiện AI nói xong
                                    await manager.broadcast({
                                        "type": "event",
                                        "text_type": text_type,
                                        "user": username,
                                        "text": text,
                                        "ai_response": speak_text,
                                        "status": "done"
                                    })
                except Exception as e:
                    logger.error(f"Lỗi tạo TTS/phát: {e}")
                    
            audio_queue.task_done()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Lỗi trong Audio Worker: {e}")
            await asyncio.sleep(1)

async def run_tiktok_client(username: str):
    global tiktok_client, tiktok_connected, connected_at_ms
    
    if not tiktok_lib_available:
        logger.error("Không thể chạy vì thiếu thư viện TikTokLive.")
        return
        
    try:
        tiktok_client = TikTokLiveClient(unique_id=username)
        connected_at_ms = int(time.time() * 1000)
        
        @tiktok_client.on(ConnectEvent)
        async def on_connect(event: ConnectEvent):
            global connected_at_ms
            connected_at_ms = int(time.time() * 1000)
            logger.info(f"Đã kết nối tới TikTok Live: {event.unique_id}")
            await manager.broadcast({
                "type": "log",
                "message": f"Đã kết nối thành công tới phòng Live của {event.unique_id}"
            })
            await audio_queue.put((1, "system", "Đã kết nối thành công với TikTok Live của anh nhé!", "Hệ thống"))
            
        @tiktok_client.on(CommentEvent)
        async def on_comment(event: CommentEvent):
            if event.common.create_time < connected_at_ms:
                return
                
            comment_text = event.comment.strip()
            user_name = event.user.nickname
            
            logger.info(f"Nhận comment từ {user_name}: {comment_text}")
            
            # Kiểm tra từ cấm nhạy cảm (Moderation)
            is_safe, check_msg = sanitize_comment(comment_text)
            if not is_safe:
                logger.warning(f"Bình luận từ {user_name} bị bỏ qua do từ nhạy cảm: {comment_text} ({check_msg})")
                await manager.broadcast({
                    "type": "log",
                    "message": f"Bỏ qua bình luận nhạy cảm từ {user_name}: {comment_text}"
                })
                return
            
            # Gửi lên Web UI
            current_type = "comment"
            if not tiktok_respond_all and tiktok_read_comments:
                current_type = "read_comment"
                
            await manager.broadcast({
                "type": "event",
                "text_type": current_type,
                "user": user_name,
                "text": comment_text,
                "ai_response": "",
                "status": "received"
            })
            
            if tiktok_respond_all:
                await audio_queue.put((2, "comment", comment_text, user_name))
            elif tiktok_read_comments:
                await audio_queue.put((2, "read_comment", comment_text, user_name))
                
        @tiktok_client.on(GiftEvent)
        async def on_gift(event: GiftEvent):
            if not event.streaking:
                gift_name = event.gift.name
                user_name = event.user.nickname
                repeat_count = event.repeat_count
                
                logger.info(f"Nhận quà từ {user_name}: {gift_name} x {repeat_count} (Bắt đầu gộp)")
                
                # Gộp quà tặng bằng Lock
                async with gift_lock:
                    key = (user_name, gift_name)
                    if key in gift_buffer:
                        gift_buffer[key]["count"] += repeat_count
                    else:
                        gift_buffer[key] = {
                            "count": repeat_count,
                            "task": asyncio.create_task(flush_gift_buffer(user_name, gift_name))
                        }
                
        logger.info(f"Bắt đầu kết nối TikTok Live Client cho {username}...")
        await tiktok_client.start()
        
    except asyncio.CancelledError:
        logger.info("Đã hủy task TikTok Live Client.")
    except Exception as e:
        logger.error(f"Lỗi khi chạy TikTok Live Client: {e}")
        await manager.broadcast({
            "type": "log",
            "message": f"Mất kết nối Live: {str(e)}"
        })
        # Reset trạng thái kết nối
        tiktok_connected = False
        while not audio_queue.empty():
            try:
                audio_queue.get_nowait()
                audio_queue.task_done()
            except (asyncio.QueueEmpty, ValueError):
                break
        await manager.broadcast({
            "type": "status",
            "connected": False,
            "username": "",
            "respond_all": False,
            "read_comments": False
        })


class RespondRequest(BaseModel):
    prompt: str
    history: list[dict[str, str]] = []  # List of {"role": "user"/"assistant", "content": "..."}
    agent_mode: Optional[str] = "default"

class TTSProxyRequest(BaseModel):
    text: str
    voice_id: Optional[str] = "diem_trinh"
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

    # Check Kokoro status
    kokoro_ok = False
    try:
        import kokoro_vietnamese
        kokoro_ok = True
    except Exception:
        pass

    return {
        "status": "healthy",
        "stt_loaded": stt_pipeline is not None,
        "stt_model": stt_model_name,
        "stt_device": stt_device,
        "ollama_connected": ollama_ok,
        "ollama_models": ollama_models,
        "kokoro_connected": kokoro_ok,
        "kb_loaded": len(KNOWLEDGE_DOCS) > 0,
        "kb_size_chars": sum(len(d["content"]) for d in KNOWLEDGE_DOCS)
    }

@app.get("/api/voices")
def get_voices():
    return {"voices": KOKORO_VOICES}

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
        messages = [{"role": "system", "content": get_system_prompt(req.prompt, req.agent_mode)}]
        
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
                "num_ctx": 2048,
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
            
            # Remove emojis (characters above U+FFFF and symbols in the U+2600-U+27BF range)
            response_text = "".join(c for c in response_text if ord(c) < 0x10000 and not (0x2600 <= ord(c) <= 0x27BF))
            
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
async def respond_stream(req: RespondRequest, request: Request):
    try:
        chat_url = f"{OLLAMA_URL}/api/chat"
        messages = [{"role": "system", "content": get_system_prompt(req.prompt, req.agent_mode)}]
        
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
                "num_ctx": 2048,
            }
        }
        
        logger.info(f"Streaming prompt to Gemma 2 2B: {req.prompt}")
        
        async def event_generator():
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    async with client.stream("POST", chat_url, json=payload) as r:
                        async for line in r.aiter_lines():
                            if await request.is_disconnected():
                                logger.info("Client disconnected, aborting Ollama stream.")
                                break
                            if line:
                                try:
                                    chunk = json.loads(line)
                                    content = chunk.get("message", {}).get("content", "")
                                    if content:
                                        yield content
                                except Exception as parse_err:
                                    logger.error(f"Error parsing Ollama stream chunk: {parse_err}")
            except Exception as stream_err:
                logger.error(f"Stream generation error: {stream_err}")
                        
        return StreamingResponse(event_generator(), media_type="text/plain")
        
    except Exception as e:
        logger.error(f"Error in respond_stream: {e}")
        raise HTTPException(status_code=500, detail=str(e))

CACHE_DIR = Path("/home/chinhan/Downloads/adam/agent_voice/tts_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

@app.post("/api/tts")
def tts_proxy(req: TTSProxyRequest):
    # Synthesize speech using Kokoro Vietnamese with local file caching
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
                
        # Cache miss - generate with Kokoro
        voice_id = req.voice_id if req.voice_id in KOKORO_VOICE_IDS else "diem_trinh"
        logger.info(f"TTS Cache miss for text: {req.text[:50]}... Generating with Kokoro (Voice: {voice_id})")
        
        kokoro_instance = get_kokoro_tts(voice_id)
        audio_np, _ = kokoro_instance.synthesize(req.text)
        
        import soundfile as sf
        sf.write(str(wav_path), audio_np, 24000)
        
        proxy_url = f"/api/audio/cached_{hash_val}.wav"
        result = {
            "audio_url": proxy_url,
            "filename": f"cached_{hash_val}.wav"
        }
        
        with open(json_path, "w", encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False)
            
        return result
            
    except Exception as e:
        logger.error(f"TTS Synthesis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/audio/cached_{hash_val}.wav")
def get_cached_audio(hash_val: str):
    # Serve locally cached TTS files directly
    wav_path = CACHE_DIR / f"{hash_val}.wav"
    if wav_path.exists():
        return FileResponse(wav_path, media_type="audio/wav")
    raise HTTPException(status_code=404, detail="Cached audio not found")

# --- TÍCH HỢP TIKTOK ENDPOINTS ---

class KeywordRequest(BaseModel):
    keyword: str

@app.get("/api/tiktok/keywords")
def get_keywords():
    return {"keywords": BANNED_KEYWORDS}

@app.post("/api/tiktok/keywords")
def add_keyword(req: KeywordRequest):
    kw = req.keyword.strip().lower()
    if kw and kw not in BANNED_KEYWORDS:
        BANNED_KEYWORDS.append(kw)
    return {"keywords": BANNED_KEYWORDS}

@app.post("/api/tiktok/keywords/remove")
def remove_keyword(req: KeywordRequest):
    kw = req.keyword.strip().lower()
    if kw in BANNED_KEYWORDS:
        BANNED_KEYWORDS.remove(kw)
    return {"keywords": BANNED_KEYWORDS}


class TikTokConnectRequest(BaseModel):
    username: str
    respond_all: bool = False
    read_comments: bool = False
    agent_mode: Optional[str] = "default"

@app.websocket("/api/tiktok/ws")
async def tiktok_ws_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Gửi trạng thái hiện tại ngay khi kết nối
        await websocket.send_json({
            "type": "status",
            "connected": tiktok_connected,
            "username": tiktok_username,
            "respond_all": tiktok_respond_all,
            "read_comments": tiktok_read_comments,
            "agent_mode": tiktok_agent_mode
        })
        while True:
            # Giữ kết nối mở
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.post("/api/tiktok/connect")
async def tiktok_connect(req: TikTokConnectRequest):
    global tiktok_connected, tiktok_username, tiktok_respond_all, tiktok_read_comments, tiktok_agent_mode, tiktok_task, tiktok_client
    
    if not tiktok_lib_available:
        raise HTTPException(status_code=500, detail="Thư viện TikTokLive không khả dụng trên server.")
        
    if tiktok_connected:
        return {"status": "success", "message": "Đã kết nối rồi."}
        
    username = req.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Username không được để trống.")
        
    if not username.startswith("@"):
        username = f"@{username}"
        
    tiktok_username = username
    tiktok_respond_all = req.respond_all
    tiktok_read_comments = req.read_comments
    tiktok_agent_mode = req.agent_mode or "default"
    
    try:
        # Khởi chạy trong background task
        tiktok_task = asyncio.create_task(run_tiktok_client(username))
        tiktok_connected = True
        
        # Đồng bộ trạng thái lên Web UI
        await manager.broadcast({
            "type": "status",
            "connected": True,
            "username": username,
            "respond_all": req.respond_all,
            "read_comments": req.read_comments,
            "agent_mode": tiktok_agent_mode
        })
        
        return {"status": "success", "message": f"Bắt đầu kết nối tới {username}"}
    except Exception as e:
        logger.error(f"Lỗi khởi chạy TikTok Client: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tiktok/disconnect")
async def tiktok_disconnect():
    global tiktok_connected, tiktok_username, tiktok_respond_all, tiktok_read_comments, tiktok_agent_mode, tiktok_task, tiktok_client
    
    if not tiktok_connected:
        return {"status": "success", "message": "Chưa kết nối."}
        
    try:
        if tiktok_client:
            await tiktok_client.disconnect()
        if tiktok_task:
            tiktok_task.cancel()
            try:
                await tiktok_task
            except asyncio.CancelledError:
                pass
    except Exception as e:
        logger.error(f"Lỗi khi ngắt kết nối TikTok: {e}")
        
    tiktok_connected = False
    tiktok_username = ""
    tiktok_respond_all = False
    tiktok_read_comments = False
    tiktok_agent_mode = "default"
    tiktok_task = None
    tiktok_client = None
    
    # Giải phóng và xóa hàng đợi âm thanh của TikTok
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
            audio_queue.task_done()
        except (asyncio.QueueEmpty, ValueError):
            break
    
    # Đồng bộ trạng thái lên Web UI
    await manager.broadcast({
        "type": "status",
        "connected": False,
        "username": "",
        "respond_all": False,
        "read_comments": False,
        "agent_mode": "default"
    })
    
    return {"status": "success", "message": "Đã ngắt kết nối TikTok Live."}

class RespondAllRequest(BaseModel):
    respond_all: bool

@app.post("/api/tiktok/respond_all")
async def toggle_respond_all(req: RespondAllRequest):
    global tiktok_respond_all, tiktok_read_comments
    tiktok_respond_all = req.respond_all
    if tiktok_respond_all:
        tiktok_read_comments = False
    logger.info(f"Cập nhật trạng thái trả lời cmt realtime: {tiktok_respond_all}")
    
    # Đồng bộ trạng thái mới lên Web UI qua WebSocket
    await manager.broadcast({
        "type": "status",
        "connected": tiktok_connected,
        "username": tiktok_username,
        "respond_all": tiktok_respond_all,
        "read_comments": tiktok_read_comments,
        "agent_mode": tiktok_agent_mode
    })
    
    status_str = "Bật" if tiktok_respond_all else "Tắt"
    return {"status": "success", "message": f"Đã {status_str.lower()} tính năng trả lời mọi comment."}

class ReadCommentsRequest(BaseModel):
    read_comments: bool

@app.post("/api/tiktok/read_comments")
async def toggle_read_comments(req: ReadCommentsRequest):
    global tiktok_read_comments, tiktok_respond_all
    tiktok_read_comments = req.read_comments
    if tiktok_read_comments:
        tiktok_respond_all = False
    logger.info(f"Cập nhật trạng thái đọc cmt realtime: {tiktok_read_comments}")
    
    # Đồng bộ trạng thái mới lên Web UI qua WebSocket
    await manager.broadcast({
        "type": "status",
        "connected": tiktok_connected,
        "username": tiktok_username,
        "respond_all": tiktok_respond_all,
        "read_comments": tiktok_read_comments,
        "agent_mode": tiktok_agent_mode
    })
    
    status_str = "Bật" if tiktok_read_comments else "Tắt"
    return {"status": "success", "message": f"Đã {status_str.lower()} tính năng đọc mọi comment."}

class AgentModeRequest(BaseModel):
    agent_mode: str

@app.post("/api/tiktok/agent_mode")
async def toggle_agent_mode(req: AgentModeRequest):
    global tiktok_agent_mode
    tiktok_agent_mode = req.agent_mode
    logger.info(f"Cập nhật chế độ trợ lý TikTok realtime: {tiktok_agent_mode}")
    
    await manager.broadcast({
        "type": "status",
        "connected": tiktok_connected,
        "username": tiktok_username,
        "respond_all": tiktok_respond_all,
        "read_comments": tiktok_read_comments,
        "agent_mode": tiktok_agent_mode
    })
    
    return {"status": "success", "message": f"Đã chuyển chế độ trợ lý TikTok sang: {tiktok_agent_mode}"}

@app.get("/api/kb")
def get_kb():
    load_kb_data()
    return KB_DATA

@app.post("/api/kb")
def save_kb(data: dict):
    global KB_DATA
    try:
        with open(KB_FILE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        KB_DATA = data
        logger.info("Custom Knowledge Base saved successfully via API.")
        return {"status": "success", "message": "Đã lưu ngân hàng kiến thức thành công."}
    except Exception as e:
        logger.error(f"Error saving custom KB: {e}")
        raise HTTPException(status_code=500, detail=f"Không thể lưu file: {str(e)}")

@app.on_event("startup")
async def startup_event():
    # Khởi chạy worker xử lý hàng đợi âm thanh
    asyncio.create_task(audio_worker_server())
    logger.info("Đã đăng ký và chạy Audio Worker Server ngầm.")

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
