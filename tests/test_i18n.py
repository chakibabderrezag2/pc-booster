import json
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from i18n_keys import keys  # noqa: E402

I18N = Path(__file__).resolve().parents[1] / "pcbooster" / "data" / "i18n"


def fields(s):
    return sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)


def test_every_text_is_translated_with_same_placeholders():
    ks = keys()
    for lang in ("fr", "ar"):
        table = json.loads((I18N / f"{lang}.json").read_text(encoding="utf-8"))
        missing = sorted(k for k in ks if not table.get(k))
        assert not missing, f"{lang}: {len(missing)} missing, e.g. {missing[:5]}"
        bad = [k for k in ks if fields(k) != fields(table[k])]
        assert not bad, f"{lang}: placeholders differ in {bad[:5]}"


def test_tr_formats_and_falls_back():
    from pcbooster import i18n
    i18n.init("en")
    assert i18n.tr("Uses {size} of RAM", size="1 GB") == "Uses 1 GB of RAM"
    i18n.init("fr")
    assert i18n.tr("Home") != "Home"
    assert i18n.tr("some text that has no translation") == "some text that has no translation"
    i18n.init("en")
