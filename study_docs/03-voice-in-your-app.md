# Lesson 2: Voice in Your App

## Vấn đề

Standalone voice agent (chỉ nghe và nói) là trường hợp dễ. Trường hợp khó: **voice sống bên trong sản phẩm** — dashboard, game, checkout flow.

Khi voice ở trong product, agent và UI phải đồng bộ liên tục:
- User nói → UI phải update ngay
- User click → agent phải biết mid-conversation
- State thay đổi bên nào → bên kia phải biết ngay

## Giải pháp: Client Actions

Một typed message channel duy nhất giữa voice agent và app, mở suốt session.

### Agent → App
| Action | Mô tả |
|--------|-------|
| `render_widget` | Bảo UI show/thay đổi gì đó |
| `update_state` | Push agent-side state vào app |

### App → Agent
| Action | Mô tả |
|--------|-------|
| `user_event` | User clicked, typed, dragged |
| `app_state` | UI's current state gửi làm context |

**Quan trọng:** Cả 2 direction đều chạy trên cùng WebRTC data channel với audio — agent và app thấy nhau như một hệ thống.

## Code Example: Tic-Tac-Toe

### Setup
```python
# Vocal Bridge CLI + helpers
from helpers import mint_token, vb, voice_widget
```

### Prompt (2 rules quan trọng)
```
RULE A: Always end a response with speech, never with a tool call.
RULE B: The CLIENT owns the board. You do NOT.
```

### Action Schema
```json
{
  "agent_to_app": ["show_tic_tac_toe", "place_mark", "user_move", "clear_ui"],
  "app_to_agent": ["user_placed_mark", "board_sync"]
}
```

### Create Agent
```bash
vb agent create \
  --prompt prompt.md \
  --client-actions actions.json \
  --style Chatty \
  --deploy web
```

### React Hook
```jsx
import { useAgentActions } from '@vocalbridgeai/react';

function TicTacToe() {
  const { onAction, sendAction } = useAgentActions();

  // Agent → App: agent chọn ô, vẽ lên UI
  useEffect(() => onAction('place_mark', ({ row, col }) => {
    setBoard(b => place(b, row, col, 'O'));
  }), [onAction]);

  // App → Agent: user click, báo agent
  const handleClick = (row, col) => {
    const next = place(board, row, col, 'X');
    setBoard(next);
    sendAction('user_placed_mark', { row, col, board: next });
  };

  return <Board cells={board} onCell={handleClick} />;
}
```

### Luồng 1 nước đi
1. User nói: "Put my mark in the center"
2. Agent fire `place_mark` với row/col → UI re-render
3. User click góc → app gửi `user_placed_mark` → agent biết
4. Agent đáp: "Nice, I'll block your diagonal"

### Key Takeaway
```jsx
const { onAction, sendAction } = useAgentActions();
// onAction: listen events from agent
// sendAction: send events to agent
// Same hook, both directions, one channel
```
