from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    parts = [p.strip() for p in raw.replace(";", ",").split(",")]
    ids: list[int] = []
    for p in parts:
        if not p:
            continue
        ids.append(int(p))
    return ids


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_url: str
    yougile_api_key: str
    yougile_column_id: str
    yougile_base_url: str
    admin_ids: list[int]
    tg_group_id: int


def load_settings() -> Settings:
    return Settings(
        bot_token=os.environ["BOT_TOKEN"],
        database_url=os.environ["DATABASE_URL"],
        yougile_api_key=os.environ["YOUGILE_API_KEY"],
        yougile_column_id=os.environ["YOUGILE_COLUMN_ID"],
        yougile_base_url=os.getenv("YOUGILE_BASE_URL", "https://yougile.com"),
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS")),
        tg_group_id=os.getenv("TG_GROUP_ID")
    )
