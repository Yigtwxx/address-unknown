import gzip

from address_unknown.cli import main
from address_unknown.scan import Finding, forbidden_values, scan_paths, scan_text

KEY = "sk-ant-api03-" + "abcdefghij" * 3


def test_scan_text_finds_a_model_key_by_line():
    found = scan_text("a.jsonl", f'x\n{{"k": "{KEY}"}}\n', {})
    assert found == [Finding("a.jsonl", 2, "anthropic_key")]


def test_scan_text_finds_a_print_service_key_shape():
    found = scan_text("b", "key test_" + "Q1w2E3r4T5y6U7i8O9p0", {})
    assert [f.kind for f in found] == ["print_key"]


def test_scan_text_finds_env_values_and_private_words_in_any_case():
    values = {"s3cretvalue123": "env_value", "Jane Example": "private_word"}
    found = scan_text("c", "JANE EXAMPLE\nand s3cretvalue123", values)
    assert {(f.line, f.kind) for f in found} == {(1, "private_word"), (2, "env_value")}


def test_scan_text_clean_text_has_no_finding():
    assert scan_text("d", "12 cards sent, test_mode on", {"Jane Example": "x"}) == []


def test_scan_paths_reads_gzip(tmp_path):
    path = tmp_path / "r.jsonl.gz"
    path.write_bytes(gzip.compress(KEY.encode()))
    assert [f.kind for f in scan_paths([path], {})] == ["anthropic_key"]


def test_forbidden_values_reads_env_key_file_and_word_list(tmp_path):
    env = tmp_path / ".env"
    env.write_text('MODEL_API_KEY="longenoughvalue"\nSHORT=abc\n# x=commentvalue\n')
    key = tmp_path / "local-print.key"
    key.write_text("0123456789abcdef\n")
    words = tmp_path / "private-words"
    words.write_text("Jane Example\n\n")
    values = forbidden_values(env, [key], words)
    assert values == {
        "longenoughvalue": "env_value",
        "0123456789abcdef": "env_value",
        "Jane Example": "private_word",
    }


def test_scan_command_prints_where_never_what(tmp_path, capsys):
    (tmp_path / "f.txt").write_text(f"ok\n{KEY}\n", "utf-8")
    assert main(["scan", str(tmp_path / "f.txt")]) == 1
    out = capsys.readouterr()
    assert "f.txt:2 anthropic_key" in out.out
    assert KEY not in out.out + out.err


def test_scan_command_clean_file_passes(tmp_path):
    (tmp_path / "f.txt").write_text("12 cards sent\n", "utf-8")
    assert main(["scan", str(tmp_path / "f.txt")]) == 0
