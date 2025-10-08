# Data Escape in FastAPI Application - Analysis & Prevention

## Overview
This document identifies **specific locations** in the FastAPI application where data escape can occur and provides solutions.

---

## 🔴 PROBLEM AREA 1: Pydantic Schemas Exposing Mutable Data

### Location: `presentation/schemas.py`

### ❌ VULNERABLE CODE:
```python
class OrderResponse(BaseModel):
    id: int
    user_id: int
    status: str
    created_at: datetime
    items: List[OrderItemSchema]  # ⚠️ Returns mutable list
    total_amount: float
```

### Why It's Dangerous:
```python
# In controller
order_response = OrderResponse(...)

# External code can modify the response
order_response.items.append(fake_item)  # ⚠️ Data escape!
order_response.items.clear()             # ⚠️ Corrupts response!
```

### ✅ SOLUTION 1: Return Tuple (Immutable)
```python
from typing import Tuple

class OrderResponse(BaseModel):
    id: int
    user_id: int
    status: str
    created_at: datetime
    items: Tuple[OrderItemSchema, ...]  # ✅ Immutable tuple
    total_amount: float
    
    class Config:
        # Pydantic will convert list to tuple automatically
        from_attributes = True
```

### ✅ SOLUTION 2: Use Frozen Models
```python
class OrderItemSchema(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    
    class Config:
        frozen = True  # ✅ Makes schema immutable

class OrderResponse(BaseModel):
    id: int
    user_id: int
    status: str
    created_at: datetime
    items: List[OrderItemSchema]  # Safe because items are frozen
    total_amount: float
    
    class Config:
        frozen = True  # ✅ Makes entire response immutable
```

---

## 🔴 PROBLEM AREA 2: Controllers Returning Domain Objects Directly

### Location: `presentation/controllers.py`

### ❌ VULNERABLE CODE:
```python
async def get_order(self, order_id: int, service: OrderService):
    order = await service.get_order(order_id)  # Domain object
    # If we return this directly, caller can modify it!
    return order  # ⚠️ Data escape!
```

### Why It's Dangerous:
```python
# Caller code
order = await controller.get_order(1)
order._items.clear()  # ⚠️ Modifies the domain object!
order.add_item(malicious_item)  # ⚠️ No API validation!
```

### ✅ SOLUTION: Always Convert to DTO
```python
async def get_order(self, order_id: int, service: OrderService) -> OrderResponse:
    order = await service.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # ✅ Convert to immutable DTO/Schema
    return self._to_response(order)  # Returns Pydantic model

def _to_response(self, order: Order) -> OrderResponse:
    """Convert domain entity to DTO - creates a copy"""
    return OrderResponse(
        id=order.id,
        user_id=order.user_id,
        status=order.status.value,
        created_at=order.created_at,
        items=tuple([  # ✅ Convert to tuple
            OrderItemSchema(
                product_id=i.product_id,
                product_name=i.product_name,
                quantity=i.quantity,
                unit_price=i.unit_price
            ) for i in order.items  # order.items already returns a copy
        ]),
        total_amount=order.total_amount
    )
```

---

## 🔴 PROBLEM AREA 3: Service Layer Returning Domain Objects

### Location: `application/services.py`

### ❌ VULNERABLE CODE (Before Fix):
```python
class OrderService:
    async def get_order(self, order_id: int) -> Optional[Order]:
        order = await self._order_repo.get_by_id(order_id)
        return order  # ⚠️ Returns the actual domain object
```

### Why It's Dangerous:
```python
# Controller code
order = await service.get_order(1)
# If Order had public mutable fields, controller could modify them
order.items.append(item)  # Would modify the domain object!
```

### ✅ SOLUTION: Domain Objects Already Protected
Our current implementation is already safe because:
1. `Order._items` is private
2. `Order.items` property returns a copy
3. Modifications must go through `add_item()` method

```python
class OrderService:
    async def get_order(self, order_id: int) -> Optional[Order]:
        order = await self._order_repo.get_by_id(order_id)
        # ✅ Safe to return - domain object is properly encapsulated
        return order
```

---

## 🔴 PROBLEM AREA 4: Repository Returning SQLAlchemy Models

### Location: `infrastructure/repositories.py`

### ❌ VULNERABLE CODE:
```python
async def get_by_id(self, order_id: int) -> Optional[Order]:
    db_order = self.db.query(OrderModel).filter(...).first()
    # What if we returned db_order directly?
    return db_order  # ⚠️ Would expose ORM model!
```

### Why It's Dangerous:
```python
# Service code
db_order = await repo.get_by_id(1)
# Direct access to SQLAlchemy model
db_order.items.clear()  # ⚠️ Would affect database session!
db_order.total_amount = -1000  # ⚠️ No validation!
self.db.commit()  # ⚠️ Invalid data persisted!
```

### ✅ SOLUTION: Always Use Mapper
```python
async def get_by_id(self, order_id: int) -> Optional[Order]:
    db_order = self.db.query(OrderModel)\
        .options(joinedload(OrderModel.items))\
        .filter(OrderModel.id == order_id)\
        .first()
    
    # ✅ Convert ORM model to domain entity
    return OrderMapper.to_domain(db_order) if db_order else None
```

