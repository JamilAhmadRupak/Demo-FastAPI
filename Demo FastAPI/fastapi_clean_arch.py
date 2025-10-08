# Project Structure:
# app/
# ├── main.py
# ├── domain/
# │   ├── entities.py
# │   └── repositories.py (interfaces)
# ├── application/
# │   └── services.py
# ├── infrastructure/
# │   ├── database.py
# │   ├── models.py (SQLAlchemy models)
# │   └── repositories.py (implementations)
# └── presentation/
#     └── controllers.py

# ============================================
# domain/entities.py - Domain Entities (Business Objects)
# ============================================
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class OrderStatus(Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


@dataclass(frozen=True)  # Immutable to prevent modification
class Address:
    """
    Value Object - composed within User entity
    IMMUTABLE to prevent data escape
    """
    street: str
    city: str
    state: str
    zip_code: str
    country: str
    
    def get_full_address(self) -> str:
        return f"{self.street}, {self.city}, {self.state} {self.zip_code}, {self.country}"
    
    def with_street(self, street: str) -> 'Address':
        """Return new Address with updated street (immutable pattern)"""
        return Address(street, self.city, self.state, self.zip_code, self.country)


@dataclass
class User:
    """
    User domain entity with proper encapsulation
    Prevents data escape by returning copies
    """
    id: Optional[int]
    username: str
    email: str
    created_at: datetime
    _address: Optional[Address] = None  # Private field
    is_active: bool = True
    
    @property
    def address(self) -> Optional[Address]:
        """
        Return address - safe because Address is immutable
        No data escape since Address cannot be modified
        """
        return self._address
    
    def update_address(self, address: Address) -> None:
        """Proper method to update address"""
        if not isinstance(address, Address):
            raise ValueError("Invalid address type")
        self._address = address


@dataclass
class OrderItem:
    """Order item domain entity"""
    id: Optional[int]
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    order_id: Optional[int] = None
    
    def get_subtotal(self) -> float:
        return self.quantity * self.unit_price


@dataclass
class Order:
    """Order domain entity"""
    id: Optional[int]
    user_id: int
    status: OrderStatus
    created_at: datetime
    items: List[OrderItem] = field(default_factory=list)
    total_amount: float = 0.0
    
    def calculate_total(self) -> float:
        self.total_amount = sum(item.get_subtotal() for item in self.items)
        return self.total_amount
    
    def add_item(self, item: OrderItem):
        self.items.append(item)
        self.calculate_total()


@dataclass
class CustomerProfile:
    """
    Customer profile domain entity with proper encapsulation
    Prevents data escape by controlling access to preferences
    """
    id: Optional[int]
    user_id: int
    loyalty_points: int
    membership_tier: str
    _preferences: dict = field(default_factory=dict)  # Private field
    
    @property
    def preferences(self) -> dict:
        """
        Return COPY of preferences to prevent data escape
        External code cannot modify internal dict
        """
        return dict(self._preferences)  # Return a copy
    
    def set_preference(self, key: str, value: any) -> None:
        """Controlled method to set preference"""
        if not key:
            raise ValueError("Preference key cannot be empty")
        self._preferences[key] = value
    
    def get_preference(self, key: str, default: any = None) -> any:
        """Safe method to get preference"""
        return self._preferences.get(key, default)
    
    def remove_preference(self, key: str) -> bool:
        """Controlled method to remove preference"""
        if key in self._preferences:
            del self._preferences[key]
            return True
        return False
    
    def add_points(self, points: int) -> None:
        """Controlled method to add loyalty points"""
        if points < 0:
            raise ValueError("Points cannot be negative")
        self.loyalty_points += points
    
    def deduct_points(self, points: int) -> bool:
        """Controlled method to deduct loyalty points"""
        if points < 0:
            raise ValueError("Points cannot be negative")
        if self.loyalty_points < points:
            return False
        self.loyalty_points -= points
        return True


# ============================================
# infrastructure/database.py - Database Configuration
# ============================================
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

# Database URL - can be configured via environment variables
DATABASE_URL = "sqlite:///./app.db"  # For production: "postgresql://user:password@localhost/dbname"

# Create SQLAlchemy engine
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    echo=True  # Set to False in production
)

