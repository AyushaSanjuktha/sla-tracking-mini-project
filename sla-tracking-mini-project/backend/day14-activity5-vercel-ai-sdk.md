# Day 14 — Activity 5: Vercel AI SDK Concepts and Stack Mapping

**Status:** Documentation only. No Vercel AI SDK packages were installed, and no
Next.js application was added.

**Purpose:** Understand how the Vercel AI SDK's `streamText` and `useChat`
concepts work, then map those ideas onto this project's existing FastAPI +
Gemini backend and React + Vite frontend. Activity 6 implements the mapped
design.

---

## 1. Why streaming matters

Without streaming, an AI request behaves like a normal API call:

1. The browser sends a request.
2. The server calls the model.
3. The server waits for the complete answer.
4. The browser receives the whole answer at once.

That is simple, but the user stares at a loading state until the model finishes.

With streaming:

1. The browser sends a request.
2. The server calls the model.
3. The model returns small pieces of text as they are generated.
4. The server forwards each piece immediately.
5. The browser appends each piece to the assistant message.

The result feels faster, shows progress, and can be cancelled while it is still
running. This project already has the backend building blocks for streaming in
`ticket_api/streaming.py`; Activity 6 adds an HTTP endpoint and a React client
for it.

---

## 2. What the Vercel AI SDK is

The Vercel AI SDK is a TypeScript toolkit for building AI features in web
applications. It is not a model and it does not replace Gemini, OpenAI, or
another provider. It provides a common interface for calling models and
streaming their output.

Typical packages:

| Package | Role |
|---|---|
| `ai` | Core functions such as `streamText` and `generateText`. |
| `@ai-sdk/react` | React helpers such as `useChat`. |
| `@ai-sdk/google` | Google Gemini provider integration. |

A typical Next.js application uses all three:

- A server route handler calls `streamText`.
- The route converts the result into a streaming HTTP response.
- A React component uses `useChat` to send messages and render the stream.

The important point is that the SDK is split into **server-side generation** and
**client-side chat state**. Those are two separate responsibilities, and we can
implement both without adopting the SDK.

---

## 3. `streamText` — server-side token streaming

`streamText` starts a model call and returns a result object immediately. The
result exposes streams and metadata that the server can forward to the browser.

A simplified Next.js example looks like this:

```ts
// Conceptual example only — not added to this repository.
import { google } from "@ai-sdk/google";
import { convertToModelMessages, streamText } from "ai";

export async function POST(request: Request) {
  const { messages } = await request.json();

  const result = streamText({
    model: google("gemini-3.5-flash-lite"),
    system: "You are a concise support assistant.",
    messages: convertToModelMessages(messages),
    temperature: 0.2,
    maxOutputTokens: 512,
    abortSignal: request.signal,
  });

  return result.toUIMessageStreamResponse();
}
```

Key ideas:

- **`model`** selects the provider and model.
- **`system`** sets behavior that is not part of the visible conversation.
- **`messages`** contains the conversation history.
- **`temperature`** controls randomness.
- **`maxOutputTokens`** limits the response length.
- **`abortSignal`** lets the request be cancelled.
- **`result.toUIMessageStreamResponse()`** turns the result into a streaming
  HTTP response for the client.

`streamText` does not render UI. It produces a stream. The route handler decides
how that stream is sent over HTTP.

### Useful result properties

The result object can expose:

- `textStream` — an async iterable of text chunks.
- `fullStream` — a richer stream of events, including text and tool events.
- `usage` — token usage after the call finishes.
- `finishReason` — why generation stopped.

For this project we only need the text chunks and a completion signal.

### How this maps to our backend

Our backend already has:

```text
ticket_api/streaming.py
├── stream_text(...)          # sync generator
└── stream_text_async(...)    # async generator
```

Activity 6 will add multi-turn variants:

```text
ticket_api/streaming.py
├── stream_contents(...)          # sync, accepts list[types.Content]
└── stream_contents_async(...)    # async, accepts list[types.Content]
```

