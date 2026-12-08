# Frontend Subsystem (`frontend/`)

React 19 + Vite + Tailwind CSS v4 **Support Desk Notebook** web interface with real-time SSE token and reasoning streaming, expandable tool call cards, theme switching, and a per-turn **"What the AI saw"** security and routing inspector.

## Key Files & Components

- [`package.json`](package.json) & [`vite.config.js`](vite.config.js) — Vite 6 build configuration (`react`, `@tailwindcss/vite`, `@base-ui/react`, `lucide-react`, `react-markdown`, `remark-gfm`) with `/api` dev proxy targeting `http://127.0.0.1:8000`.
- [`src/App.jsx`](src/App.jsx) — Root application state coordinating authentication, thread selection, SSE streaming, and inspector drawer state.
- [`src/api.js`](src/api.js) — HTTP & SSE client helpers communicating with [`../api/server.py`](../api/server.py).
- [`src/components/LoginScreen.jsx`](src/components/LoginScreen.jsx) — Account selector and login view for seeded demo accounts (`acc_free_101`, `acc_pro_202`, `acc_enterprise_303`).
- [`src/components/Sidebar.jsx`](src/components/Sidebar.jsx) — Thread list, new conversation creation, thread deletion, and account/session controls.
- [`src/components/ChatMessages.jsx`](src/components/ChatMessages.jsx) — Markdown message rendering, collapsible `Thinking` blocks, tool execution cards (`tool_start` / `tool_end`), and per-turn security/routing badges.
- [`src/components/SystemPromptDrawer.jsx`](src/components/SystemPromptDrawer.jsx) — Side drawer displaying the sanitized hardened system prompt and per-turn `turn_inspection` telemetry (Presidio PII masking, Prompt Guard 2 score, cache status, `<untrusted_user_input>` XML payload, and model tier).
- [`src/components/PaletteSwitcher.jsx`](src/components/PaletteSwitcher.jsx), [`src/components/CartographicBackdrop.jsx`](src/components/CartographicBackdrop.jsx), [`src/components/CollagePrimitives.jsx`](src/components/CollagePrimitives.jsx), and [`src/components/ui/`](src/components/ui/) — Notebook aesthetic primitives, theme switcher, and Base UI / Tailwind components.

## Connections to the Capstone

- Connects to [`../api/server.py`](../api/server.py) via `/api/accounts`, `/api/auth/login`, `/api/threads`, `/api/threads/{thread_id}`, and `/api/chat/stream`.
- When built (`npm run build`), the output in `dist/` is automatically served by FastAPI at `/`.

## Running & Building

From `customer_support_account_operations_agent/frontend`:

```bash
npm install
npm run dev      # Starts Vite dev server on port 5173 with /api proxy to :8000
npm run build    # Builds production bundle into dist/ (served by FastAPI)
```

---

[← Back to Project Overview](../README.md)
