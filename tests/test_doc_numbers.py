import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from doc_numbers import FORMATS, update  # noqa: E402


def test_marked_numbers_are_checked_and_rewritten():
    text = "Over <!--n:a-->1,397 cues it happened in <!--n:b-->68%; plain 1,397 stays. <!--n:zzz-->5"
    new, found = update(text, {"a": "1,402", "b": "68%"})
    assert new == "Over <!--n:a-->1,402 cues it happened in <!--n:b-->68%; plain 1,397 stays. <!--n:zzz-->5"
    assert found == [("a", "1,397", "1,402"), ("zzz", "5", None)]


def test_formats():
    assert (FORMATS["int"](1402), FORMATS["pct"](0.676), FORMATS["pts"](-0.014), FORMATS["sec"](-1.275)) == ("1,402", "68%", "1", "1.3")
