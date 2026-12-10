"""The component document supplies the contract, with full data from the prototype."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_cockpit_prototype_fixture as generator


def fence(value):
    return "```plaintext\n" + json.dumps(value, ensure_ascii=False) + "\n```\n"


def card_request(viewpoint):
    return {"cardId": "customer-summary", "filters": [],
            "viewpoint": {"label": viewpoint, "value": viewpoint}}


def card_response(content, rows):
    return {"title": "客户总结", "content": content, "datasets": {"table": {
        "slots": {"tableFields": [{"identifierCode": "name", "label": "客户"}]},
        "rows": [{"name": name} for name in rows],
    }}}


def full_prototype():
    return {
        "requests": [
            {"request": card_request("总裁视角"), "payload": "president"},
            {"request": card_request("产品部视角"), "payload": "department"},
        ],
        "payloads": {
            "president": {"componentType": "ai-summary-card",
                          "data": card_response("总裁视角原型文案", ["S1", "S2"])},
            "department": {"componentType": "ai-summary-card",
                           "data": card_response("产品部视角原型文案", ["S1", "S3"])},
        },
    }


class PrototypeFixtureTests(unittest.TestCase):
    def test_shared_request_preserves_full_rows_and_copy_for_each_view(self):
        prototype = full_prototype()
        text = (
            "### 2.1客户总结\n" + generator.SHARED_VIEWPOINTS + "\n"
            + fence(card_request("总裁视角"))
            + fence({"success": True, "data": card_response("展示格式用文案", ["S1"])})
        )
        fixture, errors, _ = generator.build(text, prototype)
        self.assertEqual(errors, [])
        self.assertEqual(fixture, prototype)

    def test_invalid_document_cannot_replace_main_fixture_or_export(self):
        prototype = full_prototype()
        text = "### 2.1客户总结\n" + fence(card_request("总裁视角"))
        with tempfile.TemporaryDirectory() as directory:
            document = Path(directory) / "contract.md"
            baseline = Path(directory) / "prototype.json"
            export = Path(directory) / "generated.json"
            document.write_text(text, encoding="utf-8")
            original = json.dumps(prototype, ensure_ascii=False)
            baseline.write_text(original, encoding="utf-8")
            with patch.multiple(generator, DOC=document, OUT=baseline):
                for arguments in (["--write"], ["--out", str(export)]):
                    with self.subTest(arguments=arguments), patch.object(sys, "argv", ["generate", *arguments]):
                        self.assertEqual(generator.main(), 1)
            self.assertEqual(baseline.read_text(encoding="utf-8"), original)
            self.assertFalse(export.exists())
