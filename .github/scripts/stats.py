"""Genera dist/stats.svg: un panel animado de estadísticas de GitHub (tema morado).

Uso en GitHub Actions:  GH_TOKEN=... python3 .github/scripts/stats.py lauths12 dist/stats.svg
Uso local con datos de prueba:  python3 stats.py --demo salida.svg
"""
import json, math, os, sys, urllib.request, datetime, html, random

FONT = "'JetBrains Mono','Fira Code',Consolas,Menlo,'DejaVu Sans Mono','Courier New',monospace"
PURPLES = ["#c792ff", "#a78bfa", "#f0abfc", "#8b5cf6", "#e879f9", "#7c3aed", "#d8b4fe", "#6d28d9"]

QUERY = """
query($login:String!){
  user(login:$login){
    name login
    repositoriesContributedTo(first:1, contributionTypes:[COMMIT,PULL_REQUEST,REPOSITORY]){ totalCount }
    pullRequests{ totalCount }
    followers{ totalCount }
    issues{ totalCount }
    repositories(first:100, ownerAffiliations:OWNER, isFork:false, orderBy:{field:PUSHED_AT,direction:DESC}){
      nodes{ stargazerCount
        languages(first:10, orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name } } } }
    }
    contributionsCollection{
      totalCommitContributions restrictedContributionsCount totalPullRequestReviewContributions
      contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount date } } }
    }
  }
}"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req) as r:
        res = json.load(r)
    if "errors" in res:
        raise SystemExit(res["errors"])
    u = res["data"]["user"]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return {
        "name": u["name"] or u["login"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "contributed": u["repositoriesContributedTo"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "reviews": cc["totalPullRequestReviewContributions"],
        "total": cc["contributionCalendar"]["totalContributions"],
        "langs": langs,
        "days": [(d["date"], d["contributionCount"]) for d in days],
    }


def demo():
    random.seed(3)
    start = datetime.date.today() - datetime.timedelta(days=364)
    days = []
    for i in range(365):
        d = start + datetime.timedelta(days=i)
        c = 0 if random.random() < .55 else random.choice([1, 1, 2, 3, 5, 8])
        days.append((d.isoformat(), c))
    return {"name": "Laura Carretero", "stars": 9, "commits": 107, "prs": 27, "issues": 0,
            "contributed": 2, "followers": 6, "reviews": 0, "total": sum(c for _, c in days),
            "langs": {"C#": 6737, "HTML": 1061, "C++": 798, "ShaderLab": 523, "CSS": 514, "JavaScript": 368},
            "days": days}


def streaks(days):
    counts = [c for _, c in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur = 0
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1  # hoy todavía puede no tener contribuciones
    while i >= 0 and counts[i]:
        cur += 1
        i -= 1
    return cur, longest


def rank(s):
    """Mismo cálculo de nota que github-readme-stats (S, A+ ... C)."""
    exp = lambda x: 1 - 2 ** -x
    logn = lambda x: x / (1 + x)
    parts = [(2, exp(s["commits"] / 250)), (3, exp(s["prs"] / 50)), (1, exp(s["issues"] / 25)),
             (1, exp(s.get("reviews", 0) / 2)), (4, logn(s["stars"] / 50)), (1, logn(s.get("followers", 0) / 10))]
    pct = (1 - sum(w * v for w, v in parts) / sum(w for w, _ in parts)) * 100
    for t, lvl in zip([1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100], ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]):
        if pct <= t:
            return lvl, pct
    return "C", pct


def esc(s):
    return html.escape(str(s), quote=True)


def counter(x, y, value, delay, cls="num", anchor="end", steps=14, step=.07):
    """Número que cuenta desde 0 hasta value (fotogramas que se encienden uno tras otro)."""
    out = []
    for k in range(steps):
        t = k / (steps - 1)
        v = round(value * (1 - (1 - t) ** 3))
        d = delay + k * step
        if k < steps - 1:
            anim = f"animation:blip {step}s linear {d:.2f}s"
        else:
            anim = f"animation:appear .01s linear {d:.2f}s forwards"
        out.append(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}" style="opacity:0;{anim}">{v:,}</text>')
    return "".join(out)


def render(s, login):
    W, H = 860, 330
    grade, pct_rank = rank(s)
    prog = max(.03, (100 - pct_rank) / 100)

    css = f"""
