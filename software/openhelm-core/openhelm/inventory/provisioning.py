"""
OpenHelm Provisioning System

Meal planning and provisioning calculator for passages:
- Passage provisioning calculator (crew x days)
- Meal planning from inventory
- Recipe database with ingredients
- Shopping list generation
- Nutritional tracking
"""

import json
import uuid
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field
from enum import Enum

from .inventory import InventoryManager, ItemCategory, Unit


class MealType(str, Enum):
    """Types of meals."""
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class DietaryRestriction(str, Enum):
    """Common dietary restrictions."""
    NONE = "none"
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"
    GLUTEN_FREE = "gluten_free"
    DAIRY_FREE = "dairy_free"
    NUT_FREE = "nut_free"
    PESCATARIAN = "pescatarian"
    HALAL = "halal"
    KOSHER = "kosher"


@dataclass
class Ingredient:
    """Recipe ingredient with quantity."""
    name: str
    quantity: float
    unit: Unit
    inventory_item_id: Optional[str] = None
    optional: bool = False
    substitutes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "quantity": self.quantity,
            "unit": self.unit.value if isinstance(self.unit, Unit) else self.unit,
            "inventory_item_id": self.inventory_item_id,
            "optional": self.optional,
            "substitutes": self.substitutes
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Ingredient':
        unit = data.get("unit", "each")
        if isinstance(unit, str):
            try:
                unit = Unit(unit)
            except ValueError:
                unit = Unit.EACH
        return cls(
            name=data["name"],
            quantity=data["quantity"],
            unit=unit,
            inventory_item_id=data.get("inventory_item_id"),
            optional=data.get("optional", False),
            substitutes=data.get("substitutes", [])
        )


@dataclass
class NutritionInfo:
    """Nutritional information per serving."""
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    fiber_g: float = 0
    sodium_mg: float = 0
    sugar_g: float = 0

    def to_dict(self) -> Dict[str, float]:
        return {
            "calories": self.calories,
            "protein_g": self.protein_g,
            "carbs_g": self.carbs_g,
            "fat_g": self.fat_g,
            "fiber_g": self.fiber_g,
            "sodium_mg": self.sodium_mg,
            "sugar_g": self.sugar_g
        }

    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> 'NutritionInfo':
        return cls(**data)

    def __add__(self, other: 'NutritionInfo') -> 'NutritionInfo':
        return NutritionInfo(
            calories=self.calories + other.calories,
            protein_g=self.protein_g + other.protein_g,
            carbs_g=self.carbs_g + other.carbs_g,
            fat_g=self.fat_g + other.fat_g,
            fiber_g=self.fiber_g + other.fiber_g,
            sodium_mg=self.sodium_mg + other.sodium_mg,
            sugar_g=self.sugar_g + other.sugar_g
        )

    def multiply(self, factor: float) -> 'NutritionInfo':
        return NutritionInfo(
            calories=self.calories * factor,
            protein_g=self.protein_g * factor,
            carbs_g=self.carbs_g * factor,
            fat_g=self.fat_g * factor,
            fiber_g=self.fiber_g * factor,
            sodium_mg=self.sodium_mg * factor,
            sugar_g=self.sugar_g * factor
        )


