# Lesson 1: Overview of Voice UI

## Tại sao Voice lại quan trọng?

1. **Natural interface** — con người đã nói hàng trăm nghìn năm, typing chỉ vài thập kỷ. Voice là cách ít friction nhất để diễn đạt intent.
2. **Paralinguistics** — giọng nói mang nhiều signal hơn text: tone, pace, hesitation, urgency, prosody, emotion. Agent nghe được *cách* bạn nói sẽ hoạt động khác hẳn.
3. **Multimodality** — Voice không thay thế UI, nó kết hợp với UI. Nói intent, xem structured info.
4. **Accessibility** — tiếp cận người không thể gõ, không thể đọc màn hình.

## Ví dụ: Booking flight

- **GUI:** 4 phases, 2+ phút, tapping liên tục
- **Voice:** "Book me a flight from SF to NYC next Friday morning" → <10 giây

## Voice Agent Universe

| Khu vực | Ví dụ |
|---------|-------|
| Contact Center (hiện tại) | Support, IVR, Agent Assist, Call Q&A |
| Fintech | Voice interface đến tài khoản, portfolio |
| In-car | Hands-free |
| Healthcare | Clinical dictation, patient intake |
| Devtools | Coding assistant bằng giọng nói |
| Education | Cho trẻ chưa biết đọc |
| Productivity | Meeting, scheduling, inbox agents |
| Gaming | Tương tác bằng giọng nói |

## Production Voice Stack (12 bước)

1. **Capture** — microphone permissions, WebRTC ingest, codecs, device hot swaps
2. **Audio Pre-Process** — noise cancellation, echo cancellation, silence frames
3. **STT + VAD** — streaming speech-to-text, voice activity detection, endpointing, diarization
4. **Agent / Dialogue Manager** — turn-taking, tool routing, RAG, memory, prompt, business logic
5. **TTS** — sentence chunking, voice selection, prosody config, streaming synthesis
6. **Telephony Bridge** — Twilio, SIP, DTMF, inbound/outbound
7. **Cross-cutting** — auth, session state, reconnections, failovers, latency budgets, observability

## 2 Architectures & Tradeoff

### Cascaded (Classic Stack)
```
STT → LLM → TTS
```
- **Pros:** Dễ debug, mọi bước đều là text
- **Cons:** Latency 1-3s/turn, mất paralinguistics (tone, emotion, pacing)

### Real-time (Voice-to-Voice)
```
[Single model: speech → speech]
```
- **Pros:** Latency 200-500ms, giữ được paralinguistics
- **Cons:** Brain generic, khó wire với RAG/tools/domain knowledge

### Concierge Architecture (Vocal Bridge)
```
[Real-time brain] ──chỉ delegate khi cần──→ [Your LLM/Agent]
```
- Real-time brain xử lý conversation: fillers, turn-taking, paralinguistics
- Chỉ delegate cho LLM khi cần deep reasoning hoặc specialized task
- **Kết quả:** real-time latency + LLM stack nguyên vẹn
