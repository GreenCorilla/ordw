from onenote_troubleshooting.markdown import html_to_clean_markdown, markdown_to_plain_text


def test_html_to_clean_markdown_removes_noise_and_adds_title():
    html = """
    <html><head><style>.x{}</style><script>alert(1)</script></head>
    <body><div style="position:absolute"><h2>Steps</h2><p>Restart the service&nbsp;first.</p></div></body></html>
    """

    markdown = html_to_clean_markdown(html, title="Refresh Failure")

    assert markdown.startswith("# Refresh Failure")
    assert "alert" not in markdown
    assert "position:absolute" not in markdown
    assert "Restart the service first" in markdown


def test_markdown_to_plain_text_strips_links_and_markers():
    text = markdown_to_plain_text("# Title\n\n- See [Runbook](https://example.test) for `status`.")

    assert text == "Title See Runbook for status."
