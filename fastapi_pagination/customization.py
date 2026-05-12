from __future__ import annotations

from abc import abstractmethod
from collections.abc import Sequence
from copy import copy
from dataclasses import dataclass
from types import new_class
from typing import (
    Any,
    ClassVar,
    Generic,
    Protocol,
    TypeAlias,
    TypeVar,
    cast,
    get_type_hints,
    runtime_checkable,
)

from fastapi import Query
from fastapi.params import Param
from pydantic import BaseModel, ConfigDict, create_model
from pydantic.fields import FieldInfo

from .core import PageBase, PaginationParams, RawParamsBase

ClsNamespace: TypeAlias = dict[str, Any]

TPage = TypeVar("TPage")


def _get_page_bases(cls: type) -> tuple[type[Any], ...]:
    params = cls.__pydantic_generic_metadata__["parameters"]
    if not params:
        return (cls,)
    return (cls[params], Generic[params])


def _create_page_subclass(cls: type, new_ns: ClsNamespace) -> type:
    new_cls = new_class(
        new_ns.get("__name__", cls.__name__),
        _get_page_bases(cls),
        exec_body=lambda ns: ns.update(new_ns),
    )
    return new_cls


def _create_params_subclass(cls: type[PaginationParams], new_ns: ClsNamespace) -> type[PaginationParams]:
    new_cls = new_class(
        new_ns.get("__name__", cls.__name__),
        (cls,),
        exec_body=lambda ns: ns.update(new_ns),
    )
    return cast(type[PaginationParams], new_cls)


def _get_caller_module() -> str | None:
    import inspect
    frame = inspect.currentframe()
    # Walk up: _get_caller_module -> customize_page_ns/CustomizedPage.__class_getitem__ -> caller
    for _ in range(2):
        if frame is None:
            return None
        frame = frame.f_back
    if frame is None:
        return None
    return cast(str | None, frame.f_globals.get("__name__"))


class CustomizedPage:
    def __class_getitem__(cls, item: Any) -> Any:
        if not isinstance(item, tuple):
            item = (item,)

        page_cls, *customizers = item

        assert isinstance(page_cls, type), f"Expected type, got {page_cls!r}"
        assert issubclass(page_cls, PageBase), f"Expected subclass of PageBase, got {page_cls!r}"

        if not customizers:
            return page_cls

        for c in customizers:
            if not isinstance(c, (PageCustomizer, PageTransformer)):
                raise TypeError(f"Expected PageCustomizer or PageTransformer, got {c!r}")

        for c in customizers:
            if isinstance(c, PageTransformer):
                page_cls = c.transform_page_cls(page_cls)

        original_name = page_cls.__name__.removesuffix("Customized")
        cls_name = f"{original_name}Customized"

        new_ns: ClsNamespace = {
            "__name__": cls_name,
            "__qualname__": cls_name,
            "__module__": _get_caller_module(),
            "__params_type__": page_cls.__params_type__,
            "__field_aliases__": copy(getattr(page_cls, "__field_aliases__", {})),
            "__excluded_fields__": copy(getattr(page_cls, "__excluded_fields__", set())),
            "model_config": {},
        }

        for c in customizers:
            if isinstance(c, PageCustomizer):
                c.customize_page_ns(page_cls, new_ns)

        params_type = _create_params_subclass(
            cast(type[PaginationParams], new_ns["__params_type__"]),
            {"__page_type__": None},
        )
        new_ns["__params_type__"] = params_type

        return _create_page_subclass(page_cls, new_ns)


@runtime_checkable
class PageCustomizer(Protocol):
    @abstractmethod
    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        pass


@runtime_checkable
class PageTransformer(Protocol):
    @abstractmethod
    def transform_page_cls(self, page_cls: type) -> type:
        pass


@dataclass
class UseName(PageCustomizer):
    name: str

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        ns["__name__"] = self.name
        ns["__qualname__"] = self.name


@dataclass
class UseModule(PageCustomizer):
    module: str

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        ns["__module__"] = self.module


@dataclass
class UseParams(PageCustomizer):
    params: type[PaginationParams]

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        if page_cls.__params_type__ is not ns["__params_type__"]:
            raise ValueError(
                "Params type was already customized, cannot customize it again. "
                "(IncludeTotal/UseParamsFields must go after UseParams)"
            )
        ns["__params_type__"] = self.params


def _resolve_params_field_updates(
    cls: type[PaginationParams],
    fields: ClsNamespace,
) -> ClsNamespace:
    if not issubclass(cls, BaseModel):
        raise TypeError(f"{cls.__name__} must be subclass of BaseModel")

    model_fields = dict(cls.model_fields)
    class_vars = cls.__class_vars__ if hasattr(cls, '__class_vars__') else set()
    unknown = sorted(fields.keys() - model_fields.keys() - class_vars)
    if unknown:
        ending = "s" if len(unknown) > 1 else ""
        raise ValueError(f"Unknown field{ending} {', '.join(unknown)}")

    anns = get_type_hints(cls)

    def _wrap(name: str, v: Any) -> Any:
        if name in class_vars:
            return v
        if isinstance(v, (Param, FieldInfo)):
            return v
        return Query(v)

    def _ann(name: str, v: Any) -> Any:
        return getattr(v, "annotation", None) or anns[name]

    return {name: (_ann(name, val), _wrap(name, val)) for name, val in fields.items()}


