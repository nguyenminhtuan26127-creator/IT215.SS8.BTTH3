from datetime import datetime
from typing import Any, List, Optional

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

app = FastAPI(title="Co-working Space Booking API")

# ------------------------------------------------------------------
# In-memory data
# ------------------------------------------------------------------

desks: List[dict] = [
    {"id": 1, "desk_number": "DSK-A-01", "zone": "Zone A - Quiet Space", "price_per_day": 150000.0, "status": "AVAILABLE"},
    {"id": 2, "desk_number": "DSK-B-02", "zone": "Zone B - Creative", "price_per_day": 200000.0, "status": "AVAILABLE"},
    {"id": 3, "desk_number": "DSK-C-03", "zone": "Zone C - Panoramic", "price_per_day": 250000.0, "status": "MAINTENANCE"},
]

bookings: List[dict] = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": "2026-07-01",
        "payment_status": "PAID",
    }
]

VALID_DESK_STATUS = {"AVAILABLE", "UNAVAILABLE", "MAINTENANCE"}
VALID_PAYMENT_STATUS = {"PENDING", "PAID", "CANCELLED"}


def next_id(items: List[dict]) -> int:
    return (max((i["id"] for i in items), default=0)) + 1


# ------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------

class Desk(BaseModel):
    id: int
    desk_number: str
    zone: str
    price_per_day: float
    status: str


class DeskCreate(BaseModel):
    desk_number: str
    zone: str
    price_per_day: float
    status: str = "AVAILABLE"

    @field_validator("desk_number")
    @classmethod
    def validate_desk_number(cls, v: str) -> str:
        if v is None or len(v.strip()) == 0:
            raise ValueError("desk_number không được để rỗng.")
        return v

    @field_validator("zone")
    @classmethod
    def validate_zone(cls, v: str) -> str:
        if v is None or len(v.strip()) == 0:
            raise ValueError("zone không được để rỗng.")
        return v

    @field_validator("price_per_day")
    @classmethod
    def validate_price(cls, v: float) -> float:
        if v is None or v <= 0:
            raise ValueError("price_per_day phải là số thực lớn hơn 0.")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in VALID_DESK_STATUS:
            raise ValueError(f"status chỉ được nhận một trong các giá trị: {', '.join(VALID_DESK_STATUS)}.")
        return v


class DeskUpdate(BaseModel):
    desk_number: Optional[str] = None
    zone: Optional[str] = None
    price_per_day: Optional[float] = None
    status: Optional[str] = None

    @field_validator("desk_number")
    @classmethod
    def validate_desk_number(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v.strip()) == 0:
            raise ValueError("desk_number không được để rỗng.")
        return v

    @field_validator("zone")
    @classmethod
    def validate_zone(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v.strip()) == 0:
            raise ValueError("zone không được để rỗng.")
        return v

    @field_validator("price_per_day")
    @classmethod
    def validate_price(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("price_per_day phải là số thực lớn hơn 0.")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_DESK_STATUS:
            raise ValueError(f"status chỉ được nhận một trong các giá trị: {', '.join(VALID_DESK_STATUS)}.")
        return v


class Booking(BaseModel):
    id: int
    desk_id: int
    customer_name: str
    booking_date: str
    payment_status: str


class BookingCreate(BaseModel):
    desk_id: int
    customer_name: str
    booking_date: str
    payment_status: str = "PENDING"

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, v: str) -> str:
        if v is None or len(v.strip()) == 0:
            raise ValueError("customer_name không được để rỗng.")
        return v

    @field_validator("booking_date")
    @classmethod
    def validate_booking_date(cls, v: str) -> str:
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except (ValueError, TypeError):
            raise ValueError("booking_date phải có định dạng YYYY-MM-DD.")
        return v

    @field_validator("payment_status")
    @classmethod
    def validate_payment_status(cls, v: str) -> str:
        if v not in VALID_PAYMENT_STATUS:
            raise ValueError(f"payment_status chỉ được nhận một trong các giá trị: {', '.join(VALID_PAYMENT_STATUS)}.")
        return v


class APIResponseModel(BaseModel):
    status: str
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None
    timestamp: str
    path: str


def create_response(status: str, message: str, path: str, data: Any = None, error: Optional[str] = None):
    return {
        "status": status,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.now().isoformat(),
        "path": path,
    }


# ------------------------------------------------------------------
# Exception handlers
# ------------------------------------------------------------------

@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    body = create_response(
        status="fail",
        message="Yêu cầu không thể thực hiện.",
        path=request.url.path,
        data=None,
        error=exc.detail,
    )
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = "; ".join(err.get("msg", "Dữ liệu không hợp lệ.") for err in exc.errors())
    body = create_response(
        status="fail",
        message="Dữ liệu đầu vào không hợp lệ.",
        path=request.url.path,
        data=None,
        error=errors,
    )
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=body)


