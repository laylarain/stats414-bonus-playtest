#!/usr/bin/env python3
"""Run the 40 AI playtester trials with Claude Code driving Claude in Chrome.

Every trial is a separate `claude -p` process started in a brand-new empty temp folder, so
- no conversation history, CLAUDE.md, or auto memory carries over between trials;
- the only tools are the Claude in Chrome browser tools (built-in file/shell/web tools are off),
  so the agent can only judge the game by playing it in the browser.

Run from the repo root on the Mac with Chrome open and the Claude in Chrome extension signed in:

    python3 tools/run_ai_trials.py --only 1          # pilot: run 1 only, then check the log
    caffeinate -i python3 tools/run_ai_trials.py     # all remaining runs; keeps the Mac awake

Finished trials are skipped, so you can stop with Ctrl-C and re-run to resume.
Outputs:
    logs/ai_sessions/raw/<trial_id>.jsonl   full machine-readable transcript (stream-json)
    logs/ai_sessions/<trial_id>.md          readable transcript (submit these)
    data/ai_ratings.csv                     scores, model, effort, date filled in per trial
"""
import argparse, csv, datetime, json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'logs', 'ai_sessions', 'raw')
MD = os.path.join(ROOT, 'logs', 'ai_sessions')
RATINGS = os.path.join(ROOT, 'data', 'ai_ratings.csv')
ORDER = os.path.join(ROOT, 'data', 'ai_run_order.csv')
PROMPTS = os.path.join(ROOT, 'protocol', 'ai_prompts')
PLAYED_RE = re.compile(r'PLAYED:\s*moves\s*=\s*(\d+)\s*;\s*completed\s*=\s*(yes|no)', re.I)
SCORE_RE = re.compile(r'engagement\s*=\s*(\d+)\s*;\s*functionality\s*=\s*(\d+)\s*;\s*willingness_to_continue\s*=\s*(\d+)', re.I)


def build_cmd(args, prompt):
    return [args.claude, '-p', prompt,
            '--chrome',
            '--model', args.model,
            '--effort', args.effort,
            '--tools', '',                                   # no built-in tools (no file/shell/web fetch)
            '--allowedTools', 'mcp__claude-in-chrome__*',    # browser tools run without prompting
            '--permission-mode', args.permission_mode,
            '--max-turns', str(args.max_turns),
            '--output-format', 'stream-json', '--verbose',
            '--no-session-persistence']


def short(x, n=400):
    s = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + ' …'


def to_markdown(tid, prompt, events, args, started, ended):
    init = next((e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), {})
    result = next((e for e in reversed(events) if e.get('type') == 'result'), {})
    out = [f'# AI playtester session: {tid}', '',
           f'- Agent: Claude Code (`claude -p --chrome`) driving the Claude in Chrome extension',
           f'- Model: {init.get("model", args.model)}  |  Effort: {args.effort}',
           f'- Started: {started}  |  Ended: {ended}',
           f'- Turns: {result.get("num_turns", "?")}  |  Duration: {round(result.get("duration_ms", 0) / 1000)} s  |  Error: {result.get("is_error", "?")}',
           '- Fresh session: new `claude -p` process in an empty temp folder, session persistence off',
           '', '## Prompt (user)', '', '```', prompt, '```', '', '## Transcript', '']
    step = 0
    for e in events:
        t = e.get('type')
        content = (e.get('message') or {}).get('content') or []
        if isinstance(content, str):
            content = [{'type': 'text', 'text': content}]
        if t == 'assistant':
            for c in content:
                if c.get('type') == 'text' and c.get('text', '').strip():
                    out += ['**Agent:**', '', c['text'].strip(), '']
                elif c.get('type') == 'tool_use':
                    step += 1
                    name = c.get('name', '').replace('mcp__claude-in-chrome__', '')
                    out.append(f'{step}. `{name}` {short(c.get("input", {}), 300)}')
        elif t == 'user':
            for c in content:
                if c.get('type') == 'tool_result':
                    parts = c.get('content')
                    if isinstance(parts, list):
                        txt = ' '.join(p.get('text', '') for p in parts if p.get('type') == 'text')
                        imgs = sum(1 for p in parts if p.get('type') == 'image')
                    else:
                        txt, imgs = str(parts or ''), 0
                    note = (f' [{imgs} screenshot(s)]' if imgs else '')
                    if txt.strip() or note:
                        out.append(f'   - result{note}: {short(txt.strip(), 300)}')
    out += ['', '## Final answer', '', (result.get('result') or '(no final answer)').strip(), '']
    return '\n'.join(out)


