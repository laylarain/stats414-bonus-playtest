"""STATS 414 bonus: AI vs human playtest analysis.

Usage (from repo root):  python3 analysis/analyze.py
Reads data/ai_ratings.csv and data/human_ratings.csv (human rows with blank scores are ignored),
writes tables and figures to analysis/output/. Needs pandas, scipy, matplotlib.
"""
import os, warnings
warnings.filterwarnings('ignore', category=RuntimeWarning)
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'analysis', 'output')
os.makedirs(OUT, exist_ok=True)

GAMES = ['water-sort', 'gem-match', '2048', 'retroban']
GNAME = {'water-sort': 'Water Sort', 'gem-match': 'Gem Match', '2048': '2048', 'retroban': 'Retroban'}
CATS = ['engagement', 'functionality', 'willingness_to_continue', 'total']
CNAME = {'engagement': 'Engagement', 'functionality': 'Functionality',
         'willingness_to_continue': 'Willingness to continue', 'total': 'Total (/30)'}
CHANGE = {'water-sort': 'Objective-first instructions', 'gem-match': 'Falling/cascade animation',
          '2048': 'Second stat row removed', 'retroban': 'Easier level 1 (60 → 25 moves)'}
COL = {'Human': '#257de0', 'AI': '#f47230'}          # validated categorical slots 1-2
INK, INK2, GRID = '#191919', '#666666', '#e6e6e6'


def load():
    ai = pd.read_csv(os.path.join(ROOT, 'data', 'ai_ratings.csv'))
    ai = ai.dropna(subset=['engagement', 'functionality', 'willingness_to_continue']).copy()
    ai['rater'] = 'AI'
    ai['total'] = ai[['engagement', 'functionality', 'willingness_to_continue']].sum(axis=1)
    ai['over_cap'] = ai['moves_played'] > 35
    # Gem Match always ends after its own 20-move budget; agents coded that ending inconsistently.
    ai['played_full'] = np.where(ai.game == 'gem-match', ai.moves_played >= 20,
                                 (ai.completed.str.lower() == 'yes') | (ai.moves_played >= 35))
    hu = pd.read_csv(os.path.join(ROOT, 'data', 'human_ratings.csv'))
    for c in ['engagement', 'functionality', 'willingness_to_continue']:
        hu[c] = pd.to_numeric(hu[c], errors='coerce')
    hu = hu.dropna(subset=['engagement', 'functionality', 'willingness_to_continue']).copy()
    hu['rater'] = 'Human'
    hu['total'] = hu[['engagement', 'functionality', 'willingness_to_continue']].sum(axis=1)
    return ai, hu


def summary(df):
    long = df.melt(id_vars=['rater', 'game', 'version_label'], value_vars=CATS, var_name='category', value_name='score')
    s = long.groupby(['rater', 'game', 'version_label', 'category'])['score'].agg(['mean', 'std', 'count']).reset_index()
    return s


def effects(ai, hu):
    rows = []
    for g in GAMES:
        for c in CATS:
            r = {'game': g, 'category': c}
            a_o = ai[(ai.game == g) & (ai.version_label == 'original')][c]
            a_m = ai[(ai.game == g) & (ai.version_label == 'modified')][c]
            r['ai_original'], r['ai_modified'] = a_o.mean(), a_m.mean()
            r['ai_delta'] = a_m.mean() - a_o.mean()
            r['ai_n'] = f'{len(a_o)}/{len(a_m)}'
            if a_o.nunique() + a_m.nunique() > 2 or a_o.mean() != a_m.mean():
                r['ai_welch_p'] = stats.ttest_ind(a_m, a_o, equal_var=False).pvalue if (a_o.std() + a_m.std()) > 0 else np.nan
                r['ai_mannwhitney_p'] = stats.mannwhitneyu(a_m, a_o, alternative='two-sided').pvalue
            if len(hu):
                h = hu[hu.game == g].pivot_table(index='player', columns='version_label', values=c)
                if {'original', 'modified'} <= set(h.columns):
                    h = h.dropna()
                    d = h['modified'] - h['original']
                    r['human_original'], r['human_modified'] = h['original'].mean(), h['modified'].mean()
                    r['human_delta'], r['human_n'] = d.mean(), len(d)
                    if len(d) > 1 and d.std() > 0:
                        r['human_paired_t_p'] = stats.ttest_rel(h['modified'], h['original']).pvalue
                    if len(d) > 1 and (d != 0).any():
                        r['human_wilcoxon_p'] = stats.wilcoxon(d).pvalue
                    r['same_direction'] = np.sign(r['human_delta']) == np.sign(r['ai_delta'])
            rows.append(r)
    return pd.DataFrame(rows)