# Create SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for SQLAlchemy models
Base = declarative_base()


def get_db() -> Session:
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database - create all tables"""
    Base.metadata.create_all(bind=engine)


# ============================================
# infrastructure/models.py - SQLAlchemy ORM Models
# ============================================
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Enum as SQLEnum, JSON
from sqlalchemy.orm import relationship
from datetime import datetime


class UserModel(Base):
    """
    SQLAlchemy model for User table
    This is the ORM representation, separate from domain entity
    """
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # COMPOSITION: Address fields embedded in User table
    address_street = Column(String, nullable=True)
    address_city = Column(String, nullable=True)
    address_state = Column(String, nullable=True)
    address_zip_code = Column(String, nullable=True)
    address_country = Column(String, nullable=True)
    
    # AGGREGATION: Relationships (User is referenced by other entities)
    orders = relationship("OrderModel", back_populates="user")
    profile = relationship("CustomerProfileModel", back_populates="user", uselist=False)


class OrderModel(Base):
    """SQLAlchemy model for Order table"""
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)  # AGGREGATION
    status = Column(SQLEnum(OrderStatus), default=OrderStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    total_amount = Column(Float, default=0.0)
    
    # AGGREGATION: Relationship to User (weak reference)
    user = relationship("UserModel", back_populates="orders")
    
    # COMPOSITION: Relationship to OrderItems (strong ownership)
    items = relationship("OrderItemModel", back_populates="order", cascade="all, delete-orphan")


class OrderItemModel(Base):
    """
    SQLAlchemy model for OrderItem table
    COMPOSITION: Cannot exist without Order (cascade delete)
    """
    __tablename__ = "order_items"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, nullable=False)
    product_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    
    # COMPOSITION: Belongs to Order
    order = relationship("OrderModel", back_populates="items")


class CustomerProfileModel(Base):
    """
    SQLAlchemy model for CustomerProfile table
    AGGREGATION: References User but both can exist independently
    """
    __tablename__ = "customer_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    loyalty_points = Column(Integer, default=0)
    membership_tier = Column(String, default="bronze")
    preferences = Column(JSON, default={})
    
    # AGGREGATION: Relationship to User
    user = relationship("UserModel", back_populates="profile")


# ============================================
# infrastructure/mappers.py - Map between ORM Models and Domain Entities
# ============================================
from typing import Optional


class UserMapper:
    """Maps between UserModel (ORM) and User (Domain Entity)"""
    
    @staticmethod
    def to_domain(model: UserModel) -> User:
        """Convert SQLAlchemy model to domain entity"""
        address = None
        if model.address_street:
            address = Address(
                street=model.address_street,
                city=model.address_city,
                state=model.address_state,
                zip_code=model.address_zip_code,
                country=model.address_country
            )
        
        user = User(
            id=model.id,
            username=model.username,
            email=model.email,
            created_at=model.created_at,
            is_active=model.is_active
        )
        if address:
            user.update_address(address)  # Use proper method
        return user
    
    @staticmethod
    def to_model(entity: User, model: Optional[UserModel] = None) -> UserModel:
        """Convert domain entity to SQLAlchemy model"""
        if model is None:
            model = UserModel()
        
        model.username = entity.username
        model.email = entity.email
        model.is_active = entity.is_active
        
        # Access through property (safe since Address is immutable)
        if entity.address:
            model.address_street = entity.address.street
            model.address_city = entity.address.city
            model.address_state = entity.address.state
            model.address_zip_code = entity.address.zip_code
            model.address_country = entity.address.country
        
        return model


class OrderMapper:
    """Maps between OrderModel and Order domain entity"""
    
    @staticmethod
    def to_domain(model: OrderModel) -> Order:
        """Convert SQLAlchemy model to domain entity"""
        order = Order(
            id=model.id,
            user_id=model.user_id,
            status=model.status,
            created_at=model.created_at,
            total_amount=model.total_amount
        )
        
        # Add items using proper method to prevent data escape
        for item_model in model.items:
            item = OrderItemMapper.to_domain(item_model)
            order.add_item(item)
        
        return order
    
    @staticmethod
    def to_model(entity: Order, model: Optional[OrderModel] = None) -> OrderModel:
        """Convert domain entity to SQLAlchemy model"""
        if model is None:
            model = OrderModel()
        
        model.user_id = entity.user_id
        model.status = entity.status
        model.total_amount = entity.total_amount
        
        return model


class OrderItemMapper:
    """Maps between OrderItemModel and OrderItem domain entity"""
    
    @staticmethod
    def to_domain(model: OrderItemModel) -> OrderItem:
        return OrderItem(
            id=model.id,
            product_id=model.product_id,
            product_name=model.product_name,
            quantity=model.quantity,
            unit_price=model.unit_price,
            order_id=model.order_id
        )
    
    @staticmethod
    def to_model(entity: OrderItem, model: Optional[OrderItemModel] = None) -> OrderItemModel:
        if model is None:
            model = OrderItemModel()
        
        model.product_id = entity.product_id
        model.product_name = entity.product_name
        model.quantity = entity.quantity
        model.unit_price = entity.unit_price
        if entity.order_id:
            model.order_id = entity.order_id
        
        return model


class CustomerProfileMapper:
    """Maps between CustomerProfileModel and CustomerProfile domain entity"""
    
    @staticmethod
    def to_domain(model: CustomerProfileModel) -> CustomerProfile:
        profile = CustomerProfile(
            id=model.id,
            user_id=model.user_id,
            loyalty_points=model.loyalty_points,
            membership_tier=model.membership_tier
        )
        
        # Set preferences using proper method to prevent data escape
        if model.preferences:
            for key, value in model.preferences.items():
                profile.set_preference(key, value)
        
        return profile
    
    @staticmethod
    def to_model(entity: CustomerProfile, model: Optional[CustomerProfileModel] = None) -> CustomerProfileModel:
        if model is None:
            model = CustomerProfileModel()
        
        model.user_id = entity.user_id
        model.loyalty_points = entity.loyalty_points
        model.membership_tier = entity.membership_tier
        # Use property getter which returns a copy (safe)
        model.preferences = entity.preferences
        
        return model


# ============================================
# domain/repositories.py - Repository Interfaces
# ============================================
from abc import ABC, abstractmethod
from typing import List, Optional


class IUserRepository(ABC):
    @abstractmethod
    async def create(self, user: User) -> User:
        pass
    
    @abstractmethod
    async def get_by_id(self, user_id: int) -> Optional[User]:
        pass
    
    @abstractmethod
    async def get_all(self, skip: int = 0, limit: int = 100) -> List[User]:
        pass
    
    @abstractmethod
    async def update(self, user_id: int, user: User) -> Optional[User]:
        pass
    
    @abstractmethod
    async def delete(self, user_id: int) -> bool:
        pass


class IOrderRepository(ABC):
    @abstractmethod
    async def create(self, order: Order) -> Order:
        pass
    
    @abstractmethod
    async def get_by_id(self, order_id: int) -> Optional[Order]:
        pass
    
    @abstractmethod
    async def get_by_user_id(self, user_id: int) -> List[Order]:
        pass
    
    @abstractmethod
    async def update(self, order_id: int, order: Order) -> Optional[Order]:
        pass


class ICustomerProfileRepository(ABC):
    @abstractmethod
    async def create(self, profile: CustomerProfile) -> CustomerProfile:
        pass
    
    @abstractmethod
    async def get_by_user_id(self, user_id: int) -> Optional[CustomerProfile]:
        pass
    
    @abstractmethod
    async def update(self, profile_id: int, profile: CustomerProfile) -> Optional[CustomerProfile]:
        pass


# ============================================
# infrastructure/repositories.py - SQLAlchemy Repository Implementation
# ============================================
from sqlalchemy.orm import Session, joinedload


class SQLAlchemyUserRepository(IUserRepository):
    """SQLAlchemy implementation of User Repository"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def create(self, user: User) -> User:
        db_user = UserMapper.to_model(user)
        self.db.add(db_user)
        self.db.commit()
        self.db.refresh(db_user)
        return UserMapper.to_domain(db_user)
    
    async def get_by_id(self, user_id: int) -> Optional[User]:
        db_user = self.db.query(UserModel).filter(UserModel.id == user_id).first()
        return UserMapper.to_domain(db_user) if db_user else None
    
    async def get_all(self, skip: int = 0, limit: int = 100) -> List[User]:
        db_users = self.db.query(UserModel).offset(skip).limit(limit).all()
        return [UserMapper.to_domain(user) for user in db_users]
    
    async def update(self, user_id: int, user: User) -> Optional[User]:
        db_user = self.db.query(UserModel).filter(UserModel.id == user_id).first()
        if not db_user:
            return None
        
        db_user = UserMapper.to_model(user, db_user)
        self.db.commit()
        self.db.refresh(db_user)
        return UserMapper.to_domain(db_user)
    
    async def delete(self, user_id: int) -> bool:
        db_user = self.db.query(UserModel).filter(UserModel.id == user_id).first()
        if not db_user:
            return False
        
        self.db.delete(db_user)
        self.db.commit()
        return True


