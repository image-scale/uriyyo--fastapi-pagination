from typing import ClassVar, Generic, TypeVar

import pytest
from fastapi import FastAPI, Query

from fastapi_pagination import Page, Params, add_pagination, paginate
from fastapi_pagination.core import PageBase, PaginationParams
from fastapi_pagination.customization import (
    ClsNamespace,
    CustomizedPage,
    PageCustomizer,
    UseAdditionalFields,
    UseExcludedFields,
    UseFieldsAliases,
    UseIncludeTotal,
    UseModelConfig,
    UseModule,
    UseName,
    UseOptionalParams,
    UseParams,
    UseParamsFields,
)


class _NoopCustomizer(PageCustomizer):
    def customize_page_ns(self, page_cls, ns):
        pass


def test_no_customizers_returns_same():
    assert CustomizedPage[Page] is Page


def test_invalid_customizer_raises():
    with pytest.raises(TypeError, match="Expected PageCustomizer or PageTransformer"):
        CustomizedPage[Page, object()]


def test_use_name():
    MyPage = CustomizedPage[Page, UseName("MyPage")]
    assert MyPage.__name__ == "MyPage"
    assert MyPage.__qualname__ == "MyPage"


def test_use_module():
    MyPage = CustomizedPage[Page, UseModule("my_module")]
    assert MyPage.__module__ == "my_module"


def test_default_module():
    MyPage = CustomizedPage[Page, _NoopCustomizer()]
    assert MyPage.__module__ == __name__


def test_use_params():
    class CustomParams(PaginationParams):
        pass

    MyPage = CustomizedPage[Page, UseParams(CustomParams)]
    assert issubclass(MyPage.__params_type__, CustomParams)


def test_use_params_after_include_total_raises():
    class CustomParams(PaginationParams):
        pass

    with pytest.raises(ValueError, match="Params type was already customized"):
        CustomizedPage[Page, UseIncludeTotal(True), UseParams(CustomParams)]


def test_use_params_fields():
    MyPage = CustomizedPage[Page, UseParamsFields(page=10, size=20)]
    params = MyPage.__params_type__()
    assert params.page == 10
    assert params.size == 20


def test_use_params_fields_unknown():
    with pytest.raises(ValueError, match="Unknown field unknown_field"):
        CustomizedPage[Page, UseParamsFields(unknown_field=10)]

    with pytest.raises(ValueError, match="Unknown fields a, b"):
        CustomizedPage[Page, UseParamsFields(a=10, b=1)]


def test_use_query_field():
    MyPage = CustomizedPage[Page, UseParamsFields(page=Query(10), size=Query(20))]
    params = MyPage.__params_type__()
    assert params.page == 10
    assert params.size == 20


def test_use_params_fields_class_var():
    class _Params(Page.__params_type__):
        var: ClassVar[int] = 10

    T = TypeVar("T")

    class _Page(Page[T], Generic[T]):
        __params_type__ = _Params

    MyPage = CustomizedPage[_Page, UseParamsFields(var=20)]
    assert MyPage.__params_type__.var == 20


def test_use_params_fields_non_pydantic():
    T = TypeVar("T")

    class BadPage(Page[T]):
        __params_type__ = object

    with pytest.raises(TypeError, match="must be subclass of BaseModel"):
        CustomizedPage[BadPage, UseParamsFields(page=10)]


def test_use_optional_params():
    MyPage = CustomizedPage[Page, UseOptionalParams()]
    params = MyPage.__params_type__()
    assert params.page is None
    assert params.size is None


def test_use_include_total_false():
    MyPage = CustomizedPage[Page, UseIncludeTotal(False)]
    raw = MyPage.__params_type__().to_raw_params()
    assert raw.include_total is False


def test_use_include_total_true():
    MyPage = CustomizedPage[Page, UseIncludeTotal(True)]
    raw = MyPage.__params_type__().to_raw_params()
    assert raw.include_total is True


def test_additional_fields():
    MyPage = CustomizedPage[
        Page,
        UseAdditionalFields(
            a=int,
            b=(str, "my-default"),
        ),
    ]

    from pydantic_core import PydanticUndefined

    assert MyPage.model_fields["a"].annotation is int
    assert MyPage.model_fields["a"].default is PydanticUndefined

    assert MyPage.model_fields["b"].annotation is str
    assert MyPage.model_fields["b"].default == "my-default"


def test_use_excluded_fields():
    MyPage = CustomizedPage[Page, UseExcludedFields("total")]
    assert MyPage.model_fields["total"].exclude


def test_use_field_aliases():
    MyPage = CustomizedPage[Page, UseFieldsAliases(total="count")]
    assert MyPage.model_fields["total"].serialization_alias == "count"


def test_use_model_config():
    MyPage = CustomizedPage[
        Page,
        UseModelConfig(populate_by_name=False),
    ]
    assert MyPage.model_config["populate_by_name"] is False


def test_double_customization():
    First = CustomizedPage[Page, UseModule("first")]
    Second = CustomizedPage[First, UseModule("second")]
    assert Second.__name__ == "PageCustomized"
    assert Second.__module__ == "second"


def test_custom_customizer():
    class MyCustomizer(PageCustomizer):
        def customize_page_ns(self, page_cls, ns):
            ns["__customized__"] = True

    MyPage = CustomizedPage[Page, MyCustomizer()]
    assert MyPage.__customized__ is True


def test_happy_path_multiple_customizers():
    MyPage = CustomizedPage[
        Page,
        UseName("CustomPage"),
        UseModule("custom_module"),
        UseParams(Params),
        UseIncludeTotal(False),
        UseParamsFields(page=10),
        UseOptionalParams(),
    ]
    assert MyPage.__name__ == "CustomPage"
    assert MyPage.__module__ == "custom_module"
