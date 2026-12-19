import logging
from random import choice
from typing import Annotated

from fastapi import APIRouter, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BeforeValidator

from schemas.v1 import Allergen, BubbleTea, Category, ErrorResponse, Milk, Size, Topping

logger = logging.getLogger(__name__)


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"code": code, "message": message})


class CatalogRoute(APIRoute):
    """Keep validation and response serialization errors local to this router."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def route(request: Request):
            try:
                return await handle(request)
            except RequestValidationError as exc:
                parameter = exc.errors()[0]["loc"][1]
                expected = "a positive integer" if parameter in ("id", "category") else "true or false"
                return error(422, "invalidParameter", f"{parameter} must be {expected}.")
            except Exception:
                logger.exception("Catalog request failed")
                return error(500, "internalError", "An unexpected error occurred.")

        return route


router = APIRouter(
    prefix="/v1",
    route_class=CatalogRoute,
    responses={500: {"model": ErrorResponse}},
)


def decimal_id(value: str) -> int:
    # Pydantic's default integer conversion also accepts strings like "1.0".
    if not value.isascii() or not value.isdecimal():
        raise ValueError("Invalid id")
    return int(value)


ResourceId = Annotated[int, Path(gt=0), BeforeValidator(decimal_id)]
DETAIL_ERRORS = {404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}}


def find_item(items: list[dict], item_id: int, label: str):
    for item in items:
        if item["id"] == item_id:
            return item
    return error(404, "notFound", f"{label} not found.")


@router.get("/categories", tags=["Categories"], response_model=list[Category])
async def list_categories(request: Request):
    return request.app.state.catalog["categories"]


@router.get(
    "/categories/{id}", tags=["Categories"], response_model=Category, responses=DETAIL_ERRORS
)
async def get_category(request: Request, id: ResourceId):
    return find_item(request.app.state.catalog["categories"], id, "Category")


@router.get("/allergens", tags=["Allergens"], response_model=list[Allergen])
async def list_allergens(request: Request):
    return request.app.state.catalog["allergens"]


@router.get("/sizes", tags=["Sizes"], response_model=list[Size])
async def list_sizes(request: Request):
    return request.app.state.catalog["sizes"]


@router.get("/milks", tags=["Milks"], response_model=list[Milk])
async def list_milks(request: Request):
    return request.app.state.catalog["milks"]


@router.get("/toppings", tags=["Toppings"], response_model=list[Topping])
async def list_toppings(request: Request):
    return request.app.state.catalog["toppings"]


@router.get(
    "/toppings/{id}", tags=["Toppings"], response_model=Topping, responses=DETAIL_ERRORS
)
async def get_topping(request: Request, id: ResourceId):
    return find_item(request.app.state.catalog["toppings"], id, "Topping")


def boolean_filter(value: str) -> bool:
    if value not in ("true", "false"):
        raise ValueError("Expected true or false")
    return value == "true"


Flag = Annotated[bool, BeforeValidator(boolean_filter)]
CategoryId = Annotated[int, Query(gt=0), BeforeValidator(decimal_id)]


@router.get(
    "/bubble-teas", tags=["Bubble teas"], response_model=list[BubbleTea],
    responses={422: {"model": ErrorResponse}},
)
async def list_drinks(
    request: Request,
    category: CategoryId = None,
    vegan: Flag = None,
    hot: Flag = None,
    caffeine: Flag = None,
):
    return [
        drink for drink in request.app.state.catalog["bubble-teas"]
        if (category is None or drink["categoryId"] == category)
        and (vegan is None or drink["isVegan"] == vegan)
        and (hot is None or drink["isHotAvailable"] == hot)
        and (caffeine is None or drink["hasCaffeine"] == caffeine)
    ]


@router.get(
    "/bubble-teas/random", tags=["Bubble teas"], response_model=BubbleTea,
    responses={404: {"model": ErrorResponse}},
)
async def random_drink(request: Request):
    drinks = request.app.state.catalog["bubble-teas"]
    if not drinks:
        return error(404, "notFound", "No published drinks found.")
    return choice(drinks)


@router.get(
    "/bubble-teas/{id}", tags=["Bubble teas"], response_model=BubbleTea,
    responses=DETAIL_ERRORS,
)
async def get_drink(request: Request, id: ResourceId):
    return find_item(request.app.state.catalog["bubble-teas"], id, "Bubble tea")
