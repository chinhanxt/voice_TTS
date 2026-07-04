# Lesson 4: Voice as a Tool

## Ý tưởng cốt lõi

**Voice là một function call mà LLM chọn để invoke.** Cùng shape với `send_email` hay `query_database`.

Hầu hết voice agents là receivers — user bắt đầu conversation. Nhưng nhiều workflow cần **agent chủ động gọi**: xác nhận lịch hẹn, cập nhật đơn hàng, check-in bệnh nhân...

## Tại sao tự build phức tạp?

Dưới hood 1 câu lệnh `make_phone_call`:
1. **Telephony provider** — Twilio, Plivo, Telnyx với verified caller ID
2. **SIP trunk** — outbound config, dial plan, caller-ID rotation
3. **Realtime Media Bridge** — bridge SIP audio vào real-time model, codec conversion
4. **Callee-side agent** — second voice agent để conversation
5. **Live observability** — transcript, tool events, streaming
6. **Compliance** — TCPA-aware

Vocal Bridge gom tất cả thành **1 CLI call**: `vb call <phone-number>`

## Use Cases

- Appointment confirmations
- Candidate outreach
- Order/shipment updates
- Lead qualification (B2B)
- Post-procedure check-ins
- Service reminders

## Architecture: Purpose Injection

```
[Operator] → task cho Claude
  → Claude chọn tool `make_phone_call`
    → Vocal Bridge dial số
      → Caller agent (with purpose injected in prompt)
        ↔ Callee agent (conversation)
          → Tool trả về structured summary
            → Claude report kết quả
```

### Key Pattern: Purpose Injection

Caller agent có base prompt (identity, style, safety guardrails) nhưng **không có lý do gọi cụ thể**. Lý do (purpose) được inject per-call:

```
Prompt caller agent:
  ...
  The specific purpose of this call is provided
  in the CONTEXT block at the bottom of this prompt.

  CONTEXT:
  {purpose}
```

## Implementation

### 1. Tool Schema
```python
tools = [{
    "name": "make_phone_call",
    "description": "Place an outbound phone call",
    "input_schema": {
        "type": "object",
        "properties": {
            "phone_number": {"type": "string"},
            "purpose": {
                "type": "string",
                "description": "Purpose injected into caller prompt"
            }
        },
        "required": ["phone_number", "purpose"]
    }
}]
```

### 2. Tạo Caller Agent
```bash
vb agent create \
  --prompt caller-prompt.md \
  --deploy phone \
  --outbound-enabled
```

### 3. Place Call
```python
# helpers.py
def place_call(purpose: str, phone_number: str):
    set_caller_purpose(purpose)     # inject purpose vào prompt
    result = vb.call(phone_number)  # dial
    return {"call_id": result.id, "status": result.status}
```

### 4. Stream Transcript
```python
for event in stream_call_transcript(session_id):
    print(f"{event.speaker}: {event.text}")
```

### 5. Download Recording
```python
recording = download_recording(session_id)
# Play inline in notebook
```

## Kết quả

- Claude thấy request → chọn `make_phone_call` → pick purpose → place call
- 2 AI voice agents conversation real-time qua phone
- Stream live transcript
- Download recording
- Voice là 1 function call trong Claude's toolbox

```
Example call:
Caller: "Hi, I'm calling to confirm your 2pm appointment tomorrow."
Callee: "Yeah, 2pm works for me. I'll arrive a little early."
Caller: "Arriving 10 minutes early is usually a great idea."
```
