# FB2 Trainer

> [!WARNING]
> **This is AI slop.** Almost all of this code was generated with an AI
> assistant and has not been properly reviewed, cleaned up or fleshed out.
> It's a personal learning tool, not a finished product: expect rough edges,
> bugs and wrong answers. Double-check anything you learn here against the
> official sources.

A local learning app for the theory exam of the Austrian **Befähigungsausweis
Fahrtbereich 2 (FB2)**: practice exams, practice by chapter with spaced
repetition, the full question catalogue, statistics, and a "Lichter & Signale"
module.

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python ≥ 3.11 and the backend
  dependencies for you)
- [Node.js](https://nodejs.org) 22.6 or newer, plus
  [pnpm](https://pnpm.io) (npm works too)

## Run it

```sh
git clone <repo-url> fb2
cd fb2
uv run run.py --open
```

The first start installs the frontend dependencies and builds the frontend,
then serves the app on http://127.0.0.1:8000.

Options:

| Command | What it does |
|---|---|
| `uv run run.py` | serve the app on http://127.0.0.1:8000 |
| `uv run run.py dev` | development mode with hot reload on http://127.0.0.1:5173 |
| `--open` | open the browser |
| `--port 9000` | use a different backend port |
| `--build` / `--no-build` | always / never rebuild the frontend |

Your progress is saved locally in `var/progress.db` (git-ignored). To use a
different file, set `FB2_DB=/path/to/file.db`. The server only listens on
127.0.0.1.

## Tests

```sh
uv run pytest            # backend
pnpm --dir frontend test # frontend
```