def update_ratings(tid, scores, model, effort, date, played=None):
    rows = list(csv.DictReader(open(RATINGS)))
    fields = list(rows[0].keys())
    for extra in ('moves_played', 'completed'):
        if extra not in fields:
            fields.insert(fields.index('log_file'), extra)
    for r in rows:
        for extra in ('moves_played', 'completed'):
            r.setdefault(extra, '')
        if r['trial_id'] == tid:
            r.update(model=model, effort=effort, date=date)
            if played:
                r.update(moves_played=played[0], completed=played[1].lower())
            if scores:
                e, f, w = map(int, scores)
                r.update(engagement=e, functionality=f, willingness_to_continue=w, total=e + f + w)
    with open(RATINGS, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)


def done(tid):
    p = os.path.join(MD, f'{tid}.md')
    return os.path.exists(p) and SCORE_RE.search(open(p).read().split('## Final answer')[-1] or '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', help='comma-separated run numbers, e.g. 1 or 1,2,3')
    ap.add_argument('--model', default='sonnet')
    ap.add_argument('--effort', default='low')
    ap.add_argument('--max-turns', type=int, default=200)
    ap.add_argument('--timeout-min', type=int, default=30)
    ap.add_argument('--permission-mode', default='default',
                    help='use bypassPermissions only if the pilot stalls on permission prompts')
    ap.add_argument('--claude', default=shutil.which('claude') or 'claude')
    ap.add_argument('--redo', action='store_true', help='re-run trials even if already finished')
    args = ap.parse_args()

    os.makedirs(RAW, exist_ok=True)
    runs = list(csv.DictReader(open(ORDER)))
    if args.only:
        keep = {int(x) for x in args.only.split(',')}
        runs = [r for r in runs if int(r['run_order']) in keep]

    for r in runs:
        tid = r['trial_id']
        if done(tid) and not args.redo:
            print(f'[{r["run_order"]:>2}] {tid}: already done, skipping'); continue
        prompt = open(os.path.join(PROMPTS, f'{tid}.txt')).read()
        work = tempfile.mkdtemp(prefix='playtest-')          # empty folder: nothing to read, no memory
        started = datetime.datetime.now().isoformat(timespec='seconds')
        print(f'[{r["run_order"]:>2}] {tid}: running ({started}) …', flush=True)
        raw_path = os.path.join(RAW, f'{tid}.jsonl')
        try:
            with open(raw_path, 'w') as fh:
                subprocess.run(build_cmd(args, prompt), cwd=work, stdout=fh, stderr=subprocess.STDOUT,
                               timeout=args.timeout_min * 60)
        except subprocess.TimeoutExpired:
            print(f'     timed out after {args.timeout_min} min (partial log kept)')
        finally:
            shutil.rmtree(work, ignore_errors=True)
        ended = datetime.datetime.now().isoformat(timespec='seconds')
        events = []
        for line in open(raw_path):
            try: events.append(json.loads(line))
            except ValueError: pass
        md = to_markdown(tid, prompt, events, args, started, ended)
        open(os.path.join(MD, f'{tid}.md'), 'w').write(md)
        init = next((e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), {})
        final = next((e.get('result') or '' for e in reversed(events) if e.get('type') == 'result'), '')
        m = SCORE_RE.search(final)
        pl = PLAYED_RE.search(final)
        update_ratings(tid, m.groups() if m else None, init.get('model', args.model), args.effort, started[:10],
                       pl.groups() if pl else None)
        print(f'     scores: {m.groups() if m else "NOT FOUND - check " + os.path.relpath(raw_path, ROOT)}', flush=True)
        if pl:
            flag = '' if (pl.group(2).lower() == 'yes' or int(pl.group(1)) >= 35) else '   <-- STOPPED EARLY'
            print(f'     played: moves={pl.group(1)} completed={pl.group(2)}{flag}', flush=True)
        else:
            print('     played: NOT REPORTED', flush=True)
        time.sleep(3)


if __name__ == '__main__':
    main()
