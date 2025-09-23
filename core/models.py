from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class Event(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=200)
    color = models.CharField(max_length=7)  # e.g. #RRGGBB
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def to_dict(self, include_items: bool = True) -> dict:
        data = {
            "id": self.id,
            "title": self.title,
            "color": self.color,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
        if include_items:
            data["items"] = [item.to_dict() for item in self.items.all()]
        return data


class EventItem(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="items")
    date = models.DateField()
    title = models.CharField(max_length=255)
    time = models.CharField(max_length=16, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "event_id": self.event_id,
            "date": self.date.isoformat(),
            "title": self.title,
            "time": self.time,
            "description": self.description,
            "notes": self.notes,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


# ===== Logging models for /log =====

class FoodItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="food_items")
    name = models.CharField(max_length=200)
    calories_per_100g = models.FloatField(default=0)
    protein_per_100g = models.FloatField(default=0)
    carbs_per_100g = models.FloatField(default=0)
    fat_per_100g = models.FloatField(default=0)
    fiber_per_100g = models.FloatField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.name


class UserFood(models.Model):
    """Centralized food database for users with nutritional data per 100g"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="user_foods")
    name = models.CharField(max_length=200)
    calories_per_100g = models.FloatField(default=0)
    protein_per_100g = models.FloatField(default=0)
    carbs_per_100g = models.FloatField(default=0)
    fat_per_100g = models.FloatField(default=0)
    fiber_per_100g = models.FloatField(default=0)

    # Source tracking
    SOURCE_CHOICES = [
        ('gpt', 'GPT'),
        ('import', 'Import'),
        ('manual', 'Manual'),
        ('migrated', 'Migrated from FoodItem'),
    ]
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='manual')

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['user', 'name']

    def __str__(self) -> str:
        return f"{self.name} ({self.source})"

    def calculate_macros_for_weight(self, weight_grams):
        """Calculate macros for a given weight in grams"""
        if not weight_grams or weight_grams <= 0:
            return {
                'calories': 0,
                'protein': 0,
                'carbs': 0,
                'fat': 0,
                'fiber': 0
            }

        factor = weight_grams / 100.0
        return {
            'calories': self.calories_per_100g * factor,
            'protein': self.protein_per_100g * factor,
            'carbs': self.carbs_per_100g * factor,
            'fat': self.fat_per_100g * factor,
            'fiber': self.fiber_per_100g * factor
        }


class UserIntegration(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="integration")
    openai_api_key = models.CharField(max_length=200, blank=True, default="")
    nutritionix_app_id = models.CharField(max_length=100, blank=True, default="")
    nutritionix_api_key = models.CharField(max_length=200, blank=True, default="")
    parser_provider = models.CharField(max_length=20, default="openai")  # openai|nutritionix
    updated_at = models.DateTimeField(auto_now=True)

    def to_dict(self) -> dict:
        return {
            "has_openai_key": bool(self.openai_api_key),
            "has_nutritionix": bool(self.nutritionix_app_id and self.nutritionix_api_key),
            "parser_provider": self.parser_provider,
        }


class Meal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="meals")
    date = models.DateField()
    time = models.TimeField(null=True, blank=True)
    original_text = models.TextField(help_text="Raw meal description as entered", blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def total_macros(self) -> dict:
        """Calculate total macros for the meal using the new calculation system"""
        totals = {"calories": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "fiber": 0.0}
        for mf in self.foods.all():
            # Use the new calculation system
            calculated = mf.get_calculated_macros()
            totals["calories"] += calculated['calories']
            totals["protein"] += calculated['protein']
            totals["carbs"] += calculated['carbs']
            totals["fat"] += calculated['fat']
            totals["fiber"] += calculated['fiber']
        return {k: round(v, 2) for k, v in totals.items()}

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "date": self.date.isoformat(),
            "time": self.time.isoformat() if self.time else None,
            "original_text": self.original_text,
            "notes": self.notes,
            "foods": [mf.to_dict() for mf in self.foods.all()],
        }
        data.update(self.total_macros())
        return data


class MealFood(models.Model):
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="foods")
    food = models.ForeignKey(UserFood, on_delete=models.CASCADE, related_name="meal_usages")
    weight_grams = models.FloatField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    amount_text = models.CharField(max_length=120, blank=True)

    # Legacy fields for backward compatibility during migration
    # These will be removed in a future migration
    calories = models.FloatField(null=True, blank=True)
    protein = models.FloatField(null=True, blank=True)
    carbs = models.FloatField(null=True, blank=True)
    fat = models.FloatField(null=True, blank=True)
    fiber = models.FloatField(null=True, blank=True)

    def get_calculated_macros(self):
        """Calculate macros on-demand from UserFood data"""
        if not self.weight_grams or self.weight_grams <= 0:
            return {
                'calories': 0,
                'protein': 0,
                'carbs': 0,
                'fat': 0,
                'fiber': 0
            }
        return self.food.calculate_macros_for_weight(self.weight_grams)

    @property
    def calculated_calories(self):
        """Get calculated calories for this food item"""
        return self.get_calculated_macros()['calories']

    @property
    def calculated_protein(self):
        """Get calculated protein for this food item"""
        return self.get_calculated_macros()['protein']

    @property
    def calculated_carbs(self):
        """Get calculated carbs for this food item"""
        return self.get_calculated_macros()['carbs']

    @property
    def calculated_fat(self):
        """Get calculated fat for this food item"""
        return self.get_calculated_macros()['fat']

    @property
    def calculated_fiber(self):
        """Get calculated fiber for this food item"""
        return self.get_calculated_macros()['fiber']

    def to_dict(self) -> dict:
        """Return dict with calculated macros (not stored ones)"""
        calculated = self.get_calculated_macros()
        return {
            "id": self.id,
            "meal_id": self.meal_id,
            "food_id": self.food_id,
            "food_name": self.food.name,
            "weight_grams": self.weight_grams,
            "amount_text": self.amount_text,
            "calories": calculated['calories'],
            "protein": calculated['protein'],
            "carbs": calculated['carbs'],
            "fat": calculated['fat'],
            "fiber": calculated['fiber'],
        }


class FeelingType(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feeling_types")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "name")

    def __str__(self) -> str:
        return self.name


class FeelingEntry(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feelings")
    type = models.ForeignKey(FeelingType, on_delete=models.CASCADE, related_name="entries")
    date = models.DateField()
    time = models.TimeField(null=True, blank=True)
    intensity = models.PositiveSmallIntegerField(help_text="0-5 scale")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type_id": self.type_id,
            "type_name": self.type.name,
            "date": self.date.isoformat(),
            "time": self.time.isoformat() if self.time else None,
            "intensity": self.intensity,
            "notes": self.notes,
        }


class StoolEntry(models.Model):
    BRISTOL_CHOICES = [
        (1, "Type 1"), (2, "Type 2"), (3, "Type 3"), (4, "Type 4"), (5, "Type 5"), (6, "Type 6"), (7, "Type 7"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="stools")
    date = models.DateField()
    time = models.TimeField(null=True, blank=True)
    bristol = models.PositiveSmallIntegerField(choices=BRISTOL_CHOICES, default=4)
    quantity = models.PositiveSmallIntegerField(default=1, help_text="1-5 occurrences")
    urgency = models.PositiveSmallIntegerField(null=True, blank=True, help_text="1-5")
    floats = models.BooleanField(default=False)
    fatty = models.BooleanField(default=False)
    soft_tail = models.BooleanField(default=False)
    smell = models.PositiveSmallIntegerField(null=True, blank=True, help_text="1-5 (1 ok, 5 putrid)")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    # Workaround for choices display without importing from DB
    def bristol_display(self) -> str:
        mapping = {
            1: "Type 1", 2: "Type 2", 3: "Type 3", 4: "Type 4", 5: "Type 5", 6: "Type 6", 7: "Type 7"
        }
        return mapping.get(self.bristol, str(self.bristol))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "time": self.time.isoformat() if self.time else None,
            "bristol": self.bristol,
            "quantity": self.quantity,
            "urgency": self.urgency,
            "floats": self.floats,
            "fatty": self.fatty,
            "soft_tail": self.soft_tail,
            "smell": self.smell,
            "notes": self.notes,
        }


class PillType(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="pill_types")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "name")

    def __str__(self) -> str:
        return self.name


class PillIntake(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="pill_intakes")
    pill = models.ForeignKey(PillType, on_delete=models.CASCADE, related_name="intakes")
    date = models.DateField()
    time = models.TimeField(null=True, blank=True)
    dose = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pill_id": self.pill_id,
            "pill_name": self.pill.name,
            "date": self.date.isoformat(),
            "time": self.time.isoformat() if self.time else None,
            "dose": self.dose,
            "notes": self.notes,
        }


class UserPreferences(models.Model):
    """User preferences including daily target macros"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preferences')
    target_calories = models.PositiveIntegerField(default=2300, help_text="Daily calorie target")
    target_carbs = models.PositiveIntegerField(default=95, help_text="Daily carbs target (g)")
    target_fat = models.PositiveIntegerField(default=135, help_text="Daily fat target (g)")
    target_protein = models.PositiveIntegerField(default=150, help_text="Daily protein target (g)")
    target_fiber = models.PositiveIntegerField(default=40, help_text="Daily fiber target (g)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s preferences"

    def to_dict(self) -> dict:
        return {
            "target_calories": self.target_calories,
            "target_carbs": self.target_carbs,
            "target_fat": self.target_fat,
            "target_protein": self.target_protein,
            "target_fiber": self.target_fiber,
        }
