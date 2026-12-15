"""Load the versioned prototype cases into the conversation PostgreSQL target."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from bi_agent.cockpit.component_results import ComponentPublication, publish_components
from bi_agent.web import conversation_pg

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "API/provided/fixtures/cockpit-component-prototype.json"


def load_publications() -> list[ComponentPublication]:
    fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return [
        ComponentPublication(request=case["request"], **fixture["payloads"][case["payload"]])
        for case in fixture["requests"]
    ]


def main() -> None:
    config = conversation_pg.config()
    if config is None:
        raise SystemExit("请先为联调环境配置会话 PostgreSQL")
    changed = publish_components(
        config, load_publications(), dataset="prototype", published_at=datetime.now().astimezone()
    )
    print(f"已写入 {changed} 条 Cockpit 原型结果 · {config.database}/{config.schema}")


if __name__ == "__main__":
    main()
