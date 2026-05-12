import inspect
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import ExitStack, asynccontextmanager, contextmanager
from contextvars import ContextVar
from copy import copy
from typing import Annotated, Any, Callable, TypeVar, cast, get_origin

from fastapi import Depends, FastAPI, Request, Response
from fastapi.dependencies.utils import (
    get_parameterless_sub_dependant,
    lenient_issubclass,
)
from fastapi.routing import APIRoute, APIRouter
from pydantic import BaseModel

try:
    from fastapi.routing import request_response
except ImportError:
    from starlette.routing import request_response

from .core import (
    PageBase,
    PaginationParams,
    UninitializedError,
)

T = TypeVar("T")

_params_var: ContextVar[PaginationParams] = ContextVar("_params_var")
_page_var: ContextVar[type[PageBase[Any]]] = ContextVar("_page_var")

_response_var: ContextVar[Response] = ContextVar("_response_var")
_request_var: ContextVar[Request] = ContextVar("_request_var")

_items_var: ContextVar[Sequence[Any]] = ContextVar("_items_var")
_transformer_var: ContextVar[Callable | None] = ContextVar("_transformer_var", default=None)


def _unwrap_annotated(ann: Any) -> Any:
    if get_origin(ann) is Annotated:
        return ann.__args__[0]
    return ann


@contextmanager
def _set_ctx_var(var: ContextVar[T], value: T) -> Iterator[None]:
    token = var.set(value)
    try:
        yield
    finally:
        try:
            var.reset(token)
        except ValueError:
            pass


def resolve_params(params: PaginationParams | None = None) -> PaginationParams:
    if params is not None:
        return params
    try:
        return _params_var.get()
    except LookupError:
        raise UninitializedError(
            "Use params argument, add_pagination, or pagination_ctx"
        ) from None


def resolve_page(params: PaginationParams | None = None) -> type[PageBase[Any]]:
    try:
        return _page_var.get()
    except LookupError:
        if params is not None:
            p = params
        else:
            try:
                p = _params_var.get()
            except LookupError:
                p = None

        if p is not None and p.__page_type__ is not None:
            return p.__page_type__

        raise UninitializedError(
            "Cannot resolve page type. Use set_page or pagination_ctx."
        ) from None


def set_params(params: PaginationParams) -> Any:
    return _set_ctx_var(_params_var, params)


def set_page(page_cls: type[PageBase[Any]]) -> Any:
    return _set_ctx_var(_page_var, page_cls)


def set_items_transformer(transformer: Callable) -> Any:
    return _set_ctx_var(_transformer_var, transformer)


def get_request() -> Request:
    try:
        return _request_var.get()
    except LookupError:
        raise RuntimeError("request context var must be set") from None


def get_response() -> Response:
    try:
        return _response_var.get()
    except LookupError:
        raise RuntimeError("response context var must be set") from None


def create_page(
    items: Sequence[T],
    /,
    total: int | None = None,
    params: PaginationParams | None = None,
    **kwargs: Any,
) -> PageBase[T]:
    resolved_params = resolve_params(params)
    page_cls = resolve_page(resolved_params)

    with _set_ctx_var(_items_var, items):
        return page_cls.create(
            items,
            resolved_params,
            total=total,
            **kwargs,
        )


def pagination_items() -> Sequence[Any]:
    try:
        return _items_var.get()
    except LookupError:
        raise UninitializedError(
            "pagination_items must be called inside create_page"
        ) from None


def resolve_items_transformer(
    transformer: Callable | None = None,
) -> Callable | None:
    if transformer is not None:
        return transformer
    return _transformer_var.get()


def apply_items_transformer(
    items: Sequence[Any],
    transformer: Callable | None = None,
    *,
    async_: bool = False,
) -> Any:
    transformer = resolve_items_transformer(transformer)
    if transformer is None:
        return items

    is_coro = _is_async_callable(transformer)

    if is_coro and not async_:
        raise ValueError(
            "apply_items_transformer called with async_=False but transformer is async"
        )

    result = transformer(items)
    return result


def _is_async_callable(obj: Any) -> bool:
    import functools

    while isinstance(obj, functools.partial):
        obj = obj.func
    return inspect.iscoroutinefunction(obj) or (
        callable(obj) and inspect.iscoroutinefunction(getattr(obj, "__call__", None))
    )


