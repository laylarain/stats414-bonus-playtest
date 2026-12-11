# STATS 414 Bonus Project: AI Agents as Playtesters

Can an LLM agent stand in for human A/B testers? Each of four open-source browser mini-games has an
**original** and a **modified** version that differ in one design element. An LLM agent (Claude in Chrome)
and six human players rate both versions on engagement, functionality and willingness to continue (1–10 each).

## The four modifications

| Game | Design element | Change in the modified version | Hypothesis |
|---|---|---|---|
| Water Sort | Instructions | Start-screen tip now leads with the objective: "Separate the colors — select a tube, then tap where you want to pour. You can only pour onto the **same color** or into an empty tube." (removed "Every deal is verified solvable.") | Objective-first instructions raise functionality/usability ratings |
| Gem Match | Visual feedback | Matched gems shrink away and gems visibly fall / drop in, step by step through each cascade (original updates the board instantly) | Visible cascades raise engagement and willingness to continue |
| 2048 | Interface (information density) | Second row of statistic blocks (Pts / move, Play time, Win moves) removed; Score, Best, Moves kept | A less cluttered HUD changes functionality/usability ratings |
| Retroban (Sokoban) | Difficulty | Level 1 (Novoban #1) has one box and one goal removed: optimal solution 60 → 25 moves (verified with `tools/sokosolve.py`) | An easier first level raises willingness to continue |

Everything else is identical between versions. The exact change for each game is one git commit; see
`git log` or `git diff <baseline>..HEAD -- games/<game>`.

## Repository layout

```
index.html                    landing page (links to all 8 versions)
games/<game>/v1, v2           the two versions; which one is original is in version_key.json
version_key.json              blinding key (seeded random, seed 414)
tools/sokosolve.py            BFS solver used to verify Retroban difficulty
tools/make_materials.py       generates player messages + AI session prompts for a given base URL
study/assignment.csv          human counterbalancing (seed 20261211): 3 original-first / 3 modified-first per game
study/player_messages.md      per-player instructions with links in assigned order
protocol/ai_session_prompts.md  the 40 AI-tester prompts in randomized run order (seed 4140)
data/human_ratings.csv        human scores (one row per player × game × version)
data/ai_ratings.csv           AI scores (one row per trial)
data/ai_run_order.csv         order the 40 AI sessions were run
logs/                         conversation logs (game-modification agent and every AI tester session)
analysis/                     analysis script and outputs
```

## Sources (pinned commits)

- Water Sort — [mashukui/web-games](https://github.com/mashukui/web-games) @ `b718ed3`
- Gem Match — [gamelabz/html5-game-match-3](https://github.com/gamelabz/html5-game-match-3) @ `54013e7`
- 2048 — [Hanazar-Games/2048-Original](https://github.com/Hanazar-Games/2048-Original) @ `d562362`
- Retroban — [607011/Retroban](https://github.com/607011/Retroban) @ `4769498`

Original licenses are kept in each game folder.

## Study harness (identical in both versions)

A small script added to the top of every game page:
- **Separates saved data for each version.** localStorage keys get a prefix from the page path, so a best score from one version never shows in the other.
- **`?fresh` clears saved data.** Opening a page with `?fresh` clears that version's saved data, so every human play and AI trial starts from a clean state.
- **Turns off service workers**, so players always get the current files.

Version folders are labeled `v1`/`v2`, not original/modified, so players and the agent are blind to the condition.

## Play rules (identical for humans and the AI agent, both versions)

Every play stops when the level/game is finished or after **35 moves**, whichever comes first.
- Water Sort: level 1.
- Gem Match: one game (20 moves); do not press "New Board".
- 2048: classic 4×4 board only, no "Watch AI".
- Retroban: Novoban level 1 only; do not view the solution.

Note: the original Retroban level 1 needs at least 60 moves, so it cannot be solved within the 35-move cap. The modified version (25-move solution) can be.

## Reproducing the experiment

1. **Host.** Push this repo to GitHub and turn on Pages (Settings → Pages → Deploy from branch → `main` / root).
   The site is `https://laylarain.github.io/stats414-bonus-playtest/`.
2. **Generate materials.** `python3 tools/make_materials.py https://<user>.github.io/stats414-bonus-playtest`
3. **AI A/B testing.** On a Mac/PC with Chrome open and the Claude in Chrome extension signed in, run
   `python3 tools/run_ai_trials.py --only 1` (pilot), then `caffeinate -i python3 tools/run_ai_trials.py`.
   Each of the 40 trials (order: `data/ai_run_order.csv`, prompts: `protocol/ai_prompts/`) is a separate
   `claude -p --chrome --model sonnet --effort low` process started in a new empty folder. That means:
   - no memory, CLAUDE.md or session history;
   - the only tools are the browser tools (`--tools ""`), so the agent can only play the game, not read its source.
   The script saves `logs/ai_sessions/<trial_id>.md` (readable transcript) and `raw/<trial_id>.jsonl` (full stream),
   and writes the scores, model, effort and date to `data/ai_ratings.csv`.
4. **Human testing.** Send each of the six players their block from `study/player_messages.md` (and their CSV from
   `study/player_csvs/`). Put the returned CSVs in `data/human_raw/` as `P#_ratings_completed.csv`, then run
   `python3 tools/import_human.py`. It fills `data/human_ratings.csv` and checks that each player followed their
   assigned order. Players must not have played either version before.
   Participant names are submitted only through the course Google Form; this public repo uses P1–P6.
5. **Analysis.** `python3 analysis/analyze.py` (needs pandas, scipy, matplotlib) → `analysis/output/`
   (`results_summary.md`, `effects.csv`, `fig1_effects.png`, `fig2_means.png`).

## Deliverables checklist

| Deliverable (Bonus_Project.docx) | Where |
|---|---|
| Source code: game versions | `games/` (one commit per modification) |
| Source code: AI agent | `tools/run_ai_trials.py` (+ prompts in `protocol/`) |
| Conversation logs (instructions + responses) | `logs/ai_sessions/` (40 trials), `logs/ai_pilot/`, `logs/modification_agent_log.md` |
| All human and AI scores, player order | `data/human_ratings.csv`, `data/ai_ratings.csv` |
| Short report | Submitted separately (not in this repo) |
| Reproduction instructions | This README |

## AI use

The game modifications, study harness and materials were produced with Claude (Opus 5.5, Claude app) in a session
that was separate from every A/B-testing session; see `logs/modification_agent_log.md`. The A/B tester was Claude Code driving the Claude in
Chrome extension (Sonnet, low effort; the modifier was Opus 5.5), with each trial in a fresh process with no memory or file access.
