# Lesson 3: Voice for Your Agent

## Vấn đề

Bạn đã có LLM trong production: prompt tuned, tools hoạt động, RAG wired up, eval suite green. Ai đó hỏi: "Thêm voice surface được không?"

**Giải pháp sai:** "The Sandwich" — STT trước → agent giữa → TTS sau.

### Tại sao Sandwich sai?
- Agent phải tự xử lý dialogue flow: turn-taking, barge-in, paralinguistics
- Nhưng STT đã ném hết tone/pitch/hesitation/emotion đi trước khi agent thấy input
- Mỗi turn trả STT + LLM + TTS sequentially → latency tăng
- Agent phải làm việc dialogue nó không được built for
- User ngồi im trong silence lúc agent chạy

## Giải pháp Vocal Bridge: Voice Brain ở trước

```
User → [Vocal Bridge Real-time Brain] ⇄ [Your LLM/Agent]
```

- Vocal Bridge brain có model riêng, xử lý: listening, turn-taking, paralinguistics, conversational glue
- Khi user hỏi substantial → delegate query cho agent
- Agent trả lời → brain đọc lại tự nhiên

### Lợi ích
- **Latency thấp** — không có waterfall STT→LLM→TTS trên dialogue
- **Paralinguistic context tồn tại** — brain nghe tone, hesitation, package thành context khi delegate
- **User nói tiếp được** — brain giữ conversation alive trong lúc agent chạy background
- **Không rewrite agent** — agent chỉ trả lời structured queries như chat

## Luồng 1 turn

1. User hỏi: "What's Nvidia's closing price?" (có chút hesitation)
2. Vocal Bridge brain nghe cả câu hỏi lẫn uncertainty
3. Brain nói ngay "Let me check on that" — không dead air
4. Brain gửi structured query cho agent (kèm tone info)
5. Agent chạy code path như chatbot: RAG, web search...
6. Brain nhận answer, đọc lại chậm hơn, có confirmation pauses
7. User có thể interrupt bất cứ lúc nào

## Implementation

### 1. Build agent trước (text-only)
```python
import anthropic
client = anthropic.Anthropic()

def answer(query: str) -> str:
    """Entry point cho agent. Vocal Bridge gọi hàm này."""
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        tools=[web_search_tool],
        messages=[{"role": "user", "content": query}]
    )
    return response.content[0].text
```

### 2. Expose agent qua HTTP
```python
# FastAPI server trong background thread
app = FastAPI()
@app.post("/agent")
async def agent_endpoint(query: Query):
    return {"response": answer(query.query)}
```

### 3. Voice Layer Prompt
```
You are the ears and the mouth. Claude is the brain.
Don't make up answers — delegate every substantial question
to the agent endpoint.

BRIDGE LINE INSTRUCTION:
The moment you delegate, immediately say something short
like "Hang on, checking that" — the user must not sit in dead air.
```

### 4. AI Agent Config (`ai-agent.json`)
```json
{
  "enabled": true,
  "description": "Claude with web search. Knows general knowledge, current events. Forward substantive questions, handle small-talk yourself.",
  "verbatim": false
}
```
- `verbatim: false` → Vocal Bridge lightly polish phrasing (contract numbers, drop citations)
- `verbatim: true` → exact word-for-word

### 5. Tạo agent
```bash
vb agent create \
  --prompt prompt.md \
  --ai-agent ai-agent.json \
  --deploy web
```

### 6. Client-side (React)
```jsx
import { useAIAgent } from '@vocalbridgeai/react';

function MyApp() {
  useAIAgent({
    onQuery: async (query) => {
      const answer = await yourAgent.ask(query);
      return answer;  // spoken back to user
    },
  });
  return <VoiceUI />;
}
```

**Toàn bộ delta từ text chat → voice chat:** 1 hook `useAIAgent`. Works với Claude, GPT, Gemini, fine-tune, RAG, bất kỳ framework nào — miễn là text in → text out.