The mapper creates a NEW domain object, not a reference to the ORM model.

---

## 🔴 PROBLEM AREA 5: FastAPI Dependency Injection with Mutable State

### Location: `main.py`

### ❌ VULNERABLE CODE (Singleton Pattern):
```python
# ⚠️ DANGEROUS: Shared mutable state
_shared_cache = {}

def get_user_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(
        repository=SQLAlchemyUserRepository(db),
        cache=_shared_cache  # ⚠️ Multiple requests share this!
    )
```

### Why It's Dangerous:
```python
# Request 1
service1 = get_user_service()
service1.cache["user_1"] = sensitive_data

# Request 2 can access Request 1's data!
service2 = get_user_service()
print(service2.cache["user_1"])  # ⚠️ Data leak between requests!
```

### ✅ SOLUTION 1: No Shared Mutable State
```python
def get_user_service(db: Session = Depends(get_db)) -> UserService:
    # ✅ Create fresh instance per request
    return UserService(repository=SQLAlchemyUserRepository(db))
```

### ✅ SOLUTION 2: Use Immutable Configuration
```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ServiceConfig:
    max_retries: int = 3
    timeout: int = 30

# Safe to share - immutable
_config = ServiceConfig()

def get_user_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(
        repository=SQLAlchemyUserRepository(db),
        config=_config  # ✅ Safe - frozen dataclass
    )
```

---

## 🔴 PROBLEM AREA 6: Background Tasks with Mutable References

### Location: Any controller with background tasks

### ❌ VULNERABLE CODE:
```python
from fastapi import BackgroundTasks

async def create_order(
    self,
    request: OrderCreateRequest,
    background_tasks: BackgroundTasks,
    service: OrderService
):
    order = await service.create_order(...)
    
    # ⚠️ Passing mutable object to background task
    background_tasks.add_task(send_confirmation_email, order)
    
    return order

async def send_confirmation_email(order: Order):
    # If order is modified elsewhere, email might have wrong data
    await email_service.send(f"Order {order.id}: ${order.total_amount}")
```

### Why It's Dangerous:
```python
# Main thread modifies order after adding to background tasks
order.add_item(new_item)
# Background task sees modified order - inconsistent!
```

### ✅ SOLUTION 1: Pass Only Primitives
```python
async def create_order(self, request, background_tasks, service):
    order = await service.create_order(...)
    
    # ✅ Pass only immutable data
    background_tasks.add_task(
        send_confirmation_email,
        order_id=order.id,
        user_email=order.user_email,
        total=order.total_amount
    )
    
    return order

async def send_confirmation_email(order_id: int, user_email: str, total: float):
    # ✅ Works with immutable copies
    await email_service.send(f"Order {order_id}: ${total}")
```

### ✅ SOLUTION 2: Create Snapshot
```python
@dataclass(frozen=True)
class OrderSnapshot:
    order_id: int
    user_email: str
    total_amount: float
    items_count: int

async def create_order(self, request, background_tasks, service):
    order = await service.create_order(...)
    
    # ✅ Create immutable snapshot
    snapshot = OrderSnapshot(
        order_id=order.id,
        user_email=order.user_email,
        total_amount=order.total_amount,
        items_count=order.get_item_count()
    )
    
    background_tasks.add_task(send_confirmation_email, snapshot)
    return order
```

---

## 🔴 PROBLEM AREA 7: Caching with Mutable Objects

### Location: Service layer with caching

### ❌ VULNERABLE CODE:
```python
class OrderService:
    def __init__(self):
        self._cache = {}  # Mutable cache
    
    async def get_order(self, order_id: int) -> Optional[Order]:
        # Check cache
        if order_id in self._cache:
            return self._cache[order_id]  # ⚠️ Returns same object!
        
        order = await self._order_repo.get_by_id(order_id)
        self._cache[order_id] = order  # ⚠️ Stores reference!
        return order
```

### Why It's Dangerous:
```python
# Request 1
order1 = await service.get_order(1)
order1.add_item(item)  # Modifies cached object!

# Request 2 gets modified object!
order2 = await service.get_order(1)  # ⚠️ Has the item from request 1!
```

### ✅ SOLUTION 1: Return Copies from Cache
```python
from copy import deepcopy

class OrderService:
    def __init__(self):
        self._cache = {}
    
    async def get_order(self, order_id: int) -> Optional[Order]:
        if order_id in self._cache:
            # ✅ Return a deep copy
            return deepcopy(self._cache[order_id])
        
        order = await self._order_repo.get_by_id(order_id)
        self._cache[order_id] = order
        return deepcopy(order)  # ✅ Return copy
```

