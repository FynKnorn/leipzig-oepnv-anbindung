from anbindung import report


def test_glue_protects_numbers_and_units_only_in_the_text():
    page = '<p style="margin: 2mm 0 3mm">19 % um 7 Uhr, Seite 5, A → B</p>'
    glued = report._glue(page)
    assert "19 %" in glued and "7 Uhr" in glued and "Seite 5" in glued
    assert "A → B" in glued
    assert 'style="margin: 2mm 0 3mm"' in glued  # Stilangaben bleiben unberührt


def test_table_puts_text_left_and_numbers_right():
    table = report._table(["Ort", "Wert"], [["Zentrum", "1"]])
    assert "<td>Zentrum</td>" in table and "<td class=num>1</td>" in table
