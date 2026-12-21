"""원티드 이력서 JSON(wanted.json)으로 포트폴리오 페이지(index.html)를 만든다.

사용법:
    python3 build.py [wanted.json 경로] [--phone]

- 출력: 이 스크립트와 같은 폴더의 index.html (CSS, JS 포함 단일 파일)
- 템플릿: 같은 폴더의 template.html
- 휴대폰 번호는 기본으로 넣지 않는다. 넣으려면 --phone 을 붙인다.
- 원티드 내부 ID, 이미지 URL 등 표시에 쓰지 않는 값은 출력에 넣지 않는다.
"""

import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SRC = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Downloads/wanted.json"

# 개선 전후 수치. 값은 모두 wanted.json 경력 기술에 있는 숫자다.
# (항목, 회사, 이전 표기, 이후 표기, 이전 초, 이후 초)
METRICS = [
    ("보안 Alert 처리 시간 (중앙값)", "놀유니버스", "186.8분", "18.0분", 186.8 * 60, 18.0 * 60),
    ("WAF 차단 반영 시간", "놀유니버스", "3시간", "2분", 3 * 3600, 2 * 60),
    ("IDC WAF 차단 요청 처리", "놀유니버스", "6일", "45초", 6 * 86400, 45),
    ("TI 조회 시간", "놀유니버스", "34.3분", "36초", 34.3 * 60, 36),
    ("보안 이벤트 평균 대응 시간", "이글루코퍼레이션", "15분", "3분", 15 * 60, 3 * 60),
]
SAVINGS = [
    ("연 8,280만 원 절감", "Route53 DNS 로그 수집 구조 변경"),
    ("월 1,297만 원 절감", "Cloudflare, AWS WAF 로그 수집 최적화"),
]

# 프로젝트 본문에서 찾을 기술 이름. (표시 이름, 정규식) 순서가 칩 표시 순서다.
TOOLS = [
    ("Claude", r"Claude"), ("MCP", r"MCP"), ("Python", r"Python"), ("n8n", r"n8n"),
    ("Datadog", r"Datadog"), ("Splunk", r"Splunk"), ("SIEM", r"SIEM"),
    ("Cloudflare", r"Cloudflare"), ("Akamai", r"Akamai"), ("AWS WAF", r"AWS WAF"), ("IDC WAF", r"IDC WAF"),
    ("Recorded Future", r"Recorded Future"), ("VirusTotal", r"VirusTotal"), ("AbuseIPDB", r"AbuseIPDB"),
    ("EDR", r"EDR"), ("JA4", r"JA4"), ("Zscaler", r"Zscaler"), ("Prisma Access", r"Prisma Access"),
    ("GuardDuty", r"Guard[Dd]uty"), ("Security Hub", r"Security Hub"), ("CloudTrail", r"CloudTrail"),
    ("Route53", r"Route53"), ("Lambda", r"Lambda"), ("CloudWatch", r"Cloud[Ww]atch"),
    ("Firewall Manager", r"Firewall Manager"), ("BigQuery", r"Big[Qq]uery"), ("Looker Studio", r"Looker Studio"),
    ("Grafana", r"Grafana"), ("GraphQL", r"GraphQL"), ("Slack", r"Slack"), ("Jira", r"Jira"),
    ("SAP", r"SAP"), ("PHP", r"PHP"), ("MySQL", r"MySQL"),
]

# 대표 프로젝트: (제목 앞부분, 배경 문장 앞부분, [성과 문장 일부]). 문장은 wanted.json 원문 그대로 가져온다.
FEATURED = [
    # (제목 앞부분, 배경 문장 앞부분, [성과 문장 일부], 큰 숫자, 숫자 설명, 크기)
    ("AI 기반 보안 위협 분석 자동화", "SIEM Alert을 담당자가",
     ["AI Agent 개발 (Claude, MCP)", "역할별 Agent 11종", "Alert 처리 시간 90% 단축"],
     "90%", "Alert 처리 시간 단축", "l"),
    ("공격 차단 자동화", "WAF 차단 요청 시",
     ["한 번의 승인으로", "차단 반영 시간 단축"],
     "2분", "WAF 차단 반영 시간 (기존 3시간)", "s"),
    ("Datadog SIEM", "과다한 로그 비용",
     ["20여 종 보안 로그", "Route53 DNS 로그"],
     "연 8,280만 원", "DNS 로그 비용 절감", "m"),
    ("서비스 보안 가시성", "L7 DDoS, Bot Management",
     ["Cloudflare 서비스 도입", "Recorded Future(TI) 연동", "연간 1억 7780만 건"],
     "1억 7780만 건", "연간 대응한 위협", "m"),
]

