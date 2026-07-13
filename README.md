# 🎙️ VieNeu Voice & TTS Workspace

[![Awesome](https://img.shields.io/badge/Awesome-NLP-green?logo=github)](https://github.com/keon/awesome-nlp)
[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=flat&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Gradio](https://img.shields.io/badge/Gradio-orange?style=flat)](https://gradio.app/)
[![UV](https://img.shields.io/badge/managed%20by-uv-blue?style=flat&logo=python)](https://github.com/astral-sh/uv)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-blue?style=flat&logo=python&logoColor=white)](https://www.python.org/)

Hệ thống tích hợp công nghệ chuyển đổi văn bản thành giọng nói tiếng Việt tự nhiên (**VieNeu-TTS**), ứng dụng quản lý/biên tập timeline âm thanh nâng cao và Trợ lý ảo giao tiếp giọng nói thông minh (**AI Voice Agent**).

---

## 🎨 1. Giao diện trực quan (Screenshots)

### 🦜 A. Giao diện Web gốc VieNeu-TTS (Cổng `7860`)
Giao diện tạo âm thanh nhanh, clone giọng nói tức thì (Instant Voice Cloning) và quản lý danh sách preset.
![Giao diện Web gốc VieNeu-TTS](docs/screenshots/ui_goc_vieneu.png)

### 🧩 B. Giao diện Trang riêng & Biên tập Timeline (Cổng `8787`)
Giao diện nâng cao hỗ trợ biên tập timeline âm thanh đa kênh, chèn nhãn cảm xúc (emotion tag), điều chỉnh hiệu ứng âm thanh chuyên sâu và lồng tiếng video.
![Giao diện Trang riêng](docs/screenshots/trang_rieng_api.png)

### 🎙️ C. Giao diện Trợ lý Voice Agent (Cổng `8888`)
Trợ lý giao tiếp hai chiều bằng giọng nói (Grok-style) thông minh tích hợp nhận dạng tiếng nói PhoWhisper và tổng hợp giọng nói VieNeu-TTS.
![Giao diện Voice Agent](docs/screenshots/voice_agent.png)

---

## ✨ 2. Tính năng nổi bật
* **Tổng hợp giọng nói tự nhiên:** Sử dụng VieNeu-TTS v3 Turbo với chất lượng âm thanh 24kHz/48kHz chân thực như người nói.
* **Clone giọng nói 3 giây (Zero-shot Cloning):** Chỉ cần tải lên 3-5 giây âm thanh mẫu để clone bất kỳ giọng nói nào.
* **Biên tập Timeline đa kênh:** Tạo hội thoại đa nhân vật tự động, chèn nhãn cảm xúc `[storytelling]`, `[natural]`... và hiệu ứng âm thanh.
* **Trợ lý ảo thông minh (Voice Agent):** Tương tác trò chuyện bằng giọng nói hoàn toàn offline với mô hình nhận dạng PhoWhisper và mô hình ngôn ngữ lớn (LLM).
* **Quản lý tiến trình đơn giản:** Khởi động và giám sát toàn bộ dịch vụ chỉ bằng một dòng lệnh Makefile.

---

## 🚀 3. Hướng dẫn cài đặt & Khởi chạy nhanh

Dự án được quản lý bằng bộ quản lý thư viện siêu tốc **`uv`** của Astral để đảm bảo tính đồng nhất môi trường ảo.

### Bước 1: Cài đặt `uv`
* **Linux/macOS:**
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
* **Windows (PowerShell):**
  ```powershell
  powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

### Bước 2: Clone dự án và cài đặt
1. **Clone repository này:**
   ```bash
   git clone git@github.com:chinhanxt/voice_TTS.git
   cd voice_TTS
   ```
2. **Cài đặt các thư viện (Dependencies):**
   Di chuyển vào thư mục lõi `VieNeu-TTS-main` và chạy lệnh đồng bộ:
   ```bash
   cd VieNeu-TTS-main
   ```
   * **Cách 1: Chạy CPU (Tốc độ khởi động siêu nhanh, khuyến nghị cho v3 Turbo):**
     ```bash
     uv sync
     ```
   * **Cách 2: Chạy GPU (Yêu cầu NVIDIA CUDA >= 12.8 để tăng tốc bằng GPU):**
     ```bash
     uv sync --group gpu
     ```

---

## 💻 4. Quản lý tiến trình bằng `Makefile`

Quay lại thư mục gốc của dự án (`voice_TTS`) để điều khiển toàn bộ các dịch vụ:
```bash
cd ..
```

| Lệnh | Chức năng | Địa chỉ truy cập |
| :--- | :--- | :--- |
| `make up-all` | 🚀 **Khởi động cả 3 giao diện dịch vụ** | UI Gốc: `http://127.0.0.1:7860`<br>API Timeline: `http://127.0.0.1:8787`<br>Voice Agent: `http://127.0.0.1:8888` |
| `make status` | 🔎 **Xem trạng thái hoạt động các cổng** | - |
| `make logs` | 📜 **Theo dõi log hoạt động thời gian thực** | - |
| `make stop` | 🛑 **Tắt tất cả tiến trình chạy ngầm** | - |

---

## ⚠️ 5. Lưu ý quan trọng về cấu trúc thư mục
> [!IMPORTANT]
> **THƯ MỤC `VieNeu-TTS-main` LÀ BẮT BUỘC VÀ KHÔNG ĐƯỢC XÓA!**
> Thư mục này chứa môi trường ảo cài đặt của dự án (`.venv`) và mã nguồn lõi của mô hình phát âm tiếng Việt `vieneu`. Hai dự án phụ `vieneu-local-server` và `agent_voice` khi khởi chạy đều thực hiện `cd VieNeu-TTS-main` để mượn môi trường ảo này. Nếu bạn xóa thư mục này, hệ thống sẽ **không hoạt động**.
