from __future__ import annotations

from dataclasses import dataclass

from .config import Settings


@dataclass
class GraphTokenProvider:
    settings: Settings

    def __post_init__(self) -> None:
        self._app = None

    @property
    def authority(self) -> str:
        if not self.settings.graph_tenant_id:
            raise ValueError("GRAPH_TENANT_ID is required for Microsoft Graph ingestion.")
        return f"https://login.microsoftonline.com/{self.settings.graph_tenant_id}"

    def get_token(self) -> str:
        if not self.settings.graph_client_id:
            raise ValueError("GRAPH_CLIENT_ID is required for Microsoft Graph ingestion.")
        try:
            import msal
        except ImportError as exc:
            raise RuntimeError("Install msal to authenticate with Microsoft Graph.") from exc

        if self.settings.graph_auth_mode == "client_credentials":
            return self._get_client_credentials_token(msal)
        return self._get_device_code_token(msal)

    def _get_client_credentials_token(self, msal_module) -> str:
        secret = self.settings.graph_client_secret
        if secret is None or not secret.get_secret_value():
            raise ValueError("GRAPH_CLIENT_SECRET is required for client_credentials auth.")

        if self._app is None:
            self._app = msal_module.ConfidentialClientApplication(
                client_id=self.settings.graph_client_id,
                client_credential=secret.get_secret_value(),
                authority=self.authority,
            )

        result = self._app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
        return _extract_access_token(result)

    def _get_device_code_token(self, msal_module) -> str:
        if self._app is None:
            self._app = msal_module.PublicClientApplication(
                client_id=self.settings.graph_client_id,
                authority=self.authority,
            )

        accounts = self._app.get_accounts()
        if accounts:
            result = self._app.acquire_token_silent(self.settings.scopes, account=accounts[0])
            if result and "access_token" in result:
                return result["access_token"]

        flow = self._app.initiate_device_flow(scopes=self.settings.scopes)
        if "user_code" not in flow:
            raise RuntimeError(f"Failed to create device-code flow: {flow}")

        print(flow["message"])
        result = self._app.acquire_token_by_device_flow(flow)
        return _extract_access_token(result)


def _extract_access_token(result: dict[str, object]) -> str:
    if "access_token" in result:
        return str(result["access_token"])

    error = result.get("error")
    description = result.get("error_description")
    raise RuntimeError(f"Microsoft Graph authentication failed: {error}: {description}")
