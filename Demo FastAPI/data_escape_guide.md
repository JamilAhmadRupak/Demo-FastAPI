# Data Escape in OOP - Complete Guide

## What is Data Escape?

**Data Escape** (also called **Data Leakage**) is a programming anti-pattern where internal mutable data structures of an object are exposed to external code, allowing that code to modify the object's state without going through the object's proper interface.

This breaks the fundamental OOP principle of **Encapsulation**.

---

## Why is Data Escape Bad?

### 1. **Breaks Encapsulation**
External code can bypass your object's methods and directly manipulate internal state.

### 2. **No Validation**
Changes happen without any validation or business logic checks.

### 3. **Invariants Can Be Broken**
Objects can end up in invalid or inconsistent states.

### 4. **Hard to Debug**
When state changes unexpectedly, it's difficult to trace where the modification occurred.

### 5. **Maintenance Nightmare**
You can't safely refactor internal structures because external code depends on them.

---

## Examples of Data Escape

### ❌ Bad Example 1: Mutable List Exposure

```python
from dataclasses import dataclass
from typing import List

@dataclass
class ShoppingCart:
    items: List[str]  # PUBLIC mutable list
    
    def get_total_items(self) -> int:
        return len(self.items)

# Usage
cart = ShoppingCart(items=["apple", "banana"])
print(cart.get_total_items())  # 2

# DATA ESCAPE! External code modifies internal state
cart.items.append("orange")
cart.items.clear()
cart.items = ["completely", "different", "items"]

# No validation, no tracking, object loses control!
```

**Problem**: The `items` list is directly accessible and mutable. Anyone can modify it without the object knowing.

---

### ✅ Good Example 1: Protected List with Defensive Copying

```python
from dataclasses import dataclass, field
from typing import List

@dataclass
class ShoppingCart:
    _items: List[str] = field(default_factory=list)  # PRIVATE
    
    @property
    def items(self) -> List[str]:
        """Return a COPY to prevent external modification"""
        return list(self._items)  # Defensive copy
    
    def add_item(self, item: str) -> None:
        """Controlled method with validation"""
        if not item or not item.strip():
            raise ValueError("Item cannot be empty")
        self._items.append(item)
    
    def remove_item(self, item: str) -> bool:
        """Controlled removal"""
        if item in self._items:
            self._items.remove(item)
            return True
        return False
    
    def clear(self) -> None:
        """Controlled clearing"""
        self._items.clear()
    
    def get_total_items(self) -> int:
        return len(self._items)

# Usage
cart = ShoppingCart()
cart.add_item("apple")     # ✅ Goes through validation
cart.add_item("banana")

# Try to modify - WON'T affect internal state
items = cart.items
items.append("orange")     # Only modifies the COPY
items.clear()              # Only clears the COPY

print(cart.get_total_items())  # Still 2! Internal state protected
```

---

### ❌ Bad Example 2: Mutable Object Exposure

```python
@dataclass
class Address:
    street: str
    city: str
    zip_code: str

@dataclass
class User:
    name: str
    address: Address  # Mutable object exposed

# Usage
user = User(name="John", address=Address("123 Main", "NYC", "10001"))

# DATA ESCAPE! External code modifies internal object
user.address.street = "456 Oak"  # No validation!
user.address.city = ""           # Invalid state!
```

---

### ✅ Good Example 2: Immutable Value Object

```python
from dataclasses import dataclass

@dataclass(frozen=True)  # IMMUTABLE
class Address:
    street: str
    city: str
    zip_code: str
    
    def with_street(self, street: str) -> 'Address':
        """Return new Address with updated street"""
        if not street:
            raise ValueError("Street cannot be empty")
        return Address(street, self.city, self.zip_code)

@dataclass
class User:
    name: str
    _address: Address  # Private
    
    @property
    def address(self) -> Address:
        """Safe to return - Address is immutable"""
        return self._address
    
    def update_address(self, address: Address) -> None:
        """Controlled update with validation"""
        if not isinstance(address, Address):
            raise ValueError("Invalid address")
        self._address = address

# Usage
user = User(name="John", _address=Address("123 Main", "NYC", "10001"))

# Can't modify - Address is frozen!
# user.address.street = "456 Oak"  # ❌ Raises FrozenInstanceError

# Must use proper method
new_address = user.address.with_street("456 Oak")
user.update_address(new_address)  # ✅ Goes through validation
```

---

### ❌ Bad Example 3: Dictionary Exposure

