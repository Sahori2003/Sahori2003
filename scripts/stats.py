"""Draws the stats, top-languages and streak cards. Standard library only.
Uses the GITHUB_TOKEN that Actions issues for each run, so no personal token is stored."""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = os.environ.get('GITHUB_USER', 'Sahori2003')
OUT = os.environ.get('OUT_DIR', 'dist')
TZ = timezone(timedelta(hours=3))  # Amman, UTC+3 all year
THEMES = {
    '': dict(bg='#FFFFFF', line='#D5DEE9', ui='#0E7490', por='#7C3AED', acc='#059669', txt='#0F172A', mut='#64748B'),
    '-dark': dict(bg='#0A101F', line='#1E2A44', ui='#22D3EE', por='#A78BFA', acc='#10B981', txt='#F1F5F9', mut='#94A3B8'),
}
PALETTE = ['#06B6D4', '#8B5CF6', '#10B981', '#F59E0B', '#EF4444', '#6366F1', '#EC4899', '#84CC16']


def gql(query, **variables):
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        json.dumps({'query': query, 'variables': variables}).encode(),
        {'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'], 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get('errors'):
        sys.exit('GraphQL error: ' + json.dumps(d['errors']))
    return d['data']['user']


def fetch():
    u = gql('''query($u:String!){user(login:$u){createdAt pullRequests{totalCount} issues{totalCount}
      repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount nodes{stargazerCount
      languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}''', u=USER)
    repos = u['repositories']['nodes']
    langs = {}
    for r in repos:
        for e in r['languages']['edges']:
            langs[e['node']['name']] = langs.get(e['node']['name'], 0) + e['size']
    now = datetime.now(TZ)
    days, commits = {}, 0
    for y in range(int(u['createdAt'][:4]), now.year + 1):
        c = gql('''query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b){
          totalCommitContributions contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}''',
                u=USER, a=f'{y}-01-01T00:00:00Z', b=f'{y}-12-31T23:59:59Z')['contributionsCollection']
        commits += c['totalCommitContributions']
        for w in c['contributionCalendar']['weeks']:
            for d in w['contributionDays']:
                days[d['date']] = d['contributionCount']
    return dict(commits=commits, prs=u['pullRequests']['totalCount'], issues=u['issues']['totalCount'],
                repos=u['repositories']['totalCount'], stars=sum(r['stargazerCount'] for r in repos),
                langs=langs, days=days, today=now.date().isoformat())


def streaks(days, today):
    """Total, current and longest streak. An empty today does not break the streak yet."""
    today = date.fromisoformat(today)
    past = {date.fromisoformat(k): v for k, v in days.items()}
    past = {k: v for k, v in past.items() if k <= today}
    longest = run = 0
    d = min(past, default=today)
    while d <= today:
        run = run + 1 if past.get(d, 0) else 0
        longest = max(longest, run)
        d += timedelta(1)
    d, cur = (today if past.get(today, 0) else today - timedelta(1)), 0
    while past.get(d, 0):
        cur += 1
        d -= timedelta(1)
    return sum(past.values()), cur, longest


def text(x, y, s, size, fill, anchor='start', weight=400):
    return (f'<text x="{x:g}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(str(s))}</text>')


def card(w, h, body, C, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{escape(label)}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,Liberation Mono,monospace">'
            f'<rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="12" fill="{C["bg"]}" stroke="{C["line"]}" '
            f'stroke-width="1.5"/>{body}</svg>\n')


def render(D):
    total, cur, longest = streaks(D['days'], D['today'])
    out = {}
    for suf, C in THEMES.items():
        b = text(28, 42, 'GITHUB.STATS', 16, C['ui'], weight=700)
        for i, (k, v) in enumerate([('Commits', D['commits']), ('Pull requests', D['prs']), ('Issues', D['issues']),
                                    ('Public repositories', D['repos']), ('Stars earned', D['stars'])]):
            b += text(28, 82 + i * 30, k, 15, C['mut']) + text(472, 82 + i * 30, f'{v:,}', 16, C['txt'], 'end', 700)
        out['stats' + suf] = card(500, 230, b, C, 'GitHub stats')

        b = text(28, 42, 'TOP.LANGUAGES', 16, C['ui'], weight=700)
        top = sorted(D['langs'].items(), key=lambda t: -t[1])[:8]
        size = sum(D['langs'].values()) or 1
        x = 28.0
        b += '<clipPath id="r"><rect x="28" y="62" width="444" height="12" rx="6"/></clipPath><g clip-path="url(#r)">'
        for i, (_, v) in enumerate(top):
            b += f'<rect x="{x:.1f}" y="62" width="{444 * v / size:.1f}" height="12" fill="{PALETTE[i]}"/>'
            x += 444 * v / size
        b += '</g>'
        for i, (k, v) in enumerate(top):
            cx, cy = 28 + (i % 2) * 230, 108 + (i // 2) * 30
            b += f'<circle cx="{cx + 5}" cy="{cy - 5}" r="5" fill="{PALETTE[i]}"/>'
            b += text(cx + 18, cy, k, 13, C['txt']) + text(cx + 214, cy, f'{100 * v / size:.1f}%', 13, C['mut'], 'end')
        out['langs' + suf] = card(500, 230, b, C, 'Top languages')

        b = ''
        for i, (k, v, col) in enumerate([('Total contributions', total, C['por']), ('Current streak', cur, C['acc']),
                                         ('Longest streak', longest, C['ui'])]):
            cx = round(1180 * (2 * i + 1) / 6)
            b += text(cx, 84, f'{v:,}', 46, col, 'middle', 700) + text(cx, 122, k, 17, C['mut'], 'middle')
            if i:
                b += f'<path d="M{1180 * i / 3:.0f} 36V124" stroke="{C["line"]}" stroke-width="1.5"/>'
        out['streak' + suf] = card(1180, 160, b, C, 'Contribution streak')
    os.makedirs(OUT, exist_ok=True)
    for n, s in out.items():
        with open(os.path.join(OUT, n + '.svg'), 'w', encoding='utf8', newline='\n') as f:
            f.write(s)


if __name__ == '__main__':
    render(fetch())
