"""로컬 데모 준비: Supabase·AI 키 없이 이 컴퓨터에서 화면을 둘러볼 수 있게 한다.

    cd api && uv run python scripts/demo_setup.py          # 처음 한 번(이미 있으면 빠진 것만 채운다)
    cd api && uv run python scripts/demo_setup.py --reset  # 데모 DB를 지우고 처음부터 다시

하는 일
1. 이 컴퓨터의 Postgres에 데모 DB(기본 reportory_demo)를 만들고 Supabase 대역과 마이그레이션을 적용한다.
2. 데모 사용자와 예시 데이터(일기, 경험, 공고, 지원, 요약)를 넣는다.
3. api/.env, web/.env.local이 없거나 빈 양식이면 데모 설정으로 채운다(원래 파일은 .bak으로 남긴다).

Postgres(pgvector 포함)가 필요하다. 맥: brew install postgresql@17 pgvector && brew services start postgresql@17
"""

import argparse
import asyncio
import getpass
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg

API = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API))
from app.services.skills import normalize_skill  # noqa: E402

ROOT = API.parent
DEMO_USER = "00000000-0000-4000-8000-00000000d3e0"
DEFAULT_URL = "postgresql://localhost:5432/reportory_demo"

API_ENV = """# 로컬 데모 설정(scripts/demo_setup.py가 만들었다). Supabase·AI 키 없이 동작한다.
AUTH_MODE=demo
LLM_PROVIDER=demo
DATABASE_URL={db}
STORAGE_BACKEND=local
EMBEDDING_PROVIDER=
CRON_SECRET=demo-cron-secret
ALLOWED_ORIGINS=http://localhost:3000
"""

WEB_ENV = """# 로컬 데모 설정(scripts/demo_setup.py가 만들었다).
NEXT_PUBLIC_DEMO_MODE=1
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_SITE_URL=http://localhost:3000
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
"""


def plain(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


def with_db(url: str, name: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, f"/{name}", p.query, p.fragment))


def has_real_values(path: Path, keys: tuple[str, ...]) -> bool:
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() in keys and v.strip():
            return True
    return False


def write_env(path: Path, content: str, real_keys: tuple[str, ...]) -> str:
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    if current.startswith("# 로컬 데모 설정"):
        path.write_text(content, encoding="utf-8")
        return f"데모 설정을 새로 썼다: {path}"
    if has_real_values(path, real_keys):
        return f"그대로 둔다(이미 실제 값이 있다. 데모로 바꾸려면 이 파일을 지우고 다시 실행한다): {path}"
    if path.exists():
        path.with_suffix(path.suffix + ".bak").write_text(
            path.read_text(encoding="utf-8"), encoding="utf-8"
        )
    path.write_text(content, encoding="utf-8")
    return f"데모 설정을 썼다: {path}"


async def ensure_database(url: str, reset: bool) -> None:
    name = urlsplit(url).path.lstrip("/") or "reportory_demo"
    admin = await asyncpg.connect(with_db(url, "postgres"))
    try:
        exists = await admin.fetchval("select 1 from pg_database where datname = $1", name)
        if exists and reset:
            await admin.execute(f'drop database "{name}" with (force)')
            exists = False
        if not exists:
            await admin.execute(f'create database "{name}"')
            print(f"DB를 만들었다: {name}")
    finally:
        await admin.close()


async def migrate(conn: asyncpg.Connection) -> None:
    await conn.execute("create table if not exists public._demo_migrations (name text primary key)")
    if not await conn.fetchval("select 1 from pg_namespace where nspname = 'auth'"):
        await conn.execute((ROOT / "supabase/local/supabase_shim.sql").read_text(encoding="utf-8"))
    done = {r["name"] for r in await conn.fetch("select name from public._demo_migrations")}
    for path in sorted((ROOT / "supabase/migrations").glob("*.sql")):
        if path.name in done:
            continue
        await conn.execute(path.read_text(encoding="utf-8"))
        await conn.execute("insert into public._demo_migrations values ($1)", path.name)
        print(f"마이그레이션 적용: {path.name}")


