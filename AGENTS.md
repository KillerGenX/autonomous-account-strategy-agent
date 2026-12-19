# AccountPilot — Workspace Agent Guidelines

1. **Design Contract:** Read `DESIGN.md` at the repository root before making any frontend, PDF, or PPTX design changes.
2. **Anti-Slop Enforcement:** Follow the global anti-slop rules (`~/.gemini/config/rules/`) and invoke installed skills (`unslop`, `impeccable`, `ui-ux-pro-max`, `design-taste-frontend`, `taste-copywriting`, and **Mobbin**) when designing or auditing UI.
3. **Domain Output Standard:** Keep UI menus concise in English; default all generated Account Plans, KYC profiles, Pitch Decks, and Outreach drafts to executive **Bahasa Indonesia + IDR** (with `EN`/`USD` toggle).
4. **Hard Technical Guardrails:**
   - Never use `next/font/google` (fails with `ECONNRESET` on local network).
   - Never commit `.env`, `.env.local`, API keys, or `*.db`.
   - Keep Public Demo Mode (`demo-public`) isolated from Authenticated Live RLS users (who always start at `0` accounts).
   - Always stop `next dev` before running `npm run build`, and verify both `pytest -v` and `npm run build` pass before pushing.
