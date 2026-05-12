from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, Generic, Literal, TypeAlias, TypeVar

from pydantic import BaseModel, conint
from typing_extensions import Self, TypeIs

T = TypeVar("T")

ParamsKind: TypeAlias = Literal["limit-offset", "cursor"]
Cursor: TypeAlias = str | bytes
ExtraData: TypeAlias = dict[str, Any]

GreaterEqualZero: TypeAlias = conint(ge=0)
GreaterEqualOne: TypeAlias = conint(ge=1)


class PaginationError(Exception):
    pass


class UninitializedError(PaginationError, RuntimeError):
    pass


class UnsupportedError(PaginationError):
    pass


class RawParamsBase:
    kind: ClassVar[ParamsKind]
    include_total: bool

    def as_limit_offset(self) -> LimitOffsetRawParams:
        if is_limit_offset_raw(self):
            return self
        raise ValueError("Not limit-offset params")

    def as_cursor(self) -> CursorRawParams:
        if is_cursor_raw(self):
            return self
        raise ValueError("Not cursor params")


def is_limit_offset_raw(params: RawParamsBase) -> TypeIs[LimitOffsetRawParams]:
    return params.kind == "limit-offset"


def is_cursor_raw(params: RawParamsBase) -> TypeIs[CursorRawParams]:
    return params.kind == "cursor"


@dataclass
class LimitOffsetRawParams(RawParamsBase):
    limit: int | None = None
    offset: int | None = None
    include_total: bool = True
    kind: ClassVar[ParamsKind] = "limit-offset"

    def to_slice(self) -> slice:
        start = self.offset
        if self.limit is not None:
            end = (self.offset or 0) + self.limit
        else:
            end = None
        return slice(start, end)


@dataclass
class CursorRawParams(RawParamsBase):
    cursor: Cursor | None
    size: int
    include_total: bool = True
    kind: ClassVar[ParamsKind] = "cursor"


def link_page_params(
    page_cls: type[PageBase[Any]],
    params_cls: type[PaginationParams],
) -> None:
    page_cls.__params_type__ = params_cls
    params_cls.__page_type__ = page_cls


class PaginationParams(ABC):
    __page_type__: ClassVar[type[PageBase[Any]] | None] = None

    @abstractmethod
    def to_raw_params(self) -> RawParamsBase:
        pass

    @classmethod
    def set_page(cls, page_cls: type[PageBase[Any]]) -> None:
        link_page_params(page_cls, cls)


class PageBase(BaseModel, ABC, Generic[T]):
    __params_type__: ClassVar[type[PaginationParams]]

    __field_aliases__: ClassVar[dict[str, str]] = {}
    __excluded_fields__: ClassVar[set[str]] = set()

    items: Sequence[T]
    total: GreaterEqualZero

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        try:
            if cls.__params_type__ and cls.__params_type__.__page_type__ is None:
                cls.__params_type__.set_page(cls)
        except AttributeError:
            pass

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        from contextlib import suppress
        from pydantic import PydanticUndefinedAnnotation

        for field_name in cls.__excluded_fields__:
            if field_name in cls.model_fields:
                cls.model_fields[field_name].exclude = True
        for field_name, alias in cls.__field_aliases__.items():
            if field_name in cls.model_fields:
                cls.model_fields[field_name].serialization_alias = alias

        if cls.__excluded_fields__ or cls.__field_aliases__:
            with suppress(PydanticUndefinedAnnotation):
                cls.model_rebuild(force=True)

    @classmethod
    @abstractmethod
    def create(
        cls,
        items: Sequence[T],
        params: PaginationParams,
        **kwargs: Any,
    ) -> Self:
        pass

    @classmethod
    def set_params(cls, params_cls: type[PaginationParams]) -> None:
        link_page_params(cls, params_cls)
