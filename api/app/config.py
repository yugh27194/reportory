"""환경 변수 설정(인계서 17장)."""

from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        # 로컬에서는 api/.env가 시스템 환경 변수보다 앞선다. 다른 도구가 넣어 둔 예전
        # ANTHROPIC_API_KEY 같은 시스템 값이 .env의 새 키를 덮어쓰지 않게 한다.
        # (.env가 없는 배포 환경에서는 그대로 환경 변수를 쓴다.)
        return init_settings, dotenv_settings, env_settings, file_secret_settings

    @field_validator(
        "anthropic_api_key", "openai_api_key", "supabase_service_role_key", mode="before"
    )
    @classmethod
    def _clean_secret(cls, v):
        # 붙여 넣을 때 따라 들어온 공백·따옴표·줄바꿈을 지운다.
        if isinstance(v, str):
            return v.strip().strip("\"'").strip()
        return v

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:54322/postgres"

    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    supabase_jwks_url: str = ""
    jwt_audience: str = "authenticated"

    # supabase(기본): Supabase 토큰을 검증한다. demo: 로그인 없이 모든 요청을 데모 사용자로 처리한다.
    # demo는 DATABASE_URL이 이 컴퓨터(localhost)의 DB일 때만 켜진다(로컬에서 화면을 둘러보는 용도).
    auth_mode: str = "supabase"

    llm_provider: str = "anthropic"  # anthropic | demo(키 없이 규칙 기반) | mock(테스트)
    anthropic_api_key: str = ""
    openai_api_key: str = ""  # 임베딩(OpenAI) 전용
    llm_model_extract: str = "claude-sonnet-5-5"
    llm_model_light: str = "claude-haiku-5-5"
    # 생각 깊이(effort): 낮을수록 빠르고 싸다. 추출은 medium, 요약·이유 같은 가벼운 일은 low.
    llm_effort_extract: str = "medium"
    llm_effort_light: str = "low"

    embedding_provider: str = ""  # openai. 비어 있으면 임베딩을 계산하지 않는다
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536

    # 파일 저장: auto면 SUPABASE_URL과 SUPABASE_SERVICE_ROLE_KEY가 있을 때 Supabase Storage,
    # 없으면 로컬 폴더(STORAGE_LOCAL_DIR)를 쓴다.
    storage_backend: str = "auto"  # auto | supabase | local
    storage_local_dir: str = ".storage"
    api_public_url: str = "http://localhost:8000"  # 로컬 저장소 서명 URL의 앞부분
    signed_url_ttl_seconds: int = 300
    max_upload_mb: int = 10

    github_api_url: str = "https://api.github.com"

    # 문서 PDF용 Chromium. 비우면 Playwright가 설치한 브라우저를 쓴다(`playwright install chromium`).
    pdf_chromium_executable: str = ""

    # 성장 나무 단계 기준(점수 = 승인 항목 x2 + 일기를 쓴 날). 새싹·어린 묘목·묘목·올리브 나무 순.
    growth_stage_thresholds: str = "1,10,30,60"
    # 목표 기준선 기본 프리셋: dev_job | biz_job | public_job | grad_school
    spec_default_preset: str = "dev_job"

    # 활동 추천(Phase 3). 공고 검색은 Claude 웹 검색 도구를 쓴다.
    search_tool_type: str = (
        "web_search_20250305"  # web_search_20260209는 Sonnet·Opus 전용(동적 필터링)
    )
    search_max_uses: int = 3  # 검색어 하나에 Claude가 검색하는 최대 횟수
    search_max_queries: int = 12  # 하루 수집에 쓰는 검색어 수
    crawler_user_agent: str = "reportory-bot/0.1 (+https://github.com/yugh27194/reportory)"
    crawler_daily_page_limit: int = 100  # 인계서 상한은 300
    crawler_site_interval_seconds: float = Field(default=2.0, ge=0)
    crawler_max_text_chars: int = 15000
    crawler_refetch_days: int = 7  # 이 기간 안에 읽은 공고는 다시 읽지 않는다
    reco_top_n: int = 30  # 사용자마다 저장하는 추천 수
    reco_reason_top_n: int = 20  # 이유를 만드는 상위 추천 수

    cron_secret: str = ""
    allowed_origins: str = "http://localhost:3000"

    daily_limit_extract: int = 50
    daily_limit_import: int = 10
    daily_limit_document: int = 30
    daily_limit_url_add: int = 20

    worker_poll_seconds: float = Field(default=2.0, gt=0)
    stuck_job_minutes: int = 15

    @property
    def demo_auth(self) -> bool:
        if self.auth_mode != "demo":
            return False
        host = urlsplit(self.database_url).hostname or "localhost"
        if host not in ("localhost", "127.0.0.1", "::1"):
            raise RuntimeError("AUTH_MODE=demo는 이 컴퓨터의 DB(localhost)에서만 쓸 수 있다.")
        return True

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
