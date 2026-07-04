# Vocal Bridge SDK & CLI Reference

## Installation

### Python
```bash
pip install vocal-bridge
```

### JavaScript/TypeScript
```bash
npm install @vocalbridgeai/sdk @vocalbridgeai/react
```

## Authentication

### CLI
```bash
vb auth login
```

### Environment
```bash
export VOCAL_BRIDGE_API_KEY="sk-..."
```

## CLI Commands

### Agent Management
```bash
# Create agent
vb agent create \
  --prompt my-prompt.md \
  --client-actions actions.json \
  --style Chatty \
  --deploy web|phone|both \
  --greeting "Hello!" \
  --ai-agent ai-agent.json

# List agents
vb agent list

# Select agent
vb agent select <agent-id>

# Set prompt
vb prompt set <prompt-text>
```

### Outbound Calling
```bash
vb call <phone-number>
```

### Evaluation
```bash
vb eval <session-id> --objective "<objective>"
```

### Sessions
```bash
# List recent sessions
vb session list

# Get session details
vb session get <session-id>

# Get latest session
vb session latest
```

## React SDK

### Provider (Layout Level)
```jsx
import { VocalBridgeProvider } from '@vocalbridgeai/react';

export default function Layout({ children }) {
  return (
    <VocalBridgeProvider
      options={{ auth: { tokenUrl: '/api/token' } }}
    >
      {children}
    </VocalBridgeProvider>
  );
}
```

### Hook: useAgentActions (Voice in App pattern)
```jsx
import { useAgentActions } from '@vocalbridgeai/react';

function MyComponent() {
  const { onAction, sendAction } = useAgentActions();

  // Listen for events FROM the voice agent
  useEffect(() => onAction('action_name', (payload) => {
    // Update UI based on agent action
  }), [onAction]);

  // Send events TO the voice agent
  const handleClick = () => {
    sendAction('user_action', { key: 'value' });
  };
}
```

### Hook: useAIAgent (Voice for Agent pattern)
```jsx
import { useAIAgent } from '@vocalbridgeai/react';

function MyApp() {
  useAIAgent({
    onQuery: async (query) => {
      // Forward to your existing agent
      const answer = await yourAgent.ask(query);
      return answer;  // spoken back to user
    },
  });
  return <VoiceUI />;
}
```

## AI Agent Config (`ai-agent.json`)
```json
{
  "enabled": true,
  "description": "What your agent is good at (determines delegation)",
  "verbatim": false
}
```

## Client Actions Schema (`actions.json`)
```json
{
  "agent_to_app": ["action_1", "action_2"],
  "app_to_agent": ["action_3", "action_4"]
}
```

## Agent Styles

| Style | Backend | Use case |
|-------|---------|----------|
| `Chatty` | OpenAI real-time model | General conversation |
| `Listener` | — | Never speaks, just transcribes + coaches |

## Helper Functions (Python, từ course notebooks)

```python
# Mint a voice session token
token = mint_token(agent_id)

# Thin CLI wrapper
vb = VocalBridgeCLI()

# Render in-notebook widget
voice_widget(token, use_ai_agent=True)

# Start query server (for agent pattern)
server_url = start_query_server(answer_function)

# Place call (for tool pattern)
result = place_call(purpose, phone_number)

# Stream transcript
for event in stream_call_transcript(session_id):
    print(f"{event.speaker}: {event.text}")

# Download recording
recording = download_recording(session_id)

# Eval session
report = eval_session(session_id, objective)
```
