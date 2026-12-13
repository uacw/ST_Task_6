import os
import shutil
import time
from pathlib import Path
from secrets import token_hex
from subprocess import PIPE, Popen, TimeoutExpired  # nosec B404

import pytest

from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client
from ru.hse.OperationResponse import OperationResponse

LOCAL_URL = "http://127.0.0.1:7000"


def _wait_for_server(process: Popen) -> None:
    api = ApiClient(LOCAL_URL)
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Server exited with code {process.returncode}")
        response = api.login("readiness_check", token_hex(8))
        if response.code == OperationResponse.NO_USER_INCORRECT_PASSWORD:
            return
        time.sleep(0.1)
    raise RuntimeError(f"Server did not become ready: {response}")


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self, tmp_path_factory):
        if os.getenv("SERVER_URL"):
            yield
            return

        java = shutil.which("java")
        if java is None:
            pytest.fail("Java is required for system tests")
        jar = Path(__file__).resolve().parents[4] / "server" / "HomeTask04Java.jar"
        with Popen(  # nosec B603
            [java, "-jar", str(jar)],
            cwd=tmp_path_factory.mktemp("server"),
            stdin=PIPE,
            text=True,
        ) as process:
            try:
                _wait_for_server(process)
                yield
            finally:
                try:
                    process.communicate("stop\n", timeout=10)
                except TimeoutExpired:
                    process.kill()
                    process.wait()
                    pytest.fail("Server failed to stop")

    def setup_method(self):
        self.client = Client(os.getenv("SERVER_URL") or LOCAL_URL, None)

    def test_client_register_success(self):
        login = f"register_{token_hex(6)}"
        account = self.client.register(login, token_hex(8))

        assert account is not None
        assert type(account.active_session) is int
        assert self.client.logout(account)

    def test_client_login_success(self):
        login = f"relogin_{token_hex(6)}"
        password = token_hex(8)
        account = self.client.register(login, password)
        assert self.client.logout(account)

        account = self.client.login(login, password)
        assert account is not None
        assert type(account.active_session) is int
        assert self.client.logout(account)

    def test_balance_after_deposit_and_withdrawal(self):
        account = self.client.register(f"balance_{token_hex(6)}", token_hex(8))
        assert account is not None
        try:
            assert self.client.get_balance(account) == 0.0
            assert self.client.deposit(account, 8.0) == 8.0
            assert self.client.withdraw(account, 3.0) == 5.0
            assert self.client.get_balance(account) == 5.0
        finally:
            assert self.client.logout(account)
