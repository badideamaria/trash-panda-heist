# Trash Panda Heist

A side-view sneaking game. One file, `index.html`, no build step. The shared Top 10 has a small backend.

- **Never change the raccoon's look.** `panda()` copies the honey board's raccoon shape for shape. He may only bob, tilt as he waddles, blink, swing his tail and lift his feet. Loot goes in the sack, never on his body. `look()` in `dev/test.js` compares him with `dev/original.svg`.
- `night(n)` builds a random warehouse, `step()` runs it, `guard()` is the guard's brain, `SNACKS` holds points and weights.
- Weight makes him slower (`speed()`) and his footsteps louder. A tossed snack makes a big noise and the guard goes to look.
- Preview: `trash-panda-heist` in `~/Projects/.claude/launch.json`, port 8774. `#debug` on localhost exposes `window.__h`. Load `dev/test.js` there and run `table({})` for a simple bot's win rate by night.
- Public on GitHub Pages: https://badideamaria.github.io/trash-panda-heist/. A push to `main` goes live, so ask the owner before pushing.

Top 10 notes:
- `scores-backend/` holds the Lambda, `deploy.sh` (safe to run again) and `scores_admin.py` (`list`, `delete ABC`, `delete ABC 1200`, `reset-limits`; `--test` for the test list).
- It runs in the owner's family AWS account (`family-maria` profile, us-east-2, tagged `project=trash-panda-heist`). Never the business account.
- `localhost:8774` can only use the test list, and the public site only the real one. The Claude artifact copy can't reach either and says so.
- Keep only 3 letters, the haul, the night and the date: the players are kids. A determined person can fake a score, so fix fakes with `delete`.
