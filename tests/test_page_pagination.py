import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fastapi_pagination import (
    Page,
    Params,
    UninitializedError,
    add_pagination,
    create_page,
    paginate,
    pagination_ctx,
    resolve_params,
    set_page,
    set_params,
)
from fastapi_pagination.core import LimitOffsetRawParams


class TestParamsModel:
    def test_default_values(self):
        p = Params()
        assert p.page == 1
        assert p.size == 50

    def test_custom_values(self):
        p = Params(page=3, size=25)
        assert p.page == 3
        assert p.size == 25

    def test_to_raw_params_first_page(self):
        p = Params(page=1, size=10)
        raw = p.to_raw_params()
        assert isinstance(raw, LimitOffsetRawParams)
        assert raw.limit == 10
        assert raw.offset == 0

    def test_to_raw_params_second_page(self):
        p = Params(page=2, size=20)
        raw = p.to_raw_params()
        assert raw.limit == 20
        assert raw.offset == 20

    def test_to_raw_params_third_page(self):
        p = Params(page=3, size=15)
        raw = p.to_raw_params()
        assert raw.limit == 15
        assert raw.offset == 30

    def test_invalid_page_zero(self):
        with pytest.raises(Exception):
            Params(page=0, size=10)

    def test_invalid_size_too_large(self):
        with pytest.raises(Exception):
            Params(page=1, size=200)

    def test_invalid_size_zero(self):
        with pytest.raises(Exception):
            Params(page=1, size=0)


class TestRawParams:
    def test_to_slice(self):
        raw = LimitOffsetRawParams(limit=10, offset=20)
        s = raw.to_slice()
        assert s == slice(20, 30)

    def test_to_slice_from_start(self):
        raw = LimitOffsetRawParams(limit=5, offset=0)
        s = raw.to_slice()
        assert s == slice(0, 5)

    def test_include_total_default(self):
        raw = LimitOffsetRawParams(limit=10, offset=0)
        assert raw.include_total is True


class TestPageModel:
    def test_create_page(self):
        params = Params(page=1, size=10)
        page = Page.create(
            items=[1, 2, 3, 4, 5],
            params=params,
            total=50,
        )
        assert page.items == [1, 2, 3, 4, 5]
        assert page.total == 50
        assert page.page == 1
        assert page.size == 10
        assert page.pages == 5

    def test_create_page_partial(self):
        params = Params(page=3, size=10)
        page = Page.create(
            items=[21, 22, 23],
            params=params,
            total=23,
        )
        assert page.items == [21, 22, 23]
        assert page.total == 23
        assert page.page == 3
        assert page.size == 10
        assert page.pages == 3

    def test_create_page_empty(self):
        params = Params(page=1, size=10)
        page = Page.create(items=[], params=params, total=0)
        assert page.items == []
        assert page.total == 0
        assert page.pages == 0

    def test_create_page_wrong_params_type(self):
        class FakeParams:
            pass

        with pytest.raises(TypeError, match="Page requires Params"):
            Page.create(items=[], params=FakeParams(), total=0)

    def test_pages_calculation_ceil(self):
        params = Params(page=1, size=10)
        page = Page.create(items=list(range(10)), params=params, total=25)
        assert page.pages == 3

    def test_page_generic_type(self):
        params = Params(page=1, size=5)
        page = Page[str].create(
            items=["a", "b", "c"],
            params=params,
            total=3,
        )
        assert page.items == ["a", "b", "c"]


class TestPaginate:
    def test_paginate_first_page(self):
        data = list(range(100))
        params = Params(page=1, size=10)
        with set_page(Page):
            result = paginate(data, params)
        assert result.items == list(range(10))
        assert result.total == 100
        assert result.page == 1
        assert result.size == 10
        assert result.pages == 10

    def test_paginate_second_page(self):
        data = list(range(100))
        params = Params(page=2, size=10)
        with set_page(Page):
            result = paginate(data, params)
        assert result.items == list(range(10, 20))
        assert result.total == 100
        assert result.page == 2

    def test_paginate_last_page_partial(self):
        data = list(range(25))
        params = Params(page=3, size=10)
        with set_page(Page):
            result = paginate(data, params)
        assert result.items == [20, 21, 22, 23, 24]
        assert result.total == 25
        assert result.pages == 3

    def test_paginate_empty(self):
        params = Params(page=1, size=10)
        with set_page(Page):
            result = paginate([], params)
        assert result.items == []
        assert result.total == 0

    def test_paginate_custom_length_function(self):
        data = list(range(50))
        params = Params(page=1, size=10)
        with set_page(Page):
            result = paginate(
                data,
                params,
                length_function=lambda seq: 999,
            )
        assert result.total == 999
        assert result.items == list(range(10))

    def test_paginate_with_explicit_params(self):
        data = list(range(30))
        params = Params(page=2, size=5)
        with set_page(Page):
            result = paginate(data, params)
        assert result.items == [5, 6, 7, 8, 9]
        assert result.page == 2
        assert result.size == 5


class TestContextManagement:
    def test_set_params_context(self):
        params = Params(page=1, size=10)
        with set_params(params):
            resolved = resolve_params()
            assert resolved is params

    def test_resolve_params_explicit(self):
        params = Params(page=2, size=20)
        resolved = resolve_params(params)
        assert resolved is params

    def test_resolve_params_uninitialized(self):
        with pytest.raises(UninitializedError):
            resolve_params()

    def test_set_page_context(self):
        with set_page(Page):
            with set_params(Params(page=1, size=10)):
                page = create_page([1, 2, 3], total=3)
                assert isinstance(page, Page)
                assert page.items == [1, 2, 3]


class TestFastAPIIntegration:
    def _make_app(self):
        app = FastAPI()

        @app.get("/items", response_model=Page[int])
        async def get_items():
            return paginate(list(range(100)))

        add_pagination(app)
        return app

    def test_basic_pagination_route(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?page=1&size=10")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == list(range(10))
        assert data["total"] == 100
        assert data["page"] == 1
        assert data["size"] == 10
        assert data["pages"] == 10

    def test_second_page(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?page=2&size=20")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == list(range(20, 40))
        assert data["total"] == 100
        assert data["page"] == 2
        assert data["size"] == 20
        assert data["pages"] == 5

    def test_default_params(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items")
        assert resp.status_code == 200
        data = resp.json()
        assert data["page"] == 1
        assert data["size"] == 50

    def test_invalid_page_param(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?page=0")
        assert resp.status_code == 422

    def test_size_over_limit(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?size=200")
        assert resp.status_code == 422

    def test_pagination_ctx_manual(self):
        app = FastAPI()

        @app.get(
            "/manual",
            response_model=Page[int],
            dependencies=[Depends(pagination_ctx(Page))],
        )
        async def manual_route():
            return paginate(list(range(50)))

        client = TestClient(app)
        resp = client.get("/manual?page=1&size=5")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == list(range(5))
        assert data["total"] == 50

    def test_add_pagination_idempotent(self):
        app = self._make_app()
        add_pagination(app)
        client = TestClient(app)
        resp = client.get("/items?page=1&size=10")
        assert resp.status_code == 200


from fastapi import Depends