class UseParamsFields(PageCustomizer):
    def __init__(self, **kwargs: Any) -> None:
        self.fields = kwargs

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        params_cls = ns["__params_type__"]
        ns["__params_type__"] = create_model(
            params_cls.__name__,
            __base__=params_cls,
            **_resolve_params_field_updates(params_cls, self.fields),
        )


class UseOptionalParams(PageCustomizer):
    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        params_cls = ns["__params_type__"]
        if not issubclass(params_cls, BaseModel):
            return

        optional_fields = {}
        for name, field in params_cls.model_fields.items():
            f = copy(field)
            f.annotation = f.annotation | None
            f.default = None
            f.default_factory = None
            optional_fields[name] = f

        customizer = UseParamsFields(**optional_fields)
        customizer.customize_page_ns(page_cls, ns)

        opt_fields = UseOptionalFields()
        opt_fields.customize_page_ns(page_cls, ns)


@dataclass
class UseIncludeTotal(PageCustomizer):
    include_total: bool

    update_annotations: bool = True
    affected_fields: Sequence[str] = (
        "total", "page", "size", "pages", "limit", "offset",
    )

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        include_total = self.include_total
        ParamsCls = ns["__params_type__"]

        class CustomizedParams(ParamsCls):
            def to_raw_params(self) -> RawParamsBase:
                raw = super().to_raw_params()
                raw.include_total = include_total
                return raw

        ns["__params_type__"] = CustomizedParams

        if self.update_annotations:
            if self.include_total:
                customizer = UseRequiredFields(fields=self.affected_fields)
            else:
                customizer = UseOptionalFields(fields=self.affected_fields)
            customizer.customize_page_ns(page_cls, ns)


class UseAdditionalFields(PageCustomizer):
    def __init__(self, **fields: Any) -> None:
        self.fields = fields

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        anns = ns.setdefault("__annotations__", {})
        for name, field in self.fields.items():
            if isinstance(field, tuple):
                anns[name], ns[name] = field
            else:
                anns[name] = field


class UseFieldTypeAnnotations(PageCustomizer):
    def __init__(self, **anns: Any) -> None:
        self.anns = anns

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        anns = ns.setdefault("__annotations__", {})
        anns.update(self.anns)


class UseExcludedFields(PageCustomizer):
    def __init__(self, *fields: str) -> None:
        self.fields = fields

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        ns["__excluded_fields__"].update(self.fields)


class UseFieldsAliases(PageCustomizer):
    def __init__(self, **aliases: str) -> None:
        self.aliases = aliases

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        ns["__field_aliases__"].update(self.aliases)


@dataclass
class UseModelConfig(PageCustomizer):
    def __init__(self, **kwargs: Any) -> None:
        self.config = kwargs

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        ns["model_config"].update(self.config)


@dataclass
class UseOptionalFields(PageCustomizer):
    required: bool = False
    fields: Sequence[str] = (
        "total", "page", "size", "pages", "limit", "offset",
    )

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        model_fields = dict(page_cls.model_fields)
        matching = {n: f for n, f in model_fields.items() if n in self.fields}
        if not matching:
            return

        from .core import GreaterEqualZero
        from typing import Annotated, get_origin, get_args

        additions = {}
        for name, field in matching.items():
            f = copy(field)
            f.annotation = f.annotation | None
            f.default = None
            f.default_factory = None

            tp = f.annotation
            if f.metadata:
                from typing import Annotated
                tp = Annotated[tuple([tp] + list(f.metadata))]

            additions[name] = (tp, None)

        customizer = UseAdditionalFields(**additions)
        customizer.customize_page_ns(page_cls, ns)


@dataclass
class UseRequiredFields(PageCustomizer):
    required: bool = True
    fields: Sequence[str] = (
        "total", "page", "size", "pages", "limit", "offset",
    )

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        model_fields = dict(page_cls.model_fields)
        matching = {n: f for n, f in model_fields.items() if n in self.fields}
        if not matching:
            return

        from pydantic.fields import FieldInfo
        from copy import copy

        type_updates = {}
        for name, field in matching.items():
            f = copy(field)
            ann = f.annotation
            # Remove Optional wrapper if present
            origin = getattr(ann, "__origin__", None)
            if origin is type(int | None):
                args = [a for a in ann.__args__ if a is not type(None)]
                if len(args) == 1:
                    ann = args[0]

            if f.metadata:
                from typing import Annotated
                ann = Annotated[tuple([ann] + list(f.metadata))]

            type_updates[name] = ann

        customizer = UseFieldTypeAnnotations(**type_updates)
        customizer.customize_page_ns(page_cls, ns)
