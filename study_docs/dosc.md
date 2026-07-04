https://www.deeplearning.ai/courses/voice-for-ai-agents-and-applications?utm_campaign=The%20Batch&utm_medium=email&_hsenc=p2ANqtz-_APdiDXN6VQDTAaym_toNskfU3o2PIl3e4RMwVqNEfydZknrOdrqqWzmpsdF3hXAOOmL2UKmXXibVmCAVcD90AuCJqSA&_hsmi=426727037&utm_content=426728242&utm_source=hs_email

Đây là khóa học "Voice for AI Agents and Applications" của DeepLearning.AI, giảng viên Ashwyn Sharma (CEO & Co-Founder của Vocal Bridge, một portfolio company của AI Fund).
Nội dung chính:
- Dạy cách thêm giọng nói vào AI agents/applications bằng kiến trúc của Vocal Bridge: kết hợp foreground agent thời gian thực với reasoning background agent để vừa nhanh vừa đáng tin cậy.
3 patterns thực hành:
1. Voice in Your App — nhúng giọng nói vào ứng dụng (voice + click chuột trên cùng kênh)
2. Voice for Your Agent — thêm voice layer vào agent text có sẵn mà không cần sửa prompt/RAG/tools
3. Voice as a Tool — agent tự gọi make_phone_call tool để gọi điện thoại real-time

idea: 1. Voice-Controlled Studio (Voice in Your App)
- Dùng faster-whisper (đã có) làm ASR real-time
- Cho phép ra lệnh bằng giọng nói: "chọn giọng Ngọc Lan", "thêm hiệu ứng echo", "tạo đoạn dài 30 giây"
- Voice + click hoạt động song song trên cùng một session — giống pattern tic-tac-toe trong khóa học
- Code: thêm WebSocket endpoint /voice-command, JS bắt mic → gửi audio → server ASR + parse intent → thao tác UI
2. Dubbing Review bằng Giọng Nói (Voice for Your Agent)
- Agent đọc từng đoạn dub xong, hỏi "Đoạn này ổn chưa?"
- User trả lời "ok" / "làm lại" / "sửa đoạn..." bằng giọng — không cần chạm tay
- Pattern: thêm voice layer vào video dubbing workflow mà không sửa logic ASR/translation hiện tại