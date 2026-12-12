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