ENTRIES = [
    (
        -150,
        "데이터분석 동아리에 들어갔다. 첫 모임에서 Python 기초 스터디 조를 짰고 나는 자료 정리를 맡았다.",
    ),
    (-120, "학교 식당 이용 데이터를 pandas로 정리했다. 결측치 처리 방법을 팀원들과 정했다."),
    (-95, "교내 데이터 분석 공모전에 팀원 3명과 나가기로 했다. 주제는 식당 혼잡도 예측이다."),
    (
        -80,
        "공모전 발표를 마쳤다. 결과 발표에서 우수상을 받았다. 시각화를 맡은 부분이 좋은 평가를 받았다.",
    ),
    (-60, "정보처리기사 필기 시험을 봤고 합격했다. 실기는 다음 학기에 준비하기로 했다."),
    (-45, "토익 시험 점수가 나왔다. 865점이다. 다음 목표는 900점이다."),
    (-30, "여름방학 IT 서포터즈 활동을 시작했다. 매주 서비스 소개 글을 한 편씩 쓴다."),
    (-20, "개인 프로젝트로 React와 FastAPI로 공부 기록 앱을 만들기 시작했다."),
    (-12, "공부 기록 앱에 로그인 기능을 붙였다. JWT 인증 흐름을 처음 제대로 이해했다."),
    (-5, "서포터즈 글 중 하나가 공식 블로그에 소개됐다. 조회수가 1,200회를 넘었다."),
    (
        -2,
        "알고리즘 스터디에서 그래프 탐색 문제를 풀었다. BFS로 최단 거리를 구하는 방법을 정리했다.",
    ),
    (
        -1,
        "공부 기록 앱을 친구 5명에게 보여 주고 사용 후기를 받았다. 버튼 위치가 헷갈린다는 의견이 많았다.",
    ),
]

ITEMS = [
    # (type, title, organization, role, start, end, ongoing, summary, skills, entry_index, quote)
    (
        "activity",
        "데이터분석 동아리",
        "OO대학교 데이터분석 동아리",
        "자료 정리 담당",
        -150,
        None,
        True,
        "데이터분석 동아리에서 Python 기초 스터디를 하며 자료 정리를 맡았다.",
        ["Python"],
        0,
        "첫 모임에서 Python 기초 스터디 조를 짰고 나는 자료 정리를 맡았다",
    ),
    (
        "project",
        "학교 식당 혼잡도 예측",
        "교내 데이터 분석 공모전",
        "데이터 전처리·시각화",
        -120,
        -80,
        False,
        "학교 식당 이용 데이터를 pandas로 정리하고, 팀원 3명과 혼잡도 예측 모델을 만들었다. 시각화를 맡았다.",
        ["Python", "pandas"],
        1,
        "학교 식당 이용 데이터를 pandas로 정리했다",
    ),
    (
        "award",
        "교내 데이터 분석 공모전 우수상",
        "OO대학교",
        None,
        -80,
        -80,
        False,
        "식당 혼잡도 예측 주제로 우수상을 받았다.",
        [],
        3,
        "결과 발표에서 우수상을 받았다",
    ),
    (
        "certification",
        "정보처리기사 필기 합격",
        "한국산업인력공단",
        None,
        -60,
        -60,
        False,
        "정보처리기사 필기 시험에 합격했다.",
        [],
        4,
        "정보처리기사 필기 시험을 봤고 합격했다",
    ),
    (
        "language_test",
        "TOEIC 865점",
        "ETS",
        None,
        -45,
        -45,
        False,
        "토익 865점을 받았다.",
        [],
        5,
        "토익 시험 점수가 나왔다. 865점이다",
    ),
    (
        "activity",
        "IT 서포터즈",
        "OO기업",
        "콘텐츠 작성",
        -30,
        None,
        True,
        "매주 서비스 소개 글을 한 편씩 쓴다. 글 하나가 공식 블로그에 소개돼 조회수 1,200회를 넘었다.",
        [],
        6,
        "매주 서비스 소개 글을 한 편씩 쓴다",
    ),
    (
        "project",
        "공부 기록 앱",
        None,
        "풀스택 개발",
        -20,
        None,
        True,
        "React와 FastAPI로 공부 기록 앱을 만들고 있다. JWT 로그인을 붙였고 친구 5명에게 사용 후기를 받았다.",
        ["React", "FastAPI", "JWT"],
        7,
        "React와 FastAPI로 공부 기록 앱을 만들기 시작했다",
    ),
]

