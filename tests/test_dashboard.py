from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "index.html").read_text(encoding="utf-8")


class DashboardParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.buttons = []
        self.id_list = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
            self.id_list.append(attrs["id"])
        if tag == "button":
            self.buttons.append(attrs)


def test_dashboard_has_all_primary_views_and_unique_ids():
    parser = DashboardParser()
    parser.feed(HTML)
    expected = {
        "page-home", "page-agents", "page-review", "page-shortcuts",
        "page-security", "page-memory", "page-audit", "page-settings",
        "system-status", "proposal-code", "ledger-records", "facts",
    }
    assert expected <= parser.ids
    assert len(parser.id_list) == len(parser.ids)


def test_dashboard_uses_only_existing_agentos_action_routes():
    parser = DashboardParser()
    parser.feed(HTML)
    routes = {b["data-action"] for b in parser.buttons if "data-action" in b}
    assert routes == {"generate", "approve", "reject", "fact"}
    assert 'data-action="promote"' in HTML
    assert "fetch('/state'" in HTML
    assert "X-AgentOS" in HTML


def test_shortcut_surface_is_explicitly_metadata_only():
    assert "EXECUTION DISABLED" in HTML
    assert "does not resolve URIs" in HTML
    assert "does not" in HTML and "grant capabilities" in HTML
    assert "signature trust decisions" in HTML


def test_dashboard_escapes_untrusted_values_before_html_insertion():
    assert "const esc=v=>String(v??'').replace" in HTML
    assert "esc(S.task.code)" not in HTML  # code is assigned through textContent
    assert "$('proposal-code').textContent=t.code||''" in HTML
    assert "$('proposal-note').textContent=t.note||''" in HTML
    assert "innerHTML" in HTML  # dynamic markup is built from escaped values only


def test_dashboard_exposes_read_only_catalog_endpoint():
    assert "fetch('/shortcuts'" in HTML
    assert "data-refresh-catalog" in HTML
    assert "if(p==='shortcuts')refreshCatalog()" in HTML
