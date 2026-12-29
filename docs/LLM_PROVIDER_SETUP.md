# Real LLM provider setup

The chat assistant already supports an OpenAI-compatible `/chat/completions`
provider. The default is `mock`, which is offline and deterministic. A real
provider generates the condition-aware explanation/suggestions, but it must
ground them in the retrieved catalog resources and must keep the safety rules.

## Configuration

Set these in `backend/.env` for local development or in the deployment `.env`:

```bash
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=YOUR_KEY
LLM_MODEL=gpt-4o-mini
```

`LLM_BASE_URL` must be the API root; the client appends `/chat/completions`.

Examples:

| Provider | `LLM_BASE_URL` | Example model |
|----------|----------------|---------------|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | provider-specific model id |
| Local Ollama | `http://127.0.0.1:11434/v1` | `llama3.1` |
| Azure/OpenAI-compatible gateway | gateway root | deployment name |

For Ollama, set any non-empty `LLM_API_KEY` (for example `ollama`) because the
client sends a bearer header.

## Which free option should I use?

There is no hosted LLM that is genuinely unlimited, free, private, and guaranteed
medically correct. Pick based on where it runs:

- **No API bill, no quota, best privacy: local Ollama** on a machine with enough
  RAM/GPU. Recommended model for this project: `qwen2.5:7b-instruct` or
  `llama3.1:8b`; use a 3B model only if CPU speed is too slow.
  ```bash
  ollama pull qwen2.5:7b-instruct
  ollama serve
  ```
  Then set:
  ```bash
  LLM_PROVIDER=openai_compatible
  LLM_BASE_URL=http://127.0.0.1:11434/v1
  LLM_API_KEY=ollama
  LLM_MODEL=qwen2.5:7b-instruct
  ```
  In Docker Compose, use `LLM_BASE_URL=http://host.docker.internal:11434/v1`
  so the API container can reach Ollama on the host.
- **Cloud VM without a GPU:** a hosted free tier is more practical, but free
  tiers have rate limits and may change terms. Check the provider's data policy
  before sending health questions. Do not call a rate-limited tier "unlimited".
- **Param Rudra / GPU node:** run Ollama on the GPU allocation if the cluster
  permits it, or point `LLM_BASE_URL` at an approved institutional endpoint. Keep
  the API and model on the same node so prompts do not leave the cluster.

A 7B-8B local model can produce fluent suggestions, but it is not a clinician.
The application's citations, emergency prefix, and disclaimer remain mandatory,
and you should compare its answers against the retrieved resources before a demo
or evaluation.

Restart the API after changing settings. Check the startup/provider path with a
chat message; the response reports `provider` as `mock`, `openai_compatible`,
or `mock_fallback`.

## What the model receives

The provider receives:

- the user's chat question,
- screening urgency and whether emergency symptoms were detected,
- up to four retrieved resource snippets: title, type, summary, source name,
  website, and booking URL.

The system prompt tells the model to:

- use only that context,
- give a brief explanation and 2-4 practical suggestions,
- mention video/doctor resources by their `[n]` citations when present,
- state when professional/emergency care is needed,
- never diagnose, prescribe, invent links/videos/doctors, or claim certainty.

The application still appends the safety disclaimer and emergency warning
outside the model, so a model failure cannot remove them.

## Test

```bash
curl -X POST http://127.0.0.1:8000/api/v1/chat/conversations \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d "{}"

curl -X POST http://127.0.0.1:8000/api/v1/chat/conversations/1/messages \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"content":"I have high blood pressure. What videos and doctors should I look at?"}'
```

A successful real-provider reply has `"provider": "openai_compatible"`. If the
provider is down or misconfigured, the reply uses `mock_fallback`; the app does
not fail the chat request.

## Privacy and safety

- A real provider is an external data processor. Inform users and obtain the
  consent required in your jurisdiction.
- Chat prompts can include the user's question and catalog snippets. Do **not**
  include uploaded reports, names, contact details, or other identifiers in the
  prompt.
- Never put provider keys in client code or commit them to Git.
- Keep the offline mock provider for demos/tests and for deployments without an
  approved provider.
- Suggestions are educational, not a diagnosis or prescription. A clinician
  must assess personal medical decisions.

## Limitations

- No streaming responses yet.
- No vector database, reranker, or formal RAG evaluation yet.
- No tool-calling; the model cannot book appointments or fetch live availability.
- Real catalog ingestion still needs a licensed source or explicit permission.
- Videos/doctors are only returned as sources if they exist in the retrieved
  catalog; the model is instructed not to invent them.
