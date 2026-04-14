from app.services.pdf_export_service import inject_page_numbers_into_html


def test_inject_page_numbers_inserts_footer_before_each_outer_page_close():
    html = """<body><div class="report-root">
<section class="page"><p>a</p><section class="page-section">x</section></section>
<section class="page"><p>b</p></section>
</div></body>"""
    out = inject_page_numbers_into_html(html)
    assert out.count('<div class="page-no">1</div>') == 1
    assert out.count('<div class="page-no">2</div>') == 1
    assert "</section>" in out
    assert "page-no" not in html
