"""start_server.py: the API, the flow worker and the frontend are started from the settings of .env."""

import start_server


def test_backend_command_uses_this_interpreter_and_the_configured_port():
    command = start_server.backend_command("127.0.0.1", 8042)
    assert command[:3] == [start_server.sys.executable, "-m", "uvicorn"]
    assert command[command.index("--port") + 1] == "8042"


def test_frontend_proxies_to_the_configured_api():
    assert start_server.frontend_env("127.0.0.1", 8042)["VITE_API_TARGET"] == "http://127.0.0.1:8042"
    assert start_server.frontend_command(5142)[-2:] == ["5142", "--strictPort"]


def test_worker_command_serves_the_worker_app_on_the_configured_port():
    command = start_server.worker_command("127.0.0.1", 8043)
    assert command[3] == "backend.app.worker_app:app"
    assert command[command.index("--port") + 1] == "8043"