# ------------------------------------------------------------------
# Desk endpoints
# ------------------------------------------------------------------

@app.post(
    "/desks",
    tags=["Desks"],
    status_code=status.HTTP_201_CREATED,
    response_model=APIResponseModel,
)
def create_desk(payload: DeskCreate, request: Request):
    if any(d["desk_number"].lower() == payload.desk_number.lower() for d in desks):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"desk_number '{payload.desk_number}' đã tồn tại trong hệ thống.",
        )

    new_desk = {
        "id": next_id(desks),
        "desk_number": payload.desk_number,
        "zone": payload.zone,
        "price_per_day": payload.price_per_day,
        "status": payload.status,
    }
    desks.append(new_desk)

    return create_response(
        status="success",
        message="Thêm mới bàn làm việc thành công.",
        path=request.url.path,
        data=Desk(**new_desk),
    )


@app.get(
    "/desks",
    tags=["Desks"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def get_desks(
    request: Request,
    zone_keyword: Optional[str] = None,
    max_price: Optional[float] = None,
):
    status_param = request.query_params.get("status")

    result = desks

    if zone_keyword:
        kw = zone_keyword.lower()
        result = [d for d in result if kw in d["zone"].lower()]

    if max_price is not None:
        result = [d for d in result if d["price_per_day"] <= max_price]

    if status_param:
        result = [d for d in result if d["status"] == status_param]

    data = [Desk(**d) for d in result]

    return create_response(
        status="success",
        message="Lấy thành công danh sách bàn làm việc.",
        path=request.url.path,
        data=data,
    )


@app.get(
    "/desks/{desk_id}",
    tags=["Desks"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def get_desk(desk_id: int, request: Request):
    for d in desks:
        if d["id"] == desk_id:
            return create_response(
                status="success",
                message=f"Lấy thành công bàn làm việc có mã {desk_id}.",
                path=request.url.path,
                data=Desk(**d),
            )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Desk not found",
    )


@app.put(
    "/desks/{desk_id}",
    tags=["Desks"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def update_desk(desk_id: int, payload: DeskUpdate, request: Request):
    desk = next((d for d in desks if d["id"] == desk_id), None)
    if desk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Desk not found",
        )

    if payload.desk_number is not None:
        if any(d["desk_number"].lower() == payload.desk_number.lower() and d["id"] != desk_id for d in desks):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"desk_number '{payload.desk_number}' đã tồn tại trong hệ thống.",
            )
        desk["desk_number"] = payload.desk_number

    if payload.zone is not None:
        desk["zone"] = payload.zone

    if payload.price_per_day is not None:
        desk["price_per_day"] = payload.price_per_day

    if payload.status is not None:
        desk["status"] = payload.status

    # id giữ nguyên, không thay đổi
    return create_response(
        status="success",
        message=f"Cập nhật thành công bàn làm việc có mã {desk_id}.",
        path=request.url.path,
        data=Desk(**desk),
    )


@app.delete(
    "/desks/{desk_id}",
    tags=["Desks"],
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_desk(desk_id: int):
    desk = next((d for d in desks if d["id"] == desk_id), None)
    if desk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Desk not found",
        )

    desks.remove(desk)

    # 204 No Content: không trả về body
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------
# Booking endpoints
# ------------------------------------------------------------------

@app.post(
    "/bookings",
    tags=["Bookings"],
    status_code=status.HTTP_201_CREATED,
    response_model=APIResponseModel,
)
def create_booking(payload: BookingCreate, request: Request):
    desk = next((d for d in desks if d["id"] == payload.desk_id), None)

    if desk is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Desk not found",
        )

    if desk["status"] != "AVAILABLE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Bàn làm việc '{desk['desk_number']}' hiện không ở trạng thái AVAILABLE.",
        )

    is_overbooked = any(
        b["desk_id"] == payload.desk_id and b["booking_date"] == payload.booking_date
        for b in bookings
    )
    if is_overbooked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Vị trí bàn '{desk['desk_number']}' đã có người đặt vào ngày "
                f"{payload.booking_date}."
            ),
        )

    new_booking = {
        "id": next_id(bookings),
        "desk_id": payload.desk_id,
        "customer_name": payload.customer_name,
        "booking_date": payload.booking_date,
        "payment_status": payload.payment_status,
    }
    bookings.append(new_booking)

    return create_response(
        status="success",
        message="Đăng ký đặt chỗ bàn làm việc thành công.",
        path=request.url.path,
        data=Booking(**new_booking),
    )


@app.get(
    "/bookings",
    tags=["Bookings"],
    status_code=status.HTTP_200_OK,
    response_model=APIResponseModel,
)
def get_bookings(request: Request):
    data = [Booking(**b) for b in bookings]

    return create_response(
        status="success",
        message="Lấy thành công danh sách lịch sử đặt chỗ.",
        path=request.url.path,
        data=data,
    )