```python
@dataclass
class UserSettings:
    preferences: dict  # Mutable dict exposed

# Usage
settings = UserSettings(preferences={"theme": "dark", "notifications": True})

# DATA ESCAPE! Direct modification
settings.preferences["theme"] = "invalid_theme"  # No validation
settings.preferences.clear()                      # Can break everything
del settings.preferences["notifications"]         # No control
```

---

### ✅ Good Example 3: Protected Dictionary

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class UserSettings:
    _preferences: dict = field(default_factory=dict)  # Private
    
    @property
    def preferences(self) -> dict:
        """Return COPY of preferences"""
        return dict(self._preferences)
    
    def set_preference(self, key: str, value: Any) -> None:
        """Controlled setter with validation"""
        valid_keys = {"theme", "notifications", "language"}
        if key not in valid_keys:
            raise ValueError(f"Invalid preference key: {key}")
        
        if key == "theme" and value not in ["light", "dark"]:
            raise ValueError("Theme must be 'light' or 'dark'")
        
        self._preferences[key] = value
    
    def get_preference(self, key: str, default: Any = None) -> Any:
        """Safe getter"""
        return self._preferences.get(key, default)
    
    def remove_preference(self, key: str) -> None:
        """Controlled removal"""
        self._preferences.pop(key, None)

# Usage
settings = UserSettings()
settings.set_preference("theme", "dark")      # ✅ Validated
# settings.set_preference("theme", "pink")    # ❌ Raises ValueError

prefs = settings.preferences
prefs["theme"] = "pink"  # Only modifies the COPY
print(settings.get_preference("theme"))  # Still "dark"
```

---

## Prevention Techniques Summary

### 1. **Use Immutable Objects**
```python
@dataclass(frozen=True)
class ValueObject:
    field: str
```

### 2. **Return Defensive Copies**
```python
@property
def items(self) -> List:
    return list(self._items)  # Copy
```

### 3. **Use Private Fields**
```python
_internal_data: List[str]  # Underscore prefix
```

### 4. **Provide Controlled Methods**
```python
def add_item(self, item: str) -> None:
    # Validation
    self._items.append(item)
```

### 5. **Use Properties for Access**
```python
@property
def data(self) -> dict:
    return dict(self._data)
```

### 6. **Return Read-Only Views**
```python
from typing import Tuple

@property
def items(self) -> Tuple[str, ...]:
    return tuple(self._items)  # Immutable tuple
```

---

## Real-World Comparison

### ❌ With Data Escape (Dangerous)

```python
class Order:
    def __init__(self):
        self.items = []
        self.total = 0.0

order = Order()
order.items.append({"price": 100})
order.items.append({"price": 200})
# Total is still 0.0! State is inconsistent!

order.items.clear()
# Items gone but total might still show 300!
```

### ✅ Without Data Escape (Safe)

```python
class Order:
    def __init__(self):
        self._items = []
        self._total = 0.0
    
    @property
    def items(self):
        return list(self._items)
    
    @property
    def total(self):
        return self._total
    
    def add_item(self, item):
        if item["price"] < 0:
            raise ValueError("Price cannot be negative")
        self._items.append(item)
        self._calculate_total()
    
    def _calculate_total(self):
        self._total = sum(item["price"] for item in self._items)

order = Order()
order.add_item({"price": 100})
order.add_item({"price": 200})
# Total is correctly 300!

# Can't break the state
items_copy = order.items
items_copy.clear()
# Original items still intact, total still 300!
```

---

## Checklist: Is Your Code Safe?

- [ ] Are all mutable collections private (prefixed with `_`)?
- [ ] Do properties return copies of mutable collections?
- [ ] Are value objects immutable (`frozen=True`)?
- [ ] Do all modifications go through controlled methods?
- [ ] Are invariants validated in modification methods?
- [ ] Can external code directly modify internal state?

If you answered **No** to the last question and **Yes** to all others, you're safe from data escape!

---

## Performance Considerations

**Q: Isn't copying expensive?**

**A:** It depends:
- For small collections (< 1000 items), copying is negligible
- For large collections, consider:
  - Return iterators instead of copies
  - Use immutable data structures
  - Return read-only views
  - Cache copies if accessed frequently

**Example with Iterator:**
```python
def iter_items(self):
    """Return iterator instead of copy"""
    return iter(self._items)
```

---

## Conclusion

**Data Escape** is a serious violation of encapsulation that leads to:
- Unpredictable behavior
- Difficult debugging
- Maintenance nightmares
- Security vulnerabilities

**Prevent it by:**
- Making fields private
- Returning defensive copies
- Using immutable objects
- Providing controlled modification methods
- Validating all changes

**Remember:** If external code can modify your object's internal state without going through your methods, you have data escape!