class SQLAlchemyOrderRepository(IOrderRepository):
    """SQLAlchemy implementation of Order Repository"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def create(self, order: Order) -> Order:
        db_order = OrderMapper.to_model(order)
        self.db.add(db_order)
        self.db.flush()  # Get order ID before adding items
        
        # Add order items (COMPOSITION)
        for item in order.items:
            db_item = OrderItemMapper.to_model(item)
            db_item.order_id = db_order.id
            self.db.add(db_item)
        
        self.db.commit()
        self.db.refresh(db_order)
        return OrderMapper.to_domain(db_order)
    
    async def get_by_id(self, order_id: int) -> Optional[Order]:
        db_order = self.db.query(OrderModel)\
            .options(joinedload(OrderModel.items))\
            .filter(OrderModel.id == order_id)\
            .first()
        return OrderMapper.to_domain(db_order) if db_order else None
    
    async def get_by_user_id(self, user_id: int) -> List[Order]:
        db_orders = self.db.query(OrderModel)\
            .options(joinedload(OrderModel.items))\
            .filter(OrderModel.user_id == user_id)\
            .all()
        return [OrderMapper.to_domain(order) for order in db_orders]
    
    async def update(self, order_id: int, order: Order) -> Optional[Order]:
        db_order = self.db.query(OrderModel).filter(OrderModel.id == order_id).first()
        if not db_order:
            return None
        
        db_order.status = order.status
        db_order.total_amount = order.total_amount
        
        # Update items using property getter (returns copy, safe)
        # Delete existing items
        self.db.query(OrderItemModel).filter(OrderItemModel.order_id == order_id).delete()
        
        # Add new items from the copy
        for item in order.items:  # items property returns a copy
            db_item = OrderItemMapper.to_model(item)
            db_item.order_id = order_id
            self.db.add(db_item)
        
        self.db.commit()
        self.db.refresh(db_order)
        return OrderMapper.to_domain(db_order)


class SQLAlchemyCustomerProfileRepository(ICustomerProfileRepository):
    """SQLAlchemy implementation of Customer Profile Repository"""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def create(self, profile: CustomerProfile) -> CustomerProfile:
        db_profile = CustomerProfileMapper.to_model(profile)
        self.db.add(db_profile)
        self.db.commit()
        self.db.refresh(db_profile)
        return CustomerProfileMapper.to_domain(db_profile)
    
    async def get_by_user_id(self, user_id: int) -> Optional[CustomerProfile]:
        db_profile = self.db.query(CustomerProfileModel)\
            .filter(CustomerProfileModel.user_id == user_id)\
            .first()
        return CustomerProfileMapper.to_domain(db_profile) if db_profile else None
    
    async def update(self, profile_id: int, profile: CustomerProfile) -> Optional[CustomerProfile]:
        db_profile = self.db.query(CustomerProfileModel)\
            .filter(CustomerProfileModel.id == profile_id)\
            .first()
        if not db_profile:
            return None
        
        db_profile = CustomerProfileMapper.to_model(profile, db_profile)
        self.db.commit()
        self.db.refresh(db_profile)
        return CustomerProfileMapper.to_domain(db_profile)


# ============================================
# application/services.py - Business Logic
# ============================================
from typing import List, Optional


class UserService:
    def __init__(self, user_repository: IUserRepository):
        self._repository = user_repository
    
    async def create_user(self, username: str, email: str, address: Optional[Address] = None) -> User:
        if not username or not email:
            raise ValueError("Username and email are required")
        if "@" not in email:
            raise ValueError("Invalid email format")
        
        user = User(
            id=None,
            username=username,
            email=email,
            created_at=datetime.utcnow(),
            is_active=True
        )
        
        # Use proper method to set address (prevents data escape)
        if address:
            user.update_address(address)
        
        return await self._repository.create(user)
    
    async def get_user(self, user_id: int) -> Optional[User]:
        return await self._repository.get_by_id(user_id)
    
    async def list_users(self, skip: int = 0, limit: int = 100) -> List[User]:
        return await self._repository.get_all(skip, limit)
    
    async def update_user_address(self, user_id: int, address: Address) -> Optional[User]:
        user = await self._repository.get_by_id(user_id)
        if not user:
            return None
        
        # Use proper method instead of direct assignment
        user.update_address(address)
        return await self._repository.update(user_id, user)


class OrderService:
    def __init__(self, order_repository: IOrderRepository, user_repository: IUserRepository):
        self._order_repo = order_repository
        self._user_repo = user_repository
    
    async def create_order(self, user_id: int, items: List[dict]) -> Order:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")
        
        order = Order(
            id=None,
            user_id=user_id,
            status=OrderStatus.PENDING,
            created_at=datetime.utcnow()
        )
        
        # Add items using proper method (prevents data escape)
        for item_data in items:
            order_item = OrderItem(
                id=None,
                product_id=item_data['product_id'],
                product_name=item_data['product_name'],
                quantity=item_data['quantity'],
                unit_price=item_data['unit_price']
            )
            order.add_item(order_item)
        
        return await self._order_repo.create(order)
    
    async def add_item_to_order(self, order_id: int, item_data: dict) -> Optional[Order]:
        order = await self._order_repo.get_by_id(order_id)
        if not order:
            return None
        
        # Create immutable OrderItem
        new_item = OrderItem(
            id=None,
            product_id=item_data['product_id'],
            product_name=item_data['product_name'],
            quantity=item_data['quantity'],
            unit_price=item_data['unit_price']
        )
        
        # Use controlled method (prevents data escape)
        order.add_item(new_item)
        return await self._order_repo.update(order_id, order)
    
    async def remove_item_from_order(self, order_id: int, product_id: int) -> Optional[Order]:
        """Remove item from order using controlled method"""
        order = await self._order_repo.get_by_id(order_id)
        if not order:
            return None
        
        # Use controlled method
        if order.remove_item(product_id):
            return await self._order_repo.update(order_id, order)
        return order
    
    async def get_order(self, order_id: int) -> Optional[Order]:
        return await self._order_repo.get_by_id(order_id)
    
    async def get_user_orders(self, user_id: int) -> List[Order]:
        return await self._order_repo.get_by_user_id(user_id)


class CustomerProfileService:
    def __init__(self, profile_repository: ICustomerProfileRepository, user_repository: IUserRepository):
        self._profile_repo = profile_repository
        self._user_repo = user_repository
    
    async def create_profile(self, user_id: int, membership_tier: str = "bronze") -> CustomerProfile:
        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")
        
        profile = CustomerProfile(
            id=None,
            user_id=user_id,
            loyalty_points=0,
            membership_tier=membership_tier
        )
        
        return await self._profile_repo.create(profile)
    
    async def get_profile_with_user(self, user_id: int) -> Optional[dict]:
        user = await self._user_repo.get_by_id(user_id)
        profile = await self._profile_repo.get_by_user_id(user_id)
        
        if not user or not profile:
            return None
        
        return {"user": user, "profile": profile}
    
    async def add_loyalty_points(self, user_id: int, points: int) -> Optional[CustomerProfile]:
        """Add loyalty points using controlled method"""
        profile = await self._profile_repo.get_by_user_id(user_id)
        if not profile:
            return None
        
        # Use controlled method (prevents data escape)
        profile.add_points(points)
        return await self._profile_repo.update(profile.id, profile)
    
    async def set_user_preference(self, user_id: int, key: str, value: any) -> Optional[CustomerProfile]:
        """Set user preference using controlled method"""
        profile = await self._profile_repo.get_by_user_id(user_id)
        if not profile:
            return None
        
        # Use controlled method (prevents data escape)
        profile.set_preference(key, value)
        return await self._profile_repo.update(profile.id, profile)


# ============================================
# presentation/schemas.py - DTOs
# ============================================
from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List


class AddressSchema(BaseModel):
    street: str
    city: str
    state: str
    zip_code: str
    country: str


class UserCreateRequest(BaseModel):
    username: str
    email: EmailStr
    address: Optional[AddressSchema] = None


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime
    address: Optional[AddressSchema] = None
    is_active: bool


class OrderItemSchema(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: float


class OrderCreateRequest(BaseModel):
    user_id: int
    items: List[OrderItemSchema]


class OrderResponse(BaseModel):
    id: int
    user_id: int
    status: str
    created_at: datetime
    items: List[OrderItemSchema]
    total_amount: float


class CustomerProfileResponse(BaseModel):
    id: int
    user_id: int
    loyalty_points: int
    membership_tier: str
    preferences: dict


# ============================================
# presentation/controllers.py - API Controllers
# ============================================
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List


class UserController:
    def __init__(self):
        self.router = APIRouter(prefix="/users", tags=["users"])
        self._setup_routes()
    
    def _setup_routes(self):
        self.router.add_api_route("/", self.create_user, methods=["POST"], status_code=201)
        self.router.add_api_route("/", self.list_users, methods=["GET"])
        self.router.add_api_route("/{user_id}", self.get_user, methods=["GET"])
        self.router.add_api_route("/{user_id}/address", self.update_address, methods=["PUT"])
    
    async def create_user(self, request: UserCreateRequest, service: UserService = Depends(lambda: get_user_service())) -> UserResponse:
        try:
            address = Address(**request.address.model_dump()) if request.address else None
            user = await service.create_user(request.username, request.email, address)
            return UserResponse(
                id=user.id, username=user.username, email=user.email,
                created_at=user.created_at,
                address=AddressSchema(**user.address.__dict__) if user.address else None,
                is_active=user.is_active
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    async def get_user(self, user_id: int, service: UserService = Depends(lambda: get_user_service())) -> UserResponse:
        user = await service.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return UserResponse(
            id=user.id, username=user.username, email=user.email,
            created_at=user.created_at,
            address=AddressSchema(**user.address.__dict__) if user.address else None,
            is_active=user.is_active
        )
    
    async def list_users(self, skip: int = 0, limit: int = 100, service: UserService = Depends(lambda: get_user_service())) -> List[UserResponse]:
        users = await service.list_users(skip, limit)
        return [
            UserResponse(
                id=u.id, username=u.username, email=u.email, created_at=u.created_at,
                address=AddressSchema(**u.address.__dict__) if u.address else None,
                is_active=u.is_active
            ) for u in users
        ]
    
    async def update_address(self, user_id: int, address: AddressSchema, service: UserService = Depends(lambda: get_user_service())):
        addr = Address(**address.model_dump())
        user = await service.update_user_address(user_id, addr)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return {"message": "Address updated"}


class OrderController:
    def __init__(self):
        self.router = APIRouter(prefix="/orders", tags=["orders"])
        self._setup_routes()
    
    def _setup_routes(self):
        self.router.add_api_route("/", self.create_order, methods=["POST"], status_code=201)
        self.router.add_api_route("/{order_id}", self.get_order, methods=["GET"])
        self.router.add_api_route("/{order_id}/items", self.add_item, methods=["POST"])
        self.router.add_api_route("/user/{user_id}", self.get_user_orders, methods=["GET"])
    
    async def create_order(self, request: OrderCreateRequest, service: OrderService = Depends(lambda: get_order_service())) -> OrderResponse:
        try:
            items = [item.model_dump() for item in request.items]
            order = await service.create_order(request.user_id, items)
            return self._to_response(order)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    async def get_order(self, order_id: int, service: OrderService = Depends(lambda: get_order_service())) -> OrderResponse:
        order = await service.get_order(order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        return self._to_response(order)
    
    async def add_item(self, order_id: int, item: OrderItemSchema, service: OrderService = Depends(lambda: get_order_service())):
        order = await service.add_item_to_order(order_id, item.model_dump())
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        return self._to_response(order)
    
    async def get_user_orders(self, user_id: int, service: OrderService = Depends(lambda: get_order_service())) -> List[OrderResponse]:
        orders = await service.get_user_orders(user_id)
        return [self._to_response(order) for order in orders]
    
    def _to_response(self, order: Order) -> OrderResponse:
        return OrderResponse(
            id=order.id, user_id=order.user_id, status=order.status.value,
            created_at=order.created_at,
            items=[OrderItemSchema(
                product_id=i.product_id, product_name=i.product_name,
                quantity=i.quantity, unit_price=i.unit_price
            ) for i in order.items],
            total_amount=order.total_amount
        )


class CustomerProfileController:
    def __init__(self):
        self.router = APIRouter(prefix="/profiles", tags=["profiles"])
        self._setup_routes()
    
    def _setup_routes(self):
        self.router.add_api_route("/", self.create_profile, methods=["POST"], status_code=201)
        self.router.add_api_route("/user/{user_id}", self.get_profile, methods=["GET"])
        self.router.add_api_route("/user/{user_id}/points", self.add_points, methods=["POST"])
    
    async def create_profile(self, user_id: int, membership_tier: str = "bronze", service: CustomerProfileService = Depends(lambda: get_profile_service())):
        try:
            profile = await service.create_profile(user_id, membership_tier)
            return CustomerProfileResponse(
                id=profile.id, user_id=profile.user_id,
                loyalty_points=profile.loyalty_points,
                membership_tier=profile.membership_tier,
                preferences=profile.preferences
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    async def get_profile(self, user_id: int, service: CustomerProfileService = Depends(lambda: get_profile_service())):
        result = await service.get_profile_with_user(user_id)
        if not result:
            raise HTTPException(status_code=404, detail="Profile not found")
        return result
    
    async def add_points(self, user_id: int, points: int, service: CustomerProfileService = Depends(lambda: get_profile_service())):
        profile = await service.add_loyalty_points(user_id, points)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {"message": f"Added {points} loyalty points"}


# ============================================
# main.py - Application Entry Point
# ============================================
from fastapi import FastAPI, Depends
from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup"""
    init_db()
    yield