These functions play the same role as `streamText`:

| Vercel AI SDK | This project |
|---|---|
| `streamText({ model, messages, system })` | `stream_contents_async(contents, system_instruction=...)` |
| `google("gemini-...")` | `genai.Client(...)` using `GEMINI_API_KEY` and `GEMINI_MODEL` |
| `temperature` | `types.GenerateContentConfig(temperature=...)` |
| `maxOutputTokens` | `types.GenerateContentConfig(max_output_tokens=...)` |
| `abortSignal` | FastAPI request cancellation / async generator cleanup |
| `result.textStream` | the async generator's yielded text chunks |

The Gemini call is made with `client.aio.models.generate_content_stream(...)`.
Each response chunk is reduced to text, and empty chunks are skipped.

---

## 4. `useChat` — client-side chat state

`useChat` is a React hook that manages the browser side of a chat conversation.
It does not call Gemini directly. It sends the message history to a server route
and consumes the streamed response.

A simplified example:

```tsx
// Conceptual example only — not added to this repository.
import { useChat } from "@ai-sdk/react";

export function ChatPanel() {
  const {
    messages,
    sendMessage,
    status,
    error,
    stop,
  } = useChat({ api: "/api/chat" });

  return (
    <section>
      {messages.map((message) => (
        <article key={message.id}>
          <strong>{message.role}</strong>
          <p>{message.parts.map((part) => part.text).join("")}</p>
        </article>
      ))}

      {status === "streaming" && <button onClick={stop}>Stop</button>}
      {error && <p role="alert">{error.message}</p>}

      <button onClick={() => sendMessage({ text: "How do I reset my VPN?" })}>
        Send
      </button>
    </section>
  );
}
```

Key ideas:

- **`messages`** is the conversation history.
- **`sendMessage`** sends a new user message and starts the request.
- **`status`** reports whether the assistant is idle, submitting, streaming, or
  in an error state.
- **`error`** contains a user-facing failure.
- **`stop`** cancels the current request.
- **`regenerate`** (not shown) asks for another response to the last message.

In newer AI SDK versions, the hook focuses on conversation state and transport;
the input field is managed by the component. In older versions, the hook also
provided input handlers such as `handleInputChange` and `handleSubmit`. The
concept is the same: the hook owns the chat state machine.

### How this maps to our frontend

Activity 6 will add a custom hook:

```text
frontend/src/hooks/useChatStream.ts
```

It will expose the same core ideas without the SDK:

| `useChat` concept | Our `useChatStream` equivalent |
|---|---|
| `messages` | `messages` state |
| `sendMessage` | `sendMessage(content)` |
| `status` | `"idle" \| "streaming" \| "error"` |
| `error` | `error` string |
| `stop` | `stop()` using `AbortController` |
| `regenerate` | out of scope for this activity |
| transport to `/api/chat` | `streamChat()` in `src/api/client.ts` |

The hook will append a user message, create an empty assistant message, call the
streaming API client, and append each delta to the assistant message.

---

## 5. End-to-end flow comparison

### Vercel AI SDK + Next.js

```text
Browser
  └── useChat
        ├── POST /api/chat with message history
        └── reads the streamed response

Next.js route handler
  ├── receives messages
  ├── calls streamText({ model, messages, system })
  └── returns result.toUIMessageStreamResponse()

Gemini
  └── streams text chunks back through the route to the browser
```

### This project — FastAPI + React + Vite

```text
Browser
  └── useChatStream
        ├── streamChat() in src/api/client.ts
        ├── POST /chat with message history + JWT
        └── reads SSE frames with fetch + ReadableStream

FastAPI
  ├── authenticates the user
  ├── validates the message list
  ├── converts messages to Gemini types.Content
  ├── calls streaming.stream_contents_async(...)
  └── returns StreamingResponse with text/event-stream

Gemini
  └── streams text chunks through the async generator to the browser
```

