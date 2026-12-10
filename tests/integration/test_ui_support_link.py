"""Il link per le donazioni (decisione 1 della spec) apre il sito nel
browser dell'utente e solo su clic: l'app non apre connessioni."""

from __future__ import annotations

from test_ui_support import isolated_settings, qapp  # noqa: F401  (fixture)

from stemforge.ui import home_footer


def test_support_opens_the_site_only_on_click(qapp, isolated_settings, monkeypatch):  # noqa: F811
    opened: list[str] = []
    monkeypatch.setattr(home_footer.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    footer = home_footer.HomeFooter()
    assert opened == []
    footer.support.click()
    assert opened == [home_footer.SUPPORT_URL]
    assert home_footer.SUPPORT_URL.startswith("https://") and footer.support.text()
