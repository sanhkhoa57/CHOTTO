"""Chotto Pro as a Microsoft Store durable add-on: who owns it, what it costs, and buying it.

Talks to ``Windows.Services.Store`` through pythonnet (already shipped for pywebview). pythonnet cannot call WinRT
objects directly, so every call goes through .NET reflection on the interface types. Only works inside the MSIX package
installed from the Store; everything else raises ``StoreError`` with a code the page translates.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Callable, Final, Literal, Protocol

from chotto import license as reader

from .license_crypto import launcher_data_dir

_LOG = logging.getLogger(__name__)

#: Store ID of the "Chotto Pro" durable add-on (Partner Center > Chotto Launcher > Add-ons). Empty = not on sale yet.
PRO_ADDON_STORE_ID: Final = "9N9LX84HD99M"
MOCK_ENV: Final = "CHOTTO_LAUNCHER_MOCK_STORE"

_QUERY_TIMEOUT_MS: Final = 30_000
#: StorePurchaseStatus, in order.
_PURCHASE: Final = ("succeeded", "already_owned", "cancelled", "offline", "store_error")


class StoreError(Exception):
    """A failed Store request; ``code`` is shown to the UI (translated in app.js)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Store(Protocol):
    """What ``StoreBackend`` needs: the real Store or the mock."""

    source: Literal["store", "mock"]
    addon_id: str

    def check_pro_license(self) -> bool:
        """Whether this Microsoft account owns Pro. Raises StoreError when the Store cannot tell."""

    def price(self) -> str:
        """Price to show, formatted by the Store for the user's market. Raises StoreError."""

    def purchase_pro(self, window: Any) -> None:
        """Show the purchase dialog and wait for it. Returns when Pro is owned, raises StoreError otherwise."""


def owns_addon(licenses: list[tuple[str, bool]], addon_id: str) -> bool:
    """``licenses`` = (SkuStoreId, IsActive); a SkuStoreId is ``<Store ID>/<SKU>``."""
    return bool(addon_id) and any(active and sku.split("/")[0] == addon_id for sku, active in licenses)


# --- WinRT through .NET reflection -----------------------------------------------------------------------------------
def _winrt(name: str) -> Any:
    import clr  # noqa: F401
    from System import Type

    return Type.GetType(f"{name}, Windows, ContentType=WindowsRuntime", True)


def _get(type_: Any, obj: Any, name: str) -> Any:
    return type_.GetProperty(name).GetValue(obj)


def _call(type_: Any, obj: Any, name: str, *args: Any) -> Any:
    from System import Array, Object

    method = next(m for m in type_.GetMethods() if m.Name == name and m.GetParameters().Length == len(args))
    return method.Invoke(obj, Array[Object](list(args)))


def _task(operation: Any, result_type: Any) -> Any:
    """``IAsyncOperation<result_type>`` as a .NET Task."""
    import clr
    from System import Array, Object, Type

    clr.AddReference("System.Runtime.WindowsRuntime")
    extensions = Type.GetType("System.WindowsRuntimeSystemExtensions, System.Runtime.WindowsRuntime, Version=4.0.0.0, "
                              "Culture=neutral, PublicKeyToken=b77a5c561934e089", True)
    as_task = next(m for m in extensions.GetMethods() if m.Name == "AsTask" and m.GetParameters().Length == 1
                   and m.IsGenericMethodDefinition and m.GetParameters()[0].ParameterType.Name == "IAsyncOperation`1")
    return as_task.MakeGenericMethod(Array[Type]([result_type])).Invoke(None, Array[Object]([operation]))


def _result(task: Any, timeout_ms: int) -> Any:
    """Wait for the task (pythonnet releases the GIL meanwhile)."""
    if not task.Wait(timeout_ms):
        raise StoreError("offline")
    return task.GetType().GetProperty("Result").GetValue(task)


def _attach_window(context: Any, hwnd: int) -> None:
    """``IInitializeWithWindow.Initialize``: desktop apps must say which window owns the purchase dialog."""
    import ctypes

    from System.Runtime.InteropServices import Marshal

    pointer = Marshal.GetIUnknownForObject(context)
    try:
        unknown = ctypes.c_void_p(pointer.ToInt64())
        vtable = ctypes.cast(unknown, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        iid = (ctypes.c_ubyte * 16).from_buffer_copy(
            bytes.fromhex("BDD4683E3571104D80189FB6D9F33FA1"))  # {3E68D4BD-7135-4D10-8018-9FB6D9F33FA1}
        target = ctypes.c_void_p()
        query = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(vtable[0] or 0)
        if query(unknown, ctypes.byref(iid), ctypes.byref(target)) < 0 or not target:
            raise StoreError("store_error")
        methods = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        try:
            initialize = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)(methods[3] or 0)
            if initialize(target, hwnd) < 0:
                raise StoreError("store_error")
        finally:
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(methods[2] or 0)(target)
    finally:
        Marshal.Release(pointer)


