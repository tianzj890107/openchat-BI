"""TDD RED: settings must offer 本体平台 even from a local Excel session.

Switching local → platform needs the platform repository catalog; before this
fix the catalog was fetched only when the session already was remote, so the
ontology/database dropdowns silently lost the platform entries.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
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
        import json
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


if __name__ == "__main__":
    unittest.main()
