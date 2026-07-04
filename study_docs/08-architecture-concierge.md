# Kiến trúc Concierge của Vocal Bridge

## Vấn đề

Voice AI có 2 architectures với tradeoff không ai muốn:

### Cascaded Stack (Classic)
```
[Capture] → [Audio Pre-process] → [STT + VAD] → [LLM + RAG + Tools] → [TTS] → [Audio Output]
                                       ↑                                        ↑
                              [Telephony Bridge]                     [Telephony Bridge]
```
- **Latency:** 1-3 giây/turn
- **Mất paralinguistics:** STT strip tone, emotion, pacing trước khi agent thấy input
- **Dễ debug** (mọi step là text)

### Real-time / Voice-to-Voice
```
[Single model: raw audio → raw audio]
```
- **Latency:** 200-500ms
- **Giữ paralinguistics** (tone, pitch, hesitation)
- **Brain generic** — khó wire với RAG, tools, domain knowledge

## Concierge Architecture

```
┌─────────────────────────────────────────────────┐
│              Vocal Bridge Platform               │
│                                                   │
│   ┌──────────────────────┐    ┌──────────────┐   │
│   │  Foreground Agent    │    │  Background   │   │
│   │  (Real-time Brain)   │◄──►│  Agent        │   │
│   │                      │    │  (Your LLM)   │   │
│   │  • Turn-taking       │    │  • Reasoning  │   │
│   │  • Paralinguistics   │    │  • Tools      │   │
│   │  • Fillers           │    │  • RAG        │   │
│   │  • Conversational    │    │  • Memory     │   │
│   │    glue              │    │  • Business   │   │
│   │  • Bridge lines      │    │    logic      │   │
│   └──────────────────────┘    └──────────────┘   │
│              │                        │           │
└──────────────┼────────────────────────┼───────────┘
               │                        │
         ┌─────▼─────┐          ┌───────▼────────┐
         │   User    │          │  Agent Endpoint │
         │  (Voice)  │          │  (HTTP/your     │
         │           │          │   existing API) │
         └───────────┘          └────────────────┘
```

### Cơ chế hoạt động

1. **Foreground Agent** (real-time brain) xử lý mọi conversation:
   - Listening, turn-taking
   - Paralinguistics (tone, hesitation → context packages)
   - Conversational fillers ("mm-hmm", "got it")
   - Bridge lines khi delegate ("Let me check on that")
   - **Giữ conversation alive** trong lúc background processing

2. **Foreground Agent chỉ delegate cho Background Agent khi:**
   - User hỏi câu hỏi substantial (cần knowledge)
   - Cần execute tool/task
   - Cần deep reasoning

3. **Background Agent (your LLM) hoàn toàn không thay đổi:**
   - Vẫn text in → text out
   - Không biết mình đang ở voice modality
   - Prompt, RAG, tools, evals không cần sửa

## Lợi ích

| Tiêu chí | Cascaded | Real-time | Concierge |
|----------|----------|-----------|-----------|
| Latency | 1-3s | 200-500ms | **200-500ms** ✓ |
| Paralinguistics | Mất | Giữ | **Giữ** ✓ |
| LLM stack | Giữ nguyên | Mất | **Giữ nguyên** ✓ |
| Dễ debug | ✓ | ✗ | ✓ |
| Naturalness | ✗ | ✓ | **✓** |

## Production Stack đầy đủ

```
1. Capture (mic permissions, WebRTC, codecs, device hot swaps)
2. Audio Pre-Process (noise/echo cancellation, silence frames)
3. STT + VAD (streaming speech-to-text, voice activity detection, endpointing)
4. Concierge Brain (foreground agent)
5. Your Agent/LLM (background agent - only when delegated)
6. TTS (streaming, sentence chunking, voice selection, prosody)
7. Telephony Bridge (Twilio, SIP, DTMF, inbound/outbound)
8. Cross-cutting: auth, session state, reconnections, failovers, latency budgets, observability
```

## Deployment Options

| Target | Use case |
|--------|----------|
| `web` | Voice trong browser, WebRTC |
| `phone` | Agent có số điện thoại riêng |
| `both` | Hybrid web + telephony |