SECTION_HEADS = {"배경 및 목적", "주요 성과", "핵심 기능", "개발 스택", "개발 배경", "구축 배경"}


def esc(s):
    return html.escape(s or "", quote=True)


def clean(s):
    """원티드 JSON의 HTML 엔티티(&amp;, &gt;)를 한 번 풀어 원문으로 되돌린다."""
    return html.unescape(s or "")


def ym(s):
    return s[:7].replace("-", ".") if s else ""


def months_label(n):
    y, m = divmod(n, 12)
    parts = []
    if y:
        parts.append(f"{y}년")
    if m:
        parts.append(f"{m}개월")
    return " ".join(parts) or "1개월 미만"


def parse_desc(text):
    """경력 기술 문자열을 담당 역할, 소제목, 목록으로 나눈다."""
    role = ""
    sections = []
    cur = None
    for line in clean(text).split("\n"):
        s = line.strip()
        if not s:
            continue
        if s.startswith("담당 역할:"):
            role = s.split(":", 1)[1].strip()
            continue
        head = s.rstrip(":").strip()
        if head in SECTION_HEADS:
            cur = {"head": head, "items": []}
            sections.append(cur)
            continue
        if cur is None:
            cur = {"head": "", "items": []}
            sections.append(cur)
        if s.startswith("- "):
            cur["items"].append({"text": s[2:].strip(), "subs": []})
        elif line[:1] in (" ", "\t") and cur["items"]:
            cur["items"][-1]["subs"].append(s)
        else:
            cur["items"].append({"text": s, "subs": []})
    return role, sections


def render_sections(sections):
    out = []
    for sec in sections:
        if sec["head"]:
            out.append(f'<h4>{esc(sec["head"])}</h4>')
        out.append("<ul>")
        for it in sec["items"]:
            sub = ""
            if it["subs"]:
                sub = "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in it["subs"]) + "</ul>"
            out.append(f'<li>{esc(it["text"])}{sub}</li>')
        out.append("</ul>")
    return "\n".join(out)


def find_tools(text):
    return [name for name, pat in TOOLS if re.search(r"(?<![A-Za-z])" + pat + r"(?![a-z])", text)]


def tags_html(tools, limit=None):
    shown = tools[:limit] if limit else tools
    return '<span class="tags">' + "".join(f'<span class="tag">{esc(t)}</span>' for t in shown) + "</span>"


def pick(lines, key):
    hits = [x for x in lines if key in x]
    if len(hits) != 1:
        raise SystemExit(f"대표 프로젝트 문장을 찾지 못했거나 여러 개입니다: {key!r} ({len(hits)}건)")
    return hits[0]


