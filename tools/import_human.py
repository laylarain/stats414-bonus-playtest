"""Merge returned player CSVs (data/human_raw/P#_ratings_completed.csv) into data/human_ratings.csv
and check that each player followed their assigned order. Run from repo root."""
import csv, glob, os, re
SLUG = {'Water Sort': 'water-sort', 'Gem Match': 'gem-match', '2048': '2048', 'Retroban (Sokoban)': 'retroban'}
rows = list(csv.DictReader(open('data/human_ratings.csv')))
fields = list(rows[0].keys())
assign = {(r['player'], r['game']): r for r in csv.DictReader(open('study/assignment.csv'))}
for path in sorted(glob.glob('data/human_raw/P*_ratings_completed.csv')):
    p = re.match(r'(P\d+)', os.path.basename(path)).group(1)
    got = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    issues = []
    for i, g in enumerate(got, 1):
        game, v = SLUG[g['game'].strip()], 'v' + g['version'].strip()[-1]
        a = assign[(p, game)]
        exp_pos = 1 if a['play_first'] == v else 2
        if int(g['order']) != i: issues.append(f'row {i} order column says {g["order"]}')
        for r in rows:
            if r['player'] == p and r['game'] == game and r['version_code'] == v:
                if int(r['play_position']) != exp_pos: issues.append(f'{game} {v} position mismatch')
                e, f, w = (int(g[k]) for k in ('engagement_1to10', 'functionality_1to10', 'willingness_to_continue_1to10'))
                r.update(engagement=e, functionality=f, willingness_to_continue=w, total=e + f + w,
                         notes=(g.get('notes_optional') or '').strip())
    print(p, 'imported', len(got), 'ratings', '| issues: ' + '; '.join(issues) if issues else '| order OK')
with open('data/human_ratings.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)
