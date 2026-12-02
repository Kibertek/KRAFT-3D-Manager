from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Customer, Product, ProductCategory, User
from app.schemas.module_a import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)

router = APIRouter(prefix="/module-a", tags=["catalog and customers"])


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    result = value.strip()
    return result or None


def _conflict(error: IntegrityError, message: str) -> HTTPException:
    return HTTPException(status_code=409, detail=message)


@router.get("/customers", response_model=list[CustomerResponse])
def list_customers(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    include_inactive: bool = Query(default=False),
) -> list[Customer]:
    statement = select(Customer).order_by(Customer.name, Customer.id)
    if not include_inactive:
        statement = statement.where(Customer.is_active.is_(True))
    return list(db.scalars(statement))


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Customer:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Customer name is required")
    customer = Customer(
        name=name,
        phone=_clean(payload.phone),
        email=_clean(payload.email),
        notes=_clean(payload.notes),
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.patch("/customers/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        if field in {"name", "phone", "email", "notes"}:
            value = _clean(value)
        if field == "name" and not value:
            raise HTTPException(status_code=422, detail="Customer name is required")
        setattr(customer, field, value)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    include_inactive: bool = Query(default=False),
) -> list[ProductCategory]:
    statement = select(ProductCategory).order_by(
        ProductCategory.sort_order, ProductCategory.name, ProductCategory.id
    )
    if not include_inactive:
        statement = statement.where(ProductCategory.is_active.is_(True))
    return list(db.scalars(statement))


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductCategory:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Category name is required")
    if payload.parent_id is not None and db.get(ProductCategory, payload.parent_id) is None:
        raise HTTPException(status_code=404, detail="Parent category not found")
    category = ProductCategory(
        name=name,
        parent_id=payload.parent_id,
        description=_clean(payload.description),
        sort_order=payload.sort_order,
    )
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
        return category
    except IntegrityError as error:
        db.rollback()
        raise _conflict(error, "Category with this name already exists in this parent") from error


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: int,
    payload: CategoryUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductCategory:
    category = db.get(ProductCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    changes = payload.model_dump(exclude_unset=True)
    if "parent_id" in changes:
        parent_id = changes["parent_id"]
        if parent_id == category.id:
            raise HTTPException(status_code=422, detail="Category cannot be its own parent")
        if parent_id is not None and db.get(ProductCategory, parent_id) is None:
            raise HTTPException(status_code=404, detail="Parent category not found")
    for field, value in changes.items():
        if field in {"name", "description"}:
            value = _clean(value)
        if field == "name" and not value:
            raise HTTPException(status_code=422, detail="Category name is required")
        setattr(category, field, value)
    try:
        db.commit()
        db.refresh(category)
        return category
    except IntegrityError as error:
        db.rollback()
        raise _conflict(error, "Category with this name already exists in this parent") from error


@router.get("/products", response_model=list[ProductResponse])
def list_products(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    include_inactive: bool = Query(default=False),
    category_id: int | None = Query(default=None, ge=1),
) -> list[Product]:
    statement = select(Product).order_by(Product.name, Product.id)
    if not include_inactive:
        statement = statement.where(Product.is_active.is_(True))
    if category_id is not None:
        statement = statement.where(Product.category_id == category_id)
    return list(db.scalars(statement))


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Product:
    sku = payload.sku.strip().upper()
    name = payload.name.strip()
    if not sku or not name:
        raise HTTPException(status_code=422, detail="Product SKU and name are required")
    if payload.category_id is not None:
        category = db.get(ProductCategory, payload.category_id)
        if category is None or not category.is_active:
            raise HTTPException(status_code=404, detail="Active product category not found")
    product = Product(
        sku=sku,
        name=name,
        category_id=payload.category_id,
        description=_clean(payload.description),
        unit=payload.unit.strip(),
        calculation_details=payload.calculation_details,
    )
    db.add(product)
    try:
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as error:
        db.rollback()
        raise _conflict(error, "Product SKU already exists") from error


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    changes = payload.model_dump(exclude_unset=True)
    if "category_id" in changes and changes["category_id"] is not None:
        category = db.get(ProductCategory, changes["category_id"])
        if category is None or not category.is_active:
            raise HTTPException(status_code=404, detail="Active product category not found")
    for field, value in changes.items():
        if field in {"sku", "name", "unit"}:
            value = value.strip()
            if field == "sku":
                value = value.upper()
            if not value:
                raise HTTPException(status_code=422, detail=f"{field} is required")
        elif field == "description":
            value = _clean(value)
        setattr(product, field, value)
    try:
        db.commit()
        db.refresh(product)
        return product
    except IntegrityError as error:
        db.rollback()
        raise _conflict(error, "Product SKU already exists") from error
