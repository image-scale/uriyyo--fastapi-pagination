import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fastapi_pagination import (
    LimitOffsetPage,
    LimitOffsetParams,
    add_pagination,
    paginate,
    set_page,
)
from fastapi_pagination.core import LimitOffsetRawParams


class TestLimitOffsetParamsModel:
    def test_default_values(self):
        p = LimitOffsetParams()
        assert p.limit == 50
        assert p.offset == 0

    def test_custom_values(self):
        p = LimitOffsetParams(limit=25, offset=100)
        assert p.limit == 25
        assert p.offset == 100

    def test_to_raw_params(self):
        p = LimitOffsetParams(limit=10, offset=30)
        raw = p.to_raw_params()
        assert isinstance(raw, LimitOffsetRawParams)
        assert raw.limit == 10
        assert raw.offset == 30

    def test_to_raw_params_default(self):
        p = LimitOffsetParams()
        raw = p.to_raw_params()
        assert raw.limit == 50
        assert raw.offset == 0

    def test_invalid_limit_zero(self):
        with pytest.raises(Exception):
            LimitOffsetParams(limit=0)

    def test_invalid_limit_over_max(self):
        with pytest.raises(Exception):
            LimitOffsetParams(limit=200)

    def test_invalid_offset_negative(self):
        with pytest.raises(Exception):
            LimitOffsetParams(offset=-1)


class TestLimitOffsetPageModel:
    def test_create_page(self):
        params = LimitOffsetParams(limit=10, offset=0)
        page = LimitOffsetPage.create(
            items=[1, 2, 3, 4, 5],
            params=params,
            total=50,
        )
        assert page.items == [1, 2, 3, 4, 5]
        assert page.total == 50
        assert page.limit == 10
        assert page.offset == 0

    def test_create_page_with_offset(self):
        params = LimitOffsetParams(limit=10, offset=20)
        page = LimitOffsetPage.create(
            items=[21, 22, 23],
            params=params,
            total=23,
        )
        assert page.items == [21, 22, 23]
        assert page.total == 23
        assert page.limit == 10
        assert page.offset == 20

    def test_create_page_empty(self):
        params = LimitOffsetParams(limit=10, offset=0)
        page = LimitOffsetPage.create(items=[], params=params, total=0)
        assert page.items == []
        assert page.total == 0

    def test_page_generic_type(self):
        params = LimitOffsetParams(limit=5, offset=0)
        page = LimitOffsetPage[str].create(
            items=["a", "b"],
            params=params,
            total=2,
        )
        assert page.items == ["a", "b"]


class TestLimitOffsetPaginate:
    def test_paginate_first_chunk(self):
        data = list(range(100))
        params = LimitOffsetParams(limit=10, offset=0)
        with set_page(LimitOffsetPage):
            result = paginate(data, params)
        assert result.items == list(range(10))
        assert result.total == 100
        assert result.limit == 10
        assert result.offset == 0

    def test_paginate_with_offset(self):
        data = list(range(100))
        params = LimitOffsetParams(limit=10, offset=20)
        with set_page(LimitOffsetPage):
            result = paginate(data, params)
        assert result.items == list(range(20, 30))
        assert result.total == 100
        assert result.limit == 10
        assert result.offset == 20

    def test_paginate_end_of_data(self):
        data = list(range(25))
        params = LimitOffsetParams(limit=10, offset=20)
        with set_page(LimitOffsetPage):
            result = paginate(data, params)
        assert result.items == [20, 21, 22, 23, 24]
        assert result.total == 25

    def test_paginate_empty(self):
        params = LimitOffsetParams(limit=10, offset=0)
        with set_page(LimitOffsetPage):
            result = paginate([], params)
        assert result.items == []
        assert result.total == 0


class TestLimitOffsetFastAPIIntegration:
    def _make_app(self):
        app = FastAPI()

        @app.get("/items", response_model=LimitOffsetPage[int])
        async def get_items():
            return paginate(list(range(100)))

        add_pagination(app)
        return app

    def test_basic_request(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?limit=10&offset=0")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == list(range(10))
        assert data["total"] == 100
        assert data["limit"] == 10
        assert data["offset"] == 0

    def test_with_offset(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?limit=10&offset=20")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == list(range(20, 30))
        assert data["total"] == 100
        assert data["limit"] == 10
        assert data["offset"] == 20

    def test_default_params(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items")
        assert resp.status_code == 200
        data = resp.json()
        assert data["limit"] == 50
        assert data["offset"] == 0

    def test_invalid_limit(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?limit=0")
        assert resp.status_code == 422

    def test_invalid_offset(self):
        app = self._make_app()
        client = TestClient(app)
        resp = client.get("/items?offset=-5")
        assert resp.status_code == 422
