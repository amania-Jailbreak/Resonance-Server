from typing import Generic, TypeVar, Optional
from pydantic import BaseModel

T = TypeVar("T")

class Error(BaseModel):
    code: str
    message: str

class ApiResponse(BaseModel, Generic[T]):
    success: bool
    data: Optional[T] = None
    error: Optional[Error] = None
