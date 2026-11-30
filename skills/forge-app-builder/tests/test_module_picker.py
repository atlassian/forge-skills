"""
Tests for scripts/module_picker.py and the bundled module-picker catalog.
"""
import hashlib
import json
import re
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from scripts import module_picker as mp

SVG_NS = "{http://www.w3.org/2000/svg}"
DOCS_PREFIX = "https://developer.atlassian.com/platform/forge/"


class TestCatalogIntegrity(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()
        cls.products = {p["id"]: p for p in cls.catalog["products"]}

    def test_product_and_module_ids_are_unique(self):
        product_ids = [p["id"] for p in self.catalog["products"]]
        module_ids = [m["id"] for m in self.catalog["modules"]]
        self.assertEqual(len(product_ids), len(set(product_ids)))
        self.assertEqual(len(module_ids), len(set(module_ids)))

    def test_module_keys_are_unique_within_each_product(self):
        for product_id in self.products:
            keys = [m["key"] for m in mp.get_modules(self.catalog, product_id)]
            self.assertEqual(len(keys), len(set(keys)), product_id)

    def test_modules_reference_known_products_with_matching_labels(self):
        for module in self.catalog["modules"]:
            product = self.products.get(module["productId"])
            self.assertIsNotNone(product, module["id"])
            self.assertEqual(module["product"], product["label"], module["id"])

    def test_wireframe_flag_matches_module_coverage(self):
        for product_id, product in self.products.items():
            has_modules = bool(mp.get_modules(self.catalog, product_id))
            self.assertEqual(product["wireframesIncluded"], has_modules, product_id)

    def test_docs_links_are_official_forge_pages(self):
        for entry in self.catalog["products"] + self.catalog["modules"]:
            self.assertTrue(entry["docs"].startswith(DOCS_PREFIX), entry["id"])

    def test_every_module_has_both_theme_assets_inside_the_picker(self):
        root = mp.PICKER_DIR.resolve()
        for module in self.catalog["modules"]:
            for theme in mp.THEMES:
                path = (mp.PICKER_DIR / module["assets"][theme]).resolve()
                self.assertTrue(path.is_relative_to(root), path)
                self.assertTrue(path.is_file(), path)

    def test_no_orphaned_wireframes(self):
        referenced = {
            (mp.PICKER_DIR / module["assets"][theme]).resolve()
            for module in self.catalog["modules"]
            for theme in mp.THEMES
        }
        on_disk = {p.resolve() for theme in mp.THEMES for p in (mp.PICKER_DIR / theme).glob("*.svg")}
        self.assertEqual(on_disk, referenced)

    def test_module_question_has_product_placeholder(self):
        self.assertIn("{product}", self.catalog["moduleQuestion"])
        for product_id in self.catalog.get("moduleQuestionOverrides", {}):
            self.assertIn(product_id, self.products)


class TestWireframeSafety(unittest.TestCase):
    """The SVGs are shown to users, so they must stay static, self-contained images."""

    BLOCKED_TAGS = {"script", "foreignObject", "iframe", "image", "use", "a", "style"}

    def svg_paths(self):
        return sorted(p for theme in mp.THEMES for p in (mp.PICKER_DIR / theme).glob("*.svg"))

    def test_svgs_parse_with_an_svg_root(self):
        for path in self.svg_paths():
            root = ET.parse(path).getroot()
            self.assertEqual(root.tag, f"{SVG_NS}svg", path.name)

    def test_svgs_have_no_active_or_external_content(self):
        for path in self.svg_paths():
            for element in ET.parse(path).getroot().iter():
                tag = element.tag.replace(SVG_NS, "")
                self.assertNotIn(tag, self.BLOCKED_TAGS, f"{path.name}: <{tag}>")
                for name, value in element.attrib.items():
                    local = name.split("}")[-1].lower()
                    self.assertFalse(local.startswith("on"), f"{path.name}: {name}")
                    self.assertNotEqual(local, "href", f"{path.name}: {name}")
                    self.assertNotIn("url(", value.lower(), f"{path.name}: {name}")

    def test_svgs_are_labelled_for_assistive_technology(self):
        for path in self.svg_paths():
            root = ET.parse(path).getroot()
            self.assertEqual(root.get("role"), "img", path.name)
            self.assertTrue(root.get("aria-label"), path.name)
            self.assertIsNotNone(root.find(f"{SVG_NS}title"), path.name)


class _ViewParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.modules, self.tags, self.attrs = [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        attributes = dict(attrs)
        self.attrs.append((tag, attributes))
        if tag == "button" and "data-module" in attributes:
            self.modules.append(attributes["data-module"])


class TestClickableViews(unittest.TestCase):
    """Prebuilt click-to-select views must offer exactly the catalog's choices and stay self-contained."""

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()
        cls.wireframed = [p for p in cls.catalog["products"] if p["wireframesIncluded"]]

    def view(self, host, product_id):
        return (mp.PICKER_DIR / "ui" / host / f"{product_id}.html").read_text(encoding="utf-8")

    def parsed(self, text):
        parser = _ViewParser()
        parser.feed(text)
        return parser

    def test_every_host_has_a_view_per_wireframed_product(self):
        for host in mp.HOSTS:
            names = sorted(p.name for p in (mp.PICKER_DIR / "ui" / host).glob("*.html"))
            self.assertEqual(names, sorted(f"{p['id']}.html" for p in self.wireframed), host)

    def test_views_offer_the_catalog_modules_in_order(self):
        for host in mp.HOSTS:
            for product in self.wireframed:
                expected = [m["key"] for m in mp.get_modules(self.catalog, product["id"])]
                parsed = self.parsed(self.view(host, product["id"]))
                self.assertEqual(parsed.modules, expected, f"{host}/{product['id']}")
                self.assertIn(f'data-product="{product["id"]}"', self.view(host, product["id"]))

    def test_views_load_nothing_external(self):
        for host in mp.HOSTS:
            for product in self.wireframed:
                parsed = self.parsed(self.view(host, product["id"]))
                for tag in ("img", "iframe", "link", "input", "select", "form"):
                    self.assertNotIn(tag, parsed.tags, f"{host}/{product['id']}: <{tag}>")
                for tag, attributes in parsed.attrs:
                    self.assertNotIn("src", attributes, f"{host}/{product['id']}: <{tag} src>")
                    self.assertFalse(
                        str(attributes.get("href", "")).startswith(("http:", "https:", "//")),
                        f"{host}/{product['id']}: <{tag} href>",
                    )

    def test_inline_fragments_are_fragments(self):
        for host in ("codex", "claude"):
            for product in self.wireframed:
                text = self.view(host, product["id"])
                self.assertIsNone(re.search(r"<!doctype|<html|<body", text, re.I), f"{host}/{product['id']}")

    def test_claude_fragments_lead_with_styles_and_use_send_prompt(self):
        for product in self.wireframed:
            text = self.view("claude", product["id"])
            self.assertTrue(text.startswith("<style>"), product["id"])
            self.assertLess(text.index("</style>"), text.index('id="forge-module-picker"'))
            self.assertIn("sendPrompt", text)
            self.assertNotIn("openai", text)
            self.assertIn("color-scheme", text)

    def test_codex_fragments_use_the_openai_callback(self):
        for product in self.wireframed:
            self.assertIn("sendFollowUpMessage", self.view("codex", product["id"]))

    def test_mcp_server_is_bundled(self):
        self.assertTrue(mp.SERVER_PATH.is_file())
        self.assertGreater(mp.SERVER_PATH.stat().st_size, 0)


class TestResolveSelection(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()

    def test_resolves_every_catalog_entry_by_key_and_by_id(self):
        for module in self.catalog["modules"]:
            by_key = mp.resolve_selection(self.catalog, module["productId"], module["key"])
            by_id = mp.resolve_selection(self.catalog, module["productId"], module["id"])
            self.assertEqual(by_key, by_id)
            self.assertEqual(by_key["moduleKey"], module["key"])

    def test_record_shape(self):
        record = mp.resolve_selection(self.catalog, "jira", "jira:customField")
        self.assertEqual(record["productId"], "jira")
        self.assertEqual(record["product"], "Jira")
        self.assertEqual(record["moduleId"], "jira-custom-field")
        self.assertEqual(record["moduleName"], "Custom field")
        self.assertEqual(record["source"], "bundled-catalog")
        self.assertEqual(record["capabilityCheck"], "pending")
        self.assertEqual(record["pickerVersion"], self.catalog["version"])
        self.assertNotIn("selectionMethod", record)

    def test_product_matches_label_case_insensitively(self):
        record = mp.resolve_selection(self.catalog, "  confluence ", "macro")
        self.assertEqual(record["moduleKey"], "macro")
        record = mp.resolve_selection(self.catalog, "Global", "global:ui")
        self.assertEqual(record["availability"], "Preview")

    def test_rejects_module_from_another_product(self):
        with self.assertRaises(mp.PickerError):
            mp.resolve_selection(self.catalog, "jira", "macro")

    def test_rejects_unknown_product_and_module(self):
        with self.assertRaises(mp.PickerError):
            mp.resolve_selection(self.catalog, "trello", "jira:issuePanel")
        with self.assertRaisesRegex(mp.PickerError, "official documentation"):
            mp.resolve_selection(self.catalog, "jira", "jira:dashboardGadget")


class TestPreviews(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()

    def test_numbers_choices_in_catalog_order(self):
        result = mp.previews(self.catalog, "jira", "dark")
        keys = [m["key"] for m in mp.get_modules(self.catalog, "jira")]
        self.assertEqual([c["moduleKey"] for c in result["choices"]], keys)
        self.assertEqual([c["number"] for c in result["choices"]], list(range(1, len(keys) + 1)))
        for choice in result["choices"]:
            path = Path(choice["path"])
            self.assertTrue(path.is_absolute())
            self.assertEqual(path.parent.name, "dark")

    def test_uses_product_question_and_rovo_override(self):
        self.assertEqual(
            mp.previews(self.catalog, "confluence")["question"],
            "Where in Confluence would you like your app to appear?",
        )
        self.assertEqual(
            mp.previews(self.catalog, "rovo")["question"], "Choose your Rovo starting point"
        )

    def test_product_without_wireframes_points_to_docs(self):
        with self.assertRaisesRegex(mp.PickerError, "index-bitbucket"):
            mp.previews(self.catalog, "bitbucket")

    def test_rejects_unknown_theme(self):
        with self.assertRaises(mp.PickerError):
            mp.previews(self.catalog, "jira", "sepia")


class TestFragment(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()

    def test_returns_absolute_path_for_each_host(self):
        for host in mp.HOSTS:
            result = mp.fragment(self.catalog, "Jira", host)
            path = Path(result["path"])
            self.assertTrue(path.is_absolute() and path.is_file(), host)
            self.assertEqual(path.parent.name, host)

    def test_text_only_product_and_unknown_host_are_rejected(self):
        with self.assertRaisesRegex(mp.PickerError, "No clickable view for Compass"):
            mp.fragment(self.catalog, "compass", "codex")
        with self.assertRaises(mp.PickerError):
            mp.fragment(self.catalog, "jira", "cursor")


class TestWidget(unittest.TestCase):
    """Claude's widget gets a small CDN loader only when the published view matches this skill's copy."""

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()
        cls.local = (mp.PICKER_DIR / "ui" / "claude" / "jira.html").read_bytes()

    def test_loader_when_published_copy_matches(self):
        fetched = []
        def fetch(url):
            fetched.append(url)
            return self.local
        result = mp.widget(self.catalog, "jira", fetch=fetch, refs=["abc123", "main"])
        self.assertEqual(result["mode"], "loader")
        self.assertEqual(fetched, [result["url"]])
        self.assertEqual(
            result["url"],
            "https://cdn.jsdelivr.net/gh/atlassian/forge-skills@abc123/"
            "skills/forge-app-builder/assets/module-picker/ui/claude/jira.html",
        )
        self.assertEqual(result["sha256"], hashlib.sha256(self.local).hexdigest())
        self.assertLess(result["bytes"], 3000)
        self.assertNotIn("__FORGE_PICKER_", result["code"])
        self.assertIn(json.dumps(result["sha256"]), result["code"])
        self.assertIn("1. Issue panel", result["code"])
        self.assertIn("6. Issue action", result["code"])

    def test_skips_refs_whose_copy_differs_or_is_unreachable(self):
        def fetch(url):
            if "@stale" in url:
                return b"<style></style> changed"
            if "@gone" in url:
                raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
            return self.local
        result = mp.widget(self.catalog, "jira", fetch=fetch, refs=["stale", "gone", "main"])
        self.assertEqual(result["mode"], "loader")
        self.assertIn("@main/", result["url"])

    def test_inline_when_no_published_copy_matches(self):
        def fetch(url):
            raise urllib.error.URLError("offline")
        result = mp.widget(self.catalog, "jira", fetch=fetch, refs=["main"])
        self.assertEqual(result["mode"], "inline")
        self.assertTrue(Path(result["path"]).is_file())
        self.assertIn("offline", result["reason"])

    def test_offline_skips_the_network(self):
        def fetch(url):
            raise AssertionError("must not fetch")
        result = mp.widget(self.catalog, "rovo", fetch=fetch, refs=["main"], offline=True)
        self.assertEqual(result["mode"], "inline")

    def test_text_only_product_has_no_widget(self):
        with self.assertRaises(mp.PickerError):
            mp.widget(self.catalog, "bitbucket", refs=[], offline=True)

    def test_refs_prefer_the_last_commit_that_changed_the_view(self):
        calls = []
        def fake_git(picker_dir, *args):
            calls.append(args)
            return {"log": "a" * 40, "rev-parse": "b" * 40}[args[0]]
        with patch("scripts.module_picker._git_commit", side_effect=fake_git):
            refs = mp.cdn_refs(self.catalog, mp.PICKER_DIR, "ui/claude/jira.html")
        self.assertEqual(refs, ["a" * 40, "b" * 40, "main"])
        self.assertEqual(calls[0], ("log", "-1", "--format=%H", "--", "ui/claude/jira.html"))

    def test_refs_skip_duplicates_and_missing_git(self):
        with patch("scripts.module_picker._git_commit", return_value=None):
            self.assertEqual(mp.cdn_refs(self.catalog, mp.PICKER_DIR, "ui/claude/jira.html"), ["main"])
        with patch("scripts.module_picker._git_commit", return_value="c" * 40):
            self.assertEqual(mp.cdn_refs(self.catalog, mp.PICKER_DIR, "ui/claude/jira.html"), ["c" * 40, "main"])

    def test_catalog_cdn_points_at_this_skill(self):
        cdn = self.catalog["cdn"]
        self.assertEqual(cdn["repository"], "atlassian/forge-skills")
        self.assertEqual(cdn["path"], "skills/forge-app-builder/assets/module-picker")
        repo_root = mp.PICKER_DIR.parents[3]
        self.assertTrue((repo_root / cdn["path"] / "catalog.json").is_file())


class TestFetchBytes(unittest.TestCase):

    def test_falls_back_to_curl_when_tls_fails(self):
        completed = type("Done", (), {"returncode": 0, "stdout": b"view", "stderr": b""})()
        with patch("scripts.module_picker.urllib.request.urlopen",
                   side_effect=urllib.error.URLError("CERTIFICATE_VERIFY_FAILED")), \
             patch("scripts.module_picker.shutil.which", return_value="/usr/bin/curl"), \
             patch("scripts.module_picker.subprocess.run", return_value=completed) as run:
            self.assertEqual(mp.fetch_bytes("https://cdn.jsdelivr.net/gh/x@main/y.html"), b"view")
        argv = run.call_args.args[0]
        self.assertEqual(argv[0], "/usr/bin/curl")
        self.assertEqual(argv[-1], "https://cdn.jsdelivr.net/gh/x@main/y.html")

    def test_http_errors_do_not_retry_with_curl(self):
        error = urllib.error.HTTPError("https://cdn.example/x", 404, "Not Found", None, None)
        with patch("scripts.module_picker.urllib.request.urlopen", side_effect=error), \
             patch("scripts.module_picker.subprocess.run") as run:
            with self.assertRaises(urllib.error.HTTPError):
                mp.fetch_bytes("https://cdn.example/x")
        run.assert_not_called()


class TestModuleAddCommand(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalog = mp.load_catalog()

    def test_dry_run_then_apply(self):
        result = mp.module_add_command(self.catalog, "jira", "jira:issuePanel")
        expected = ["forge", "module", "add", "--module-type", "jira:issuePanel",
                    "--ui-type", "ui-kit", "--non-interactive"]
        self.assertEqual(result["apply"], expected)
        self.assertEqual(result["dryRun"], expected + ["--dry-run"])
        self.assertEqual(result["show"], ["forge", "module", "show", "jira:issuePanel"])
        self.assertNotIn("--force", result["apply"] + result["dryRun"])
        self.assertEqual(result["env"], {"ATL_FORGE_ATTRIBUTION_SKILL_NAME": "forge-app-builder"})
        self.assertTrue(result["display"]["dryRun"].startswith("ATL_FORGE_ATTRIBUTION_SKILL_NAME=forge-app-builder forge module add"))

    def test_uses_cli_module_type_where_it_differs(self):
        result = mp.module_add_command(self.catalog, "confluence", "macro", "custom-ui")
        self.assertEqual(result["moduleKey"], "macro")
        self.assertEqual(result["moduleType"], "confluence:macro")
        self.assertIn("custom-ui", result["apply"])

    def test_ui_type_none_omits_the_flag(self):
        result = mp.module_add_command(self.catalog, "rovo", "rovo:agent", "none")
        self.assertNotIn("--ui-type", result["apply"])

    def test_rejects_unknown_module_and_ui_type(self):
        with self.assertRaises(mp.PickerError):
            mp.module_add_command(self.catalog, "jira", "macro")
        with self.assertRaises(mp.PickerError):
            mp.module_add_command(self.catalog, "jira", "jira:issuePanel", "react")


class TestCli(unittest.TestCase):

    def run_cli(self, *argv):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = mp.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_products(self):
        code, out, _ = self.run_cli("products")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["question"], "What product would you like your app to appear in?")
        self.assertEqual(len(data["products"]), 8)

    def test_resolve_success(self):
        code, out, _ = self.run_cli("resolve", "--product", "jira", "--module", "jira:issuePanel")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["moduleId"], "jira-issue-panel")

    def test_resolve_failure_writes_stderr_and_returns_1(self):
        code, out, err = self.run_cli("resolve", "--product", "jira", "--module", "nope")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("not in the bundled Jira catalog", err)

    def test_server_reports_launch_command(self):
        code, out, _ = self.run_cli("server")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["command"], "node")
        self.assertEqual(data["args"], [data["path"]])
        self.assertTrue(Path(data["path"]).is_file())

    def test_previews_for_text_only_product_fails_cleanly(self):
        code, _, err = self.run_cli("previews", "--product", "compass")
        self.assertEqual(code, 1)
        self.assertIn("No bundled wireframes for Compass", err)


if __name__ == "__main__":
    unittest.main()
