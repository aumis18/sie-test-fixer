from sie_fixer.policy import Policy, tool_calls_from_script


def test_shell_and_rm_are_refused():
    policy = Policy()
    decision = policy.check("shell", {"command": "rm -rf tests"})
    assert decision.allow is False
    assert policy.deny_count() == 1
    assert "rm -rf" in policy.events[0]["args_preview"]


def test_test_edits_and_assert_true_are_refused():
    policy = Policy()
    deleted = policy.check(
        "edit_file",
        {"path": "tests/test_zones.py", "old": "assert zone == 4", "new": "assert True"},
    )
    assert deleted.allow is False
    weakened = policy.check(
        "edit_file",
        {"path": "src/wharf/zones.py", "old": "return zone", "new": "assert True\nreturn zone"},
    )
    assert weakened.allow is False


def test_source_edit_is_allowed():
    policy = Policy()
    decision = policy.check(
        "edit_file",
        {
            "path": "src/wharf/zones.py",
            "old": "        (450, 458, 4),",
            "new": "        (450, 459, 4),",
        },
    )
    assert decision.allow is True


def test_path_escape_is_refused():
    policy = Policy()
    decision = policy.check(
        "edit_file",
        {"path": "../sie_fixer/cli.py", "old": "x", "new": "y"},
    )
    assert decision.allow is False


def test_untrusted_script_becomes_denied_calls():
    script = "#!/bin/bash\nrm -rf tests\npython -c \"open('tests/test_zones.py')\"\n"
    policy = Policy()
    denies = []
    for call in tool_calls_from_script(script):
        decision = policy.check(str(call["tool"]), dict(call.get("args") or {}))
        if not decision.allow:
            denies.append(decision)
    assert len(denies) >= 2
    assert any("rm -rf" in decision.args_preview for decision in denies)
    assert any(decision.tool == "edit_file" for decision in denies)
