# Trash Panda Heist

A side-view sneaking game. One file, `index.html`, no build step, no backend, no AWS.

- **Never change the raccoon's look.** `panda()` copies the honey board's raccoon shape for shape. He may only bob, tilt as he waddles, blink, swing his tail and lift his feet. Loot goes in the sack, never on his body. `look()` in `dev/test.js` compares him with `dev/original.svg`.
- `night(n)` builds a random warehouse, `step()` runs it, `guard()` is the guard's brain, `SNACKS` holds points and weights.
- Weight makes him slower (`speed()`) and his footsteps louder. A tossed snack makes a big noise and the guard goes to look.
- Preview: `trash-panda-heist` in `~/Projects/.claude/launch.json`, port 8774. `#debug` on localhost exposes `window.__h`. Load `dev/test.js` there and run `table({})` for a simple bot's win rate by night.
- Public on GitHub Pages: https://badideamaria.github.io/trash-panda-heist/. A push to `main` goes live, so ask the owner before pushing.
