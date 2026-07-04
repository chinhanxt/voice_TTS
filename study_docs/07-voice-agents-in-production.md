# Lesson 6: Voice Agents in Production

**Khách mời:** Scott Johnston (former CEO Docker, board member Vocal Bridge)

## Vấn đề trung tâm

> "Hầu hết khóa học voice AI dạy bạn build demo. Hầu như không có khóa học nào chuẩn bị cho bạn chuyện gì xảy ra sau khi demo tới tay users."

## Bài học từ Docker

Docker thành công không phải vì phát minh ra công nghệ mới (Linux namespaces và C groups đã có từ lâu). Docker thành công vì làm cho **con đường từ "I have an idea" → "running in production" đủ ngắn** để một developer có thể tự đi một mình.

Tương tự với voice: models đã improved dramatically. Vấn đề là con đường từ "tôi muốn app nói chuyện với user" → "1 triệu users dùng ổn định" vẫn còn dài và chỉ specialists đi được.

## Production nghĩa là gì?

> "2 giờ sáng, user ở Sao Paulo đang nói với app của bạn. Hệ thống phải đáp ứng trong <600ms, đúng dialect, đúng accent, vừa gọi payments API mid-sentence. Nếu bất kỳ thứ gì hỏng, bạn phải biết trong vòng 1 giờ."

### Latency Budget
- Voice agent latency: <600ms
- Nếu chat agent pause 2 giây → user đợi
- Nếu voice agent pause 2 giây → user tưởng chết máy, cúp máy

**Voice production bar gần với real-time trading system hơn là web app thông thường.**

## 2 Surfaces mới ngoài Contact Center

### 1. Voice là feature bên trong application
- Logistics dashboard cho tài xế (hands-free)
- Coding assistant nói chuyện về bug
- EHR system cho clinician dictate
- Learning app cho trẻ chưa biết đọc

**Khác biệt:** Voice không phải product — nó là feature. Voice layer phải sống cùng app's state, gọi cùng tools, respect những gì user đang nhìn.

### 2. Voice cho AI Agents
- Hàng triệu developers đã build agents (codebase agents, ticket triage, analytics...)
- Hầu hết là text-only
- Voice là natural next interface

**Cơ hội:** Hard work (reasoning, tool use, memory) đã xong. Chỉ thiếu modality. Người build agent không nên phải rebuild từ đầu chỉ để thêm voice.

## 2 Struggle chính của teams

### 1. Integration Model
Hầu hết voice stacks giả định agent owns conversation end-to-end. Nhưng real applications có business logic, auth, databases, existing tools. Voice agent phải là **participant** trong system đó, không phải là **the whole thing**.

### 2. Evaluation
Voice không có unit test. Output là waveform, input là conversation. Teams ship blindly, biết bad call từ users, không có cách reproduce, regress, prove fix worked.

### Boring Middle
> "Model không còn là bottleneck nữa. Bottleneck là boring middle: deploy → observe → evaluate → iterate. Đó là nơi thế hệ voice products tiếp theo sẽ được thắng hoặc thua."

## Kết luận

> "Mỗi lần trong lịch sử mà 'boring middle' đó trở nên dramatically dễ hơn — cho containers, cho web hosting, cho mobile — điều xảy ra tiếp theo là một wave sản phẩm từ những người mới được empower để build chúng. Voice là next on that list."
