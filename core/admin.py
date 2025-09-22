from django.contrib import admin
from .models import (
    Event, EventItem,
    FoodItem, Meal, MealFood,
    FeelingType, FeelingEntry,
    StoolEntry, PillType, PillIntake,
)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "color", "user", "created_at", "updated_at")
    list_filter = ("user",)
    search_fields = ("title", "user__username", "user__email")
    ordering = ("id",)


@admin.register(EventItem)
class EventItemAdmin(admin.ModelAdmin):
    list_display = ("id", "event", "date", "title", "time")
    list_filter = ("event", "date", "event__user")
    search_fields = ("title", "description", "notes", "event__title", "event__user__username")
    date_hierarchy = "date"
    ordering = ("date", "id")
    list_select_related = ("event",)


@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "user", "calories_per_100g", "protein_per_100g", "carbs_per_100g", "fat_per_100g", "fiber_per_100g")
    list_filter = ("user",)
    search_fields = ("name",)


class MealFoodInline(admin.TabularInline):
    model = MealFood
    extra = 0


@admin.register(Meal)
class MealAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "date", "time")
    list_filter = ("user", "date")
    date_hierarchy = "date"
    inlines = [MealFoodInline]


@admin.register(MealFood)
class MealFoodAdmin(admin.ModelAdmin):
    list_display = ("id", "meal", "food", "weight_grams")
    list_filter = ("meal__user",)
    list_select_related = ("meal", "food")


@admin.register(FeelingType)
class FeelingTypeAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "user")
    list_filter = ("user",)
    search_fields = ("name",)


@admin.register(FeelingEntry)
class FeelingEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "type", "date", "time", "intensity")
    list_filter = ("user", "type", "date")
    date_hierarchy = "date"
    list_select_related = ("type",)


@admin.register(StoolEntry)
class StoolEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "date", "time", "bristol", "urgency", "floats", "fatty")
    list_filter = ("user", "date", "bristol", "floats", "fatty")
    date_hierarchy = "date"


@admin.register(PillType)
class PillTypeAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "user")
    list_filter = ("user",)
    search_fields = ("name",)


@admin.register(PillIntake)
class PillIntakeAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "pill", "date", "time", "dose")
    list_filter = ("user", "pill", "date")
    date_hierarchy = "date"
    list_select_related = ("pill",)