OPPORTUNITIES = [
    (
        "hackathon",
        "공공데이터 활용 AI 해커톤",
        "행정안전부",
        6,
        "공공데이터로 AI 서비스를 만드는 해커톤이다. 대학생 팀(2~4명)이 참가할 수 있다.",
        ["AI", "데이터 분석", "Python"],
    ),
    (
        "internship",
        "데이터 분석 체험형 인턴",
        "OO기업",
        18,
        "데이터 분석 직무를 6주 동안 경험하는 인턴십이다. 3·4학년 재학생이 지원할 수 있다.",
        ["데이터 분석", "SQL"],
    ),
    (
        "contest",
        "청년 SW 아이디어 공모전",
        "과학기술정보통신부",
        30,
        "소프트웨어 아이디어를 겨루는 공모전이다. 개인이나 팀으로 참가한다.",
        ["웹 개발", "React"],
    ),
    (
        "research_internship",
        "AI 연구실 학부연구생 모집",
        "OO대학교 AI 연구실",
        25,
        "머신러닝 연구를 함께 할 학부연구생을 모집한다.",
        ["AI", "PyTorch"],
    ),
    (
        "external_activity",
        "대학생 IT 기자단 12기",
        "한국정보화진흥원",
        10,
        "IT 소식을 취재해 기사로 쓰는 대외활동이다.",
        ["콘텐츠", "IT"],
    ),
    (
        "education",
        "데이터 엔지니어링 부트캠프",
        "OO아카데미",
        40,
        "데이터 파이프라인을 만드는 8주 교육 과정이다.",
        ["SQL", "데이터 분석"],
    ),
]


async def seed(conn: asyncpg.Connection) -> None:
    if await conn.fetchval("select 1 from profiles where id = $1", DEMO_USER):
        print("예시 데이터가 이미 있다(다시 넣으려면 --reset).")
        return
    today = date.today()
    d = lambda n: today + timedelta(days=n)  # noqa: E731
    await conn.execute(
        "insert into auth.users (id, email) values ($1, 'demo@reportory.local') on conflict do nothing",
        DEMO_USER,
    )
    await conn.execute(
        """insert into profiles (id, handle, display_name, headline, goal, interests, target_roles, school,
             major, grade, public_profile_enabled, llm_consent_at, onboarding_completed_at)
           values ($1, 'demo', '데모 사용자', '데이터로 문제를 푸는 컴퓨터공학과 3학년이다.', 'employment',
             '{AI,데이터 분석}', '{데이터 분석가}', 'OO대학교', '컴퓨터공학과', 3, true, now(), now())""",
        DEMO_USER,
    )
    entry_ids = []
    for offset, body in ENTRIES:
        entry_ids.append(
            await conn.fetchval(
                """insert into entries (user_id, entry_date, body, summary, extraction_status, extracted_at)
                   values ($1, $2, $3, $4, 'succeeded', now()) returning id""",
                DEMO_USER,
                d(offset),
                body,
                body.split(". ")[0].rstrip(".") + ".",
            )
        )
    item_ids = []
    for t, title, org, role, start, end, ongoing, summary, skills, ei, quote in ITEMS:
        item_id = await conn.fetchval(
            """insert into items (user_id, type, status, title, organization, role, start_date, end_date,
                 is_ongoing, summary, visibility, approved_at)
               values ($1, $2, 'approved', $3, $4, $5, $6, $7, $8, $9, 'public', now() - make_interval(days => $10))
               returning id""",
            DEMO_USER,
            t,
            title,
            org,
            role,
            d(start),
            d(end) if end is not None else None,
            ongoing,
            summary,
            -start,
        )
        item_ids.append(item_id)
        await conn.execute(
            "insert into item_sources (item_id, user_id, entry_id, quote) values ($1, $2, $3, $4)",
            item_id,
            DEMO_USER,
            entry_ids[ei],
            quote,
        )
        for name in skills:
            norm = normalize_skill(name)
            skill_id = await conn.fetchval(
                """insert into skills (name, normalized) values ($1, $2)
                   on conflict (normalized) do update set name = skills.name returning id""",
                name,
                norm,
            )
            await conn.execute(
                "insert into item_skills (item_id, skill_id, user_id) values ($1, $2, $3) on conflict do nothing",
                item_id,
                skill_id,
                DEMO_USER,
            )
    for cat, title, org, days, summary, tags in OPPORTUNITIES:
        await conn.execute(
            """insert into opportunities (source_url, source_site, title, organizer, category, summary,
                 apply_deadline, tags, eligibility)
               values ($1, 'example.org', $2, $3, $4, $5, $6, $7, $8) on conflict do nothing""",
            f"https://example.org/demo/{cat}",
            title,
            org,
            cat,
            summary,
            d(days),
            tags,
            '{"grades": [3, 4]}' if cat == "internship" else "{}",
        )
    await conn.execute(
        """insert into applications (user_id, title, organizer, category, status, apply_deadline)
           values ($1, 'OO은행 디지털 서포터즈', 'OO은행', 'external_activity', 'interested', $2)""",
        DEMO_USER,
        d(4),
    )
    await conn.execute(
        """insert into applications (user_id, title, organizer, category, status, item_id, applied_at, result_at)
           values ($1, 'IT 서포터즈', 'OO기업', 'external_activity', 'active', $2, $3, $4)""",
        DEMO_USER,
        item_ids[5],
        d(-40),
        d(-32),
    )
    week_start = today - timedelta(days=today.weekday() + 7)
    await conn.execute(
        """insert into period_summaries (user_id, period, period_start, period_end, summary_md)
           values ($1, 'week', $2, $3, $4)""",
        DEMO_USER,
        week_start,
        week_start + timedelta(days=6),
        "- 공부 기록 앱에 로그인 기능을 붙였다.\n- 서포터즈 글이 공식 블로그에 소개됐다.\n- 이 기간에 경험 1개를 담았다.",
    )
    await conn.execute(
        """insert into notifications (user_id, type, title, link)
           values ($1, 'welcome', '로컬 데모에 온 걸 환영한다. 일기를 하나 써 보면 경험 후보가 바로 생긴다.', '/journal')""",
        DEMO_USER,
    )
    # 추천은 워커가 계산한다(API·워커를 켜면 곧 채워진다).
    await conn.execute(
        "insert into jobs (user_id, type, payload) values ($1, 'score_recommendations', '{}')",
        DEMO_USER,
    )
    print("예시 데이터를 넣었다: 일기 12편, 경험 7개, 공고 6개, 지원 2개.")


