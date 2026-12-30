# Free AI bot (Telegram)

Chat, images, files (MD/DOCX/PDF/XLSX/CSV/HTML), scripted videos, voice/photo/document input — on free model tiers.

Vercel project `free-ai-bot` (root `ai-bot/`). Supabase tables `aibot_*`, RPC `aibot()`.

## Env (Vercel → Settings → Environment Variables)
Set by Claude: `SUPABASE_URL`, `SUPABASE_ANON`, `AIBOT_DB_KEY`.
Set by the owner (never paste keys in chat):
- `AIBOT_TOKEN` — from @BotFather (required)
- `GEMINI_API_KEY` — aistudio.google.com/app/apikey (main model, sees photos)
- `GROQ_API_KEY` — console.groq.com/keys (fallback model + voice recognition)
- `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` (Workers AI permission) — images + fallback
- `OPENROUTER_API_KEY` — optional extra fallback

Then open `https://<domain>/api/setup` once: sets the webhook, commands and descriptions.
