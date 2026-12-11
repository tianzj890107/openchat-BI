"""TDD RED: settings must offer 本体平台 even from a local Excel session.

Switching local → platform needs the platform repository catalog; before this
fix the catalog was fetched only when the session already was remote, so the
ontology/database dropdowns silently lost the platform entries.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bi_agent.web import app as web_app  # noqa: E402


CATALOG = [
    {
        "id": "9",
        "name": "平台库",
        "description": "",
        "dorisDatabase": "ontology_platform",
        "namespace": "platform",
        "value": web_app.REMOTE_ONTOLOGY_PREFIX + "9",
        "databaseValue": web_app.REMOTE_DORIS_PREFIX + "9",
    }
]


def local_source():
    source = web_app._snapshot_source()
    source.ontology_backend = "local"
    source.remote_ontology = None
    source.ontology_namespace = ""
    source.use_doris = False
    return source


class SettingsPlatformCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        web_app._PLATFORM_CATALOG_CACHE.clear()

    def test_local_session_still_lists_platform_repositories(self) -> None:
        source = local_source()
        client = types.SimpleNamespace(base_url="http://platform.example/ontology", repository_id="1")
        with mock.patch.dict(os.environ, {"ONTOLOGY_BASE_URL": "http://platform.example/ontology"}), \
             mock.patch.object(web_app, "_source_for_session", return_value=source), \
             mock.patch.object(web_app.RemoteOntologyClient, "from_env", return_value=client), \
             mock.patch.object(web_app, "_remote_repository_catalog", return_value=CATALOG):
            payload = web_app.get_sources_endpoint().body
        data = json.loads(payload)
        self.assertIn(web_app.REMOTE_ONTOLOGY_PREFIX + "9", data["ontology"]["options"])
        self.assertIn(web_app.REMOTE_DORIS_PREFIX + "9", data["database"]["options"])
        repo = next(item for item in data["ontology"]["remote_repositories"] if item["id"] == "9")
        self.assertEqual(repo["name"], "平台库")

    def test_without_platform_env_the_catalog_is_not_requested(self) -> None:
        source = local_source()
        env = {key: value for key, value in os.environ.items() if key != "ONTOLOGY_BASE_URL"}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(web_app, "_source_for_session", return_value=source), \
             mock.patch.object(web_app, "_remote_repository_catalog") as catalog:
            web_app.get_sources_endpoint()
        catalog.assert_not_called()

    def test_catalog_for_local_sessions_is_cached(self) -> None:
        source = local_source()
        client = types.SimpleNamespace(base_url="http://platform.example/ontology", repository_id="1")
        with mock.patch.dict(os.environ, {"ONTOLOGY_BASE_URL": "http://platform.example/ontology"}), \
             mock.patch.object(web_app, "_source_for_session", return_value=source), \
             mock.patch.object(web_app.RemoteOntologyClient, "from_env", return_value=client), \
             mock.patch.object(web_app, "_remote_repository_catalog", return_value=CATALOG) as catalog:
            web_app.get_sources_endpoint()
            web_app.get_sources_endpoint()
        self.assertEqual(catalog.call_count, 1, "a settings refresh must not hit the manager twice")

    def test_catalog_keeps_all_sources_visible_from_both_session_types(self) -> None:
        from bi_agent.workbench_pg import SOURCE_VALUE

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for directory, filename in ((web_app.SPREADSHEETS_DIR, "local.xlsx"), (web_app.DATABASES_DIR, "test.db")):
                source_dir = root / directory
                source_dir.mkdir(parents=True, exist_ok=True)
                (source_dir / filename).touch()
            preset_workbook = root / "paired-pg.xlsx"
            preset_workbook.touch()

            local = local_source()
            client = types.SimpleNamespace(base_url="http://platform.example/ontology", repository_id="9", namespace="platform")
            remote = web_app._snapshot_source(local)
            remote.ontology_backend = "production"
            remote.remote_ontology = client
            remote.use_doris = True
            remote.doris_database = CATALOG[0]["dorisDatabase"]
            with mock.patch.object(web_app.STATE, "cwd", tmp), \
                 mock.patch.object(web_app, "_source_for_session", side_effect=[local, remote]), \
                 mock.patch.object(web_app, "_platform_catalog_client", return_value=client), \
                 mock.patch.object(web_app, "_remote_repository_catalog", return_value=CATALOG), \
                 mock.patch("bi_agent.workbench_pg.preset", return_value=(types.SimpleNamespace(schema="fixture"), preset_workbook)):
                local_list = json.loads(web_app.get_sources_endpoint("local").body)
                remote_list = json.loads(web_app.get_sources_endpoint("remote").body)

        for field in ("ontology", "database"):
            self.assertEqual(local_list[field]["options"], remote_list[field]["options"])
        self.assertCountEqual(remote_list["ontology"]["options"], [
            (web_app.SPREADSHEETS_DIR / "local.xlsx").as_posix(), preset_workbook.name, CATALOG[0]["value"],
        ])
        self.assertCountEqual(remote_list["database"]["options"], [
            (web_app.DATABASES_DIR / "test.db").as_posix(), CATALOG[0]["databaseValue"],
            web_app.DORIS_SOURCE_VALUE, SOURCE_VALUE,
        ])
        self.assertEqual(remote_list["database"]["local_postgres"], {
            "value": SOURCE_VALUE, "ontology": preset_workbook.name,
            "label": "PostgreSQL · fixture（本地 Excel 配对）",
        })

    def test_local_doris_with_a_matching_schema_still_reports_the_custom_source(self) -> None:
        source = local_source()
        source.use_doris = True
        source.doris_database = CATALOG[0]["dorisDatabase"]
        client = types.SimpleNamespace(
            base_url="http://platform.example/ontology", repository_id="9", app_id="fixture-app", auth_token="fixture-token",
        )
        with mock.patch.object(web_app, "_source_for_session", return_value=source), \
             mock.patch.object(web_app, "_platform_catalog_client", return_value=client), \
             mock.patch.object(web_app.STATE, "remote_ontology", client), \
             mock.patch.object(web_app, "_remote_repository_catalog", return_value=CATALOG):
            payload = json.loads(web_app.get_sources_endpoint().body)
            connection = web_app._doris_http_conn("http://fixture.example/query", source.doris_database)
        self.assertEqual(payload["database"]["active"], web_app.DORIS_SOURCE_VALUE)
        self.assertEqual((connection.repository_id, connection.app_id, connection.auth_token), ("", "", ""))


if __name__ == "__main__":
    unittest.main()