def order_effects(hu):
    if not len(hu):
        return pd.DataFrame()
    rows = []
    for g in GAMES:
        h = hu[hu.game == g]
        for c in CATS:
            p = h.pivot_table(index='player', columns='version_label', values=c)
            if not {'original', 'modified'} <= set(p.columns):
                continue
            first = h[h.play_position == 1].set_index('player')['version_label']
            d = (p['modified'] - p['original']).rename('delta').to_frame().join(first.rename('played_first'))
            for k, grp in d.groupby('played_first'):
                rows.append({'game': g, 'category': c, 'played_first': k, 'n': len(grp), 'mean_delta': grp.delta.mean()})
    return pd.DataFrame(rows)


def style(ax):
    for s in ['top', 'right', 'left']:
        ax.spines[s].set_visible(False)
    ax.spines['bottom'].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9, length=0)
    ax.grid(axis='x', color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def fig_deltas(eff, have_h):
    cats = ['engagement', 'functionality', 'willingness_to_continue']
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2), sharey=True)
    ys = np.arange(len(GAMES))[::-1]
    raters = (['Human'] if have_h else []) + ['AI']
    off = {'Human': 0.14, 'AI': -0.14} if have_h else {'AI': 0}
    lim = max(1.5, np.nanmax(np.abs(eff[[c for c in ['ai_delta', 'human_delta'] if c in eff]].values)) + 0.5)
    for ax, c in zip(axes, cats):
        e = eff[eff.category == c].set_index('game').loc[GAMES]
        ax.axvline(0, color=INK2, lw=1)
        for r in raters:
            col = 'human_delta' if r == 'Human' else 'ai_delta'
            ax.scatter(e[col], ys + off[r], s=70, color=COL[r], edgecolor='white', linewidth=2, zorder=3, label=r)
        ax.set_title(CNAME[c], fontsize=11, color=INK, loc='left')
        ax.set_xlim(-lim, lim)
        style(ax)
    axes[0].set_yticks(ys)
    axes[0].set_yticklabels([f'{GNAME[g]}\n{CHANGE[g]}' for g in GAMES], fontsize=9, color=INK)
    fig.supxlabel('Modified − original (mean score difference, 1–10 scale)', fontsize=10, color=INK2)
    fig.suptitle('Effect of each modification: human players vs AI agent' if have_h else
                 'Effect of each modification on AI agent ratings', fontsize=13, color=INK, x=0.01, ha='left')
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    if len(raters) > 1:
        h, l = axes[0].get_legend_handles_labels()
        fig.legend(h, l, frameon=False, fontsize=10, loc='upper right', ncol=2, bbox_to_anchor=(0.99, 0.99))
    fig.savefig(os.path.join(OUT, 'fig1_effects.png'), dpi=200)
    plt.close(fig)


def fig_means(s):
    raters = [r for r in ['Human', 'AI'] if r in set(s.rater)]
    fig, axes = plt.subplots(len(raters), 4, figsize=(12, 3.3 * len(raters)), sharey=True, squeeze=False)
    cats = ['engagement', 'functionality', 'willingness_to_continue']
    vers = [('original', '#9c9c9c'), ('modified', None)]
    for i, r in enumerate(raters):
        for j, g in enumerate(GAMES):
            ax = axes[i][j]
            x = np.arange(3)
            for k, (v, c) in enumerate(vers):
                d = s[(s.rater == r) & (s.game == g) & (s.version_label == v)].set_index('category').loc[cats]
                ax.bar(x + (k - 0.5) * 0.38, d['mean'], width=0.34, color=c or COL[r],
                       yerr=d['std'].fillna(0), error_kw=dict(ecolor=INK2, lw=1, capsize=0), label=v.capitalize())
            ax.set_xticks(x)
            ax.set_xticklabels(['Engage', 'Function', 'Continue'], fontsize=9)
            ax.set_ylim(0, 11)
            ax.set_title(f'{GNAME[g]} · {r}', fontsize=10, color=INK, loc='left')
            for sp in ['top', 'right']:
                ax.spines[sp].set_visible(False)
            ax.grid(axis='y', color=GRID, lw=0.8); ax.set_axisbelow(True)
            ax.tick_params(colors=INK2, length=0)
            if j == 3:
                ax.legend(frameon=False, fontsize=8, loc='upper right', ncol=2, bbox_to_anchor=(1, 1.02))
    fig.suptitle('Mean ratings by version (bars = mean, lines = ±1 SD)', fontsize=13, color=INK, x=0.01, ha='left')
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, 'fig2_means.png'), dpi=200)
    plt.close(fig)


