# Lesson 5: Voice AI Evals

## Tại sao Voice Evals khó hơn Text Evals?

Text evals chỉ so sánh string. Voice evals phải đối mặt với 6 thách thức:

1. **Signal multimodal** — audio, text, pacing, prosody. Score 1 dimension missed phần còn lại.
2. **Regressions silent** — TTS voice mới nghe robotic ở phrase cụ thể, transcript vẫn identical.
3. **Turn-taking matters** — Agent có đợi user nói xong không? Transcript text không thể hiện.
4. **Calls hard to replay** — Không thể rerun live call deterministically.
5. **Tool calls inline** — Agent gọi đúng function với đúng arguments mid-conversation?
6. **Latency là UX** — Câu trả lời đúng 4 giây trễ = sai.

## 2 Layers của Voice Evals

### Layer 1: Hard Numerical Metrics
| Metric | Ý nghĩa |
|--------|---------|
| WER (Word Error Rate) | Transcription accuracy |
| MOS (Mean Opinion Score) | Synthesis quality |
| TTFB (Time To First Byte) | First audio token latency |
| Turn duration | End-to-end latency |
| Tool-call accuracy | Đúng function, đúng args |
| Completion rate | % hoàn thành mục tiêu |

### Layer 2: Multimodal LLM as Judge
Đánh giá qualitative:
- Tone có phù hợp tình huống không?
- Turn-taking tự nhiên, không awkward pauses?
- Call có đạt objective không?
- Graceful handling khi user off-script?
- **Concrete prompt edits cho lần sau**

## Eval-Driven Development Loop

```
Build → Call → Eval → Fix Prompt → Call lại → Eval lại
```

Regression chỉ fixed khi fresh call cùng objective score cao hơn.

## Implementation

### 1 CLI command
```bash
vb eval <session-id> --objective "<objective>"
```

### Structured Report
```json
{
  "session_id": "...",
  "objective": "Confirm appointment for tomorrow at 2pm",
  "score": 10,
  "verdict": "PASS",
  "summary": "Agent confirmed the appointment successfully...",
  "what_worked": ["Clear introduction", "Correct purpose"],
  "what_didnt": [],
  "suggested_prompt_improvements": [
    "The prompt is highly effective for this scenario. No changes suggested."
  ]
}
```

### Full Eval Suite
```python
scenarios = [
    {"objective": "Confirm appointment for tomorrow at 2pm", "session_id": "..."},
    {"objective": "Same appointment but patient wants to reschedule", "session_id": "..."},
]

for scenario in scenarios:
    report = eval_session(scenario.session_id, scenario.objective)
    assert report.score >= 8, f"Scenario failed: {report.suggested_prompt_improvements}"
```

### Key Insight
> "Numerical metrics catch what's objective. The judge catches qualitative drift invisible otherwise. Together, that's what makes voice evals tractable."