### ✅ SOLUTION 2: Cache Immutable Data Only
```python
class OrderService:
    def __init__(self):
        self._cache = {}
    
    async def get_order(self, order_id: int) -> Optional[Order]:
        if order_id in self._cache:
            # Reconstruct from cached primitives
            cached_data = self._cache[order_id]
            return self._reconstruct_order(cached_data)
        
        order = await self._order_repo.get_by_id(order_id)
        
        # ✅ Cache only immutable data
        self._cache[order_id] = {
            'id': order.id,
            'user_id': order.user_id,
            'total': order.total_amount,
            # ... other primitives
        }
        return order
```

---

## 🔴 PROBLEM AREA 8: WebSocket Connections with Shared State

### Location: WebSocket endpoints

### ❌ VULNERABLE CODE:
```python
# Shared mutable state
active_connections = []  # ⚠️ List of WebSocket connections

@app.websocket("/ws/{order_id}")
async def websocket_endpoint(websocket: WebSocket, order_id: int):
    await websocket.accept()
    active_connections.append(websocket)  # ⚠️ Mutable list
    
    try:
        while True:
            # Any code can modify active_connections!
            for connection in active_connections:  # ⚠️ Can change during iteration
                await connection.send_json(data)
    finally:
        active_connections.remove(websocket)
```

### ✅ SOLUTION: Use Thread-Safe Collections
```python
import asyncio
from typing import Set

class ConnectionManager:
    def __init__(self):
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()
    
    async def connect(self, websocket: WebSocket):
        async with self._lock:
            self._connections.add(websocket)
    
    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            self._connections.discard(websocket)
    
    async def broadcast(self, message: dict):
        async with self._lock:
            # ✅ Create snapshot for iteration
            connections = list(self._connections)
        
        # Iterate over snapshot, not live collection
        for connection in connections:
            try:
                await connection.send_json(message)
            except:
                await self.disconnect(connection)

manager = ConnectionManager()

@app.websocket("/ws/{order_id}")
async def websocket_endpoint(websocket: WebSocket, order_id: int):
    await websocket.accept()
    await manager.connect(websocket)
    try:
        while True:
            await manager.broadcast(data)
    finally:
        await manager.disconnect(websocket)
```

---

## Summary: Complete Prevention Checklist

### ✅ Layer-by-Layer Protection

#### 1. **Domain Layer (entities.py)**
- [x] Use `@dataclass(frozen=True)` for value objects
- [x] Make collections private (`_items`, `_preferences`)
- [x] Return copies from properties
- [x] Provide controlled modification methods

#### 2. **Application Layer (services.py)**
- [x] Don't expose domain objects with public mutable fields
- [x] Use dependency injection properly
- [x] Avoid shared mutable state
- [x] Return copies when caching

#### 3. **Infrastructure Layer (repositories.py)**
- [x] Always use mappers to convert ORM ↔ Domain
- [x] Never return SQLAlchemy models directly
- [x] Create new domain objects, not references

#### 4. **Presentation Layer (controllers.py)**
- [x] Convert domain objects to DTOs/Schemas
- [x] Use frozen Pydantic models
- [x] Return tuples instead of lists
- [x] Never return domain objects directly

#### 5. **FastAPI Specific**
- [x] No shared mutable state in dependencies
- [x] Pass primitives to background tasks
- [x] Use thread-safe collections for WebSockets
- [x] Create snapshots for async operations

---

## Quick Reference: Data Escape Prevention Patterns

```python
# ❌ BAD
return self.items  # Mutable list

# ✅ GOOD
return list(self._items)  # Copy

# ❌ BAD
return self.data  # Mutable dict

# ✅ GOOD
return dict(self._data)  # Copy

# ❌ BAD
return self.object  # Mutable object

# ✅ GOOD
return deepcopy(self.object)  # Deep copy
# OR
@dataclass(frozen=True)  # Make it immutable

# ❌ BAD
background_tasks.add_task(func, mutable_object)

# ✅ GOOD
background_tasks.add_task(func, object.id, object.name)

# ❌ BAD
cache[key] = object; return cache[key]

# ✅ GOOD
cache[key] = object; return deepcopy(cache[key])
```

---

## Testing for Data Escape

```python
import pytest

def test_order_items_not_escapable():
    """Verify that modifying returned items doesn't affect order"""
    order = Order(...)
    
    # Get items
    items = order.items
    original_count = len(items)
    
    # Try to modify
    items.append(fake_item)
    items.clear()
    
    # Verify order is unaffected
    assert len(order.items) == original_count
    assert order.items != items

def test_pydantic_response_immutable():
    """Verify response schemas are frozen"""
    response = OrderResponse(...)
    
    with pytest.raises(Exception):  # Should raise if frozen
        response.total_amount = -1000
```

---

## Conclusion

Data escape in FastAPI applications occurs at **multiple layers**:

1. **Domain entities** - Fixed with private fields + defensive copying
2. **Services** - Prevented by proper encapsulation
3. **Repositories** - Prevented by mapper pattern
4. **Controllers** - Prevented by DTO conversion
5. **FastAPI specifics** - Prevented by avoiding shared mutable state

**Key Principle**: Data should only flow **OUT** through copies or immutable objects, never as mutable references.