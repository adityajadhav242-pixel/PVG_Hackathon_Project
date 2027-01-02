# ForwardTrace

ForwardTrace helps college offices and students trace scholarship forwards and compare message details with the latest office record. Admins manage notices, people, forwards, notes, reports, and documents; students check messages and view their own group messages. The core checker and fixed, role-specific demo chatbot work offline. Voice, extraction, and document checking are optional online features.

See [development_plan.md](./development_plan.md) for the full requirements and [instructions.md](./instructions.md) for repository rules.

## Run locally on Windows

1. Create a private `.env` from the example only if one does not already exist:

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   ```

   Set a private `SECRET_KEY` and `ADMIN_PASSWORD` in `.env`. Add a `GOOGLE_API_KEY` only if you want to enable online AI features. Do not replace an existing `.env`.

2. Install the dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   npm --prefix frontend install
   ```

3. In one PowerShell terminal, seed the configured college and start the API:

   ```powershell
   Push-Location backend
   ..\.venv\Scripts\python.exe -m app.seed
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```

4. In a second terminal, start the web app:

   ```powershell
   Push-Location frontend
   npm run dev
   ```

   Open the local URL printed by Vite. The seeded admin uses `ADMIN_USERNAME` and `ADMIN_PASSWORD`; seeded student IDs use the configured college code and their PIN is `SEED_STUDENT_PIN`.

The first seed creates demo data. Seeding again leaves existing data unchanged. `python -m app.seed --reset` replaces the configured college's data; use it only when you intend to reset the demo.

## Validate changes

Backend tests can be run with an in-memory SQLite database and AI disabled:

```powershell
$env:SECRET_KEY = 'test-secret-key-with-at-least-32-characters'
$env:DATABASE_URL = 'sqlite://'
$env:GOOGLE_API_KEY = ''
$env:ADMIN_PASSWORD = 'temporary-test-password'
$env:SEED_STUDENT_PIN = '123456'
Push-Location backend
..\.venv\Scripts\python.exe -m pytest tests -q
Pop-Location
```

Frontend checks:

```powershell
Push-Location frontend
npm run build
npm run lint
Pop-Location
```

## Security and offline behavior

- Never commit `.env`, database files, or uploaded documents.
- Authentication uses HTTP-only cookies; normal admin and student endpoints enforce their respective roles and college scope.
- The chatbot uses fixed demo questions and hardcoded answers based on `samples/seed.json`; it does not call an AI provider. Chat history is private to the signed-in user and session.
- Voice, extraction, and document reading require an online AI configuration.
- Approving a correction note updates its source message to the latest office value and recalculates the tree. Rejecting a note does not change message data.
- The Documents page provides a downloadable, scholarship-specific multi-forward CSV sample and a preview/import flow.
- When offline mode is enabled or the API key is missing, AI endpoints are blocked with a clear message. Local documents can still be saved; the checker and other core workflows remain available.
