# HƯỚNG DẪN CÀI ĐẶT VÀ KHỞI CHẠY HỆ THỐNG VIENEU-TTS

Tài liệu này hướng dẫn chi tiết cách cài đặt các thư viện cần thiết và cách khởi chạy toàn bộ 3 dịch vụ chính của dự án VieNeu-TTS & Voice Agent sau khi clone code từ Git về máy mới.

---

## 📌 1. Các thành phần chính trong dự án

Dự án này là một workspace tích hợp gồm 3 ứng dụng chính chạy trên các cổng khác nhau:
1. **UI gốc của VieNeu (Port `7860`):** Giao diện chính thức của thư viện VieNeu-TTS để tạo giọng nói từ văn bản và clone giọng nói.
2. **Trang riêng & API TTS (Port `8787`):** Dịch vụ API và giao diện biên tập timeline âm thanh, chèn emotion tags, hiệu ứng âm thanh và lồng tiếng video.
3. **Voice Agent (Port `8888`):** Trợ lý giọng nói thông minh (Grok-style) tích hợp PhoWhisper (nhận diện giọng nói) và VieNeu-TTS (phát âm thanh).

---

## 🛠️ 2. Chuẩn bị môi trường cài đặt

Dự án sử dụng công cụ quản lý thư viện siêu tốc **`uv`** của Astral để tự động tạo môi trường ảo và cài đặt thư viện chính xác nhất.

### Bước 1: Cài đặt `uv`
Mở Terminal trên máy của bạn và chạy lệnh sau:
- **Dành cho Linux/macOS:**
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
- **Dành cho Windows (chạy trong PowerShell):**
  ```powershell
  powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

### Bước 2: Clone dự án về máy (khi tải lại từ Git)
```bash
git clone <URL_REPO_CỦA_BẠN>
cd <THƯ_MỤC_DỰ_ÁN>
```

---

## 📥 3. Cài đặt các thư viện (Dependencies)

Di chuyển vào thư mục lõi `VieNeu-TTS-main` để đồng bộ thư viện:
```bash
cd VieNeu-TTS-main
```

Bạn có thể lựa chọn 1 trong 2 cấu hình cài đặt sau tùy thuộc vào cấu hình phần cứng:

### Lựa chọn 1: Cấu hình CPU (Tối giản, chạy cực nhanh, không cài PyTorch)
*Khuyên dùng nếu bạn chỉ chạy VieNeu v3 Turbo trên CPU hoặc máy macOS (Apple Silicon).*
```bash
uv sync
```
*Lưu ý: Chế độ này sử dụng ONNX Runtime đã được tối ưu hóa cho CPU giúp khởi động và sinh âm thanh rất nhanh.*

### Lựa chọn 2: Cấu hình GPU (Hỗ trợ CUDA và các mô hình v1/v2 cũ)
*Yêu cầu máy có card đồ họa NVIDIA và đã cài đặt CUDA Toolkit.*
```bash
uv sync --group gpu
```

---

## 🚀 4. Hướng dẫn khởi chạy chương trình

Hệ thống đã tích hợp sẵn một file quản lý tiến trình `Makefile` ở thư mục gốc của dự án. Bạn chỉ cần chạy các lệnh sau từ thư mục gốc:

### Khởi chạy toàn bộ hệ thống (Khuyên dùng)
Lệnh này sẽ khởi động cả 3 giao diện và tự động kiểm tra trạng thái hoạt động:
```bash
make up-all
```
Sau khi khởi động thành công, bạn truy cập qua các địa chỉ sau:
- **UI Gốc VieNeu:** [http://127.0.0.1:7860](http://127.0.0.1:7860)
- **Trang riêng & API:** [http://127.0.0.1:8787](http://127.0.0.1:8787)
- **Voice Agent:** [http://127.0.0.1:8888](http://127.0.0.1:8888)

### Các lệnh quản trị khác:
- **Xem trạng thái các server:**
  ```bash
  make status
  ```
- **Xem log hoạt động theo thời gian thực:**
  ```bash
  make logs
  ```
- **Tắt tất cả các server ngầm:**
  ```bash
  make stop
  ```

---

## ❓ 5. Câu hỏi thường gặp

### Hỏi: Thư mục `/home/chinhan/Downloads/adam/VieNeu-TTS-main` có xóa hẳn được không?
> [!IMPORTANT]
> **TRẢ LỜI: KHÔNG ĐƯỢC XÓA!**
> Thư mục `VieNeu-TTS-main` chứa:
> 1. Môi trường ảo chứa các thư viện Python cài đặt (`.venv`).
> 2. Source code lõi của mô hình phát âm tiếng Việt `vieneu`.
> 3. Cấu hình chạy ứng dụng Web gốc của thư viện.
> 
> Hai ứng dụng `vieneu-local-server` và `agent_voice` khi khởi chạy đều thực hiện lệnh `cd VieNeu-TTS-main` để mượn môi trường ảo `.venv` cài sẵn và import thư viện `vieneu`. Nếu bạn xóa thư mục này, toàn bộ hệ thống sẽ **ngay lập tức ngừng hoạt động** và không thể chạy lại được nữa.

---

## 🖼️ 6. Giao diện tham khảo (Screenshots)

Dưới đây là hình ảnh chụp các giao diện hiện tại của dự án để bạn dễ nhớ và đối chiếu sau này:

### A. Giao diện Web gốc VieNeu-TTS
Đây là giao diện Gradio gốc dùng để tạo tiếng nói nhanh, clone giọng và quản lý preset voice.
![Giao diện Web gốc VieNeu-TTS](docs/screenshots/ui_goc_vieneu.png)

### B. Giao diện Trang riêng & Biên tập Timeline
Giao diện biên tập timeline âm thanh chuyên sâu, hỗ trợ chèn emotion tag, thêm hiệu ứng âm thanh và lồng tiếng video.
![Giao diện Trang riêng](docs/screenshots/trang_rieng_api.png)

### C. Giao diện Voice Agent (Grok-style)
Giao diện trợ lý giọng nói thông minh hỗ trợ giao tiếp âm thanh hai chiều, nhận dạng PhoWhisper và phản hồi AI.
![Giao diện Voice Agent](docs/screenshots/voice_agent.png)
