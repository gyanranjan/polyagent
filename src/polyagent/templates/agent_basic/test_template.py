from polyagent.runtime.cli_runtime import run_agent


def test_{{agent_name}}_scaffolded_agent_runs() -> None:
    result = run_agent("{{agent_name}}", '{"task":"demo","input":{"text":"hi"}}')
    assert result.status == "ok"
    assert result.outputs["message"] == "hello from {{agent_name}}"