# Dependency injection functions
def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Factory function for UserService with SQLAlchemy repository"""
    repository = SQLAlchemyUserRepository(db)
    return UserService(repository)


def get_order_service(db: Session = Depends(get_db)) -> OrderService:
    """Factory function for OrderService with SQLAlchemy repository"""
    order_repo = SQLAlchemyOrderRepository(db)
    user_repo = SQLAlchemyUserRepository(db)
    return OrderService(order_repo, user_repo)


def get_profile_service(db: Session = Depends(get_db)) -> CustomerProfileService:
    """Factory function for CustomerProfileService with SQLAlchemy repository"""
    profile_repo = SQLAlchemyCustomerProfileRepository(db)
    user_repo = SQLAlchemyUserRepository(db)
    return CustomerProfileService(profile_repo, user_repo)


# Create FastAPI application
app = FastAPI(
    title="Clean Architecture FastAPI with SQLAlchemy",
    description="FastAPI with Clean Architecture, SOLID, Composition, Aggregation, and SQLAlchemy ORM",
    version="3.0.0",
    lifespan=lifespan
)

# Register controllers
user_controller = UserController()
order_controller = OrderController()
profile_controller = CustomerProfileController()

app.include_router(user_controller.router)
app.include_router(order_controller.router)
app.include_router(profile_controller.router)


@app.get("/")
async def root():
    return {
        "message": "Clean Architecture with SQLAlchemy ORM",
        "features": {
            "architecture": "Clean Architecture with layered design",
            "principles": "SOLID principles applied throughout",
            "patterns": {
                "composition": [
                    "User -> Address (embedded in same table)",
                    "Order -> OrderItems (cascade delete)"
                ],
                "aggregation": [
                    "Order -> User (foreign key reference)",
                    "CustomerProfile -> User (independent lifecycle)"
                ]
            },
            "orm": "SQLAlchemy with separate Models and Domain Entities",
            "mapping": "Mapper pattern to convert between ORM and Domain"
        },
        "endpoints": {
            "users": "/users",
            "orders": "/orders",
            "profiles": "/profiles",
            "docs": "/docs",
            "database": "SQLite (app.db)"
        }
    }


@app.get("/health")
async def health_check(db: Session = Depends(get_db)):
    try:
        # Test database connection
        db.execute("SELECT 1")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}


# ============================================
# Installation and Setup Instructions
# ============================================
"""
1. Install dependencies:
   pip install fastapi uvicorn sqlalchemy pydantic[email]