class MicrosoftStore:
    """The real Store."""

    source: Literal["store", "mock"] = "store"

    def __init__(self, addon_id: str = PRO_ADDON_STORE_ID) -> None:
        self.addon_id = addon_id

    def _run(self, action: Callable[[], Any]) -> Any:
        if not self.addon_id:
            raise StoreError("not_on_sale")
        if reader.package_publisher_id() is None:
            raise StoreError("not_from_store")  # run from source or the .exe installer: no Store identity
        try:
            return action()
        except StoreError:
            raise
        except Exception as error:  # .NET exceptions too
            _LOG.warning("Microsoft Store request failed", exc_info=True)
            raise StoreError("store_error") from error

    @staticmethod
    def _context() -> tuple[Any, Any]:
        type_ = _winrt("Windows.Services.Store.StoreContext")
        return type_, type_.GetMethod("GetDefault").Invoke(None, None)

    def check_pro_license(self) -> bool:
        def action() -> bool:
            type_, context = self._context()
            app_type = _winrt("Windows.Services.Store.StoreAppLicense")
            app = _result(_task(_call(type_, context, "GetAppLicenseAsync"), app_type), _QUERY_TIMEOUT_MS)
            # No licence for the (free) app itself: the Store cannot speak for this account, so an empty add-on list
            # means "unknown", not "refunded".
            if app is None or not _get(app_type, app, "IsActive"):
                raise StoreError("store_error")
            addons = app_type.GetProperty("AddOnLicenses")
            license_type = _winrt("Windows.Services.Store.StoreLicense")
            values = addons.PropertyType.GetProperty("Values").GetValue(addons.GetValue(app))
            return owns_addon([(str(_get(license_type, item, "SkuStoreId")), bool(_get(license_type, item, "IsActive")))
                               for item in values], self.addon_id)

        return bool(self._run(action))

    def price(self) -> str:
        def action() -> str:
            import clr  # noqa: F401
            from System import Array, String

            type_, context = self._context()
            query_type = _winrt("Windows.Services.Store.StoreProductQueryResult")
            operation = _call(type_, context, "GetStoreProductsAsync", Array[String](["Durable"]),
                              Array[String]([self.addon_id]))
            result = _result(_task(operation, query_type), _QUERY_TIMEOUT_MS)
            products = query_type.GetProperty("Products")
            product_type = _winrt("Windows.Services.Store.StoreProduct")
            price_type = _winrt("Windows.Services.Store.StorePrice")
            for item in products.PropertyType.GetProperty("Values").GetValue(products.GetValue(result)):
                return str(_get(price_type, _get(product_type, item, "Price"), "FormattedPrice"))
            raise StoreError("store_error")

        return str(self._run(action))

    def purchase_pro(self, window: Any) -> None:
        def action() -> None:
            import clr  # noqa: F401
            from System import Func, Object

            native = window.native
            result_type = _winrt("Windows.Services.Store.StorePurchaseResult")
            failed: list[Exception] = []

            def start() -> Any:  # on the UI thread: RequestPurchaseAsync refuses any other one
                try:
                    type_, context = self._context()
                    _attach_window(context, native.Handle.ToInt64())
                    return _task(_call(type_, context, "RequestPurchaseAsync", self.addon_id), result_type)
                except Exception as error:
                    failed.append(error)
                    return None

            task = native.Invoke(Func[Object](start))
            if failed:
                raise failed[0]
            result = _result(task, -1)  # the user may take as long as they like
            status = int(_get(result_type, result, "Status"))
            code = _PURCHASE[status] if 0 <= status < len(_PURCHASE) else "store_error"
            if code not in ("succeeded", "already_owned"):
                raise StoreError(code)

        self._run(action)


# --- mock ------------------------------------------------------------------------------------------------------------
class MockStore:
    """A pretend Store for source runs and test packages: buying always works, at once and for free."""

    source: Literal["store", "mock"] = "mock"
    addon_id = "MOCK"

    def __init__(self, data_dir: Path | None = None) -> None:
        self._path = (data_dir or launcher_data_dir()) / "mock_store.json"  # delete it to "refund"

    def check_pro_license(self) -> bool:
        try:
            data = json.loads(self._path.read_text("utf-8"))
        except (OSError, ValueError):
            return False
        return isinstance(data, dict) and data.get("owned") is True

    def price(self) -> str:
        return "[MOCK] 0 ₫"

    def purchase_pro(self, window: Any) -> None:
        self._path.write_text(json.dumps({"owned": True}), "utf-8")


def open_store() -> Store:
    """The real Store, or the mock when asked for (never in a released build)."""
    if os.environ.get(MOCK_ENV) == "1" and reader.mock_allowed():
        return MockStore()
    return MicrosoftStore()
