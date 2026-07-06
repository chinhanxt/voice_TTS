import asyncio
import logging
import subprocess
import httpx
import sys
from datetime import datetime
from pathlib import Path
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, CommentEvent, GiftEvent

# Cấu hình logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tiktok_agent")

# Cấu hình kết nối
API_BASE_URL = "http://127.0.0.1:8888"  # URL của agent_voice FastAPI
DEFAULT_VOICE = "diem_trinh"  # Giọng đọc Kokoro mặc định (có sẵn: diem_trinh, hung_thinh, mai_linh...)

# Thư mục chứa tts cache (để đọc file WAV trực tiếp phát ra loa)
BASE_DIR = Path(__file__).resolve().parent
TTS_CACHE_DIR = BASE_DIR / "tts_cache"

# Hàng đợi các câu cần nói (độ ưu tiên, text_type, text_content)
# Priority: 1 = Quà tặng (Cao), 2 = Trả lời bình luận (Thấp)
audio_queue = asyncio.PriorityQueue()

# Lưu trữ thời điểm kết nối để tránh trả lời bình luận cũ trước khi chạy script
connected_at_ms = 0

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
            
            await audio_queue.put((1, "gift", thank_you_text))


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
        # paplay (PulseAudio) thường dùng trên Ubuntu/Debian GUI
        process = await asyncio.create_subprocess_exec(
            "paplay", str(path),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        await process.wait()
    except FileNotFoundError:
        # Fallback sang aplay nếu không có PulseAudio (ví dụ chạy trong terminal thuần)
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

async def call_respond_api(prompt: str) -> str:
    """Gọi LLM API để lấy câu trả lời từ Gemma 2"""
    async with httpx.AsyncClient(timeout=45.0) as client:
        try:
            r = await client.post(f"{API_BASE_URL}/api/respond", json={
                "prompt": prompt,
                "history": []
            })
            if r.status_code == 200:
                return r.json().get("response", "")
            else:
                logger.error(f"API respond trả về mã lỗi: {r.status_code}")
        except Exception as e:
            logger.error(f"Lỗi kết nối Respond API: {e}")
    return ""

async def call_tts_api(text: str) -> str:
    """Gọi TTS API để tạo file audio và lấy đường dẫn cục bộ"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            r = await client.post(f"{API_BASE_URL}/api/tts", json={
                "text": text,
                "voice_id": DEFAULT_VOICE,
                "temperature": 0.8
            })
            if r.status_code == 200:
                audio_url = r.json().get("audio_url", "")
                
                # Chuyển đổi url từ '/api/audio/cached_{hash_val}.wav' thành đường dẫn file local
                # Cấu trúc: /api/audio/cached_c98f828a2a0a2df33122b10a2cd60f9e.wav
                if "cached_" in audio_url:
                    parts = audio_url.split("cached_")
                    if len(parts) > 1:
                        hash_val = parts[1].split(".wav")[0]
                        local_wav = TTS_CACHE_DIR / f"{hash_val}.wav"
                        return str(local_wav)
                
                # Trường hợp không dùng cache (trả về filename gốc)
                filename = r.json().get("filename", "")
                if filename:
                    local_wav = TTS_CACHE_DIR / filename
                    return str(local_wav)
            else:
                logger.error(f"API TTS trả về mã lỗi: {r.status_code}")
        except Exception as e:
            logger.error(f"Lỗi kết nối TTS API: {e}")
    return ""

async def audio_worker():
    """
    Worker chạy ngầm liên tục xử lý queue âm thanh.
    Đảm bảo phát tuần tự và ưu tiên quà tặng trước.
    """
    logger.info("Khởi động Audio Worker thành công.")
    while True:
        try:
            # Lấy công việc từ Queue
            priority, text_type, text = await audio_queue.get()
            logger.info(f"Đang xử lý task [{text_type}] (Độ ưu tiên {priority}): {text}")
            
            # 1. Nếu là bình luận, cần hỏi LLM trước
            if text_type == "comment":
                response_text = await call_respond_api(text)
                if not response_text:
                    logger.warning("Không nhận được phản hồi từ LLM, bỏ qua.")
                    audio_queue.task_done()
                    continue
                speak_text = response_text
            else:
                # Nếu là Gift / System, nói trực tiếp mẫu câu
                speak_text = text
                
            # 2. Sinh âm thanh bằng TTS
            local_wav_path = await call_tts_api(speak_text)
            
            # 3. Phát ra loa
            if local_wav_path:
                await play_audio_linux(local_wav_path)
            else:
                logger.error("Không tạo được âm thanh để phát.")
                
            audio_queue.task_done()
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Lỗi xảy ra trong Audio Worker: {e}")
            await asyncio.sleep(1)

# Khởi tạo TikTok Live Client tạm thời với unique_id trống
client = None

def setup_tiktok_client(unique_id: str):
    global client
    
    # Định dạng lại username (thêm @ nếu thiếu)
    if not unique_id.startswith("@"):
        unique_id = f"@{unique_id}"
        
    client = TikTokLiveClient(unique_id=unique_id)

    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        global connected_at_ms
        connected_at_ms = int(datetime.now().timestamp() * 1000)
        logger.info(f"Đã kết nối thành công đến phòng Live của: {event.unique_id}")
        await audio_queue.put((1, "system", "Đã kết nối thành công với TikTok Live của anh nhé!"))

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        # Bỏ qua bình luận cũ trước khi chạy script
        if event.common.create_time < connected_at_ms:
            return
            
        comment_text = event.comment.strip()
        user_name = event.user.nickname
        
        logger.info(f"Phát hiện comment từ {user_name}: {comment_text}")
        
        # Kiểm tra từ cấm nhạy cảm (Moderation)
        is_safe, check_msg = sanitize_comment(comment_text)
        if not is_safe:
            logger.warning(f"Bình luận từ {user_name} bị bỏ qua do chứa từ nhạy cảm: {comment_text} ({check_msg})")
            return
            
        if comment_text:
            # Đưa vào hàng đợi với độ ưu tiên 2 (Thấp hơn cảm ơn quà tặng)
            await audio_queue.put((2, "comment", comment_text))

    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        # Lọc chuỗi quà: Chỉ cảm ơn khi kết thúc streak hoặc quà không streak
        if not event.streaking:
            gift_name = event.gift.name
            user_name = event.user.nickname
            repeat_count = event.repeat_count
            
            logger.info(f"Phát hiện quà tặng từ {user_name}: {gift_name} x {repeat_count} (Bắt đầu gộp)")
            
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

async def main():
    if len(sys.argv) < 2:
        print("Sử dụng: python tiktok_agent.py <TikTok_Username_Or_Url>")
        print("Ví dụ: python tiktok_agent.py @tv_asahi_news")
        sys.exit(1)
        
    username = sys.argv[1]
    
    # Đăng ký các sự kiện TikTok
    setup_tiktok_client(username)
    
    # 1. Chạy background worker phát âm thanh
    worker_task = asyncio.create_task(audio_worker())
    
    # 2. Khởi động kết nối tới TikTok Live
    try:
        logger.info(f"Đang kết nối tới TikTok Live của {username}...")
        await client.start()
    except KeyboardInterrupt:
        logger.info("Đang dừng kết nối do người dùng yêu cầu...")
    except Exception as e:
        logger.error(f"Lỗi khi chạy TikTokLiveClient: {e}")
    finally:
        # Dọn dẹp task ngầm
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass
        logger.info("Chương trình đã dừng hoàn toàn.")

if __name__ == "__main__":
    asyncio.run(main())