text{{font-family:{FONT}}}
.dim{{fill:#7d6aa8;font-size:12px}} .lab{{fill:#efe6ff;font-size:14px}} .num{{fill:#f0abfc;font-size:15px;font-weight:bold}}
.h{{fill:#c792ff;font-size:14px;font-weight:bold}} .big{{fill:#efe6ff;font-size:26px;font-weight:bold}} .pr{{fill:#ff8ad8;font-size:14px}} .grade{{fill:#efe6ff;font-size:34px;font-weight:bold;opacity:0;transform-box:fill-box;transform-origin:center;animation:gpop .6s cubic-bezier(.3,1.6,.5,1) 1.8s forwards}}
.row{{opacity:0;animation:slide .45s ease-out forwards}}
.bar{{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow 1.1s cubic-bezier(.2,.8,.2,1) forwards}}
.shine{{animation:shine 3.5s ease-in-out infinite}}
.cell{{transform-box:fill-box;transform-origin:center;transform:scale(0);animation:pop .35s cubic-bezier(.3,1.6,.5,1) forwards}}
.ring{{animation:ring 1.6s cubic-bezier(.3,.8,.2,1) .6s forwards}}
.pulse{{animation:pulse 2.4s ease-in-out infinite}}
.spark{{stroke-dasharray:1400;stroke-dashoffset:1400;animation:draw 2.2s ease-out 1.6s forwards}}
.cur{{animation:blink 1s step-end infinite}} .flame{{animation:flick .5s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:bottom center}}
@keyframes slide{{from{{opacity:0;transform:translateX(-10px)}}to{{opacity:1;transform:none}}}}
@keyframes gpop{{from{{opacity:0;transform:scale(.3)}}to{{opacity:1;transform:scale(1)}}}}
@keyframes grow{{to{{transform:scaleX(1)}}}}
@keyframes pop{{to{{transform:scale(1)}}}}
@keyframes blip{{0%,100%{{opacity:1}}}}
@keyframes appear{{to{{opacity:1}}}}
@keyframes ring{{to{{stroke-dashoffset:{(1 - prog) * 2 * math.pi * 46:.1f}}}}}
@keyframes pulse{{0%,100%{{opacity:.35}}50%{{opacity:.9}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes blink{{50%{{opacity:0}}}}
@keyframes shine{{0%{{transform:translateX(-50px);opacity:0}}15%{{opacity:.8}}55%{{transform:translateX(220px);opacity:0}}100%{{transform:translateX(220px);opacity:0}}}}
@keyframes flick{{from{{transform:scaleY(1)}}to{{transform:scaleY(1.25)}}}}
@keyframes type{{to{{width:290px}}}}
@media (prefers-reduced-motion:reduce){{*{{animation-duration:.01s!important;animation-delay:0s!important}}}}
"""
    p = []
    p.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    p.append(f"""<defs>
<filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#000" opacity=".35"/></pattern>
<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#7c3aed"/><stop offset="1" stop-color="#f0abfc"/></linearGradient>
<linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="typeclip"><rect x="40" y="44" height="22" width="0" style="animation:type .9s steps(32) forwards"/></clipPath>
</defs><style>{css}</style>""")
    # ventana
    p.append(f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="12" fill="#120b22" stroke="#3b2a5c"/>')
    p.append(f'<path d="M.5 30V12.5a12 12 0 0 1 12-12H{W-12.5}a12 12 0 0 1 12 12V30Z" fill="#1c1233"/><line x1="0" y1="30" x2="{W}" y2="30" stroke="#3b2a5c"/>')
    p.append('<circle cx="20" cy="15.5" r="6" fill="#ff5f57"/><circle cx="40" cy="15.5" r="6" fill="#febc2e"/><circle cx="60" cy="15.5" r="6" fill="#28c840"/>')
    p.append(f'<text x="{W/2}" y="20" text-anchor="middle" class="dim">~/{esc(login)} $ gh stats --live</text>')
    p.append('<text x="24" y="60" class="pr">❯</text>')
    p.append(f'<g clip-path="url(#typeclip)"><text x="42" y="60" class="lab">gh stats {esc(login)} --year --live</text></g>')

    # columna izquierda: estadísticas
    rows = [("★", "Stars earned", s["stars"]), ("◆", "Commits (last year)", s["commits"]),
            ("⇄", "Pull requests", s["prs"]), ("!", "Issues opened", s["issues"]),
            ("◎", "Contributed to", s["contributed"]), ("▲", "Contributions (year)", s["total"])]
    p.append(f'<text x="26" y="98" class="h" style="opacity:0;animation:appear .01s .8s forwards">GitHub stats</text>')
    y0 = 128
    for i, (ic, lab, v) in enumerate(rows):
        y = y0 + i * 29
        d = 0.9 + i * 0.12
        p.append(f'<g class="row" style="animation-delay:{d:.2f}s"><text x="26" y="{y}" class="h">{ic}</text>'
                 f'<text x="48" y="{y}" class="lab">{esc(lab)}</text>'
                 f'<line x1="48" y1="{y+9}" x2="300" y2="{y+9}" stroke="#2a1d47" stroke-dasharray="2 4"/></g>')
        p.append(counter(300, y, v, d + .25))

    # anillo de nivel
    cx, cy, r = 380, 200, 46
    circ = 2 * math.pi * r
    p.append(f'<circle cx="{cx}" cy="{cy}" r="{r+10}" fill="none" stroke="#c792ff" stroke-width="1" class="pulse"/>')
    p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#1c1233" stroke="#2a1d47" stroke-width="9"/>')
    p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#g)" stroke-width="9" stroke-linecap="round" '
             f'stroke-dasharray="{circ:.1f}" stroke-dashoffset="{circ:.1f}" transform="rotate(-90 {cx} {cy})" class="ring" filter="url(#glow)"/>')
    p.append(f'<text x="{cx}" y="{cy-14}" text-anchor="middle" class="dim">RANK</text>')
    p.append(f'<text x="{cx}" y="{cy+20}" text-anchor="middle" class="grade" filter="url(#glow)">{esc(grade)}</text>')

    # columna derecha: lenguajes
    lx = 478
    p.append(f'<text x="{lx}" y="98" class="h" style="opacity:0;animation:appear .01s .8s forwards">Most used languages</text>')
    total = sum(s["langs"].values()) or 1
    top = sorted(s["langs"].items(), key=lambda kv: -kv[1])[:6]
    for i, (name, size) in enumerate(top):
        pct = 100 * size / total
        y = 128 + i * 30
        d = 1.0 + i * .15
        w = max(4, 186 * pct / (100 * top[0][1] / total))
        col = PURPLES[i % len(PURPLES)]
        p.append(f'<g class="row" style="animation-delay:{d:.2f}s"><text x="{lx}" y="{y}" class="lab">{esc(name)}</text></g>')
        p.append(f'<rect x="{lx+112}" y="{y-11}" width="186" height="12" rx="6" fill="#1c1233"/>')
        p.append(f'<clipPath id="bc{i}"><rect x="{lx+112}" y="{y-11}" width="{w:.1f}" height="12" rx="6"/></clipPath>')
        p.append(f'<g><rect x="{lx+112}" y="{y-11}" width="{w:.1f}" height="12" rx="6" fill="{col}" class="bar" style="animation-delay:{d+.1:.2f}s" filter="url(#glow)"/></g>')
        p.append(f'<g clip-path="url(#bc{i})"><rect x="{lx+112}" y="{y-11}" width="40" height="12" fill="url(#sh)" class="shine" style="opacity:0;animation-delay:{2.6+i*.25:.2f}s"/></g>')
        p.append(f'<text x="{W-24}" y="{y}" text-anchor="end" class="num" style="opacity:0;animation:appear .01s {d+1:.2f}s forwards">{pct:.1f}%</text>')

    # pie
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    p.append(f'<text x="24" y="{H-12}" class="dim">updated {stamp}</text>')
    p.append(f'<text x="{W-24}" y="{H-12}" text-anchor="end" class="pr">❯ <tspan class="cur">█</tspan></text>')
    p.append(f'<rect x="1" y="31" width="{W-2}" height="{H-32}" fill="url(#scan)" opacity=".45" pointer-events="none"/>')
    p.append("</svg>")
    return "\n".join(p)


if __name__ == "__main__":
    if sys.argv[1] == "--demo":
        out = sys.argv[2]
        svg = render(demo(), "lauths12")
    else:
        login, out = sys.argv[1], sys.argv[2]
        svg = render(fetch(login, os.environ["GH_TOKEN"]), login)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w").write(svg)
    print("ok", out)
