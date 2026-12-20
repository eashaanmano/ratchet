from pathlib import Path

import pytest

from ratchet.cases import CaseError, case_fingerprint, load_suite

FIXTURES = Path(__file__).parent / "fixtures" / "suites"


def _suite(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    return tmp_path


def test_single_and_list_files_load() -> None:
    cases = load_suite(FIXTURES / "basic")
    assert [c.id for c in cases] == ["plans-01", "plans-02", "refund-01"]
    refund = cases[2]
    assert refund.expect.tools == ["create_ticket"]
    assert refund.session == {"verified_user": "ana@example.test"}
    assert refund.source.name == "single.yaml"


def test_misspelled_key_names_file_and_key(tmp_path: Path) -> None:
    text = "id: x\nmessages: [{role: user, content: hi}]\nexpcet: {}\n"
    suite = _suite(tmp_path, {"bad.yaml": text})
    with pytest.raises(CaseError) as exc:
        load_suite(suite)
    assert "bad.yaml" in str(exc.value)
    assert "expcet" in str(exc.value)


def test_misspelled_expect_key_rejected(tmp_path: Path) -> None:
    text = "id: x\nmessages: [{role: user, content: hi}]\nexpect: {tool: [a]}\n"
    with pytest.raises(CaseError, match=r"expect\.tool"):
        load_suite(_suite(tmp_path, {"bad.yaml": text}))


def test_duplicate_case_id_across_files_rejected(tmp_path: Path) -> None:
    case = "id: dup\nmessages: [{role: user, content: hi}]\n"
    with pytest.raises(CaseError, match="dup"):
        load_suite(_suite(tmp_path, {"a.yaml": case, "b.yaml": case}))


def test_first_message_must_be_user(tmp_path: Path) -> None:
    text = "id: x\nmessages: [{role: assistant, content: hi}]\n"
    with pytest.raises(CaseError, match="first message"):
        load_suite(_suite(tmp_path, {"a.yaml": text}))


def test_empty_suite_dir_is_error(tmp_path: Path) -> None:
    with pytest.raises(CaseError, match="no cases"):
        load_suite(tmp_path)


def test_missing_suite_dir_is_error(tmp_path: Path) -> None:
    with pytest.raises(CaseError, match="not found"):
        load_suite(tmp_path / "missing")


def test_fingerprint_ignores_crlf_and_source_path(tmp_path: Path) -> None:
    text = "id: x\nmessages:\n  - role: user\n    content: |\n      line one\n      line two\n"
    (tmp_path / "lf").mkdir()
    (tmp_path / "crlf").mkdir()
    lf = load_suite(_suite(tmp_path / "lf", {"a.yaml": text}))[0]
    crlf = load_suite(_suite(tmp_path / "crlf", {"other.yaml": text.replace("\n", "\r\n")}))[0]
    assert case_fingerprint(lf) == case_fingerprint(crlf)


def test_fingerprint_changes_when_content_changes(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    case = "id: x\nmessages: [{{role: user, content: {}}}]\n"
    a = load_suite(_suite(tmp_path / "a", {"c.yaml": case.format("hi")}))
    b = load_suite(_suite(tmp_path / "b", {"c.yaml": case.format("ho")}))
    assert case_fingerprint(a[0]) != case_fingerprint(b[0])
