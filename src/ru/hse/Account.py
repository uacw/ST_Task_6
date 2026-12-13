from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse


class Account:
    def __init__(self, login: str):
        self.storage: IAccountDataSource | None = None
        self.login = login
        self.active_session: int | None = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self) -> int | None:
        return self.active_session

    def init_data_storage(self, accounts_data: IAccountDataSource) -> None:
        self.storage = accounts_data

    @staticmethod
    def _balance_response(
        response: OperationResponse, *, withdrawal: bool = False
    ) -> OperationResponse:
        if response.code in (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        ):
            return OperationResponse(response.code)
        if response.code == OperationResponse.UNDEFINED_ERROR:
            return response
        has_balance = response.code == OperationResponse.SUCCEED or (
            withdrawal and response.code == OperationResponse.NO_MONEY
        )
        if has_balance and isinstance(response.body, float):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def withdraw(self, amount: float) -> OperationResponse:
        if self.storage is None:
            return OperationResponse(OperationResponse.CONNECTION_ERROR)
        if self.active_session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)

        response = self.storage.withdraw(self.login, self.active_session, amount)
        return self._balance_response(response, withdrawal=True)

    def deposit(self, amount: float) -> OperationResponse:
        if self.storage is None:
            return OperationResponse(OperationResponse.CONNECTION_ERROR)
        if self.active_session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)

        response = self.storage.deposit(self.login, self.active_session, amount)
        return self._balance_response(response)

    def get_balance(self) -> OperationResponse:
        if self.storage is None:
            return OperationResponse(OperationResponse.CONNECTION_ERROR)
        if self.active_session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)

        response = self.storage.get_balance(self.login, self.active_session)
        return self._balance_response(response)