The responsibilities are the same. Only the implementation language and the
transport details differ.

---

## 6. Our chosen SSE contract

Activity 6 will use Server-Sent Events (SSE) over a `POST` request.

Each event is a small block of text ending with a blank line:

```text
event: delta
data: {"text":"Hello"}

event: delta
data: {"text":" there"}

event: done
data: {}

event: error
data: {"detail":"Gemini rate limit reached. Please wait and try again later."}
```

Event meanings:

| Event | Meaning |
|---|---|
| `delta` | A piece of assistant text to append. |
| `done` | Generation finished normally. |
| `error` | Generation failed after the response started. |

Why not use the browser's `EventSource` API?

- `EventSource` only supports `GET` requests.
- It cannot send an `Authorization: Bearer ...` header.
- It cannot send a JSON request body containing the message history.

Instead, the frontend will use:

```text
fetch("/chat", { method: "POST", headers, body })
  → response.body.getReader()
  → TextDecoder
  → parse SSE events
```

This is the same general approach `useChat` uses internally: a streaming HTTP
response is read incrementally and converted into UI updates.

---

## 7. Why we are not adding the Vercel AI SDK or Next.js

The existing application is:

- **Backend:** Python, FastAPI, SQLAlchemy, Gemini via `google-genai`.
- **Frontend:** React 19, TypeScript, Vite, React Router.

Adding the Vercel AI SDK would not remove the Python Gemini integration. It
would add a TypeScript/Node-oriented AI layer beside it. Adding Next.js would
create a second application and duplicate routing, authentication, and API
responsibilities. Both changes are unnecessary for this activity and conflict
with the instruction to avoid a second app, avoid duplicate features, and avoid
unnecessary dependencies.

What we deliberately borrow from the SDK:

- The separation between server-side generation and client-side chat state.
- Incremental rendering of assistant text.
- A message history sent with each request.
- Status, error, and cancellation handling.
- A streaming HTTP response instead of waiting for the full answer.
- The idea of a transport function that hides SSE parsing from the UI.

What we deliberately do not copy:

- The Next.js route handler.
- The SDK's UI message stream format.
- Provider packages such as `@ai-sdk/google`.
- SDK-specific message part structures.

---

## 8. Detailed concept mapping

| Vercel AI SDK | This project | Notes |
|---|---|---|
| `streamText` | `streaming.stream_contents_async` | Server-side Gemini streaming. |
| `generateText` | `llm.generate_text` | Non-streaming Gemini call, already used by Activities 1–3. |
| `google("gemini-...")` | `genai.Client` + `GEMINI_API_KEY` | The key stays on the server. |
| `system` | `system_instruction` | Fixed support-assistant instructions. |
| `messages` | `ChatRequest.messages` | `user` and `assistant` roles from the client. |
| `convertToModelMessages` | `chat.to_gemini_contents` | Converts to Gemini `user` / `model` roles. |
| `temperature` | `GenerateContentConfig.temperature` | Planned value: `0.2`. |
| `maxOutputTokens` | `GenerateContentConfig.max_output_tokens` | Planned value: `512`. |
| `abortSignal` | FastAPI cancellation + `AbortController` | Client stops reading and the generator is closed. |
| `result.toUIMessageStreamResponse()` | `StreamingResponse(..., media_type="text/event-stream")` | SSE frames instead of the SDK format. |
| `result.textStream` | async generator of text chunks | Empty chunks are skipped. |
| `useChat` | `useChatStream` hook | Manages messages, status, error, stop. |
| `sendMessage` | `sendMessage(content)` | Appends the user message and starts streaming. |
| `status` | `"idle" \| "streaming" \| "error"` | Kept deliberately small. |
| `error` | `error` string | Displayed with `role="alert"`. |
| `stop` | `AbortController.abort()` | Cancels the fetch and the server stream. |
| `onFinish` | optional | Not required; chat messages are not persisted. |

---

## 9. Planned Activity 6 implementation files