@dataclass
class Recipe:
    """A recipe with ingredients and instructions."""
    id: str
    name: str
    meal_type: MealType
    servings: int
    ingredients: List[Ingredient]
    instructions: List[str]

    # Optional details
    prep_time_minutes: int = 0
    cook_time_minutes: int = 0
    description: Optional[str] = None
    notes: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    dietary_info: List[DietaryRestriction] = field(default_factory=list)

    # Nutrition per serving
    nutrition: Optional[NutritionInfo] = None

    # Metadata
    source: Optional[str] = None
    photo: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    # Boat-specific considerations
    one_pot: bool = False  # Can be made in one pot (easier cleanup)
    no_oven: bool = False  # Doesn't require oven
    rough_weather_friendly: bool = False  # Safe in rough conditions
    pressure_cooker_ok: bool = False

    def __post_init__(self):
        if isinstance(self.meal_type, str):
            self.meal_type = MealType(self.meal_type)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "meal_type": self.meal_type.value,
            "servings": self.servings,
            "ingredients": [i.to_dict() for i in self.ingredients],
            "instructions": self.instructions,
            "prep_time_minutes": self.prep_time_minutes,
            "cook_time_minutes": self.cook_time_minutes,
            "description": self.description,
            "notes": self.notes,
            "tags": self.tags,
            "dietary_info": [d.value for d in self.dietary_info],
            "nutrition": self.nutrition.to_dict() if self.nutrition else None,
            "source": self.source,
            "photo": self.photo,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "one_pot": self.one_pot,
            "no_oven": self.no_oven,
            "rough_weather_friendly": self.rough_weather_friendly,
            "pressure_cooker_ok": self.pressure_cooker_ok
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Recipe':
        ingredients = [Ingredient.from_dict(i) for i in data.get("ingredients", [])]
        dietary = [DietaryRestriction(d) for d in data.get("dietary_info", [])]
        nutrition = NutritionInfo.from_dict(data["nutrition"]) if data.get("nutrition") else None

        return cls(
            id=data["id"],
            name=data["name"],
            meal_type=data["meal_type"],
            servings=data["servings"],
            ingredients=ingredients,
            instructions=data.get("instructions", []),
            prep_time_minutes=data.get("prep_time_minutes", 0),
            cook_time_minutes=data.get("cook_time_minutes", 0),
            description=data.get("description"),
            notes=data.get("notes"),
            tags=data.get("tags", []),
            dietary_info=dietary,
            nutrition=nutrition,
            source=data.get("source"),
            photo=data.get("photo"),
            one_pot=data.get("one_pot", False),
            no_oven=data.get("no_oven", False),
            rough_weather_friendly=data.get("rough_weather_friendly", False),
            pressure_cooker_ok=data.get("pressure_cooker_ok", False)
        )

    def total_time_minutes(self) -> int:
        return self.prep_time_minutes + self.cook_time_minutes

    def scale_to_servings(self, target_servings: int) -> 'Recipe':
        """Create a scaled copy of recipe for different serving size."""
        scale_factor = target_servings / self.servings

        scaled_ingredients = []
        for ing in self.ingredients:
            scaled_ing = Ingredient(
                name=ing.name,
                quantity=ing.quantity * scale_factor,
                unit=ing.unit,
                inventory_item_id=ing.inventory_item_id,
                optional=ing.optional,
                substitutes=ing.substitutes
            )
            scaled_ingredients.append(scaled_ing)

        # Create new recipe with scaled values
        scaled = Recipe(
            id=self.id,
            name=self.name,
            meal_type=self.meal_type,
            servings=target_servings,
            ingredients=scaled_ingredients,
            instructions=self.instructions,
            prep_time_minutes=self.prep_time_minutes,
            cook_time_minutes=self.cook_time_minutes,
            description=self.description,
            notes=self.notes,
            tags=self.tags,
            dietary_info=self.dietary_info,
            nutrition=self.nutrition.multiply(scale_factor) if self.nutrition else None,
            source=self.source,
            photo=self.photo,
            one_pot=self.one_pot,
            no_oven=self.no_oven,
            rough_weather_friendly=self.rough_weather_friendly,
            pressure_cooker_ok=self.pressure_cooker_ok
        )

        return scaled


@dataclass
class MealPlan:
    """A planned meal for a specific date."""
    id: str
    date: date
    meal_type: MealType
    recipe_id: Optional[str] = None
    recipe_name: Optional[str] = None
    servings: int = 1
    notes: Optional[str] = None
    prepared: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "meal_type": self.meal_type.value,
            "recipe_id": self.recipe_id,
            "recipe_name": self.recipe_name,
            "servings": self.servings,
            "notes": self.notes,
            "prepared": self.prepared
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MealPlan':
        return cls(
            id=data["id"],
            date=date.fromisoformat(data["date"]),
            meal_type=MealType(data["meal_type"]),
            recipe_id=data.get("recipe_id"),
            recipe_name=data.get("recipe_name"),
            servings=data.get("servings", 1),
            notes=data.get("notes"),
            prepared=data.get("prepared", False)
        )


