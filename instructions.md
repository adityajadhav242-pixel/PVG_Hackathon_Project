Project rules
Read development_plan.md before any change. It is the source of truth; do not add features or dependencies it does not list.
Build one phase at a time, run it, and report what works and what fails.
The engine in backend/app/engine is pure Python: no database, network or AI imports. Run its tests after every change to it.
The core must work offline with an empty GOOGLE_API_KEY. All Gemini calls go through backend/app/ai/client.py.
The chatbot uses fixed role-specific demo questions and responses and does not call Gemini or read live college data. Only the server saves chat turns.
Follow development_plan.md section 8.1 for the supported prompts. Never expose PINs, hashes, secrets or file paths.
Every query filters by college_id. Check the role on every route.
Secrets come from .env only. Never print, hardcode or send them to the frontend. Do not edit .env.
No CDN links. Fonts and libraries are installed locally.
Keep files small and code simple. Ask before changing the database schema or an API route.
UI text is plain, sentence case. Status is always icon + word + colour.