This section records the mapping so Activity 6 can follow it directly.

### Backend

| File | Responsibility |
|---|---|
| `ticket_api/chat.py` | Chat schemas/helpers, `to_gemini_contents`, SSE formatting, streaming generator. |
| `ticket_api/streaming.py` | Add `stream_contents` and `stream_contents_async` while keeping the existing text helpers. |
| `ticket_api/main.py` | Add `POST /chat`. |
| `ticket_api/llm_http.py` | Map Gemini errors to HTTP responses. |

### Frontend

| File | Responsibility |
|---|---|
| `src/api/client.ts` | `ChatMessage` type, `streamChat()` transport, SSE parsing, auth handling. |
| `src/hooks/useChatStream.ts` | Chat state machine equivalent to `useChat`. |
| `src/components/ChatPanel.tsx` | Message list, input, send/stop controls, error display. |
| `src/pages/ChatPage.tsx` | Protected `/chat` page. |
| `src/App.tsx` | Add the `/chat` route. |
| `src/pages/TicketListPage.tsx` | Add an “Ask AI” navigation link. |

### Backend chat flow

```text
POST /chat
  → get_current_user
  → validate ChatRequest
  → llm.validate_config()
  → chat.to_gemini_contents(messages)
  → StreamingResponse(chat.stream_chat_sse(contents))
        → streaming.stream_contents_async(...)
              → Gemini generate_content_stream
        → event: delta / event: done / event: error
```

### Frontend chat flow

```text
ChatPanel
  → useChatStream.sendMessage(text)
      → append user message
      → append empty assistant message
      → streamChat(messages, { onDelta, signal })
          → fetch POST /chat
          → read response.body
          → parse SSE
          → onDelta(text) appends to assistant message
      → status = "idle" or "error"
```

---

## 10. Security and privacy notes

- `GEMINI_API_KEY` must stay on the backend. It must never be placed in a
  `VITE_*` environment variable.
- `/chat` requires the existing JWT authentication.
- Message count and content length are validated before calling Gemini.
- Chat messages are not stored in the database.
- The backend does not expose raw API keys or full provider responses.
- The client treats streamed text as plain text, not HTML.
- Chat history is kept in React state and is lost on page reload.
- Rate limiting for AI endpoints is not part of this activity.

---

## 11. Beginner-friendly glossary

| Term | Meaning |
|---|---|
| Token | A small piece of text produced by a language model. |
| Streaming | Sending tokens to the browser as they are generated. |
| SSE | Server-Sent Events; a text format for pushing events over HTTP. |
| Chunk | One piece of a streamed response. |
| Async generator | A Python function that yields values over time and is consumed with `async for`. |
| ReadableStream | The browser API for reading a response body incrementally. |
| `AbortController` | The browser API for cancelling an in-flight request. |
| System instruction | Server-side guidance that shapes the model's behavior. |
| Structured output | Asking the model to return JSON matching a schema. |

---

## 12. Key takeaway

`streamText` and `useChat` are useful because they separate two concerns:

1. **Server:** generate and stream model output.
2. **Client:** hold conversation state and render chunks as they arrive.

This project already has the server-side streaming primitive and the React
application. Activity 6 connects them with a FastAPI `/chat` endpoint and a
custom React hook. We adopt the concepts, not the SDK dependency or the Next.js
framework.

---

## 13. References

- Vercel AI SDK — Generating text: <https://ai-sdk.dev/docs/ai-sdk-core/generating-text>
- Vercel AI SDK — Chatbot guide: <https://ai-sdk.dev/docs/ai-sdk-ui/chatbot>
- Vercel AI SDK — `useChat` reference: <https://ai-sdk.dev/docs/reference/ai-sdk-ui/use-chat>
- Google Gen AI SDK for Python: <https://googleapis.github.io/python-genai/>
- MDN — Using server-sent events: <https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events>
- MDN — `ReadableStream`: <https://developer.mozilla.org/en-US/docs/Web/API/ReadableStream>
