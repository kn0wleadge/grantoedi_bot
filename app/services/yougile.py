from __future__ import annotations

from dataclasses import dataclass
import httpx


@dataclass(frozen=True)
class YougileConfig:
    base_url: str
    api_key: str
    column_id: str


class YougileClient:
    def __init__(self, cfg: YougileConfig) -> None:
        self._cfg = cfg

    async def create_consultation_task(self, *, title: str, description: str) -> str | None:
        # POST {base_url}/tasks, Authorization: Bearer ...
        # Минимально: title + columnId. :contentReference[oaicite:1]{index=1}
        url = f"{self._cfg.base_url}/tasks"
        headers = {
            "Authorization": f"Bearer {self._cfg.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "title": title,
            "columnId": self._cfg.column_id,
            "description": description,
        }

        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()

        # В разных окружениях API может возвращать разный JSON, поэтому безопасно:
        task_id = data.get("id") if isinstance(data, dict) else None
        return str(task_id) if task_id else None
