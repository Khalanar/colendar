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
        totals = {"calories": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "fiber": 0.0}
        for mf in self.foods.all():
            if any(v is not None for v in (getattr(mf, 'calories', None), getattr(mf, 'protein', None), getattr(mf, 'carbs', None), getattr(mf, 'fat', None), getattr(mf, 'fiber', None))):
                totals["calories"] += getattr(mf, 'calories', 0.0) or 0.0
                totals["protein"] += getattr(mf, 'protein', 0.0) or 0.0
                totals["carbs"] += getattr(mf, 'carbs', 0.0) or 0.0
                totals["fat"] += getattr(mf, 'fat', 0.0) or 0.0
                totals["fiber"] += getattr(mf, 'fiber', 0.0) or 0.0
            else:
                w = mf.weight_grams or 0.0
                totals["calories"] += (mf.food.calories_per_100g or 0.0) * w / 100.0
                totals["protein"] += (mf.food.protein_per_100g or 0.0) * w / 100.0
                totals["carbs"] += (mf.food.carbs_per_100g or 0.0) * w / 100.0
                totals["fat"] += (mf.food.fat_per_100g or 0.0) * w / 100.0
                totals["fiber"] += (mf.food.fiber_per_100g or 0.0) * w / 100.0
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
    food = models.ForeignKey(FoodItem, on_delete=models.CASCADE, related_name="meal_usages")
    weight_grams = models.FloatField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    amount_text = models.CharField(max_length=120, blank=True)
    calories = models.FloatField(null=True, blank=True)
    protein = models.FloatField(null=True, blank=True)
    carbs = models.FloatField(null=True, blank=True)
    fat = models.FloatField(null=True, blank=True)
    fiber = models.FloatField(null=True, blank=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "meal_id": self.meal_id,
            "food_id": self.food_id,
            "food_name": self.food.name,
            "weight_grams": self.weight_grams,
            "amount_text": self.amount_text,
            "calories": self.calories,
            "protein": self.protein,
            "carbs": self.carbs,
            "fat": self.fat,
            "fiber": self.fiber,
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
