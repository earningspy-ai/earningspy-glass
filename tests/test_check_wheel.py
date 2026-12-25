"""The wheel check the pull requests and the release share."""
import importlib.util
import zipfile
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("check_wheel", Path(__file__).parents[1] / "tools" / "check_wheel.py")
check_wheel = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_wheel)

SHIPPED = ("earningspy_glass/__init__.py", "earningspy_glass/sample.json", "earningspy_glass/sample_signals.json",
           "earningspy_glass-1.0.0.dist-info/METADATA")


def _wheel(folder, *names, tag="py3-none-any"):
    with zipfile.ZipFile(folder / f"earningspy_glass-1.0.0-{tag}.whl", "w") as z:
        for name in names:
            z.writestr(name, "")
    return folder


def test_the_code_both_samples_and_the_metadata_may_ship(tmp_path):
    assert check_wheel.problems(_wheel(tmp_path, *SHIPPED)) == []


def test_anything_else_stops_it(tmp_path):
    wrong = check_wheel.problems(_wheel(tmp_path, *SHIPPED, "earningspy_glass/.env", ".internal/notes.md"))
    assert wrong == ["the wheel ships a file clients should not get: earningspy_glass/.env",
                     "the wheel ships a file clients should not get: .internal/notes.md"]


def test_a_wheel_without_code_or_not_pure_python_stops_it(tmp_path):
    assert check_wheel.problems(_wheel(tmp_path, "earningspy_glass/sample.json")) == ["no code in the wheel"]
    other = tmp_path / "other"
    other.mkdir()
    assert check_wheel.problems(_wheel(other, *SHIPPED, tag="cp312-cp312-linux_x86_64"))[0].startswith("not a pure")


def test_one_wheel_exactly(tmp_path):
    assert check_wheel.problems(tmp_path) == [f"expected exactly one wheel in {tmp_path}, found 0"]