def _build_params_dependency(
    params_cls: type[PaginationParams],
) -> Callable[..., AsyncIterator[PaginationParams]]:
    async def _params_dep(**kwargs: Any) -> AsyncIterator[PaginationParams]:
        if issubclass(params_cls, BaseModel):
            val = params_cls.model_validate(kwargs, by_name=True)
        else:
            val = params_cls(**kwargs)
        with set_params(val):
            yield val

    if issubclass(params_cls, BaseModel):
        sig_params = []
        for name, field in params_cls.model_fields.items():
            sig_params.append(
                inspect.Parameter(
                    name=name,
                    kind=inspect.Parameter.KEYWORD_ONLY,
                    annotation=field.annotation,
                    default=field,
                )
            )
        _params_dep.__signature__ = inspect.Signature(parameters=sig_params)
    else:
        _params_dep.__signature__ = inspect.signature(params_cls)

    return _params_dep


async def _noop_dep() -> None:
    pass


def pagination_ctx(
    page: type[PageBase[Any]] | None = None,
    params: type[PaginationParams] | None = None,
    transformer: Callable | None = None,
    __page_ctx_dep__: bool = False,
) -> Callable[..., AsyncIterator[PaginationParams]]:
    if page is not None and params is None:
        params = page.__params_type__

    params_dep: Any = _build_params_dependency(params) if params is not None else _noop_dep

    async def _ctx_dependency(
        req: Request,
        res: Response,
        _params: Annotated[Any, Depends(params_dep)],
    ) -> AsyncIterator[PaginationParams]:
        with ExitStack() as stack:
            if page is not None:
                stack.enter_context(set_page(page))
            if transformer is not None:
                stack.enter_context(set_items_transformer(transformer))
            stack.enter_context(_set_ctx_var(_response_var, res))
            stack.enter_context(_set_ctx_var(_request_var, req))
            yield cast(PaginationParams, _params)

    if __page_ctx_dep__:
        _ctx_dependency.__page_ctx_dep__ = True

    return _ctx_dependency


def _try_get_body_field(route: APIRoute) -> Any:
    from fastapi.dependencies.utils import get_body_field

    try:
        return get_body_field(
            flat_dependant=route.dependant,
            name=route.unique_id,
            embed_body_fields=route._embed_body_fields,
        )
    except (TypeError, AttributeError):
        return get_body_field(
            dependant=route.dependant,
            name=route.unique_id,
        )


def _patch_route(route: APIRoute) -> None:
    if any(
        hasattr(d.call, "__page_ctx_dep__")
        for d in route.dependant.dependencies
    ):
        return

    page_cls = _unwrap_annotated(route.response_model)

    if not lenient_issubclass(page_cls, PageBase):
        return

    dep = Depends(pagination_ctx(page_cls, __page_ctx_dep__=True))
    route.dependencies.append(dep)
    route.dependant.dependencies.append(
        get_parameterless_sub_dependant(
            depends=dep,
            path=route.path_format,
        ),
    )
    route.body_field = _try_get_body_field(route)
    route.app = request_response(route.get_route_handler())


def _apply_pagination(parent: FastAPI | APIRouter) -> None:
    for route in parent.routes:
        if isinstance(route, APIRoute):
            _patch_route(route)

    if isinstance(parent, FastAPI) and parent.openapi_schema:
        old_schema = parent.openapi_schema
        parent.openapi_schema = None
        new_schema = parent.openapi()
        try:
            old_schema["paths"].update(new_schema["paths"])
        except KeyError:
            pass
        try:
            old_schema["components"]["schemas"].update(
                new_schema["components"]["schemas"]
            )
        except KeyError:
            pass
        parent.openapi_schema = old_schema


ParentT = TypeVar("ParentT", APIRouter, FastAPI)


def add_pagination(parent: ParentT) -> ParentT:
    _apply_pagination(parent)

    router = parent.router if isinstance(parent, FastAPI) else parent
    original_lifespan = router.lifespan_context

    @asynccontextmanager
    async def lifespan(app: Any) -> AsyncIterator[Any]:
        _apply_pagination(parent)
        async with original_lifespan(app) as state:
            yield state

    router.lifespan_context = lifespan
    return parent
