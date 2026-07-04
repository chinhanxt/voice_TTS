# Glossary — Voice for AI Agents and Applications

| Thuật ngữ | Định nghĩa |
|-----------|------------|
| **Cascaded Architecture** | Kiến trúc voice agent gồm 3 bước tuần tự: STT → LLM → TTS. Dễ debug nhưng latency cao (1-3s) và mất paralinguistics. |
| **Real-time Architecture** | Voice-to-voice model đơn nhất, latency thấp (200-500ms), giữ paralinguistics nhưng khó tích hợp RAG/tools. |
| **Concierge Architecture** | Kiến trúc của Vocal Bridge: foreground real-time brain + background reasoning LLM. Low latency + giữ được LLM stack. |
| **Foreground Agent** | Real-time brain xử lý conversation: turn-taking, paralinguistics, fillers, bridge lines. |
| **Background Agent** | LLM/agent hiện tại của bạn, chỉ được delegate khi cần deep reasoning hoặc tools. |
| **Client Actions** | Bidirectional message channel giữa voice agent và UI trên cùng WebRTC data channel. |
| **Bridge Line** | Câu nói ngắn ("Let me check on that") agent dùng để lấp dead air khi đang xử lý background. |
| **Voice as a Tool** | Pattern mà LLM dùng `make_phone_call` như một function call, cùng shape với `send_email`. |
| **Purpose Injection** | Kỹ thuật inject mục đích cuộc gọi vào prompt caller agent ngay trước khi dial. |
| **Eval-Driven Development** | Build và iterate system dùng eval scores làm primary signal thay vì intuition. |
| **Multimodal Evaluator** | LLM-as-judge đánh giá cả audio, transcript, tool call log, agent config. Trả về score + prompt suggestion. |
| **Paralinguistics** | Signal trong giọng nói ngoài nội dung text: tone, pitch, hesitation, emotion, pacing, prosody. |
| **VAD (Voice Activity Detection)** | Phát hiện khi nào người dùng đang nói (vs im lặng/background noise). |
| **Endpointing** | Xác định khi nào người dùng đã nói xong turn của họ. |
| **Barge-in** | Khả năng user ngắt lời agent giữa chừng. |
| **Turn-taking** | Nhịp điệu luân phiên nói giữa user và agent. |
| **STT (Speech-to-Text)** | Chuyển đổi audio giọng nói thành text. |
| **TTS (Text-to-Speech)** | Chuyển đổi text thành audio giọng nói. |
| **WebRTC** | Giao thức real-time communication hỗ trợ audio/video/data channels trong browser. |
| **SIP (Session Initiation Protocol)** | Giao thức signaling cho telephony. |
| **DTMF (Dual-Tone Multi-Frequency)** | Tín hiệu từ bàn phím điện thoại (các phím số). |
| **Concierge Brain** | Tên gọi khác của foreground agent trong kiến trúc Vocal Bridge. |
| **Verbatim Mode** | Chế độ Vocal Bridge đọc chính xác từng chữ agent trả về, không làm mượt phrasing. |
| **Passive Observer / Listener Mode** | Agent không bao giờ nói, chỉ transcript + coaching suggestions dựa trên prompt policy. |
| **The Sandwich** | (Anti-pattern) Nhồi STT trước agent + TTS sau agent, bắt agent làm dialogue không được thiết kế cho. |
| **Silent Regression** | Lỗi chất lượng voice (giọng robotic, timing sai) không thấy được qua transcript text. |
