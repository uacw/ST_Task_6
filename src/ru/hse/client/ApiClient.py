import shutil
import subprocess  # nosec B404

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url: str):
        self.connection_uri = url.rstrip("/")

    def _post(self, path: str, **data: str | int | float) -> OperationResponse:
        try:
            response = requests.post(
                f"{self.connection_uri}/{path}", json=data, timeout=10
            )
            response.raise_for_status()
        except (requests.ConnectionError, requests.Timeout) as error:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(error))
        except requests.RequestException as error:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(error))
        return OperationResponse.from_string(response.text)

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "account/withdraw", login=login, session=session, amount=balance
        )

    def deposit(self, login: str, session: int, amount: float) -> OperationResponse:
        return self._post(
            "account/deposit", login=login, session=session, amount=amount
        )

    def get_balance(self, login: str, session: int) -> OperationResponse:
        return self._post("account/balance", login=login, session=session)

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("register", login=login, password=password)

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("login", login=login, password=password)

    def logout(self, login: str, active_session: int) -> OperationResponse:
        return self._post("account/logout", login=login, session=active_session)

    def ping_server(self, host: str) -> subprocess.Popen[bytes]:
        executable = shutil.which("ping")
        if not executable:
            raise FileNotFoundError("ping")
        return subprocess.Popen(  # nosec B603
            [executable, "-c", "1", "-W", "3", "--", host]
        )

    def ping(self, host: str, retry_count: int) -> bool:
        for _ in range(max(1, retry_count + 1)):
            if self.ping_server(host).wait() == 0:
                return True
        return False