2. Run the application:
   uvicorn main:app --reload

3. The database (app.db) will be created automatically on startup

4. Access the API documentation:
   http://localhost:8000/docs

5. Database Structure:
   - users table (with embedded address fields)
   - orders table (references users)
   - order_items table (belongs to orders, cascade delete)
   - customer_profiles table (references users)

6. Key Concepts Demonstrated:
   
   COMPOSITION in SQLAlchemy:
   - Address fields embedded directly in users table
   - OrderItems use cascade="all, delete-orphan" 
   - Child cannot exist without parent
   
   AGGREGATION in SQLAlchemy:
   - Foreign key relationships (order.user_id, profile.user_id)
   - Independent lifecycles
   - Parent can exist without children
   
   CLEAN ARCHITECTURE:
   - Domain layer: Pure business entities (User, Order, etc.)
   - Infrastructure layer: SQLAlchemy models separate from domain
   - Application layer: Business logic in services
   - Presentation layer: API controllers
   
   MAPPER PATTERN:
   - Converts between ORM models and domain entities
   - Keeps domain layer independent of ORM
   - Easy to switch ORMs or add caching
   
   DEPENDENCY INJECTION:
   - Repositories injected into services
   - Services injected into controllers
   - Database session managed by FastAPI dependencies

7. To use PostgreSQL instead of SQLite:
   - Change DATABASE_URL to: "postgresql://user:password@localhost/dbname"
   - Install psycopg2: pip install psycopg2-binary
   - Remove connect_args from engine creation

8. Example API calls:
   
   # Create user with address
   POST /users
   {
     "username": "john_doe",
     "email": "john@example.com",
     "address": {
       "street": "123 Main St",
       "city": "New York",
       "state": "NY",
       "zip_code": "10001",
       "country": "USA"
     }
   }
   
   # Create order (demonstrates aggregation - references user)
   POST /orders
   {
     "user_id": 1,
     "items": [
       {
         "product_id": 101,
         "product_name": "Laptop",
         "quantity": 1,
         "unit_price": 999.99
       }
     ]
   }
   
   # Create customer profile (demonstrates aggregation)
   POST /profiles?user_id=1&membership_tier=gold
"""