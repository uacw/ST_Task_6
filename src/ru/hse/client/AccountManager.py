from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self, serv: IAuthorizationSource, server_accounts_data: IAccountDataSource
    ):
        self.exceptions_list: list[OperationException] = []
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self, auth_source: IAuthorizationSource, data_source: IAccountDataSource
    ) -> None:
        if hasattr(self, "server_auth_data"):
            raise OperationException(
                OperationResponse(OperationResponse.ALREADY_INITIATED)
            )
        if auth_source is None or data_source is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def register(self, login: str, password: str) -> Account | None:
        return self._authenticate(login, password, register=True)

    def login(self, login: str, password: str) -> Account | None:
        return self._authenticate(login, password, register=False)

    def _authenticate(
        self, login: str, password: str, *, register: bool
    ) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or not encoded:
            self._record_error(OperationResponse.NULL_ARGUMENT)
            return None

        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if active:
                self._record_duplicate(active, register)
                return None

            authenticate = self.call_register if register else self.call_login
            response = authenticate(login, encoded)
            if response.code != OperationResponse.SUCCEED:
                self.register_exception(OperationException(response))
                return None
            self.active_accounts[login] = response.body
            return response.body

    def _record_duplicate(self, active: Account, register: bool) -> None:
        if register:
            self._record_error(OperationResponse.ALREADY_INITIATED)
        else:
            self._record_error(OperationResponse.ALREADY_LOGGED, active.active_session)

    def _session_response(
        self, login: str, response: OperationResponse, expected_errors: tuple[int, ...]
    ) -> OperationResponse:
        if response.code in (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            *expected_errors,
        ):
            return response
        if response.code != OperationResponse.SUCCEED or type(response.body) is not int:
            return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        account = Account(login)
        account.active_session = response.body
        account.init_data_storage(self.server_accounts_data)
        return OperationResponse(OperationResponse.SUCCEED, account)

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.register(login, password)
        return self._session_response(
            login, response, (OperationResponse.ALREADY_INITIATED,)
        )

    def call_login(self, login: str, password: str) -> OperationResponse:
        return self._session_response(
            login,
            self.server_auth_data.login(login, password),
            (
                OperationResponse.NO_USER_INCORRECT_PASSWORD,
                OperationResponse.ALREADY_LOGGED,
            ),
        )

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in (
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        ):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if not account or not account.get_login():
            self._record_error(OperationResponse.NULL_ARGUMENT)
            return False
        login = account.get_login()
        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if not active:
                self._record_error(OperationResponse.NOT_LOGGED)
                return False
            response = self.call_logout(active)
            if response.code != OperationResponse.SUCCEED:
                self.register_exception(OperationException(response))
                return False
            del self.active_accounts[login]
            return True

    def _record_error(self, code: int, session: int | None = None) -> None:
        self.register_exception(OperationException(OperationResponse(code, session)))

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return self.exceptions_list.copy()