async def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--reset", action="store_true", help="데모 DB를 지우고 처음부터 다시 만든다"
    )
    parser.add_argument(
        "--db", default=os.environ.get("DEMO_DATABASE_URL", DEFAULT_URL), help="데모 DB 주소"
    )
    args = parser.parse_args()
    url = plain(args.db)
    host = urlsplit(url).hostname or "localhost"
    if host not in ("localhost", "127.0.0.1", "::1"):
        sys.exit("데모 DB는 이 컴퓨터(localhost)의 Postgres만 쓸 수 있다.")
    try:
        await ensure_database(url, args.reset)
    except (OSError, asyncpg.PostgresError) as exc:
        sys.exit(
            f"Postgres에 연결하지 못했다({type(exc).__name__}: {exc}).\n"
            "맥이라면: brew install postgresql@17 pgvector && brew services start postgresql@17"
        )
    conn = await asyncpg.connect(url)
    try:
        try:
            await migrate(conn)
        except (asyncpg.UndefinedFileError, asyncpg.FeatureNotSupportedError) as exc:
            sys.exit(
                f"켜져 있는 Postgres에서 pgvector를 찾지 못했다({exc}).\n"
                "Homebrew의 pgvector는 특정 Postgres 버전용으로 설치된다. 어느 버전용인지 확인한다:\n"
                "  ls $(brew --prefix)/share/postgresql*/extension/vector.control\n"
                "나온 버전(예: postgresql@18)으로 Postgres를 바꿔 켠 뒤 다시 실행한다:\n"
                "  brew services stop postgresql@17 && brew install postgresql@18 "
                "&& brew services start postgresql@18"
            )
        await seed(conn)
    finally:
        await conn.close()
    db_url = url.replace("postgresql://", "postgresql+asyncpg://")
    print(
        write_env(
            API / ".env",
            API_ENV.format(db=db_url),
            ("SUPABASE_URL", "ANTHROPIC_API_KEY", "SUPABASE_SERVICE_ROLE_KEY", "DATABASE_URL"),
        )
    )
    print(write_env(ROOT / "web/.env.local", WEB_ENV, ("NEXT_PUBLIC_SUPABASE_URL",)))
    print(
        f"\n준비가 끝났다({getpass.getuser()}). 이제 API·워커·웹을 켜고 http://localhost:3000 에 들어간다."
    )


if __name__ == "__main__":
    asyncio.run(main())
