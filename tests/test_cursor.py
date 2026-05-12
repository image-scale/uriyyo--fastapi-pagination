import pytest
from fastapi import FastAPI, status
from fastapi.testclient import TestClient

from fastapi_pagination import (
    Params,
    add_pagination,
    paginate,
    resolve_params,
)
from fastapi_pagination.cursor import (
    CursorPage,
    CursorParams,
    decode_cursor_value,
    encode_cursor_value,
)
from fastapi_pagination.core import CursorRawParams


class TestCursorEncoding:
    def test_encode_none(self):
        assert encode_cursor_value(None) is None

    def test_encode_string(self):
        result = encode_cursor_value("hello")
        assert result is not None
        assert isinstance(result, str)

    def test_decode_none(self):
        assert decode_cursor_value(None) is None

    def test_encode_decode_roundtrip(self):
        original = "position:42"
        encoded = encode_cursor_value(original)
        decoded = decode_cursor_value(encoded)
        assert decoded == original

    def test_encode_decode_bytes(self):
        original = b"raw_bytes_data"
        encoded = encode_cursor_value(original)
        decoded = decode_cursor_value(encoded, as_string=False)
        assert decoded == original

    def test_decode_invalid_raises_400(self):
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            decode_cursor_value("not-valid-base64!!!")
        assert exc_info.value.status_code == 400
        assert exc_info.value.detail == "Invalid cursor value"

    def test_encode_unquoted(self):
        result = encode_cursor_value("test", quoted=False)
        assert result is not None

    def test_decode_empty_string(self):
        assert decode_cursor_value("") is None


class TestCursorParamsModel:
    def test_default_values(self):
        p = CursorParams()
        assert p.cursor is None
        assert p.size == 50

    def test_custom_values(self):
        p = CursorParams(cursor="abc", size=25)
        assert p.cursor == "abc"
        assert p.size == 25

    def test_to_raw_params_no_cursor(self):
        p = CursorParams()
        raw = p.to_raw_params()
        assert isinstance(raw, CursorRawParams)
        assert raw.cursor is None
        assert raw.size == 50

    def test_to_raw_params_with_cursor(self):
        encoded = encode_cursor_value("offset:10")
        p = CursorParams(cursor=encoded, size=10)
        raw = p.to_raw_params()
        assert raw.cursor == "offset:10"
        assert raw.size == 10

    def test_invalid_size_over_max(self):
        with pytest.raises(Exception):
            CursorParams(size=200)


class TestCursorPageModel:
    def test_create_page(self):
        params = CursorParams()
        page = CursorPage.create(
            items=[1, 2, 3],
            params=params,
            total=10,
            current="pos:0",
            next_="pos:3",
        )
        assert page.items == [1, 2, 3]
        assert page.total == 10
        assert page.current_page is not None
        assert page.next_page is not None
        assert page.previous_page is None

    def test_create_page_with_all_cursors(self):
        params = CursorParams()
        page = CursorPage.create(
            items=[4, 5, 6],
            params=params,
            total=10,
            current="pos:3",
            current_backwards="pos:6",
            next_="pos:6",
            previous="pos:0",
        )
        assert page.current_page is not None
        assert page.current_page_backwards is not None
        assert page.next_page is not None
        assert page.previous_page is not None

    def test_create_page_empty(self):
        params = CursorParams()
        page = CursorPage.create(
            items=[],
            params=params,
            total=0,
        )
        assert page.items == []
        assert page.total == 0
        assert page.current_page is None
        assert page.next_page is None

    def test_create_page_wrong_params_type(self):
        with pytest.raises(TypeError, match="CursorPage should be used with CursorParams"):
            CursorPage[int].create(
                items=[1, 2, 3],
                total=3,
                params=Params(),
            )


class TestCursorPaginateUnsupported:
    def test_paginate_raises_for_cursor_params(self):
        with pytest.raises(ValueError, match="'cursor' params not supported"):
            paginate([1, 2, 3], CursorParams())


class TestCursorFastAPIIntegration:
    def test_invalid_cursor_returns_400(self):
        app = FastAPI()

        @app.get("/route", response_model=CursorPage[int])
        def route():
            params = resolve_params()
            params.to_raw_params()
            return CursorPage(items=[], total=0)

        add_pagination(app)
        client = TestClient(app)
        response = client.get("/route", params={"cursor": "invalid"})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json() == {"detail": "Invalid cursor value"}

    def test_cursor_page_route_no_cursor(self):
        app = FastAPI()

        @app.get("/route", response_model=CursorPage[int])
        def route():
            params = resolve_params()
            assert isinstance(params, CursorParams)
            return CursorPage(items=[1, 2, 3], total=3)

        add_pagination(app)
        client = TestClient(app)
        response = client.get("/route?size=10")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == [1, 2, 3]
        assert data["total"] == 3

    def test_valid_cursor_decoded(self):
        app = FastAPI()
        encoded = encode_cursor_value("start:0")

        @app.get("/route", response_model=CursorPage[int])
        def route():
            params = resolve_params()
            raw = params.to_raw_params()
            assert raw.cursor == "start:0"
            return CursorPage(items=[1, 2], total=5)

        add_pagination(app)
        client = TestClient(app)
        response = client.get(f"/route?cursor={encoded}&size=2")
        assert response.status_code == 200
