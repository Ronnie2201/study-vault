from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Query

T = TypeVar("T", bound=BaseModel)


class PaginationParams:
    """Dependency class for extracting pagination query parameters."""

    def __init__(
        self,
        page: int = 1,
        page_size: int = 20,
    ):
        if page < 1:
            page = 1
        if page_size < 1:
            page_size = 1
        if page_size > 100:
            page_size = 100  # Cap to prevent abuse
        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size


def paginate(
    query: Query,
    params: PaginationParams,
    response_schema: type[T],
) -> dict:
    """
    Apply pagination to a SQLAlchemy query and return a structured response.
    """
    total = query.count()
    items = query.offset(params.offset).limit(params.page_size).all()

    total_pages = (total + params.page_size - 1) // params.page_size  # Ceiling division

    return {
        "items": [response_schema.model_validate(item) for item in items],
        "total": total,
        "page": params.page,
        "page_size": params.page_size,
        "total_pages": total_pages,
    }
