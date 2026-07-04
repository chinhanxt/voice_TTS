# Voice for AI Agents and Applications — Tổng quan khóa học

**Nền tảng:** DeepLearning.AI  
**Đối tác:** Vocal Bridge (AI Fund portfolio company)  
**Giảng viên:** Ashwyn Sharma (CEO & Co-Founder, Vocal Bridge)  
**Khách mời:** Scott Johnston (former CEO Docker, board member Vocal Bridge)  
**Thời lượng:** 1h26m  
**Trình độ:** Beginner  
**Cấu trúc:** 8 video lessons, 5 code examples, 1 quiz

## Giới thiệu (Andrew Ng)

Phần lớn mọi người trên thế giới thấy nói và nghe dễ hơn viết và đọc. Voice UI đang mở ra nhiều ứng dụng mới.

**Vấn đề cốt lõi:** Voice applications từ trước đến nay phải đánh đổi giữa:
- **Native voice-to-voice models:** nhanh (200-500ms) nhưng kém tin cậy, khó kiểm soát
- **Cascaded pipeline (STT → LLM → TTS):** đáng tin cậy hơn nhưng latency 1-3 giây mỗi turn

**Giải pháp của Vocal Bridge:** Kiến trúc **Concierge Architecture** — kết hợp real-time foreground agent với reasoning background agent, vừa nhanh vừa thông minh.

## 3 Integration Patterns

1. **Voice in Your App** — voice commands + clicks trên cùng channel bidirectional
2. **Voice for Your Agent** — thêm voice layer vào agent text có sẵn, không cần rewrite
3. **Voice as a Tool** — LLM tự gọi `make_phone_call` như một function call

## Những gì học được

- Xây voice-interactive game (tic-tac-toe bằng giọng nói + click chuột)
- Thêm voice vào agent có sẵn với vài dòng code, không đụng prompt/RAG/tools
- Agent tự động gọi điện thoại và stream transcript live
- Eval-driven development với multimodal evaluator
- Production best practices từ Scott Johnston
