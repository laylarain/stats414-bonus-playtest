"""Generate player messages and the 40 AI-tester session prompts.

Usage:  python3 tools/make_materials.py https://<user>.github.io/stats414-bonus-playtest
Outputs: study/player_messages.md, protocol/ai_session_prompts.md, data/ai_run_order.csv
"""
import csv, json, random, sys

BASE = sys.argv[1].rstrip('/')
KEY = json.load(open('version_key.json'))
GAMES = ['water-sort', 'gem-match', '2048', 'retroban']
NAME = {'water-sort': 'Water Sort', 'gem-match': 'Gem Match', '2048': '2048', 'retroban': 'Retroban (Sokoban)'}
PATH = {'water-sort': 'games/water-sort/{v}/water-sort/', 'gem-match': 'games/gem-match/{v}/',
        '2048': 'games/2048/{v}/', 'retroban': 'games/retroban/{v}/'}
# How much to play before rating -- identical for humans and the AI agent, and for both versions.
PLAY = {
    'water-sort': 'Play until you clear level 1, or for about 40 pours if you get stuck.',
    'gem-match': 'Play one full game (all 20 moves).',
    '2048': 'Play at least 60 moves, or until the game ends. Do not use the "Watch AI" button.',
    'retroban': 'Play level 1 only (the level shown when the game starts). Play until you solve it, or for about 120 moves if you get stuck. Do not switch levels or collections.',
}
RUBRIC = """Rate this version on three scales from 1 (very poor) to 10 (excellent):
1. Engagement: how engaging or fun the game was to play.
2. Functionality: how well the game works and how easy it is to understand and use (instructions, controls, feedback, any bugs or confusion).
3. Willingness to continue: how willing you would be to keep playing this game."""


def url(g, v):
    return f"{BASE}/{PATH[g].format(v=v)}?fresh"


# ---------- human player messages ----------
assign = list(csv.DictReader(open('study/assignment.csv')))
out = ["# Messages to send each player\n",
       "Fill in the participant's real name in data/human_ratings.csv; P1-P6 here are placeholders.\n"]
for p in sorted({r['player'] for r in assign}):
    rows = sorted([r for r in assign if r['player'] == p], key=lambda r: int(r['game_position']))
    out.append(f"\n---\n\n## {p}\n")
    out.append("Thanks for helping with my class project! You'll play 4 small browser games, each in two versions "
               "(8 short plays, about 30-40 minutes total). Please play in exactly this order, on a laptop/desktop if you can. "
               "After EACH version, before opening the next link, write down three scores from 1 (very poor) to 10 (excellent):\n"
               "- Engagement: how engaging or fun it was\n"
               "- Functionality: how well it works and how easy it is to understand and use\n"
               "- Willingness to continue: how willing you'd be to keep playing\n"
               "Plus one sentence on anything you liked or found confusing (optional).\n")
    n = 1
    for r in rows:
        g = r['game']
        out.append(f"\n**{NAME[g]}** - {PLAY[g]}")
        for v in (r['play_first'], r['play_second']):
            out.append(f"\n{n}. {NAME[g]}, version {v[-1]}: {url(g, v)}  ->  Engagement __ / Functionality __ / Continue __")
            n += 1
        out.append("")
    out.append("\nPlease don't look up or discuss the games with other players until you're done. Thank you!\n")
open('study/player_messages.md', 'w').write('\n'.join(out))

# ---------- AI tester prompts (one fresh session each) ----------
PROMPT = """You are an independent playtester evaluating a browser mini-game for a user-experience study.

Open this page in the browser: {url}

Play the game yourself, making real moves, before you judge it. {play}
Base your judgment only on what you see and experience while playing. Do not read the page source, do not visit any other website or repository, and do not look for other versions of the game.

When you have finished playing:
{rubric}

Reply with:
- A short play summary (what you did, how far you got, roughly how many moves).
- Pros and cons you noticed (bullet points).
- Your scores in exactly this format on the last line:
SCORES: engagement=<1-10>; functionality=<1-10>; willingness_to_continue=<1-10>"""

rng = random.Random(4140)
sessions = [(g, v, t) for g in GAMES for v in ('v1', 'v2') for t in range(1, 6)]
rng.shuffle(sessions)  # spread versions over time so drift doesn't line up with condition
lines = ["# AI playtester sessions (40)\n",
         "Run each in a NEW Claude in Chrome chat (no memory, not in any Project), in the run order below. "
         "Use the same model and effort for all 40 (different from the model that modified the games). "
         "Paste the prompt exactly. Save the full conversation as logs/ai_sessions/<trial_id>.md and copy the SCORES line into data/ai_ratings.csv.\n"]
with open('data/ai_run_order.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['run_order', 'trial_id', 'game', 'version_code', 'url'])
    for i, (g, v, t) in enumerate(sessions, 1):
        tid = f"{g}_{v}_t{t}"
        w.writerow([i, tid, g, v, url(g, v)])
        lines.append(f"\n---\n\n## Run {i}: {tid}\n\n```\n{PROMPT.format(url=url(g, v), play=PLAY[g], rubric=RUBRIC)}\n```\n")
open('protocol/ai_session_prompts.md', 'w').write('\n'.join(lines))
print('wrote study/player_messages.md, protocol/ai_session_prompts.md, data/ai_run_order.csv')
