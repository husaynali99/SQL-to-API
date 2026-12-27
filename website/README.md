# SQL-to-API Website & Documentation Architecture

## Architectural Decision: Modular Native ES Modules (Zero-Build)

Rather than introducing a heavy Node.js/React bundler for a Python-first developer tool, the website uses **native browser ES Modules** (`<script type="module">`) with strict separation of concerns:

```text
website/
├── index.html                           # Product Landing Page (/)
├── docs/
│   └── index.html                       # Classic 3-Column Documentation Portal (/docs)
├── src/
│   ├── styles/
│   │   ├── tokens.css                   # Centralized light-default & dark design tokens
│   │   └── base.css                     # Shared layout, typography, accessibility, print CSS
│   ├── utilities/
│   │   └── theme.js                     # OS-aware theme toggle, clipboard, reading progress
│   ├── content/
│   │   └── docs/
│   │       └── pages.js                 # Structured documentation content (separated from UI)
│   ├── components/
│   │   └── interactive/
│   │       ├── playground.js            # Reusable client-side SQL-to-API playground
│   │       └── workflow.js              # Animated request lifecycle & architecture explorer
│   └── pages/
│       ├── landing/
│       │   └── main.js                  # Landing page controller
│       └── documentation/
│           └── main.js                  # Documentation portal controller (sidebar, search, TOC)
└── README.md
```

## Preview Locally

```bash
python -m http.server 4173 --directory website
# Landing page:  http://127.0.0.1:4173/
# Documentation: http://127.0.0.1:4173/docs/
```
