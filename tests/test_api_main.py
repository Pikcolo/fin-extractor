"""เทสต์ entrypoint `python -m fin_extractor.api` ผ่าน main() โดยฉีด run ปลอมแทน uvicorn.run."""

from fin_extractor.api.__main__ import main
from fin_extractor.api.app import create_cli_app


def _run_main(argv):
    calls = []
    main(argv, run=lambda *args, **kwargs: calls.append((args, kwargs)))
    (args, kwargs), = calls
    return args, kwargs


def test_main_serves_factory_app_on_localhost_with_default_port():
    args, kwargs = _run_main([])

    assert args[0].func is create_cli_app
    assert args[0].keywords == {"config_path": None}
    assert kwargs == {"factory": True, "host": "127.0.0.1", "port": 8000}


def test_main_takes_port_and_config_path_from_argv():
    args, kwargs = _run_main(["--port", "9100", "--config", "my.yaml"])

    assert args[0].keywords == {"config_path": "my.yaml"}
    assert kwargs == {"factory": True, "host": "127.0.0.1", "port": 9100}


# --- FIN_API_HOST: container ต้องผูก 0.0.0.0 พอร์ตจึง map ออกได้ นอก container ยังล็อก 127.0.0.1 เหมือนเดิม -----------

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_host_env(monkeypatch):
    monkeypatch.delenv("FIN_API_HOST", raising=False)


def test_host_stays_localhost_without_the_env_var():
    _args, kwargs = _run_main([])
    assert kwargs["host"] == "127.0.0.1"


@pytest.mark.parametrize("host", ["0.0.0.0", "127.0.0.1", "::1", "192.168.1.20"])
def test_valid_ip_from_env_is_passed_to_the_server(monkeypatch, host):
    monkeypatch.setenv("FIN_API_HOST", host)
    _args, kwargs = _run_main([])
    assert kwargs["host"] == host


@pytest.mark.parametrize("bad", ["", "  ", "localhost", "example.com", "0.0.0", "999.1.1.1", "0.0.0.0/0", "all"])
def test_invalid_host_is_refused_instead_of_silently_binding_everywhere(monkeypatch, bad):
    monkeypatch.setenv("FIN_API_HOST", bad)
    with pytest.raises(SystemExit, match="FIN_API_HOST"):
        main([], run=lambda *a, **k: pytest.fail("ต้องไม่เริ่ม server เมื่อ host ผิด"))