def md_table(df, floatfmt=2):
    df = df.copy()
    for c in df.columns:
        if df[c].dtype.kind == 'f':
            df[c] = df[c].map(lambda v: '' if pd.isna(v) else f'{v:.{floatfmt}f}')
    cols = list(df.columns)
    lines = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    lines += ['| ' + ' | '.join(str(v) for v in row) + ' |' for row in df.values]
    return '\n'.join(lines)


def main():
    ai, hu = load()
    have_h = len(hu) > 0
    both = pd.concat([ai, hu], ignore_index=True) if have_h else ai
    s = summary(both)
    eff = effects(ai, hu)
    s.to_csv(os.path.join(OUT, 'summary_means.csv'), index=False)
    eff.to_csv(os.path.join(OUT, 'effects.csv'), index=False)
    fig_deltas(eff, have_h)
    fig_means(s)

    rep = ['# Results summary (auto-generated by analysis/analyze.py)', '',
           f'AI trials with scores: {len(ai)} | Human ratings with scores: {len(hu)} '
           f'({hu.player.nunique() if have_h else 0} players)', '']
    rep += ['## Modified − original, by game and category', '']
    keep = ['game', 'category', 'ai_original', 'ai_modified', 'ai_delta', 'ai_mannwhitney_p']
    if have_h:
        keep += ['human_original', 'human_modified', 'human_delta', 'human_wilcoxon_p', 'same_direction']
    rep += [md_table(eff[[c for c in keep if c in eff]]), '']
    if have_h:
        cell = s[s.category != 'total'].pivot_table(index=['game', 'version_label', 'category'], columns='rater', values='mean').dropna()
        sub = eff[eff.category != 'total'].dropna(subset=['human_delta'])
        agree = (np.sign(sub.human_delta) == np.sign(sub.ai_delta)).sum()
        rep += ['## Human–AI agreement', '',
                f'- Direction of effect agrees in {agree} of {len(sub)} game × category comparisons.',
                f'- Correlation of the {len(cell)} cell means (game × version × category): '
                f'Pearson r = {cell.corr().iloc[0, 1]:.2f}, Spearman ρ = {cell.corr(method="spearman").iloc[0, 1]:.2f}.',
                f'- Mean absolute gap between human and AI cell means: {(cell.Human - cell.AI).abs().mean():.2f} points.',
                f'- Spread of scores (SD across all ratings): humans {hu[CATS[:3]].stack().std():.2f}, AI {ai[CATS[:3]].stack().std():.2f}.', '']
        oe = order_effects(hu)
        if len(oe):
            oe.to_csv(os.path.join(OUT, 'human_order_effects.csv'), index=False)
            rep += ['## Human order effects (mean modified − original, by which version was played first)', '',
                    md_table(oe[oe.category == 'total']), '']
    rep += ['## AI data-quality notes', '',
            f'- Trials over the 35-move cap: {", ".join(ai[ai.over_cap].trial_id) or "none"}.',
            f'- Trials that did not play the full budget (and did not complete): '
            f'{", ".join(ai[~ai.played_full].trial_id) or "none"}.',
            '- Gem Match `completed` is self-reported inconsistently; use `played_full` (20-move budget used) instead.', '']
    sens = ai[~ai.over_cap]
    if len(sens) < len(ai):
        e2 = effects(sens, pd.DataFrame())
        rep += ['Sensitivity check, AI effects excluding over-cap trials (total score):', '',
                md_table(e2[e2.category == 'total'][['game', 'ai_original', 'ai_modified', 'ai_delta', 'ai_n']]), '']
    open(os.path.join(OUT, 'results_summary.md'), 'w').write('\n'.join(rep))
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
