from collections.abc import Callable
from typing import Annotated, Any

import pytest
from fastapi import Cookie, FastAPI, Header, Query
from fastapi._compat.v2 import (  # noqa: PLC2701
    DEFAULT_MODEL_FIELDS_CACHE_SIZE,
    _get_model_fields_cache_size,
)
from fastapi.testclient import TestClient
from pydantic import create_model


@pytest.fixture(autouse=True)
def _large_model_fields_cache(monkeypatch):
    monkeypatch.setenv("FASTAPI_MODEL_FIELDS_CACHE_SIZE", "1024")


def _create_app(n_models: int, param_type: Callable[..., Any]) -> FastAPI:
    app = FastAPI()

    for index in range(n_models):
        model = create_model(
            f"Model{index}",
            page=(int, 0),
            per_page=(int, 10),
        )

        def endpoint(filters):
            return {"page": filters.page, "per_page": filters.per_page}

        endpoint.__annotations__ = {"filters": Annotated[model, param_type()]}
        app.get(f"/items/{index}")(endpoint)

    return app


@pytest.mark.parametrize("n_models", [128, 129, 160])
@pytest.mark.parametrize("param_type", [Query, Header, Cookie])
def test_openapi_many_parameter_models(
    n_models: int, param_type: Callable[..., Any]
) -> None:
    app = _create_app(n_models, param_type)

    response = TestClient(app).get("/openapi.json")

    assert response.status_code == 200, response.text
    openapi = response.json()
    assert len(openapi["paths"]) == n_models

    parameter_names = {
        parameter["name"]
        for parameter in openapi["paths"]["/items/0"]["get"]["parameters"]
    }
    if param_type is Header:
        assert parameter_names == {"page", "per-page"}
    else:
        assert parameter_names == {"page", "per_page"}


def test_invalid_cache_size_env_var_falls_back_to_default(monkeypatch) -> None:
    monkeypatch.setenv("FASTAPI_MODEL_FIELDS_CACHE_SIZE", "not-a-number")

    assert _get_model_fields_cache_size() == DEFAULT_MODEL_FIELDS_CACHE_SIZE


def test_non_positive_cache_size_env_var_falls_back_to_default(
    monkeypatch,
) -> None:
    monkeypatch.setenv("FASTAPI_MODEL_FIELDS_CACHE_SIZE", "0")

    assert _get_model_fields_cache_size() == DEFAULT_MODEL_FIELDS_CACHE_SIZE
