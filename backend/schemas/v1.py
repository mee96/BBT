from typing import Annotated

from pydantic import BaseModel, Field, PositiveInt


class NamedResource(BaseModel):
    id: PositiveInt
    name: str


class Allergen(NamedResource):
    pass


class Size(NamedResource):
    code: str


Amount = Annotated[str, Field(pattern=r"^[0-9]+[.][0-9]{2}$")]


class PricedResource(NamedResource):
    extraPrice: Amount


class Milk(PricedResource):
    pass


class Topping(PricedResource):
    pass


class Category(NamedResource):
    nameZh: str | None


class ErrorResponse(BaseModel):
    code: str
    message: str


class SizePrice(BaseModel):
    sizeId: PositiveInt
    price: Amount


class BubbleTea(NamedResource):
    description: str | None
    categoryId: PositiveInt
    isHotAvailable: bool
    isVegan: bool
    hasCaffeine: bool
    imageUrl: str | None
    allergenIds: list[PositiveInt]
    prices: list[SizePrice] = Field(min_length=1)