@dataclass
class PassageProvision:
    """Provisioning calculation for a passage."""
    name: str
    start_date: date
    end_date: date
    crew_count: int
    dietary_restrictions: List[DietaryRestriction] = field(default_factory=list)
    rough_weather_days: int = 0
    notes: Optional[str] = None

    def duration_days(self) -> int:
        return (self.end_date - self.start_date).days + 1

    def total_meals(self) -> Dict[str, int]:
        """Calculate total meals needed."""
        days = self.duration_days()
        return {
            "breakfast": days * self.crew_count,
            "lunch": days * self.crew_count,
            "dinner": days * self.crew_count,
            "snack": days * self.crew_count * 2  # Two snacks per person per day
        }


class ProvisioningManager:
    """
    Manages meal planning and provisioning for passages.

    Features:
    - Recipe database
    - Meal planning
    - Passage provisioning calculator
    - Shopping list generation
    - Nutritional tracking
    """

    # Recommended daily intake for active sailing
    DAILY_CALORIES = 2500
    DAILY_PROTEIN_G = 75
    DAILY_CARBS_G = 300
    DAILY_FAT_G = 80

    # Standard provisions per person per day
    STANDARD_PROVISIONS = {
        "water_liters": 3.0,  # Drinking water
        "coffee_servings": 2,
        "tea_servings": 2,
        "fresh_fruit_pieces": 2,
        "vegetables_kg": 0.3,
        "bread_slices": 4,
        "snack_bars": 2,
    }

    def __init__(
        self,
        data_dir: Union[str, Path] = None,
        inventory_manager: Optional[InventoryManager] = None
    ):
        """
        Initialize provisioning manager.

        Args:
            data_dir: Directory for data storage
            inventory_manager: Optional inventory manager for integration
        """
        if data_dir is None:
            data_dir = Path.home() / ".openhelm" / "provisioning"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.recipes_file = self.data_dir / "recipes.json"
        self.meal_plans_file = self.data_dir / "meal_plans.json"

        self.recipes: Dict[str, Recipe] = {}
        self.meal_plans: List[MealPlan] = []
        self.inventory = inventory_manager

        self._load_data()
        self._add_default_recipes()

    def _load_data(self):
        """Load recipes and meal plans from storage."""
        # Load recipes
        if self.recipes_file.exists():
            try:
                with open(self.recipes_file, 'r') as f:
                    data = json.load(f)
                for recipe_data in data.get("recipes", []):
                    recipe = Recipe.from_dict(recipe_data)
                    self.recipes[recipe.id] = recipe
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load recipes: {e}")

        # Load meal plans
        if self.meal_plans_file.exists():
            try:
                with open(self.meal_plans_file, 'r') as f:
                    data = json.load(f)
                self.meal_plans = [MealPlan.from_dict(mp) for mp in data.get("meal_plans", [])]
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load meal plans: {e}")

    def _save_recipes(self):
        """Save recipes to storage."""
        data = {
            "recipes": [r.to_dict() for r in self.recipes.values()],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.recipes_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _save_meal_plans(self):
        """Save meal plans to storage."""
        data = {
            "meal_plans": [mp.to_dict() for mp in self.meal_plans],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.meal_plans_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _add_default_recipes(self):
        """Add some default boat-friendly recipes if none exist."""
        if len(self.recipes) > 0:
            return

        default_recipes = [
            Recipe(
                id="oatmeal_01",
                name="Hearty Oatmeal",
                meal_type=MealType.BREAKFAST,
                servings=2,
                ingredients=[
                    Ingredient("rolled oats", 1, Unit.EACH),  # 1 cup
                    Ingredient("water", 2, Unit.EACH),  # 2 cups
                    Ingredient("salt", 0.25, Unit.EACH),  # pinch
                    Ingredient("honey", 2, Unit.EACH),  # tablespoons
                    Ingredient("dried fruit", 0.25, Unit.EACH, optional=True),
                ],
                instructions=[
                    "Bring water to boil with salt",
                    "Add oats and reduce heat",
                    "Simmer for 5 minutes, stirring occasionally",
                    "Remove from heat, add honey and dried fruit"
                ],
                prep_time_minutes=2,
                cook_time_minutes=10,
                one_pot=True,
                no_oven=True,
                rough_weather_friendly=True,
                nutrition=NutritionInfo(calories=300, protein_g=10, carbs_g=50, fat_g=5),
                tags=["quick", "easy", "warm"]
            ),
            Recipe(
                id="pasta_01",
                name="One-Pot Pasta Marinara",
                meal_type=MealType.DINNER,
                servings=4,
                ingredients=[
                    Ingredient("pasta", 500, Unit.GRAM),
                    Ingredient("canned tomatoes", 400, Unit.GRAM),
                    Ingredient("garlic", 3, Unit.EACH),
                    Ingredient("olive oil", 2, Unit.EACH),
                    Ingredient("dried oregano", 1, Unit.EACH),
                    Ingredient("salt", 1, Unit.EACH),
                    Ingredient("parmesan cheese", 50, Unit.GRAM, optional=True),
                ],
                instructions=[
                    "Mince garlic and saute in olive oil",
                    "Add tomatoes, oregano, and salt",
                    "Simmer for 10 minutes",
                    "Cook pasta separately, drain",
                    "Combine pasta with sauce",
                    "Top with parmesan if available"
                ],
                prep_time_minutes=10,
                cook_time_minutes=25,
                one_pot=True,
                no_oven=True,
                rough_weather_friendly=False,
                nutrition=NutritionInfo(calories=450, protein_g=15, carbs_g=80, fat_g=8),
                tags=["filling", "italian", "easy"]
            ),
            Recipe(
                id="sandwich_01",
                name="Simple Lunch Sandwich",
                meal_type=MealType.LUNCH,
                servings=1,
                ingredients=[
                    Ingredient("bread slices", 2, Unit.EACH),
                    Ingredient("cheese", 2, Unit.EACH),
                    Ingredient("deli meat or tuna", 100, Unit.GRAM),
                    Ingredient("lettuce", 2, Unit.EACH, optional=True),
                    Ingredient("mayonnaise", 1, Unit.EACH, optional=True),
                ],
                instructions=[
                    "Layer ingredients on bread",
                    "Close and serve"
                ],
                prep_time_minutes=5,
                cook_time_minutes=0,
                one_pot=False,
                no_oven=True,
                rough_weather_friendly=True,
                nutrition=NutritionInfo(calories=400, protein_g=25, carbs_g=35, fat_g=18),
                tags=["quick", "no-cook", "simple"]
            ),
            Recipe(
                id="curry_01",
                name="Pressure Cooker Chickpea Curry",
                meal_type=MealType.DINNER,
                servings=4,
                ingredients=[
                    Ingredient("canned chickpeas", 400, Unit.GRAM),
                    Ingredient("coconut milk", 400, Unit.MILLILITER),
                    Ingredient("curry powder", 2, Unit.EACH),
                    Ingredient("onion", 1, Unit.EACH),
                    Ingredient("garlic", 2, Unit.EACH),
                    Ingredient("ginger", 1, Unit.EACH),
                    Ingredient("rice", 300, Unit.GRAM),
                ],
                instructions=[
                    "Saute onion, garlic, ginger in pressure cooker",
                    "Add curry powder, stir 1 minute",
                    "Add chickpeas and coconut milk",
                    "Pressure cook for 10 minutes",
                    "Serve over rice"
                ],
                prep_time_minutes=10,
                cook_time_minutes=15,
                one_pot=True,
                no_oven=True,
                rough_weather_friendly=False,
                pressure_cooker_ok=True,
                dietary_info=[DietaryRestriction.VEGAN, DietaryRestriction.GLUTEN_FREE],
                nutrition=NutritionInfo(calories=500, protein_g=18, carbs_g=70, fat_g=18),
                tags=["vegan", "filling", "spicy"]
            ),
        ]

        for recipe in default_recipes:
            self.recipes[recipe.id] = recipe

        self._save_recipes()

    # Recipe Management
    def add_recipe(self, recipe: Recipe) -> Recipe:
        """Add a new recipe."""
        if not recipe.id:
            recipe.id = str(uuid.uuid4())[:8]
        self.recipes[recipe.id] = recipe
        self._save_recipes()
        return recipe

    def get_recipe(self, recipe_id: str) -> Optional[Recipe]:
        """Get recipe by ID."""
        return self.recipes.get(recipe_id)

    def update_recipe(self, recipe_id: str, **kwargs) -> Optional[Recipe]:
        """Update a recipe."""
        recipe = self.recipes.get(recipe_id)
        if not recipe:
            return None

        for key, value in kwargs.items():
            if hasattr(recipe, key):
                setattr(recipe, key, value)

        recipe.updated_at = datetime.now()
        self._save_recipes()
        return recipe

    def delete_recipe(self, recipe_id: str) -> bool:
        """Delete a recipe."""
        if recipe_id in self.recipes:
            del self.recipes[recipe_id]
            self._save_recipes()
            return True
        return False

    def search_recipes(
        self,
        query: Optional[str] = None,
        meal_type: Optional[MealType] = None,
        tags: Optional[List[str]] = None,
        dietary: Optional[List[DietaryRestriction]] = None,
        one_pot: Optional[bool] = None,
        rough_weather: Optional[bool] = None,
        max_time_minutes: Optional[int] = None
    ) -> List[Recipe]:
        """Search recipes with filters."""
        results = list(self.recipes.values())

        if query:
            query_lower = query.lower()
            results = [
                r for r in results
                if query_lower in r.name.lower()
                or (r.description and query_lower in r.description.lower())
                or any(query_lower in tag.lower() for tag in r.tags)
            ]

        if meal_type:
            results = [r for r in results if r.meal_type == meal_type]

        if tags:
            results = [r for r in results if any(t in r.tags for t in tags)]

        if dietary:
            results = [r for r in results if all(d in r.dietary_info for d in dietary)]

        if one_pot is not None:
            results = [r for r in results if r.one_pot == one_pot]

        if rough_weather is not None:
            results = [r for r in results if r.rough_weather_friendly == rough_weather]

        if max_time_minutes:
            results = [r for r in results if r.total_time_minutes() <= max_time_minutes]

        return results

    # Meal Planning
    def add_meal_plan(
        self,
        meal_date: date,
        meal_type: MealType,
        recipe_id: Optional[str] = None,
        recipe_name: Optional[str] = None,
        servings: int = 1,
        notes: Optional[str] = None
    ) -> MealPlan:
        """Add a meal to the plan."""
        plan_id = str(uuid.uuid4())[:8]

        # Get recipe name if not provided
        if recipe_id and not recipe_name:
            recipe = self.recipes.get(recipe_id)
            if recipe:
                recipe_name = recipe.name

        meal_plan = MealPlan(
            id=plan_id,
            date=meal_date,
            meal_type=meal_type,
            recipe_id=recipe_id,
            recipe_name=recipe_name,
            servings=servings,
            notes=notes
        )

        self.meal_plans.append(meal_plan)
        self._save_meal_plans()
        return meal_plan

    def get_meal_plan_for_date(self, meal_date: date) -> List[MealPlan]:
        """Get all meals planned for a specific date."""
        return [mp for mp in self.meal_plans if mp.date == meal_date]

    def get_meal_plan_range(self, start: date, end: date) -> List[MealPlan]:
        """Get all meals planned within a date range."""
        return [mp for mp in self.meal_plans if start <= mp.date <= end]

    def mark_meal_prepared(self, meal_plan_id: str) -> Optional[MealPlan]:
        """Mark a meal as prepared."""
        for mp in self.meal_plans:
            if mp.id == meal_plan_id:
                mp.prepared = True
                self._save_meal_plans()
                return mp
        return None

    def delete_meal_plan(self, meal_plan_id: str) -> bool:
        """Delete a meal plan."""
        for i, mp in enumerate(self.meal_plans):
            if mp.id == meal_plan_id:
                self.meal_plans.pop(i)
                self._save_meal_plans()
                return True
        return False

    # Passage Provisioning
    def calculate_provisions(self, passage: PassageProvision) -> Dict[str, Any]:
        """
        Calculate required provisions for a passage.

        Returns detailed provisioning requirements.
        """
        days = passage.duration_days()
        crew = passage.crew_count
        total_person_days = days * crew

        # Basic provisions
        provisions = {
            "passage_info": {
                "name": passage.name,
                "duration_days": days,
                "crew_count": crew,
                "total_person_days": total_person_days,
                "start_date": passage.start_date.isoformat(),
                "end_date": passage.end_date.isoformat()
            },
            "water": {
                "drinking_liters": total_person_days * self.STANDARD_PROVISIONS["water_liters"],
                "cooking_liters": total_person_days * 1.0,
                "reserve_liters": total_person_days * 1.0,
                "total_liters": total_person_days * 5.0
            },
            "meals": passage.total_meals(),
            "daily_provisions_per_person": self.STANDARD_PROVISIONS.copy(),
            "total_provisions": {}
        }

        # Calculate total provisions
        for item, amount in self.STANDARD_PROVISIONS.items():
            provisions["total_provisions"][item] = amount * total_person_days

        # Nutritional targets
        provisions["nutrition_targets"] = {
            "daily_per_person": {
                "calories": self.DAILY_CALORIES,
                "protein_g": self.DAILY_PROTEIN_G,
                "carbs_g": self.DAILY_CARBS_G,
                "fat_g": self.DAILY_FAT_G
            },
            "total_passage": {
                "calories": self.DAILY_CALORIES * total_person_days,
                "protein_g": self.DAILY_PROTEIN_G * total_person_days,
                "carbs_g": self.DAILY_CARBS_G * total_person_days,
                "fat_g": self.DAILY_FAT_G * total_person_days
            }
        }

        # Rough weather considerations
        if passage.rough_weather_days > 0:
            provisions["rough_weather"] = {
                "expected_days": passage.rough_weather_days,
                "recommended_meals": passage.rough_weather_days * crew * 3,
                "suggestions": [
                    "Pre-prepare sandwiches that can be eaten cold",
                    "Stock up on energy bars and dried fruit",
                    "Have thermos for hot drinks",
                    "Prepare one-pot meals in advance"
                ]
            }

        # Dietary restrictions
        if passage.dietary_restrictions:
            provisions["dietary_restrictions"] = [d.value for d in passage.dietary_restrictions]

        return provisions

    def generate_shopping_list(
        self,
        start_date: date,
        end_date: date,
        servings_per_meal: int = 1
    ) -> Dict[str, Any]:
        """
        Generate shopping list from meal plans.

        Compares planned meals against inventory to determine what to buy.
        """
        # Get all meal plans in range
        meal_plans = self.get_meal_plan_range(start_date, end_date)

        # Aggregate ingredients
        ingredient_needs: Dict[str, Dict[str, Any]] = {}

        for mp in meal_plans:
            if not mp.recipe_id:
                continue

            recipe = self.recipes.get(mp.recipe_id)
            if not recipe:
                continue

            # Scale recipe to servings
            scaled = recipe.scale_to_servings(mp.servings)

            for ing in scaled.ingredients:
                key = f"{ing.name}_{ing.unit.value if isinstance(ing.unit, Unit) else ing.unit}"

                if key not in ingredient_needs:
                    ingredient_needs[key] = {
                        "name": ing.name,
                        "quantity": 0,
                        "unit": ing.unit.value if isinstance(ing.unit, Unit) else ing.unit,
                        "inventory_item_id": ing.inventory_item_id,
                        "recipes": []
                    }

                ingredient_needs[key]["quantity"] += ing.quantity
                if recipe.name not in ingredient_needs[key]["recipes"]:
                    ingredient_needs[key]["recipes"].append(recipe.name)

        # Check against inventory
        shopping_list = []
        have_list = []

        for item in ingredient_needs.values():
            need_to_buy = True
            in_stock = 0

            if self.inventory and item["inventory_item_id"]:
                inv_item = self.inventory.get_item(item["inventory_item_id"])
                if inv_item:
                    in_stock = inv_item.quantity
                    if inv_item.quantity >= item["quantity"]:
                        need_to_buy = False

            if need_to_buy:
                shopping_list.append({
                    **item,
                    "in_stock": in_stock,
                    "to_buy": max(0, item["quantity"] - in_stock)
                })
            else:
                have_list.append({
                    **item,
                    "in_stock": in_stock
                })

        return {
            "date_range": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat()
            },
            "meals_planned": len(meal_plans),
            "shopping_list": shopping_list,
            "already_have": have_list,
            "generated_at": datetime.now().isoformat()
        }

    def get_nutrition_summary(
        self,
        start_date: date,
        end_date: date
    ) -> Dict[str, Any]:
        """Calculate nutrition summary for meal plan period."""
        meal_plans = self.get_meal_plan_range(start_date, end_date)

        total_nutrition = NutritionInfo()
        meals_with_nutrition = 0

        for mp in meal_plans:
            if not mp.recipe_id:
                continue

            recipe = self.recipes.get(mp.recipe_id)
            if not recipe or not recipe.nutrition:
                continue

            scaled_nutrition = recipe.nutrition.multiply(mp.servings / recipe.servings)
            total_nutrition = total_nutrition + scaled_nutrition
            meals_with_nutrition += 1

        days = (end_date - start_date).days + 1

        return {
            "date_range": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days": days
            },
            "meals_analyzed": meals_with_nutrition,
            "total": total_nutrition.to_dict(),
            "daily_average": NutritionInfo(
                calories=total_nutrition.calories / days if days > 0 else 0,
                protein_g=total_nutrition.protein_g / days if days > 0 else 0,
                carbs_g=total_nutrition.carbs_g / days if days > 0 else 0,
                fat_g=total_nutrition.fat_g / days if days > 0 else 0,
                fiber_g=total_nutrition.fiber_g / days if days > 0 else 0,
                sodium_mg=total_nutrition.sodium_mg / days if days > 0 else 0,
                sugar_g=total_nutrition.sugar_g / days if days > 0 else 0
            ).to_dict(),
            "vs_recommended": {
                "calories_pct": (total_nutrition.calories / days / self.DAILY_CALORIES * 100) if days > 0 else 0,
                "protein_pct": (total_nutrition.protein_g / days / self.DAILY_PROTEIN_G * 100) if days > 0 else 0,
                "carbs_pct": (total_nutrition.carbs_g / days / self.DAILY_CARBS_G * 100) if days > 0 else 0,
                "fat_pct": (total_nutrition.fat_g / days / self.DAILY_FAT_G * 100) if days > 0 else 0
            }
        }

    def suggest_meals(
        self,
        meal_date: date,
        meal_type: MealType,
        crew_count: int = 2,
        rough_weather: bool = False
    ) -> List[Recipe]:
        """Suggest recipes for a meal based on conditions."""
        filters = {
            "meal_type": meal_type
        }

        if rough_weather:
            filters["rough_weather"] = True

        recipes = self.search_recipes(**filters)

        # Sort by various factors
        def score_recipe(r: Recipe) -> float:
            score = 0

            # Prefer one-pot meals for simplicity
            if r.one_pot:
                score += 10

            # Prefer quick meals
            if r.total_time_minutes() < 30:
                score += 5

            # If rough weather, strongly prefer appropriate meals
            if rough_weather and r.rough_weather_friendly:
                score += 20

            return score

        recipes.sort(key=score_recipe, reverse=True)
        return recipes[:5]

    def to_json(self) -> str:
        """Export all provisioning data as JSON."""
        return json.dumps({
            "recipes": [r.to_dict() for r in self.recipes.values()],
            "meal_plans": [mp.to_dict() for mp in self.meal_plans],
            "exported_at": datetime.now().isoformat()
        }, indent=2)
