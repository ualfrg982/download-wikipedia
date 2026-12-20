import pytest

from download_wikipedia.naming import normalize_lang, output_name, zim_lang_code


@pytest.mark.parametrize("lang,expected", [("es", "WIKIPEDIA_ES"), ("EN", "WIKIPEDIA_EN"), ("be-tarask", "WIKIPEDIA_BE_TARASK"), ("simple", "WIKIPEDIA_SIMPLE")])
def test_output_name(lang, expected):
    assert output_name(lang) == expected


def test_output_name_includes_flavor_when_provided():
    assert output_name("es", "nopic") == "WIKIPEDIA_ES_nopic"
    assert output_name("simple", "mini") == "WIKIPEDIA_SIMPLE_mini"


@pytest.mark.parametrize("bad", ["", "e", "../es", "es/en", "es es", "1es"])
def test_invalid_lang(bad):
    with pytest.raises(ValueError):
        normalize_lang(bad)


def test_zim_lang_code():
    assert zim_lang_code("es") == "es"
    assert zim_lang_code("simple") == "en-simple"
