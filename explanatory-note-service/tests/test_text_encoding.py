from __future__ import annotations

from app.note_checker.extraction.text_encoding import (
    cyrillic_letter_share,
    detect_mojibake,
    transcode,
)
from app.note_checker.extraction.common import fix_mixed_homoglyphs
from app.note_checker.extraction.pdf_fonts import (
    apply_mapping,
    combined_mapping,
    glyph_to_unicode,
)
import pytest


def test_share_counts_only_letters():
    assert cyrillic_letter_share("Код 123 и текст") == 1.0
    assert cyrillic_letter_share("Hello world") == 0.0
    assert cyrillic_letter_share("Привет world") == pytest.approx(6 / 11)


def test_mojibake_is_detected_and_repaired():
    original = "Обзор существующих решений и подходов"
    mojibake = original.encode("cp1251").decode("latin-1")

    assert detect_mojibake(mojibake) == "cp1251"
    assert transcode(mojibake, "cp1251") == original


def test_cp1251_is_preferred_over_koi8r_for_russian_text():
    """Обе кодировки дают 100% кириллицы, но читаемый текст — только cp1251."""
    original = (
        "Министерство образования Республики Беларусь "
        "Учреждение образования Белорусский государственный университет"
    )
    mojibake = original.encode("cp1251").decode("latin-1")

    assert detect_mojibake(mojibake) == "cp1251"
    assert transcode(mojibake, "cp1251") == original


def test_real_koi8r_mojibake_is_still_detected():
    original = "Список использованных источников и литературы"
    mojibake = original.encode("koi8-r").decode("latin-1")

    assert detect_mojibake(mojibake) == "koi8-r"
    assert transcode(mojibake, "koi8-r") == original


def test_normal_russian_text_is_not_touched():
    assert detect_mojibake("Обзор существующих решений") is None


def test_transcode_keeps_non_latin_characters():
    assert transcode("Текст – с тире", "cp1251") == "Текст – с тире"


def test_mixed_homoglyphs_are_fixed_only_inside_russian_words():
    assert fix_mixed_homoglyphs("CПИСОК ИСПОЛЬЗОВАННЫХ") == "СПИСОК ИСПОЛЬЗОВАННЫХ"
    assert fix_mixed_homoglyphs("Google Sheets") == "Google Sheets"
    assert fix_mixed_homoglyphs("ГОСТ C") == "ГОСТ C"


def test_glyph_names_are_mapped_to_unicode():
    assert glyph_to_unicode("afii10035") == "С"
    assert glyph_to_unicode("afii10017") == "А"
    assert glyph_to_unicode("one") == "1"
    assert apply_mapping({"!": "С"}, "!") == "С"


def test_combined_mapping_skips_conflicts():
    assert combined_mapping({"a": {"!": "С"}, "b": {"!": "С"}}) == {"!": "С"}
    assert combined_mapping({"a": {"!": "С"}, "b": {"!": "П"}}) == {}