def period_of(c):
    return f'{ym(c["start_time"])} - {ym(c["end_time"]) if c["end_time"] else "재직중"}'


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    show_phone = "--phone" in sys.argv
    src = Path(args[0]) if args else DEFAULT_SRC
    d = json.loads(src.read_text(encoding="utf-8"))
    r = d["resume"]
    today = dt.date.today()
    careers = d["careers"]
    chrono = sorted(careers, key=lambda c: c["start_time"])

    def to_date(s):
        return dt.date.fromisoformat(s[:10]) if s else today

    t0 = to_date(chrono[0]["start_time"])
    span = (today - t0).days

    def pct(day):
        return (day - t0).days / span * 100

    # 경력 요약: 막대, 눈금, 정적 라벨
    seg_html, label_html = [], []
    for i, c in enumerate(chrono):
        s, e = to_date(c["start_time"]), to_date(c["end_time"])
        name = clean(c["company"]["name"])
        seg_html.append(
            f'<span class="seg seg-{i}" title="{esc(name)} {esc(period_of(c))}" '
            f'style="left:{pct(s):.3f}%;width:{pct(e) - pct(s):.3f}%"></span>'
        )
        label_html.append(
            f'<a class="tl-label" href="#career-{c["order"]}"><span class="sw seg-{i}"></span>'
            f'<b>{esc(name)}</b><span>{esc(period_of(c))}</span>'
            f'<span>{months_label(c["total_period"])}</span></a>'
        )
    ticks = []
    for y in range(t0.year + 1, today.year + 1):
        x = pct(dt.date(y, 1, 1))
        if 0 < x < 100:
            show = (y - t0.year) % 2 == 1 or y == today.year
            ticks.append(
                f'<span class="tick{"" if show else " minor"}" style="left:{x:.3f}%">{y if show else ""}</span>'
            )

    # 스크롤 연출에 쓰는 데이터 (표시용 값만 넣는다)
    data = {
        "start": t0.isoformat(),
        "today": today.isoformat(),
        "careers": [
            {
                "anchor": f'career-{c["order"]}',
                "name": clean(c["company"]["name"]),
                "start": c["start_time"][:10],
                "end": c["end_time"][:10] if c["end_time"] else None,
                "period": period_of(c),
                "months": months_label(c["total_period"]),
                "meta": " / ".join(
                    x for x in (clean(c.get("job_role")), clean(c.get("business_title"))) if x
                ),
                "projects": [
                    {
                        "title": clean(p["title"]),
                        "s": (p.get("start_time") or "")[:7],
                        "e": (p.get("end_time") or "")[:7],
                        "period": f'{ym(p.get("start_time"))} - {ym(p.get("end_time"))}'
                        if p.get("start_time") else "",
                    }
                    for p in sorted(c["projects"], key=lambda p: p.get("start_time") or "", reverse=True)
                ],
            }
            for c in chrono
        ],
        "metrics": [
            {"before": b, "after": a, "beforeText": bt, "afterText": at}
            for _, _, bt, at, b, a in METRICS
        ],
    }

    # 개선 전후 (자바스크립트가 없을 때는 최종 상태로 보인다)
    metric_rows = []
    for label, company, before_t, after_t, before_s, after_s in METRICS:
        ratio = after_s / before_s * 100
        metric_rows.append(
            f'<li class="metric"><div class="m-label"><b>{esc(label)}</b><span>{esc(company)}</span></div>'
            f'<div class="m-bars">'
            f'<div class="bar before"><i></i><em>{esc(before_t)}</em></div>'
            f'<div class="bar after"><i style="width:max(3px,calc((100% - var(--lab)) * {ratio / 100:.5f}))"></i><em>{esc(after_t)}</em></div>'
            f"</div></li>"
        )
    savings = "".join(f"<li><b>{esc(v)}</b><span>{esc(t)}</span></li>" for v, t in SAVINGS)

    # 경력 상세
    career_html = []
    tool_count = {}
    proj_index = {}
    for c in careers:
        projects = []
        for j, p in enumerate(c["projects"]):
            role, sections = parse_desc(p.get("description"))
            pperiod = f'{ym(p.get("start_time"))} - {ym(p.get("end_time"))}' if p.get("start_time") else ""
            is_open = " open" if (c["order"] == 0 and j == 0) else ""
            role_html = f'<p class="role">담당 역할: {esc(role)}</p>' if role else ""
            tools = find_tools(clean(p["title"]) + "\n" + clean(p.get("description")))
            for t in tools:
                tool_count[t] = tool_count.get(t, 0) + 1
            pid = f'proj-{c["order"]}-{j}'
            proj_index[clean(p["title"])] = (c, p, pid, role, sections, tools, pperiod)
            projects.append(
                f'<details class="project" id="{pid}" data-tools="{esc("|".join(tools))}"{is_open}><summary>'
                f'<span class="p-main"><span class="p-title">{esc(clean(p["title"]))}</span>'
                f'{tags_html(tools, 6) if tools else ""}</span>'
                f'<span class="p-period">{esc(pperiod)}</span></summary>'
                f'<div class="p-body">{role_html}{render_sections(sections)}</div></details>'
            )
        meta = [x for x in (clean(c.get("job_role")), clean(c.get("business_title"))) if x]
        career_html.append(
            f'<article class="career" id="career-{c["order"]}">'
            f'<header class="c-head"><h3>{esc(clean(c["company"]["name"]))}</h3>'
            f'<p>{esc(period_of(c))}<br>{months_label(c["total_period"])}</p>'
            f'<p>{esc(" / ".join(meta))}</p></header>'
            f'<div class="c-projects"><span class="c-progress" aria-hidden="true"></span>{"".join(projects)}</div>'
            f"</article>"
        )

    featured_html = []
    for title_key, prob_key, result_keys, big, big_label, size in FEATURED:
        hits = [v for k, v in proj_index.items() if k.startswith(title_key)]
        if len(hits) != 1:
            raise SystemExit(f"대표 프로젝트를 찾지 못했습니다: {title_key!r}")
        c, p, pid, role, sections, tools, pperiod = hits[0]
        lines = {sec["head"]: [it["text"] for it in sec["items"]] for sec in sections}
        problem = pick(lines.get("배경 및 목적", []), prob_key)
        results_ = [pick(lines.get("주요 성과", []), k) for k in result_keys]
        # 큰 숫자는 원문에 있는 값만 쓴다
        if big.replace("연 ", "") not in clean(p.get("description")):
            raise SystemExit(f"대표 프로젝트 숫자가 원문에 없습니다: {big!r}")
        featured_html.append(
            f'<article class="feature size-{size}">'
            f'<p class="f-metric"><b>{esc(big)}</b><span>{esc(big_label)}</span></p>'
            f'<div class="f-body"><p class="f-meta">{esc(clean(c["company"]["name"]))}, {esc(pperiod)}</p>'
            f'<h3>{esc(clean(p["title"]))}</h3>'
            f'<p class="f-problem"><span>배경</span>{esc(problem)}</p>'
            f'<ul>{"".join(f"<li>{esc(x)}</li>" for x in results_)}</ul></div>'
            f'<div class="f-foot">{tags_html(tools)}<a class="f-more" href="#{pid}">내용 전체 보기</a></div>'
            f'</article>'
        )
    filter_tools = sorted((t for t, n in tool_count.items() if n >= 3),
                          key=lambda t: (-tool_count[t], [x for x, _ in TOOLS].index(t)))
    filter_html = '<button type="button" class="chip" data-tool="" aria-pressed="true">전체</button>' + "".join(
        f'<button type="button" class="chip" data-tool="{esc(t)}" aria-pressed="false">{esc(t)} {tool_count[t]}</button>'
        for t in filter_tools
    )

    edu_html = "".join(
        f'<li><b>{esc(clean(e["school_name"]))}</b> {esc(clean(e["major"]))}'
        f'<span class="when">{ym(e["start_time"])} - {ym(e["end_time"])}</span>'
        f'<p>{esc(clean(e.get("description")))}</p></li>'
        for e in d["educations"]
    )
    awards = [a for a in d["activities"] if a.get("activity_type") == "AWARD"]
    awards_html = ", ".join(esc(clean(a["title"])) for a in sorted(awards, key=lambda a: a["start_time"]))
    act_html = "".join(
        f'<li><b>{esc(clean(a["title"]))}</b><span class="when">{ym(a["start_time"])}</span>'
        f'<p>{esc(clean(a.get("description")))}</p></li>'
        for a in d["activities"]
    )
    skills = ", ".join(esc(clean(s["text"])) for s in d["skills"])
    links = "".join(
        f'<a href="{esc(l["url"])}" rel="noopener">{esc(clean(l["title"]))}</a>' for l in d["links"]
    )
    phone = f'<a href="tel:{esc(r["mobile"])}">{esc(r["mobile"])}</a>' if show_phone and r.get("mobile") else ""
    about = "".join(f"<p>{esc(p)}</p>" for p in clean(r["about"]).split("\n\n")).replace("\n", "<br>")

    # </script> 가 데이터 안에 들어가도 태그가 닫히지 않게 한다
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    page = (HERE / "template.html").read_text(encoding="utf-8")
    repl = {
        "{{NAME}}": esc(clean(r["name"])),
        "{{EMAIL}}": esc(r["email"]),
        "{{PHONE}}": phone,
        "{{LINKS}}": links,
        "{{ABOUT}}": about,
        "{{TOTAL}}": months_label(r["career_months"]),
        "{{FIRST}}": ym(chrono[0]["start_time"]),
        "{{SEGMENTS}}": "".join(seg_html),
        "{{LABELS}}": "".join(label_html),
        "{{TICKS}}": "".join(ticks),
        "{{METRICS}}": "".join(metric_rows),
        "{{SAVINGS}}": savings,
        "{{CAREERS}}": "".join(career_html),
        "{{FEATURED}}": "".join(featured_html),
        "{{AWARDS}}": awards_html,
        "{{FILTERS}}": filter_html,
        "{{EDU}}": edu_html,
        "{{ACT}}": act_html,
        "{{SKILLS}}": skills,
        "{{UPDATED}}": ym(r.get("update_time")) or today.strftime("%Y.%m"),
        "{{DATA}}": data_json,
    }
    for k, v in repl.items():
        page = page.replace(k, v)
    out = HERE / "index.html"
    out.write_text(page, encoding="utf-8")
    n_proj = sum(len(c["projects"]) for c in careers)
    print(f"wrote {out} careers={len(careers)} projects={n_proj} edu={len(d['educations'])} "
          f"activities={len(d['activities'])} skills={len(d['skills'])} phone={show_phone}")


if __name__ == "__main__":
    main()
