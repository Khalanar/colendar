import json
import re
from datetime import datetime, date, timedelta
from typing import Optional
import random


from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpRequest, HttpResponse, JsonResponse, HttpResponseNotAllowed
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from django.conf import settings
import time
import logging

from .models import (
    Event, EventItem,
    FoodItem, Meal, MealFood, UserFood,
    FeelingType, FeelingEntry,
    StoolEntry, PillType, PillIntake,
    UserIntegration, UserPreferences,
)
logger = logging.getLogger(__name__)


def get_random_color():
    """Generate a random color in hex format"""
    colors = [
        '#3B82F6', '#EF4444', '#10B981', '#F59E0B', '#8B5CF6',
        '#06B6D4', '#F97316', '#84CC16', '#EC4899', '#6366F1',
        '#14B8A6', '#F43F5E', '#EAB308', '#A855F7', '#0EA5E9'
    ]
    return random.choice(colors)


def create_sample_data_for_user(user):
    """Create sample events and items for a new user"""
    # Check if user already has events
    if Event.objects.filter(user=user).exists():
        return None

    # Sample event titles
    event_titles = [
        "Work Meetings",
        "Personal Tasks",
        "Health & Fitness",
        "Learning & Study",
        "Social Events",
        "Home Projects"
    ]

    # Sample item titles
    item_titles = [
        "Team standup",
        "Project review",
        "Gym workout",
        "Read documentation",
        "Call with client",
        "Code review",
        "Lunch with team",
        "Weekly planning",
        "Exercise routine",
        "Study session"
    ]

    # Sample descriptions
    descriptions = [
        "Important team discussion",
        "Review project progress",
        "Daily fitness routine",
        "Learning new technology",
        "Client consultation",
        "Code quality check",
        "Team building activity",
        "Plan next week's tasks",
        "Physical activity",
        "Educational content review"
    ]

    # Create 2 random events
    selected_events = random.sample(event_titles, 2)

    today = date.today()
    tomorrow = today + timedelta(days=1)

    # Get a random day this week (not today or tomorrow)
    days_this_week = []
    for i in range(7):
        day = today + timedelta(days=i)
        if day != today and day != tomorrow:
            days_this_week.append(day)
    other_day_this_week = random.choice(days_this_week)

    # Event 1: Items today and tomorrow
    event1 = Event.objects.create(
        title=selected_events[0],
        color=get_random_color(),
        user=user
    )

    # Create items for event 1 (today and tomorrow)
    for day in [today, tomorrow]:
        num_items = random.randint(1, 2)  # 1-2 items per day
        for _ in range(num_items):
            item_title = random.choice(item_titles)
            description = random.choice(descriptions)

            # Random time between 9 AM and 5 PM
            hour = random.randint(9, 17)
            minute = random.choice([0, 15, 30, 45])
            time_str = f"{hour:02d}:{minute:02d}"

            EventItem.objects.create(
                event=event1,
                title=item_title,
                time=time_str,
                description=description,
                notes="Sample item - feel free to edit or delete!",
                date=day
            )

    # Event 2: Items tomorrow and another day this week
    event2 = Event.objects.create(
        title=selected_events[1],
        color=get_random_color(),
        user=user
    )

    # Create items for event 2 (tomorrow and another day this week)
    for day in [tomorrow, other_day_this_week]:
        num_items = random.randint(1, 2)  # 1-2 items per day
        for _ in range(num_items):
            item_title = random.choice(item_titles)
            description = random.choice(descriptions)

            # Random time between 9 AM and 5 PM
            hour = random.randint(9, 17)
            minute = random.choice([0, 15, 30, 45])
            time_str = f"{hour:02d}:{minute:02d}"

            EventItem.objects.create(
                event=event2,
                title=item_title,
                time=time_str,
                description=description,
                notes="Sample item - feel free to edit or delete!",
                date=day
            )

    # Return the created event IDs for preselection
    return [event1.id, event2.id]


@login_required
def index(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        return redirect('account_login')

    # Create sample data for new users and get preselected event IDs
    preselected_event_ids = create_sample_data_for_user(request.user)

    context = {
        'timestamp': int(time.time()),  # Cache busting for JavaScript
        'preselected_event_ids': preselected_event_ids,
        'debug': settings.DEBUG
    }
    return render(request, "core/index.html", context)


@login_required
def log_index(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        return redirect('account_login')
    context = {
        'timestamp': int(time.time()),
        'debug': settings.DEBUG,
    }
    return render(request, "core/log.html", context)


@login_required
def log_export_page(request: HttpRequest) -> HttpResponse:
    """Export page that shows JSON data in a textarea with copy button"""
    return render(request, "core/log_export.html")


@login_required
def log_import_page(request: HttpRequest) -> HttpResponse:
    """Import page with textarea and import button"""
    return render(request, "core/log_import.html")


@login_required
def meal_track_page(request: HttpRequest) -> HttpResponse:
    """Mobile meal tracking page"""
    return render(request, "core/meal_track.html")


@login_required
def poop_track_page(request: HttpRequest) -> HttpResponse:
    """Mobile poop tracking page"""
    return render(request, "core/poop_track.html")


@login_required
def settings_view(request):
    if not request.user.is_authenticated:
        return redirect('account_login')

    # Ensure integration row exists for status display
    integ, _ = UserIntegration.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        # Handle settings updates
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        openai_api_key = request.POST.get('openai_api_key')
        nutritionix_app_id = request.POST.get('nutritionix_app_id')
        nutritionix_api_key = request.POST.get('nutritionix_api_key')
        parser_provider = request.POST.get('parser_provider')

        # Clear any existing messages
        from django.contrib.messages import get_messages
        list(get_messages(request))

        if username and username != request.user.username:
            if User.objects.filter(username=username).exclude(id=request.user.id).exists():
                messages.error(request, 'Username already taken')
            else:
                request.user.username = username
                request.user.save()
                messages.success(request, 'Username updated successfully')

        if email and email != request.user.email:
            if User.objects.filter(email=email).exclude(id=request.user.id).exists():
                messages.error(request, 'Email already taken')
            else:
                request.user.email = email
                request.user.save()
                messages.success(request, 'Email updated successfully')

        if first_name != request.user.first_name:
            request.user.first_name = first_name or ''
            request.user.save()
            messages.success(request, 'First name updated successfully')

        if last_name != request.user.last_name:
            request.user.last_name = last_name or ''
            request.user.save()
            messages.success(request, 'Last name updated successfully')

        # Save AI settings (separate submit or combined)
        if openai_api_key is not None:
            key = (openai_api_key or '').strip()
            integ.openai_api_key = key
            integ.save(update_fields=["openai_api_key", "updated_at"])
            messages.success(request, 'OpenAI API key saved' if key else 'OpenAI API key cleared')
        if nutritionix_app_id is not None or nutritionix_api_key is not None:
            integ.nutritionix_app_id = (nutritionix_app_id or '').strip()
            integ.nutritionix_api_key = (nutritionix_api_key or '').strip()
            integ.save(update_fields=["nutritionix_app_id","nutritionix_api_key","updated_at"])
            messages.success(request, 'Nutritionix credentials saved')
        if parser_provider:
            integ.parser_provider = parser_provider if parser_provider in ("openai","nutritionix") else "openai"
            integ.save(update_fields=["parser_provider","updated_at"])

        # Handle target macros saving
        if request.POST.get('save_targets'):
            target_calories = request.POST.get('target_calories')
            target_carbs = request.POST.get('target_carbs')
            target_fat = request.POST.get('target_fat')
            target_protein = request.POST.get('target_protein')
            target_fiber = request.POST.get('target_fiber')

            # Get or create user preferences
            prefs, created = UserPreferences.objects.get_or_create(user=request.user)

            # Update target values
            if target_calories:
                prefs.target_calories = int(target_calories)
            if target_carbs:
                prefs.target_carbs = int(target_carbs)
            if target_fat:
                prefs.target_fat = int(target_fat)
            if target_protein:
                prefs.target_protein = int(target_protein)
            if target_fiber:
                prefs.target_fiber = int(target_fiber)

            prefs.save()
            messages.success(request, 'Target macros saved successfully')

        # Redirect to prevent form resubmission
        return redirect('settings')

    # Get user preferences for target macros
    try:
        prefs = UserPreferences.objects.get(user=request.user)
    except UserPreferences.DoesNotExist:
        prefs = None

    return render(request, "core/settings.html", {
        'has_openai_key': bool(integ.openai_api_key),
        'has_nutritionix': bool(integ.nutritionix_app_id and integ.nutritionix_api_key),
        'parser_provider': integ.parser_provider,
        'nutritionix_app_id': integ.nutritionix_app_id,
        'user_prefs': prefs,
    })


@login_required
def event_detail_page(request, event_id):
    """Display a detailed view of an event with all its items"""
    event = get_object_or_404(Event, id=event_id, user=request.user)
    items = EventItem.objects.filter(event=event).order_by('date', 'time')

    context = {
        'event': event,
        'items': items,
    }
    return render(request, "core/event_detail.html", context)


def _json(request: HttpRequest) -> dict:
    if request.body:
        try:
            return json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def default_macros_for(name: str) -> dict:
    """Return default per-100g macros for common foods when creating on the fly.
    Values are approximate and can be refined later.
    """
    key_raw = (name or '').strip().lower()
    key = key_raw
    # naive singularization
    if key.endswith('es') and len(key) > 3:
        key = key[:-2]
    elif key.endswith('s') and len(key) > 2:
        key = key[:-1]
    defaults = {
        'cabbage':      dict(calories_per_100g=25, protein_per_100g=1.3, carbs_per_100g=6, fat_per_100g=0.1, fiber_per_100g=2.5),
        'rice':         dict(calories_per_100g=130, protein_per_100g=2.7, carbs_per_100g=28, fat_per_100g=0.3, fiber_per_100g=0.4),
        'chicken':      dict(calories_per_100g=165, protein_per_100g=31, carbs_per_100g=0, fat_per_100g=3.6, fiber_per_100g=0),
        'egg':          dict(calories_per_100g=155, protein_per_100g=13, carbs_per_100g=1.1, fat_per_100g=11, fiber_per_100g=0),
        'avocado':      dict(calories_per_100g=160, protein_per_100g=2, carbs_per_100g=9, fat_per_100g=15, fiber_per_100g=7),
        'ham':          dict(calories_per_100g=145, protein_per_100g=20, carbs_per_100g=1.5, fat_per_100g=6, fiber_per_100g=0),
        'kiwi':         dict(calories_per_100g=61, protein_per_100g=1.1, carbs_per_100g=15, fat_per_100g=0.5, fiber_per_100g=3),
        'oatmeal':      dict(calories_per_100g=68, protein_per_100g=2.4, carbs_per_100g=12, fat_per_100g=1.4, fiber_per_100g=1.7),
        'milk':         dict(calories_per_100g=42, protein_per_100g=3.4, carbs_per_100g=5, fat_per_100g=1, fiber_per_100g=0),
        'apple':        dict(calories_per_100g=52, protein_per_100g=0.3, carbs_per_100g=14, fat_per_100g=0.2, fiber_per_100g=2.4),
        'banana':       dict(calories_per_100g=89, protein_per_100g=1.1, carbs_per_100g=23, fat_per_100g=0.3, fiber_per_100g=2.6),
        'broccoli':     dict(calories_per_100g=34, protein_per_100g=2.8, carbs_per_100g=7, fat_per_100g=0.4, fiber_per_100g=2.6),
        'salmon':       dict(calories_per_100g=208, protein_per_100g=20, carbs_per_100g=0, fat_per_100g=13, fiber_per_100g=0),
    }
    return defaults.get(key, defaults.get(key_raw, dict(calories_per_100g=0, protein_per_100g=0, carbs_per_100g=0, fat_per_100g=0, fiber_per_100g=0)))


def food_defaults(name: str) -> dict:
    """Return per-100g macros and typical unit grams for known foods.
    unit_grams is used when only quantity is provided (e.g., 3 eggs).
    """
    key_raw = (name or '').strip().lower()
    key = key_raw
    if key.endswith('es') and len(key) > 3:
        key = key[:-2]
    elif key.endswith('s') and len(key) > 2:
        key = key[:-1]
    per100 = default_macros_for(key)
    unit_grams_map = {
        'egg': 50,
        'avocado': 150,
        'kiwi': 75,
        'banana': 120,
        'apple': 150,
        'ham': 30,  # per slice
    }
    return { **per100, 'unit_grams': unit_grams_map.get(key) }


@login_required
@csrf_exempt
def events_api(request, event_id=None):
    if request.method == 'GET':
        if event_id:
            event = get_object_or_404(Event, id=event_id, user=request.user)
            return JsonResponse(event.to_dict())
        else:
            events = Event.objects.filter(user=request.user)
            return JsonResponse([event.to_dict() for event in events], safe=False)
    elif request.method == 'POST':
        data = json.loads(request.body)
        event = Event.objects.create(
            title=data['title'],
            color=data['color'],
            user=request.user
        )
        return JsonResponse(event.to_dict(), status=201)
    elif request.method == 'PUT':
        data = json.loads(request.body)
        event = Event.objects.get(id=data['id'], user=request.user)
        event.title = data['title']
        event.color = data['color']
        event.save()
        return JsonResponse(event.to_dict())
    elif request.method == 'DELETE':
        if event_id:
            # Delete specific event
            event = get_object_or_404(Event, id=event_id, user=request.user)
            event.delete()
            return JsonResponse({}, status=204)
        else:
            # Delete event from request body (for backward compatibility)
            data = json.loads(request.body)
            event = Event.objects.get(id=data['id'], user=request.user)
            event.delete()
            return JsonResponse({}, status=204)

# @login_required
def event_detail(request: HttpRequest, event_id: int):
    ev = get_object_or_404(Event, id=event_id, user=request.user)
    if request.method == "PATCH":
        data = _json(request)
        if "title" in data and data["title"] is not None:
            ev.title = data["title"]
        if "color" in data and data["color"] is not None:
            ev.color = data["color"]
        ev.save()
        return JsonResponse(ev.to_dict(include_items=False))
    if request.method == "DELETE":
        ev.delete()
        return HttpResponse(status=204)
    return HttpResponseNotAllowed(["PATCH", "DELETE"])


@login_required
@csrf_exempt
def items_api(request):
    if request.method == 'GET':
        event_id = request.GET.get('event_id')
        date_str = request.GET.get('date')

        if event_id:
            items = EventItem.objects.filter(event_id=event_id, event__user=request.user)
        elif date_str:
            items = EventItem.objects.filter(date=date_str, event__user=request.user)
        else:
            items = EventItem.objects.filter(event__user=request.user)

        return JsonResponse([item.to_dict() for item in items], safe=False)
    elif request.method == 'POST':
        data = json.loads(request.body)
        event = Event.objects.get(id=data['event_id'], user=request.user)
        item = EventItem.objects.create(
            event=event,
            title=data['title'],
            time=data.get('time', ''),
            description=data.get('description', ''),
            notes=data.get('notes', ''),
            date=datetime.strptime(data['date'], '%Y-%m-%d').date()
        )
        return JsonResponse(item.to_dict(), status=201)
    elif request.method == 'PUT':
        data = json.loads(request.body)
        item = EventItem.objects.get(id=data['id'], event__user=request.user)
        item.title = data['title']
        item.time = data.get('time', '')
        item.description = data.get('description', '')
        item.notes = data.get('notes', '')
        item.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        item.save()
        return JsonResponse(item.to_dict())
    elif request.method == 'DELETE':
        data = json.loads(request.body)
        item = EventItem.objects.get(id=data['id'], event__user=request.user)
        item.delete()
        return JsonResponse({}, status=204)


@login_required
@csrf_exempt
def items_collection(request: HttpRequest):
    if request.method == "GET":
        event_id: Optional[str] = request.GET.get("event_id")
        date: Optional[str] = request.GET.get("date")
        qs = EventItem.objects.filter(event__user=request.user)
        if event_id:
            qs = qs.filter(event_id=event_id)
        if date:
            qs = qs.filter(date=date)
        items = [it.to_dict() for it in qs]
        return JsonResponse(items, safe=False)
    if request.method == "POST":
        data = _json(request)
        try:
            parsed_date = datetime.strptime(data.get("date"), "%Y-%m-%d").date()
        except Exception:
            return JsonResponse({"detail": "Invalid date format, expected YYYY-MM-DD"}, status=422)
        try:
            ev = Event.objects.get(id=data.get("event_id"), user=request.user)
        except Event.DoesNotExist:
            return JsonResponse({"detail": "Parent event not found"}, status=404)
        item = EventItem.objects.create(
            event=ev,
            date=parsed_date,
            title=data.get("title") or "",
            time=data.get("time"),
            notes=data.get("notes"),
        )
        return JsonResponse(item.to_dict(), status=201)
    return HttpResponseNotAllowed(["GET", "POST"])


@login_required
@csrf_exempt
def item_detail(request: HttpRequest, item_id: int):
    item = get_object_or_404(EventItem, id=item_id, event__user=request.user)
    if request.method == "PATCH":
        data = _json(request)
        for field in ("title", "time", "notes"):
            if field in data:
                setattr(item, field, data[field])

        # Handle date field separately since it needs parsing
        if "date" in data:
            try:
                parsed_date = datetime.strptime(data["date"], "%Y-%m-%d").date()
                item.date = parsed_date
            except Exception:
                return JsonResponse({"detail": "Invalid date format, expected YYYY-MM-DD"}, status=422)

        item.save()
        return JsonResponse(item.to_dict())
    if request.method == "DELETE":
        item.delete()
        return HttpResponse(status=204)
    return HttpResponseNotAllowed(["PATCH", "DELETE"])


# ===== Logging APIs =====

@login_required
@csrf_exempt
def meals_collection(request: HttpRequest):
    if request.method == 'GET':
        date_str = request.GET.get('date')
        qs = Meal.objects.filter(user=request.user)
        if date_str:
            qs = qs.filter(date=date_str)
        data = [m.to_dict() for m in qs.order_by('date', 'time', 'id')]
        return JsonResponse(data, safe=False)
    if request.method == 'POST':
        data = _json(request)
        logger.info("meals_collection POST %s", data)
        try:
            meal = Meal.objects.create(
                user=request.user,
                date=datetime.strptime(data.get('date'), '%Y-%m-%d').date(),
                time=datetime.strptime(data.get('time'), '%H:%M').time() if data.get('time') else None,
                original_text=data.get('original_text', '') or '',
                notes=data.get('notes') or '',
            )
        except Exception:
            return JsonResponse({'detail': 'Invalid date/time'}, status=422)

        # Optional foods array
        for fd in data.get('foods', []) or []:
            name = (fd.get('food_name') or fd.get('name') or '').strip()
            if not name:
                continue
            food, _ = UserFood.objects.get_or_create(user=request.user, name=name, defaults=default_macros_for(name))
            mf = MealFood.objects.create(
                meal=meal,
                food=food,
                weight_grams=fd.get('weight_grams'),
                notes=fd.get('notes') or '',
                amount_text=fd.get('amount_text') or '',
                calories=fd.get('calories'),
                protein=fd.get('protein'),
                carbs=fd.get('carbs'),
                fat=fd.get('fat'),
                fiber=fd.get('fiber'),
            )
            # If macros missing but we have per-100g and weight_grams, compute and persist per item
            if (mf.calories is None and ((mf.weight_grams is not None and mf.weight_grams > 0) or (mf.amount_text and food_defaults(name).get('unit_grams'))) and
                any([(mf.food.calories_per_100g or 0), (mf.food.protein_per_100g or 0), (mf.food.carbs_per_100g or 0), (mf.food.fat_per_100g or 0), (mf.food.fiber_per_100g or 0)])):
                if mf.weight_grams is not None and mf.weight_grams > 0:
                    w = mf.weight_grams
                else:
                    unit = food_defaults(name).get('unit_grams') or 0
                    qty = 1
                    try:
                        qty = int(mf.amount_text) if mf.amount_text else 1
                    except Exception:
                        qty = 1
                    w = unit * qty
                mf.calories = (mf.food.calories_per_100g or 0.0) * w / 100.0
                mf.protein = (mf.food.protein_per_100g or 0.0) * w / 100.0
                mf.carbs = (mf.food.carbs_per_100g or 0.0) * w / 100.0
                mf.fat = (mf.food.fat_per_100g or 0.0) * w / 100.0
                mf.fiber = (mf.food.fiber_per_100g or 0.0) * w / 100.0
                mf.save(update_fields=["calories","protein","carbs","fat","fiber"])

        logger.info("meal created id=%s totals=%s", meal.id, meal.total_macros())
        return JsonResponse(meal.to_dict(), status=201)
    return HttpResponseNotAllowed(['GET', 'POST'])


@login_required
@csrf_exempt
def meal_detail(request: HttpRequest, meal_id: int):
    meal = get_object_or_404(Meal, id=meal_id, user=request.user)
    if request.method == 'PATCH':
        data = _json(request)
        if 'date' in data and data['date']:
            try:
                meal.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
            except Exception:
                return JsonResponse({'detail': 'Invalid date'}, status=422)
        if 'time' in data:
            meal.time = datetime.strptime(data['time'], '%H:%M').time() if data['time'] else None
        if 'original_text' in data:
            meal.original_text = data.get('original_text') or ''
        if 'notes' in data:
            meal.notes = data.get('notes') or ''
        meal.save()
        # Optionally replace foods
        if 'foods' in data:
            meal.foods.all().delete()
            for fd in data.get('foods') or []:
                name = (fd.get('food_name') or fd.get('name') or '').strip()
                if not name:
                    continue
                food, _ = UserFood.objects.get_or_create(user=request.user, name=name, defaults=default_macros_for(name))
                MealFood.objects.create(
                    meal=meal,
                    food=food,
                    weight_grams=fd.get('weight_grams'),
                    notes=fd.get('notes') or '',
                    amount_text=fd.get('amount_text') or '',
                    calories=fd.get('calories'),
                    protein=fd.get('protein'),
                    carbs=fd.get('carbs'),
                    fat=fd.get('fat'),
                    fiber=fd.get('fiber'),
                )
        return JsonResponse(meal.to_dict())
    if request.method == 'DELETE':
        meal.delete()
        return HttpResponse(status=204)
    return HttpResponseNotAllowed(['PATCH', 'DELETE'])


@login_required
@csrf_exempt
def feelings_collection(request: HttpRequest):
    if request.method == 'GET':
        date_str = request.GET.get('date')
        qs = FeelingEntry.objects.filter(user=request.user)
        if date_str:
            qs = qs.filter(date=date_str)
        data = [f.to_dict() for f in qs.select_related('type').order_by('date', 'time', 'id')]
        return JsonResponse(data, safe=False)
    if request.method == 'POST':
        data = _json(request)
        name = (data.get('type_name') or data.get('name') or '').strip()
        if not name:
            return JsonResponse({'detail': 'type_name required'}, status=422)
        ft, _ = FeelingType.objects.get_or_create(user=request.user, name=name)
        try:
            entry = FeelingEntry.objects.create(
                user=request.user,
                type=ft,
                date=datetime.strptime(data.get('date'), '%Y-%m-%d').date(),
                time=datetime.strptime(data.get('time'), '%H:%M').time() if data.get('time') else None,
                intensity=int(data.get('intensity') or 0),
                notes=data.get('notes') or '',
            )
        except Exception:
            return JsonResponse({'detail': 'Invalid payload'}, status=422)
        return JsonResponse(entry.to_dict(), status=201)
    return HttpResponseNotAllowed(['GET', 'POST'])


@login_required
@csrf_exempt
def feeling_detail(request: HttpRequest, feeling_id: int):
    entry = get_object_or_404(FeelingEntry, id=feeling_id, user=request.user)
    if request.method == 'PATCH':
        data = _json(request)
        if 'type_name' in data and data['type_name']:
            ft, _ = FeelingType.objects.get_or_create(user=request.user, name=data['type_name'].strip())
            entry.type = ft
        if 'date' in data and data['date']:
            try:
                entry.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
            except Exception:
                return JsonResponse({'detail': 'Invalid date'}, status=422)
        if 'time' in data:
            entry.time = datetime.strptime(data['time'], '%H:%M').time() if data['time'] else None
        if 'intensity' in data:
            entry.intensity = int(data.get('intensity') or 0)
        if 'notes' in data:
            entry.notes = data.get('notes') or ''
        entry.save()
        return JsonResponse(entry.to_dict())
    if request.method == 'DELETE':
        entry.delete()
        return HttpResponse(status=204)
    return HttpResponseNotAllowed(['PATCH', 'DELETE'])


@login_required
@csrf_exempt
def feelings_bulk_delete(request: HttpRequest):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    data = _json(request)
    q = FeelingEntry.objects.filter(user=request.user)
    # Optional filters
    type_name = (data.get('type_name') or data.get('name') or '').strip()
    date_str = (data.get('date') or '').strip()
    from_date = (data.get('from') or '').strip()
    to_date = (data.get('to') or '').strip()
    if type_name:
        q = q.filter(type__name__iexact=type_name)
    if date_str:
        q = q.filter(date=date_str)
    if from_date:
        q = q.filter(date__gte=from_date)
    if to_date:
        q = q.filter(date__lte=to_date)
    n = q.count()
    q.delete()
    return JsonResponse({'deleted': n})


@login_required
@csrf_exempt
def stools_collection(request: HttpRequest):
    if request.method == 'GET':
        date_str = request.GET.get('date')
        qs = StoolEntry.objects.filter(user=request.user)
        if date_str:
            qs = qs.filter(date=date_str)
        data = [s.to_dict() for s in qs.order_by('date', 'time', 'id')]
        return JsonResponse(data, safe=False)
    if request.method == 'POST':
        data = _json(request)
        try:
            qty = int(data.get('quantity') or 1)
            if qty < 1: qty = 1
            if qty > 5: qty = 5
            urg = data.get('urgency')
            urg_val = int(urg) if urg is not None else None
            if urg_val is not None:
                urg_val = max(1, min(5, urg_val))
            entry = StoolEntry.objects.create(
                user=request.user,
                date=datetime.strptime(data.get('date'), '%Y-%m-%d').date(),
                time=datetime.strptime(data.get('time'), '%H:%M').time() if data.get('time') else None,
                bristol=int(data.get('bristol') or 4),
                quantity=qty,
                urgency=urg_val,
                floats=bool(data.get('floats')),
                fatty=bool(data.get('fatty')),
                soft_tail=bool(data.get('soft_tail')),
                smell=(int(data.get('smell')) if data.get('smell') is not None and str(data.get('smell')).strip()!='' else None),
                notes=data.get('notes') or '',
            )
        except Exception:
            return JsonResponse({'detail': 'Invalid payload'}, status=422)
        return JsonResponse(entry.to_dict(), status=201)
    return HttpResponseNotAllowed(['GET', 'POST'])


@login_required
@csrf_exempt
def stool_detail(request: HttpRequest, stool_id: int):
    entry = get_object_or_404(StoolEntry, id=stool_id, user=request.user)
    if request.method == 'PATCH':
        data = _json(request)
        if 'date' in data and data['date']:
            try:
                entry.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
            except Exception:
                return JsonResponse({'detail': 'Invalid date'}, status=422)
        if 'time' in data:
            entry.time = datetime.strptime(data['time'], '%H:%M').time() if data['time'] else None
        if 'bristol' in data:
            entry.bristol = int(data.get('bristol') or 4)
        if 'quantity' in data:
            try:
                q = int(data.get('quantity') or 1)
            except Exception:
                q = 1
            entry.quantity = max(1, min(5, q))
        if 'urgency' in data:
            try:
                u = int(data.get('urgency')) if data.get('urgency') is not None else None
            except Exception:
                u = None
            if u is not None:
                u = max(1, min(5, u))
            entry.urgency = u
        if 'floats' in data:
            entry.floats = bool(data.get('floats'))
        if 'fatty' in data:
            entry.fatty = bool(data.get('fatty'))
        if 'soft_tail' in data:
            entry.soft_tail = bool(data.get('soft_tail'))
        if 'smell' in data:
            try:
                sm = int(data.get('smell')) if data.get('smell') is not None and str(data.get('smell')).strip()!='' else None
            except Exception:
                sm = None
            if sm is not None:
                sm = max(1, min(5, sm))
            entry.smell = sm
        if 'notes' in data:
            entry.notes = data.get('notes') or ''
        entry.save()
        return JsonResponse(entry.to_dict())
    if request.method == 'DELETE':
        entry.delete()
        return HttpResponse(status=204)
    return HttpResponseNotAllowed(['PATCH', 'DELETE'])


@login_required
@csrf_exempt
def pills_collection(request: HttpRequest):
    if request.method == 'GET':
        date_str = request.GET.get('date')
        qs = PillIntake.objects.filter(user=request.user)
        if date_str:
            qs = qs.filter(date=date_str)
        data = [p.to_dict() for p in qs.select_related('pill').order_by('date', 'time', 'id')]
        return JsonResponse(data, safe=False)
    if request.method == 'POST':
        data = _json(request)
        pill_name = (data.get('pill_name') or data.get('name') or '').strip()
        if not pill_name:
            return JsonResponse({'detail': 'pill_name required'}, status=422)
        pt, _ = PillType.objects.get_or_create(user=request.user, name=pill_name)
        try:
            intake = PillIntake.objects.create(
                user=request.user,
                pill=pt,
                date=datetime.strptime(data.get('date'), '%Y-%m-%d').date(),
                time=datetime.strptime(data.get('time'), '%H:%M').time() if data.get('time') else None,
                dose=data.get('dose') or '',
                notes=data.get('notes') or '',
            )
        except Exception:
            return JsonResponse({'detail': 'Invalid payload'}, status=422)
        return JsonResponse(intake.to_dict(), status=201)
    return HttpResponseNotAllowed(['GET', 'POST'])


@login_required
@csrf_exempt
def pill_detail(request: HttpRequest, intake_id: int):
    intake = get_object_or_404(PillIntake, id=intake_id, user=request.user)
    if request.method == 'PATCH':
        data = _json(request)
        if 'pill_name' in data and data['pill_name']:
            pt, _ = PillType.objects.get_or_create(user=request.user, name=data['pill_name'].strip())
            intake.pill = pt
        if 'date' in data and data['date']:
            try:
                intake.date = datetime.strptime(data['date'], '%Y-%m-%d').date()
            except Exception:
                return JsonResponse({'detail': 'Invalid date'}, status=422)
        if 'time' in data:
            intake.time = datetime.strptime(data['time'], '%H:%M').time() if data['time'] else None
        if 'dose' in data:
            intake.dose = data.get('dose') or ''
        if 'notes' in data:
            intake.notes = data.get('notes') or ''
        intake.save()
        return JsonResponse(intake.to_dict())
    if request.method == 'DELETE':
        intake.delete()
        return HttpResponse(status=204)
    return HttpResponseNotAllowed(['PATCH', 'DELETE'])


@login_required
def log_summary(request: HttpRequest):
    date_str = request.GET.get('date')
    if not date_str:
        return JsonResponse({'detail': 'date required YYYY-MM-DD'}, status=422)
    # Aggregate meals
    meals = Meal.objects.filter(user=request.user, date=date_str).prefetch_related('foods__food')
    totals = {"calories": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0, "fiber": 0.0}
    meals_payload = []
    for m in meals:
        tm = m.total_macros()
        for k in totals:
            totals[k] += tm[k]
        meals_payload.append(m.to_dict())
    totals = {k: round(v, 2) for k, v in totals.items()}

    feelings = [f.to_dict() for f in FeelingEntry.objects.filter(user=request.user, date=date_str).select_related('type')]
    stools = [s.to_dict() for s in StoolEntry.objects.filter(user=request.user, date=date_str)]
    pills = [p.to_dict() for p in PillIntake.objects.filter(user=request.user, date=date_str).select_related('pill')]

    return JsonResponse({
        'date': date_str,
        'totals': totals,
        'meals': meals_payload,
        'feelings': feelings,
        'stools': stools,
        'pills': pills,
    })


@login_required
def insights_page(request: HttpRequest) -> HttpResponse:
    return render(request, "core/insights.html")


@login_required
def insights_v2_page(request: HttpRequest) -> HttpResponse:
    return render(request, "core/insights_v2.html")

@login_required
def insights_v3_page(request: HttpRequest) -> HttpResponse:
    return render(request, "core/insights_v3.html")

@login_required
def insights_v3_api(request: HttpRequest) -> HttpResponse:
    from_date = request.GET.get('from', '')
    to_date = request.GET.get('to', '')
    min_meals = int(request.GET.get('min_meals', 1))

    if not from_date or not to_date:
        return JsonResponse({'error': 'from and to dates required'}, status=400)

    try:
        from_dt = datetime.strptime(from_date, '%Y-%m-%d').date()
        to_dt = datetime.strptime(to_date, '%Y-%m-%d').date()
    except ValueError:
        return JsonResponse({'error': 'Invalid date format'}, status=400)

    # Get meals and stools in date range
    meals_qs = Meal.objects.filter(date__gte=from_dt, date__lte=to_dt).prefetch_related('foods__food')
    stools_qs = StoolEntry.objects.filter(date__gte=from_dt, date__lte=to_dt)

    def is_good_stool(bristol, urgency, fatty, soft_tail):
        # Good: Bristol 3-4, low urgency, not fatty (soft tail is OK for Bristol 4)
        if bristol == 4:
            return (urgency is None or urgency <= 2) and not fatty
        elif bristol == 3:
            return (urgency is None or urgency <= 2) and not fatty and not soft_tail
        return False

    def is_bad_stool(bristol, urgency, fatty, soft_tail):
        # Bad: fatty, Bristol 6+, high urgency, Bristol 5 with soft tail, or Bristol 3 with soft tail
        if fatty:
            return True
        if bristol >= 6:
            return True
        if urgency and urgency >= 4:
            return True
        if bristol == 5 and soft_tail:
            return True
        if bristol == 3 and soft_tail:
            return True
        return False

    # Count total meals and stools
    total_meals = meals_qs.count()
    total_stools = stools_qs.count()
    good_stools = sum(1 for s in stools_qs if is_good_stool(s.bristol, s.urgency, getattr(s, 'fatty', False), getattr(s, 'soft_tail', False)))
    bad_stools = sum(1 for s in stools_qs if is_bad_stool(s.bristol, s.urgency, getattr(s, 'fatty', False), getattr(s, 'soft_tail', False)))

    # Food effects: count stools 0-24h after each meal
    from collections import defaultdict
    food_counts = defaultdict(lambda: {'good': 0, 'bad': 0, 'meals': set(), 'counted_stools': set()})
    meal_stool_pairs = []

    # First, count unique meals for each food
    for meal in meals_qs:
        foods = [mf.food.name.strip().lower() for mf in meal.foods.all()]
        for food_name in foods:
            food_counts[food_name]['meals'].add(meal.id)

    # Then count stools exactly like the detail view does
    for meal in meals_qs:
        meal_dt = datetime.combine(meal.date, meal.time or datetime.min.time())
        foods = [mf.food.name.strip().lower() for mf in meal.foods.all()]

        # Find stools 0-24h after this meal
        for stool in stools_qs:
            stool_dt = datetime.combine(stool.date, stool.time or datetime.min.time())
            hours_diff = (stool_dt - meal_dt).total_seconds() / 3600

            if 0 <= hours_diff < 24:
                is_good = is_good_stool(stool.bristol, stool.urgency, getattr(stool, 'fatty', False), getattr(stool, 'soft_tail', False))
                is_bad = is_bad_stool(stool.bristol, stool.urgency, getattr(stool, 'fatty', False), getattr(stool, 'soft_tail', False))

                # Record meal-stool pair with macro data using new calculation system
                meal_macros = {
                    'calories': sum(mf.get_calculated_macros()['calories'] for mf in meal.foods.all()),
                    'carbs': sum(mf.get_calculated_macros()['carbs'] for mf in meal.foods.all()),
                    'fat': sum(mf.get_calculated_macros()['fat'] for mf in meal.foods.all()),
                    'protein': sum(mf.get_calculated_macros()['protein'] for mf in meal.foods.all()),
                    'fiber': sum(mf.get_calculated_macros()['fiber'] for mf in meal.foods.all())
                }

                meal_stool_pairs.append({
                    'meal': {
                        'date': meal.date.isoformat(),
                        'time': meal.time.isoformat() if meal.time else None,
                        'foods': foods,
                        'macros': meal_macros
                    },
                    'stool': {
                        'date': stool.date.isoformat(),
                        'time': stool.time.isoformat() if stool.time else None,
                        'bristol': stool.bristol,
                        'urgency': stool.urgency,
                        'fatty': getattr(stool, 'fatty', False),
                        'soft_tail': getattr(stool, 'soft_tail', False),
                        'smell': getattr(stool, 'smell', None)
                    }
                })

                # Only count this stool once per food (same logic as detail view)
                for food_name in foods:
                    if stool.id not in food_counts[food_name]['counted_stools']:
                        food_counts[food_name]['counted_stools'].add(stool.id)
                        if is_good:
                            food_counts[food_name]['good'] += 1
                        if is_bad:
                            food_counts[food_name]['bad'] += 1

    # Convert to list and filter by min_meals
    food_effects = []
    for food_name, counts in food_counts.items():
        meal_count = len(counts['meals'])
        if meal_count >= min_meals:
            total_stools_for_food = counts['good'] + counts['bad']
            food_effects.append({
                'name': food_name,
                'total_stools': total_stools_for_food,
                'good_stools': counts['good'],
                'bad_stools': counts['bad'],
                'meals': meal_count
            })

    # Sort by total stools (most impactful first)
    food_effects.sort(key=lambda x: x['total_stools'], reverse=True)

    # Food effects 6h: count stools 0-6h after each meal
    food_counts_6h = defaultdict(lambda: {'good': 0, 'bad': 0, 'meals': set(), 'counted_stools': set()})

    # First, count unique meals for each food
    for meal in meals_qs:
        foods = [mf.food.name.strip().lower() for mf in meal.foods.all()]
        for food_name in foods:
            food_counts_6h[food_name]['meals'].add(meal.id)

    # Then count stools exactly like the detail view does
    for meal in meals_qs:
        meal_dt = datetime.combine(meal.date, meal.time or datetime.min.time())
        foods = [mf.food.name.strip().lower() for mf in meal.foods.all()]

        # Find stools 0-6h after this meal
        for stool in stools_qs:
            stool_dt = datetime.combine(stool.date, stool.time or datetime.min.time())
            hours_diff = (stool_dt - meal_dt).total_seconds() / 3600

            if 0 <= hours_diff < 6:
                is_good = is_good_stool(stool.bristol, stool.urgency, getattr(stool, 'fatty', False), getattr(stool, 'soft_tail', False))
                is_bad = is_bad_stool(stool.bristol, stool.urgency, getattr(stool, 'fatty', False), getattr(stool, 'soft_tail', False))

                # Only count this stool once per food (same logic as detail view)
                for food_name in foods:
                    if stool.id not in food_counts_6h[food_name]['counted_stools']:
                        food_counts_6h[food_name]['counted_stools'].add(stool.id)
                        if is_good:
                            food_counts_6h[food_name]['good'] += 1
                        if is_bad:
                            food_counts_6h[food_name]['bad'] += 1

    # Convert 6h to list and filter by min_meals
    food_effects_6h = []
    for food_name, counts in food_counts_6h.items():
        meal_count = len(counts['meals'])
        if meal_count >= min_meals:
            total_stools_for_food = counts['good'] + counts['bad']
            food_effects_6h.append({
                'name': food_name,
                'total_stools': total_stools_for_food,
                'good_stools': counts['good'],
                'bad_stools': counts['bad'],
                'meals': meal_count
            })

    # Sort by total stools (most impactful first)
    food_effects_6h.sort(key=lambda x: x['total_stools'], reverse=True)

    # Food effects 48h: count stools that match the detail view logic
    food_counts_48h = defaultdict(lambda: {'good': 0, 'bad': 0, 'meals': set(), 'counted_stools': set()})

    # First, count unique meals for each food
    for meal in meals_qs:
        foods = [mf.food.name.strip().lower() for mf in meal.foods.all()]
        for food_name in foods:
            food_counts_48h[food_name]['meals'].add(meal.id)

    # Then count stools exactly like the detail view does - only count each stool once per food
    for meal in meals_qs:
        meal_dt = datetime.combine(meal.date, meal.time or datetime.min.time())
        foods = [mf.food.name.strip().lower() for mf in meal.foods.all()]

        for stool in stools_qs:
            stool_dt = datetime.combine(stool.date, stool.time or datetime.min.time())
            hours_diff = (stool_dt - meal_dt).total_seconds() / 3600

            if 0 <= hours_diff < 48:
                is_good = is_good_stool(stool.bristol, stool.urgency, getattr(stool, 'fatty', False), getattr(stool, 'soft_tail', False))
                is_bad = is_bad_stool(stool.bristol, stool.urgency, getattr(stool, 'fatty', False), getattr(stool, 'soft_tail', False))

                # Only count this stool once per food (same logic as detail view)
                for food_name in foods:
                    if stool.id not in food_counts_48h[food_name]['counted_stools']:
                        food_counts_48h[food_name]['counted_stools'].add(stool.id)
                        if is_good:
                            food_counts_48h[food_name]['good'] += 1
                        if is_bad:
                            food_counts_48h[food_name]['bad'] += 1

    # Convert 48h to list and filter by min_meals
    food_effects_48h = []
    for food_name, counts in food_counts_48h.items():
        meal_count = len(counts['meals'])
        if meal_count >= min_meals:
            total_stools_for_food = counts['good'] + counts['bad']
            food_effects_48h.append({
                'name': food_name,
                'total_stools': total_stools_for_food,
                'good_stools': counts['good'],
                'bad_stools': counts['bad'],
                'meals': meal_count
            })

    # Sort by total stools (most impactful first)
    food_effects_48h.sort(key=lambda x: x['total_stools'], reverse=True)

    # Add all meals and stools separately for comprehensive chart display
    all_meals = []
    for meal in meals_qs:
        meal_macros = {
            'calories': sum(mf.get_calculated_macros()['calories'] for mf in meal.foods.all()),
            'carbs': sum(mf.get_calculated_macros()['carbs'] for mf in meal.foods.all()),
            'fat': sum(mf.get_calculated_macros()['fat'] for mf in meal.foods.all()),
            'protein': sum(mf.get_calculated_macros()['protein'] for mf in meal.foods.all()),
            'fiber': sum(mf.get_calculated_macros()['fiber'] for mf in meal.foods.all())
        }
        all_meals.append({
            'date': meal.date.isoformat(),
            'time': meal.time.isoformat() if meal.time else None,
            'foods': [mf.food.name.strip().lower() for mf in meal.foods.all()],
            'macros': meal_macros
        })

    all_stools = []
    for stool in stools_qs:
        all_stools.append({
            'date': stool.date.isoformat(),
            'time': stool.time.isoformat() if stool.time else None,
            'bristol': stool.bristol,
            'urgency': stool.urgency,
            'fatty': getattr(stool, 'fatty', False),
            'soft_tail': getattr(stool, 'soft_tail', False),
            'smell': getattr(stool, 'smell', None)
        })

    return JsonResponse({
        'total_meals': total_meals,
        'total_stools': total_stools,
        'good_stools': good_stools,
        'bad_stools': bad_stools,
        'food_effects': food_effects,
        'food_effects_6h': food_effects_6h,
        'food_effects_48h': food_effects_48h,
        'meal_stool_pairs': meal_stool_pairs,
        'all_meals': all_meals,
        'all_stools': all_stools
    })


@login_required
def insights_api(request: HttpRequest) -> HttpResponse:
    """Compute insights across multiple views:
    - Day-level food exposure deltas (legacy)
    - Windowed (0–6h, 6–12h, 12–24h, 24–48h) food effects after meals
    - Macro threshold effects (low vs high, by median) in 0–24h window
    - Fat source effects (plant vs animal dominant fat) in 0–24h window
    - Daily macro slopes (legacy)

    Returns a superset of the previous payload for backward compatibility.
    """
    from_date = request.GET.get('from')
    to_date = request.GET.get('to')
    outcome_param = (request.GET.get('outcome') or '').strip()
    feeling_name = None
    if outcome_param.lower().startswith('feeling:'):
        feeling_name = outcome_param.split(':', 1)[1].strip()
    # Default to [yesterday, today] when not provided
    if not from_date and not to_date:
        today = date.today()
        yesterday = today - timedelta(days=1)
        from_date = yesterday.isoformat()
        to_date = today.isoformat()
    meals_qs = Meal.objects.filter(user=request.user)
    feelings_qs = FeelingEntry.objects.filter(user=request.user)
    stools_qs = StoolEntry.objects.filter(user=request.user)
    if feeling_name:
        feelings_qs = feelings_qs.filter(type__name__iexact=feeling_name)
    if from_date:
        meals_qs = meals_qs.filter(date__gte=from_date)
        feelings_qs = feelings_qs.filter(date__gte=from_date)
        stools_qs = stools_qs.filter(date__gte=from_date)
    if to_date:
        meals_qs = meals_qs.filter(date__lte=to_date)
        feelings_qs = feelings_qs.filter(date__lte=to_date)
        stools_qs = stools_qs.filter(date__lte=to_date)

    # Build day-indexed outcomes
    from collections import defaultdict
    # Helpers to classify good/bad stool consistently across daily and windowed logic
    def is_bad_stool(entry: StoolEntry) -> bool:
        # Treat fatty or soft-tail stools as bad; consider bristol 5 with urgency >=3 as bad; 6-7 or urgency >=4 always bad
        if getattr(entry, 'fatty', False) or getattr(entry, 'soft_tail', False):
            return True
        if entry.bristol >= 6:
            return True
        urg = entry.urgency or 0
        if urg >= 4:
            return True
        if entry.bristol == 5 and urg >= 3:
            return True
        return False

    def is_good_stool(entry: StoolEntry) -> bool:
        # Good: bristol 3-4, low urgency, not fatty
        return (entry.bristol in [3, 4]) and ((entry.urgency is None) or (entry.urgency <= 2)) and (not entry.fatty)
    feelings_by_day = defaultdict(list)
    for f in feelings_qs:
        feelings_by_day[f.date.isoformat()].append(f.intensity)
    # Precompute daily mean intensity for feelings
    day_mean_intensity = {}
    for d, vals in feelings_by_day.items():
        if vals:
            day_mean_intensity[d] = sum(vals)/len(vals)
    # Generic outcome containers used downstream, populated from stools or feelings depending on outcome
    stool_bad_by_day = defaultdict(list)
    stool_good_by_day = defaultdict(list)
    if feeling_name:
        # Map feeling intensity (0-5) to bad/good in [0,1]
        for f in feelings_qs:
            d = f.date.isoformat()
            val_bad = max(0.0, min(1.0, (f.intensity or 0) / 5.0))
            val_good = 1.0 - val_bad
            stool_bad_by_day[d].append(val_bad)
            stool_good_by_day[d].append(val_good)
    else:
        for s in stools_qs:
            stool_bad_by_day[s.date.isoformat()].append(1 if is_bad_stool(s) else 0)
            stool_good_by_day[s.date.isoformat()].append(1 if is_good_stool(s) else 0)

    # Exposure per day (food names)
    exposure_by_day = defaultdict(set)
    macro_by_day = defaultdict(lambda: {'calories':0,'carbs':0,'fat':0,'protein':0,'fiber':0})
    for m in meals_qs.prefetch_related('foods__food'):
        day = m.date.isoformat()
        for mf in m.foods.all():
            exposure_by_day[day].add((mf.food.name or '').strip().lower())
            calculated = mf.get_calculated_macros()
            macro_by_day[day]['calories'] += calculated['calories']
            macro_by_day[day]['carbs'] += calculated['carbs']
            macro_by_day[day]['fat'] += calculated['fat']
            macro_by_day[day]['protein'] += calculated['protein']
            macro_by_day[day]['fiber'] += calculated['fiber']

    # Compute deltas per top exposures (simple mean difference)
    def avg(lst):
        return sum(lst)/len(lst) if lst else 0
    food_scores = []
    food_scores_good = []
    daily_food_effects = []
    all_days = set(list(feelings_by_day.keys()) + list(stool_bad_by_day.keys()) + list(exposure_by_day.keys()))
    # Sorted day list used across daily summaries (feelings and stools)
    all_days_sorted = sorted(list(all_days))
    food_counts = defaultdict(int)
    for day in all_days:
        for name in exposure_by_day.get(day, set()):
            food_counts[name] += 1
    top_foods = sorted(food_counts.items(), key=lambda x: x[1], reverse=True)[:15]
    # NOTE: Day-level effects should respect causality. We base them on combined 0–72h meal outcomes per day (computed later),
    # not raw same-day stool lists. We'll compute placeholders now and fill after combined_stats is built.
    pending_daily_names = [name for name, _ in top_foods]
    food_scores.sort(key=lambda x: (abs(x['delta_stool'])+abs(x['delta_feel'])), reverse=True)
    food_scores_good.sort(key=lambda x: x['delta_good'], reverse=True)

    # Macro simple slopes (per 500 kcal, 25g carb/fat/protein, 10g fiber)
    import math
    macro_effects = []
    macro_effects_good = []
    def slope(key, per):
        xs, ys = [], []
        for day in all_days:
            xs.append(macro_by_day.get(day, {}).get(key, 0))
            ys.append(avg(stool_bad_by_day.get(day, [])))
        if len(xs) < 2 or (max(xs)-min(xs) <= 0): return None
        meanx = sum(xs)/len(xs); meany = sum(ys)/len(ys)
        num = sum((x-meanx)*(y-meany) for x,y in zip(xs,ys))
        den = sum((x-meanx)**2 for x in xs) or 1
        b = num/den
        return {'label': key, 'odds': 1+ b*per, 'per': per}
    for k, per in [('calories', 1/500), ('carbs', 1/25), ('fat', 1/25), ('protein', 1/25), ('fiber', 1/10)]:
        eff = slope(k, per)
        if eff: macro_effects.append(eff)
    # Good stool slope analog
    def slope_good(key, per):
        xs, ys = [], []
        for day in all_days:
            xs.append(macro_by_day.get(day, {}).get(key, 0))
            ys.append(avg(stool_good_by_day.get(day, [])))
        if len(xs) < 2 or (max(xs)-min(xs) <= 0): return None
        meanx = sum(xs)/len(xs); meany = sum(ys)/len(ys)
        num = sum((x-meanx)*(y-meany) for x,y in zip(xs,ys))
        den = sum((x-meanx)**2 for x in xs) or 1
        b = num/den
        return {'label': key, 'odds': 1+ b*per, 'per': per}
    for k, per in [('calories', 1/500), ('carbs', 1/25), ('fat', 1/25), ('protein', 1/25), ('fiber', 1/10)]:
        effg = slope_good(k, per)
        if effg: macro_effects_good.append(effg)

    # ========= Windowed meal -> stool/feeling analysis =========
    def dt_from(d: date, t) -> datetime:
        # Default missing times to noon to avoid biasing early/late windows
        if t is None:
            return datetime.combine(d, datetime.min.time()) + timedelta(hours=12)
        return datetime.combine(d, t)

    # Prepare meals list with timestamps (sorted) and stool outcomes with nearest-prior meal attribution
    meals_list = []
    for m in meals_qs.prefetch_related('foods__food'):
        m_dt = dt_from(m.date, m.time)
        meals_list.append({'obj': m, 'dt': m_dt})
    meals_list.sort(key=lambda x: x['dt'])
    meal_dts = [m['dt'] for m in meals_list]

    # Prepare outcome records (stools or feelings) with timestamps and prev_meal_idx
    stool_records = []
    if feeling_name:
        def feeling_rank(intensity: int) -> int:
            x = max(0, min(5, int(intensity or 0)))
            if x <= 1:
                return 1
            if x <= 2:
                return 2
            if x <= 3:
                return 3
            if x <= 4:
                return 4
            return 5
        for f in feelings_qs:
            dt = dt_from(f.date, f.time)
            prev_idx = None
            for i in range(len(meal_dts)-1, -1, -1):
                if meal_dts[i] <= dt:
                    prev_idx = i
                    break
            val_bad = max(0.0, min(1.0, (f.intensity or 0) / 5.0))
            val_good = 1.0 - val_bad
            stool_records.append({'dt': dt, 'bad': val_bad, 'good': val_good, 'rank': feeling_rank(f.intensity or 0), 'prev_meal_idx': prev_idx})
    else:
        for s in stools_qs:
            dt = dt_from(s.date, s.time)
            prev_idx = None
            for i in range(len(meal_dts)-1, -1, -1):
                if meal_dts[i] <= dt:
                    prev_idx = i
                    break
            stool_records.append({'dt': dt, 'bad': 1 if is_bad_stool(s) else 0, 'good': 1 if is_good_stool(s) else 0, 'prev_meal_idx': prev_idx})

    # Food classification helpers for fat source
    def is_animal_food(name: str) -> bool:
        n = (name or '').lower()
        animal_kw = [
            'beef','pork','lamb','veal','turkey','chicken','duck','egg','salmon','tuna','sardine','anchovy','fish','shrimp','prawn','crab','lobster',
            'ham','bacon','prosciutto','mortadella','sausage','yogurt','cheese','butter','cream','milk','gelatin'
        ]
        return any(k in n for k in animal_kw)
    def is_plant_food(name: str) -> bool:
        n = (name or '').lower()
        plant_kw = [
            'avocado','olive','oil','almond','walnut','cashew','peanut','hazelnut','pistachio','pecan','macadamia','seed','chia','flax','pumpkin','sunflower',
            'coconut','tofu','tempeh','soy','bean','lentil','chickpea','pea','sesame'
        ]
        return any(k in n for k in plant_kw)

    # Precompute meal stats
    windows = [(0,6),(6,12),(12,24),(24,48),(48,72)]
    window_labels = { (0,6): '0-6h', (6,12): '6-12h', (12,24): '12-24h', (24,48): '24-48h', (48,72): '48-72h' }
    meal_stats_by_window = {w: [] for w in windows}
    combined_window = (0,72)
    combined_stats = []

    # Also collect per-meal macros and fat split for threshold and source effects in 0-24h
    per_meal_records_0_24 = []

    # Iterate meals (use prebuilt sorted list)
    for idx, mwrap in enumerate(meals_list):
        m = mwrap['obj']
        m_dt = mwrap['dt']
        # Meal macros using new calculation system
        m_totals = {'calories':0.0,'carbs':0.0,'fat':0.0,'protein':0.0,'fiber':0.0}
        foods_in_meal = []
        plant_fat, animal_fat = 0.0, 0.0
        for mf in m.foods.all():
            name = (mf.food.name or '').strip()
            foods_in_meal.append(name.lower())
            # Use new calculation system
            calculated = mf.get_calculated_macros()
            c = calculated['calories']
            p = calculated['protein']
            cb = calculated['carbs']
            f = calculated['fat']
            fi = calculated['fiber']
            m_totals['calories'] += c
            m_totals['carbs'] += cb
            m_totals['fat'] += f
            m_totals['protein'] += p
            m_totals['fiber'] += fi
            # fat source attribution by food
            if f > 0:
                if is_animal_food(name):
                    animal_fat += f
                elif is_plant_food(name):
                    plant_fat += f
        fat_source = 'none'
        if (plant_fat + animal_fat) > 0:
            if plant_fat > animal_fat:
                fat_source = 'plant'
            elif animal_fat > plant_fat:
                fat_source = 'animal'
            else:
                fat_source = 'mixed'

        # For each window compute outcome averages
        for w in windows:
            lo, hi = w
            bad_vals, good_vals = [], []
            for rec in stool_records:
                delta_h = (rec['dt'] - m_dt).total_seconds() / 3600.0
                if delta_h >= lo and delta_h < hi:
                    bad_vals.append(rec['bad'])
                    good_vals.append(rec['good'])
            bad_rate = avg(bad_vals) if bad_vals else None
            good_rate = avg(good_vals) if good_vals else None
            meal_stats_by_window[w].append({
                'foods': set(foods_in_meal),
                'bad_rate': bad_rate,
                'good_rate': good_rate,
                'macros': m_totals,
                'fat_source': fat_source,
                'day': m.date.isoformat(),
            })

        # Combined 0-48h
        lo, hi = combined_window
        bad_vals_c, good_vals_c = [], []
        for rec in stool_records:
            delta_h = (rec['dt'] - m_dt).total_seconds() / 3600.0
            if delta_h >= lo and delta_h < hi:
                bad_vals_c.append(rec['bad'])
                good_vals_c.append(rec['good'])
        combined_stats.append({
            'foods': set(foods_in_meal),
            'bad_rate': avg(bad_vals_c) if bad_vals_c else None,
            'good_rate': avg(good_vals_c) if good_vals_c else None,
            'macros': m_totals,
            'fat_source': fat_source,
            'day': m.date.isoformat(),
        })

        # Record for 0-24h threshold analysis
        lo, hi = (0,24)
        bad_vals, good_vals = [], []
        for rec in stool_records:
            delta_h = (rec['dt'] - m_dt).total_seconds() / 3600.0
            if delta_h >= lo and delta_h < hi:
                bad_vals.append(rec['bad'])
                good_vals.append(rec['good'])
        bad_rate = avg(bad_vals) if bad_vals else None
        good_rate = avg(good_vals) if good_vals else None
        per_meal_records_0_24.append({
            'foods': set(foods_in_meal),
            'bad_rate': bad_rate,
            'good_rate': good_rate,
            'macros': m_totals,
            'fat_source': fat_source,
        })

    # 0–24h after-meal bad/good counts per food (for stool outcome only)
    food_counts_0_24 = {}
    if not feeling_name:
        from collections import defaultdict as _dd
        counts = _dd(lambda: {'good': 0, 'bad': 0, 'meals_with_stools': 0})
        for mwrap in meals_list:
            m = mwrap['obj']; m_dt = mwrap['dt']
            foods = [ (mf.food.name or '').strip().lower() for mf in m.foods.all() ]
            # collect stools 0-24h after meal
            after_bad, after_good = 0, 0
            for s in stools_qs:
                s_dt = dt_from(s.date, s.time)
                dh = (s_dt - m_dt).total_seconds()/3600.0
                if dh >= 0 and dh < 24:
                    after_bad += 1 if is_bad_stool(s) else 0
                    after_good += 1 if is_good_stool(s) else 0
            if after_bad==0 and after_good==0:
                continue
            for name in foods:
                counts[name]['bad'] += after_bad
                counts[name]['good'] += after_good
                counts[name]['meals_with_stools'] += 1
        food_counts_0_24 = [ {'label': k, **v} for k,v in counts.items() ]
        food_counts_0_24.sort(key=lambda x: (x['bad'], x['good']), reverse=True)

    # Aggregate windowed food effects
    windowed_food_effects = []
    windowed_feeling_rank_effects = []  # deprecated, kept for readability (not returned)
    for w in windows:
        stats = meal_stats_by_window[w]
        # Build food set and exposure counts
        food_counts_w = defaultdict(int)
        for s in stats:
            for nm in s['foods']:
                food_counts_w[nm] += 1
        top_foods_w = sorted(food_counts_w.items(), key=lambda x: x[1], reverse=True)[:15]

        rows = []
        for name, _cnt in top_foods_w:
            with_meals = [s for s in stats if name in s['foods']]
            if not with_meals:
                continue
            deltas_bad = []
            deltas_good = []
            for s in with_meals:
                without_all = [t for t in stats if (name not in t['foods'] and t.get('day') != s.get('day'))]
                with_val_bad = (s['bad_rate'] if s['bad_rate'] is not None else 0.0)
                base_bad_vals = [(t['bad_rate'] if t['bad_rate'] is not None else 0.0) for t in without_all]
                base_bad = avg(base_bad_vals) if base_bad_vals else 0.0
                d_bad_raw = with_val_bad - base_bad
                deltas_bad.append(d_bad_raw if d_bad_raw > 0 else 0)

                with_val_good = (s['good_rate'] if s['good_rate'] is not None else 0.0)
                base_good_vals = [(t['good_rate'] if t['good_rate'] is not None else 0.0) for t in without_all]
                base_good = avg(base_good_vals) if base_good_vals else 0.0
                d_good_raw = with_val_good - base_good
                deltas_good.append(d_good_raw if d_good_raw > 0 else 0)
            if deltas_bad:
                rows.append({'label': name, 'delta_bad': avg(deltas_bad), 'delta_good': avg(deltas_good), 'n': len(deltas_bad)})
        # sort by absolute delta_bad then delta_good
        rows.sort(key=lambda x: (abs(x['delta_bad']), abs(x['delta_good'])), reverse=True)
        windowed_food_effects.append({
            'window': window_labels[w],
            'foods': rows[:10],
        })

        # Feelings: compute 5-rank deltas per food
        if feeling_name:
            rows_rank = []
            for name, _cnt in top_foods_w:
                with_meals = [s for s in stats if name in s['foods']]
                if not with_meals:
                    continue
                deltas_rank = []
                for rk in [1,2,3,4,5]:
                    with_vals = []
                    base_vals = []
                    for s in with_meals:
                        # collect feelings in this window relative to the meal by scanning stool_records
                        lo, hi = w
                        m_day = s.get('day')
                        # find the original meal datetime again by matching day; approximate using same-day meals index
                        # Fallback: use distribution from per-meal averages we already put into bad/good via stool_records
                        # Instead, reconstruct from stool_records and meal_dts using day match
                        pass
                    # The above approach is heavy; instead approximate using per-meal aggregated rank probabilities computed below
                # We'll fill rows_rank after we compute per-meal rank probabilities within the main loop below
            # rows_rank filled later
            pass

    # Combined effects
    def summarize_food_effects(stats_list):
        food_counts_w = defaultdict(int)
        for s in stats_list:
            for nm in s['foods']:
                food_counts_w[nm] += 1
        top_foods_w = sorted(food_counts_w.items(), key=lambda x: x[1], reverse=True)[:15]
        rows_comb = []
        for name, _cnt in top_foods_w:
            with_meals = [s for s in stats_list if name in s['foods']]
            if not with_meals:
                continue
            deltas_bad = []
            deltas_good = []
            for s in with_meals:
                without_all = [t for t in stats_list if (name not in t['foods'] and t.get('day') != s.get('day'))]
                with_val_bad = (s['bad_rate'] if s['bad_rate'] is not None else 0.0)
                base_bad_vals = [(t['bad_rate'] if t['bad_rate'] is not None else 0.0) for t in without_all]
                base_bad = avg(base_bad_vals) if base_bad_vals else 0.0
                d_bad_raw = with_val_bad - base_bad
                deltas_bad.append(d_bad_raw if d_bad_raw > 0 else 0)

                with_val_good = (s['good_rate'] if s['good_rate'] is not None else 0.0)
                base_good_vals = [(t['good_rate'] if t['good_rate'] is not None else 0.0) for t in without_all]
                base_good = avg(base_good_vals) if base_good_vals else 0.0
                d_good_raw = with_val_good - base_good
                deltas_good.append(d_good_raw if d_good_raw > 0 else 0)
            if deltas_bad:
                rows_comb.append({'label': name, 'delta_bad': avg(deltas_bad), 'delta_good': avg(deltas_good), 'n': len(deltas_bad)})
        rows_comb.sort(key=lambda x: (abs(x['delta_bad']), abs(x['delta_good'])), reverse=True)
        return rows_comb[:10]

    combined_food_effects = summarize_food_effects(combined_stats)

    # If feelings: compute per-meal rank probabilities in the loops above, then compute windowed and combined MEAN-RANK effects
    feeling_mean_effects_windowed = []
    feeling_mean_effects_combined = []
    feeling_mean_effects_daily = []
    feeling_daily_series = []
    feeling_mean_intensity_daily = []
    if feeling_name:
        # Rebuild per-window stats including rank probabilities from stool_records (which carry ranks for feelings)
        window_rank_stats = {w: [] for w in windows}
        combined_rank_stats = []
        for idx, mwrap in enumerate(meals_list):
            m = mwrap['obj']
            m_dt = mwrap['dt']
            foods_in_meal = []
            for mf in m.foods.all():
                foods_in_meal.append((mf.food.name or '').strip().lower())
            foods_in_meal = set(foods_in_meal)
            # windowed
            for w in windows:
                lo, hi = w
                ranks = []
                for rec in stool_records:
                    delta_h = (rec['dt'] - m_dt).total_seconds() / 3600.0
                    if delta_h >= lo and delta_h < hi and rec.get('rank'):
                        ranks.append(rec['rank'])
                if ranks:
                    probs = [0,0,0,0,0]
                    n = len(ranks)
                    for rkv in ranks:
                        if 1 <= rkv <= 5:
                            probs[rkv-1] += 1
                    probs = [p/n for p in probs]
                else:
                    probs = None
                window_rank_stats[w].append({'foods': foods_in_meal, 'rank_probs': probs, 'day': m.date.isoformat()})
            # combined 0-72h
            lo, hi = (0,72)
            ranks_c = []
            for rec in stool_records:
                delta_h = (rec['dt'] - m_dt).total_seconds() / 3600.0
                if delta_h >= lo and delta_h < hi and rec.get('rank'):
                    ranks_c.append(rec['rank'])
            if ranks_c:
                probs_c = [0,0,0,0,0]
                n = len(ranks_c)
                for rkv in ranks_c:
                    if 1 <= rkv <= 5:
                        probs_c[rkv-1] += 1
                probs_c = [p/n for p in probs_c]
            else:
                probs_c = None
            combined_rank_stats.append({'foods': foods_in_meal, 'rank_probs': probs_c, 'day': m.date.isoformat()})

        # Aggregate per window (mean rank delta)
        for w in windows:
            stats = window_rank_stats[w]
            food_counts_w = defaultdict(int)
            for s in stats:
                for nm in s['foods']:
                    food_counts_w[nm] += 1
            top_foods_w = sorted(food_counts_w.items(), key=lambda x: x[1], reverse=True)[:15]
            rows = []
            for name, _cnt in top_foods_w:
                with_meals = [s for s in stats if name in s['foods'] and s['rank_probs'] is not None]
                without_all = [t for t in stats if (name not in t['foods'] and t['rank_probs'] is not None)]
                if not with_meals or not without_all:
                    continue
                base_probs = [sum(t['rank_probs'][i] for t in without_all)/len(without_all) for i in range(5)]
                with_probs = [sum(s['rank_probs'][i] for s in with_meals)/len(with_meals) for i in range(5)]
                mean_base = sum((i+1)*base_probs[i] for i in range(5))
                mean_with = sum((i+1)*with_probs[i] for i in range(5))
                rows.append({'label': name, 'delta_mean_rank': (mean_with - mean_base), 'n': len(with_meals)})
            rows.sort(key=lambda x: abs(x['delta_mean_rank']), reverse=True)
            feeling_mean_effects_windowed.append({'window': window_labels[w], 'foods': rows[:10]})

        # Combined 0-72 (mean rank delta)
        rows_comb = []
        food_counts_c = defaultdict(int)
        for s in combined_rank_stats:
            for nm in s['foods']:
                food_counts_c[nm] += 1
        top_foods_c = sorted(food_counts_c.items(), key=lambda x: x[1], reverse=True)[:15]
        for name, _cnt in top_foods_c:
            with_meals = [s for s in combined_rank_stats if name in s['foods'] and s['rank_probs'] is not None]
            without_all = [t for t in combined_rank_stats if (name not in t['foods'] and t['rank_probs'] is not None)]
            if not with_meals or not without_all:
                continue
            base_probs = [sum(t['rank_probs'][i] for t in without_all)/len(without_all) for i in range(5)]
            with_probs = [sum(s['rank_probs'][i] for s in with_meals)/len(with_meals) for i in range(5)]
            mean_base = sum((i+1)*base_probs[i] for i in range(5))
            mean_with = sum((i+1)*with_probs[i] for i in range(5))
            rows_comb.append({'label': name, 'delta_mean_rank': (mean_with - mean_base), 'n': len(with_meals)})
        rows_comb.sort(key=lambda x: abs(x['delta_mean_rank']), reverse=True)
        feeling_mean_effects_combined = rows_comb[:10]

        # Daily: average intensity per day -> rank; compare exposure
        day_rank = {}
        for d, vals in feelings_by_day.items():
            if not vals:
                continue
            avg_int = sum(vals)/len(vals)
            x = max(0, min(5, int(round(avg_int))))
            if x <= 1:
                r = 1
            elif x <= 2:
                r = 2
            elif x <= 3:
                r = 3
            elif x <= 4:
                r = 4
            else:
                r = 5
            day_rank[d] = r
        rows_daily = []
    for name in pending_daily_names:
        with_days = [d for d in all_days_sorted if name in exposure_by_day.get(d, set()) and d in day_rank]
        without_days = [d for d in all_days_sorted if name not in exposure_by_day.get(d, set()) and d in day_rank]
        if not with_days or not without_days:
            continue
        # mean ranks
        mean_with = sum(day_rank[d] for d in with_days) / len(with_days)
        mean_without = sum(day_rank[d] for d in without_days) / len(without_days)
        rows_daily.append({'label': name, 'delta_mean_rank': (mean_with - mean_without), 'n': len(with_days)})
    rows_daily.sort(key=lambda x: abs(x['delta_mean_rank']), reverse=True)
    feeling_mean_effects_daily = rows_daily[:15]

    # Daily series for UI when there are few/no meals
    for d in sorted(feelings_by_day.keys()):
        vals = feelings_by_day.get(d, [])
        if not vals:
            continue
        feeling_daily_series.append({'date': d, 'mean': sum(vals)/len(vals), 'n': len(vals)})

        # Day-level single metric: Δ mean intensity by food exposure
        rows_int = []
        for name in pending_daily_names:
            with_days = [d for d in all_days_sorted if name in exposure_by_day.get(d, set()) and d in day_mean_intensity]
            without_days = [d for d in all_days_sorted if name not in exposure_by_day.get(d, set()) and d in day_mean_intensity]
            if not with_days or not without_days:
                continue
            mean_with = sum(day_mean_intensity[d] for d in with_days) / len(with_days)
            mean_without = sum(day_mean_intensity[d] for d in without_days) / len(without_days)
            rows_int.append({'label': name, 'delta_mean_intensity': (mean_with - mean_without), 'n': len(with_days)})
        rows_int.sort(key=lambda x: abs(x['delta_mean_intensity']), reverse=True)
        feeling_mean_intensity_daily = rows_int[:15]

        # High-fatigue rates
        def high_flag(v):
            try:
                return 1 if float(v) >= 4 else 0
            except Exception:
                return 0
        # Logged-days rate: only days with any feeling logged
        logged_days = sorted(list(day_mean_intensity.keys()))
        all_days_list = sorted(list(all_days_sorted))
        rows_rate_logged = []
        rows_rate_alldays = []
        for name in pending_daily_names:
            with_logged = [d for d in logged_days if name in exposure_by_day.get(d, set())]
            without_logged = [d for d in logged_days if name not in exposure_by_day.get(d, set())]
            if with_logged and without_logged:
                p_with = sum(high_flag(day_mean_intensity[d]) for d in with_logged) / len(with_logged)
                p_without = sum(high_flag(day_mean_intensity[d]) for d in without_logged) / len(without_logged)
                rows_rate_logged.append({'label': name, 'delta_high_rate': p_with - p_without, 'p_with': p_with, 'p_without': p_without, 'n_with': len(with_logged), 'n_without': len(without_logged)})
            # All-days rate: treat missing as not high (0)
            with_all = [d for d in all_days_list if name in exposure_by_day.get(d, set())]
            without_all = [d for d in all_days_list if name not in exposure_by_day.get(d, set())]
            if with_all and without_all:
                p_with_all = sum(high_flag(day_mean_intensity.get(d)) for d in with_all) / len(with_all)
                p_without_all = sum(high_flag(day_mean_intensity.get(d)) for d in without_all) / len(without_all)
                rows_rate_alldays.append({'label': name, 'delta_high_rate': p_with_all - p_without_all, 'p_with': p_with_all, 'p_without': p_without_all, 'n_with': len(with_all), 'n_without': len(without_all)})
        rows_rate_logged.sort(key=lambda x: abs(x['delta_high_rate']), reverse=True)
        rows_rate_alldays.sort(key=lambda x: abs(x['delta_high_rate']), reverse=True)

        # Simple, decisive metric: per-food Δ mean intensity across days (exposed vs not)
        feeling_food_effects_simple = []
        for name in pending_daily_names:
            with_days = [d for d in all_days_sorted if name in exposure_by_day.get(d, set()) and d in day_mean_intensity]
            without_days = [d for d in all_days_sorted if name not in exposure_by_day.get(d, set()) and d in day_mean_intensity]
            if not with_days or not without_days:
                continue
            mean_with = sum(day_mean_intensity[d] for d in with_days) / len(with_days)
            mean_without = sum(day_mean_intensity[d] for d in without_days) / len(without_days)
            feeling_food_effects_simple.append({
                'label': name,
                'delta_mean': mean_with - mean_without,
                'mean_with': mean_with,
                'mean_without': mean_without,
                'n_with': len(with_days),
                'n_without': len(without_days),
            })
        feeling_food_effects_simple.sort(key=lambda x: abs(x['delta_mean']), reverse=True)
        feeling_food_effects_simple = feeling_food_effects_simple[:15]

    # Daily food effects using proper time-windowed approach (0-24h after meal)
    daily_food_effects = []
    if not feeling_name:  # Only for stool outcomes
        from collections import defaultdict as _dd
        daily_counts = _dd(lambda: {'bad': 0, 'good': 0, 'meals': 0})

        for mwrap in meals_list:
            m = mwrap['obj']; m_dt = mwrap['dt']
            foods = [ (mf.food.name or '').strip().lower() for mf in m.foods.all() ]

            # Count stools 0-24h after this meal
            after_bad, after_good = 0, 0
            for s in stools_qs:
                s_dt = dt_from(s.date, s.time)
                dh = (s_dt - m_dt).total_seconds()/3600.0
                if dh >= 0 and dh < 24:
                    after_bad += 1 if is_bad_stool(s) else 0
                    after_good += 1 if is_good_stool(s) else 0

            # Count ALL meals, even if no stools after them
            for name in foods:
                daily_counts[name]['bad'] += after_bad
                daily_counts[name]['good'] += after_good
                daily_counts[name]['meals'] += 1

        # Convert to daily_food_effects format
        for name, counts in daily_counts.items():
            total_stools = counts['bad'] + counts['good']
            if total_stools > 0:
                bad_rate = counts['bad'] / total_stools
                good_rate = counts['good'] / total_stools
                daily_food_effects.append({
                    'label': name,
                    'delta_bad': bad_rate,
                    'delta_good': good_rate,
                    'delta_feel': 0,
                    'n': counts['meals']
                })

        daily_food_effects.sort(key=lambda x: (x['delta_bad'], x['delta_good']), reverse=True)

    # Macro threshold effects (0-24h): split by median of per-meal macros
    def median(values: list[float]) -> float:
        if not values:
            return 0.0
        vs = sorted(values)
        n = len(vs)
        mid = n//2
        if n % 2 == 1:
            return vs[mid]
        return (vs[mid-1] + vs[mid]) / 2.0

    recs_valid = [r for r in per_meal_records_0_24 if r['bad_rate'] is not None]
    macro_threshold_effects = []
    macro_medians = {}
    for key in ['calories','carbs','fat','protein','fiber']:
        xs = [r['macros'][key] for r in recs_valid]
        if len(xs) < 4:
            continue
        med = median(xs)
        macro_medians[key] = med
        low = [r for r in recs_valid if r['macros'][key] <= med]
        high = [r for r in recs_valid if r['macros'][key] > med]
        if not low or not high:
            continue
        p_low = avg([r['bad_rate'] for r in low])
        p_high = avg([r['bad_rate'] for r in high])
        # odds ratio (add small epsilon for stability)
        eps = 1e-6
        odds_low = (p_low+eps) / (max(1-p_low, eps))
        odds_high = (p_high+eps) / (max(1-p_high, eps))
        oratio = odds_high / odds_low
        macro_threshold_effects.append({
            'label': key,
            'window': '0-24h',
            'odds_high_vs_low': oratio,
            'risk_diff_high_minus_low': p_high - p_low,
            'median': med,
            'n_low': len(low),
            'n_high': len(high),
        })

    # Fat source effects (0-24h)
    fat_groups = defaultdict(list)
    for r in recs_valid:
        fat_groups[r['fat_source']].append(r['bad_rate'])
    fat_effects = []
    def rate(lst):
        return avg(lst) if lst else None
    plant_rate = rate(fat_groups.get('plant', []))
    animal_rate = rate(fat_groups.get('animal', []))
    if plant_rate is not None:
        fat_effects.append({'source': 'plant', 'bad_rate': plant_rate, 'n': len(fat_groups.get('plant', []))})
    if animal_rate is not None:
        fat_effects.append({'source': 'animal', 'bad_rate': animal_rate, 'n': len(fat_groups.get('animal', []))})
    if rate(fat_groups.get('mixed', [])) is not None:
        fat_effects.append({'source': 'mixed', 'bad_rate': rate(fat_groups.get('mixed', [])), 'n': len(fat_groups.get('mixed', []))})
    if rate(fat_groups.get('none', [])) is not None:
        fat_effects.append({'source': 'none', 'bad_rate': rate(fat_groups.get('none', [])), 'n': len(fat_groups.get('none', []))})
    # Also compute comparative metrics plant vs animal if both present
    plant_vs_animal = None
    if plant_rate is not None and animal_rate is not None:
        eps = 1e-6
        odds_p = (plant_rate+eps) / (max(1-plant_rate, eps))
        odds_a = (animal_rate+eps) / (max(1-animal_rate, eps))
        plant_vs_animal = {
            'window': '0-24h',
            'odds_ratio_animal_vs_plant': odds_a / odds_p,
            'risk_diff_animal_minus_plant': (animal_rate - plant_rate),
        }

    # ===== Elimination effects (>=3 days off) =====
    try:
        # Build continuous day list in range
        def to_date_obj(iso: str) -> date:
            parts = iso.split('-')
            if len(parts) != 3:
                raise ValueError(f"invalid date: {iso}")
            y, m, d = [int(x) for x in parts]
            return date(y, m, d)
        d_from = to_date_obj(from_date)
        d_to = to_date_obj(to_date)
        days_list = []
        cur = d_from
        while cur <= d_to:
            days_list.append(cur)
            cur = cur + timedelta(days=1)

        # Day bad/good rate with default 0 if no stools recorded
        day_bad_rate = {}
        day_good_rate = {}
        for d in days_list:
            iso = d.isoformat()
            vals = stool_bad_by_day.get(iso, [])
            day_bad_rate[iso] = (sum(vals)/len(vals)) if vals else 0.0
            vals_g = stool_good_by_day.get(iso, [])
            day_good_rate[iso] = (sum(vals_g)/len(vals_g)) if vals_g else 0.0

        elimination_effects = []
        threshold_days = 3
        all_food_names = sorted(list(food_counts.keys()))
        for name in all_food_names:
            last_exposed_idx = None
            off3_rates = []
            on_rates = []
            for idx, d in enumerate(days_list):
                iso = d.isoformat()
                exposed_today = name in exposure_by_day.get(iso, set())
                if exposed_today:
                    on_rates.append(day_bad_rate[iso])
                    last_exposed_idx = idx
                else:
                    streak = idx - last_exposed_idx if last_exposed_idx is not None else 9999
                    if streak >= threshold_days:
                        off3_rates.append(day_bad_rate[iso])
            # Good rates parallel
            last_exposed_idx_g = None
            on_rates_g, off3_rates_g = [], []
            for idx, d in enumerate(days_list):
                iso = d.isoformat()
                exposed_today = name in exposure_by_day.get(iso, set())
                if exposed_today:
                    on_rates_g.append(day_good_rate[iso])
                    last_exposed_idx_g = idx
                else:
                    streak = idx - last_exposed_idx_g if last_exposed_idx_g is not None else 9999
                    if streak >= threshold_days:
                        off3_rates_g.append(day_good_rate[iso])
            if on_rates and off3_rates:
                rate_on = sum(on_rates)/len(on_rates)
                rate_off = sum(off3_rates)/len(off3_rates)
                improvement = rate_on - rate_off  # positive => better when off ≥3d
                rate_on_g = (sum(on_rates_g)/len(on_rates_g)) if on_rates_g else None
                rate_off_g = (sum(off3_rates_g)/len(off3_rates_g)) if off3_rates_g else None
                improvement_g = (rate_off_g - rate_on_g) if (rate_on_g is not None and rate_off_g is not None) else None
                elimination_effects.append({
                    'label': name,
                    'improvement_bad': improvement,
                    'rate_on_bad': rate_on,
                    'rate_off_bad': rate_off,
                    'improvement_good': improvement_g,
                    'rate_on_good': rate_on_g,
                    'rate_off_good': rate_off_g,
                    'n_on': len(on_rates),
                    'n_off': len(off3_rates),
                    'threshold_days': threshold_days,
                })
    except Exception as e:
        logger.exception("insights elimination_effects failed: %s", e)
        elimination_effects = []
    if elimination_effects:
        elimination_effects.sort(key=lambda x: (x.get('improvement_bad') or 0), reverse=True)

    # Outcome metadata for UI labels
    if feeling_name:
        fname_disp = feeling_name.capitalize()
        outcome_meta = {
            'kind': f'feeling:{feeling_name}',
            'label_bad': f'Δ mean {fname_disp} (rank)',
            'label_good': f'Δ mean {fname_disp} (rank)',
            'title': f'Insights – {fname_disp}',
        }
        legend = {
            'delta_bad': f"Δ mean rank: E[rank | with food] − E[rank | without] (positive=worse)",
            'delta_good': f"Ranks: 1 (lowest) to 5 (highest)",
            'windows': [window_labels[w] for w in windows],
        }
    else:
        outcome_meta = {
            'kind': 'stool',
            'label_bad': 'Bad stools',
            'label_good': 'Good stools',
            'title': 'Insights – Stool outcomes',
        }
        legend = {
            'delta_bad': 'Δbad/Δgood: with food minus without (same window). Odds: relative change in odds. n: number of exposed meals/windows.',
            'delta_good': 'Δgood: with food minus without (same window)',
            'windows': [window_labels[w] for w in windows],
        }

    return JsonResponse({
        # legacy sections
        'top_food_triggers': food_scores[:10],
        'top_food_good': food_scores_good[:10],
        'daily_food_effects': daily_food_effects[:15],
        'macro_effects': macro_effects,
        'macro_effects_good': macro_effects_good,
        # new sections
        'windowed_food_effects': windowed_food_effects,
        'combined_food_effects': combined_food_effects,
        'macro_threshold_effects': macro_threshold_effects,
        'macro_medians': macro_medians,
        'fat_source_effects': fat_effects,
        'fat_plant_vs_animal': plant_vs_animal,
        'elimination_effects': elimination_effects,
        # legend and metadata for UI
        'legend': legend,
        'outcome_meta': outcome_meta,
        # stool-only simple counts
        'food_poops_counts_0_24h': food_counts_0_24 if not feeling_name else [],
        # feelings-only sections (mean rank deltas)
        'feeling_mean_effects_windowed': feeling_mean_effects_windowed if feeling_name else [],
        'feeling_mean_effects_combined': feeling_mean_effects_combined if feeling_name else [],
        'feeling_mean_effects_daily': feeling_mean_effects_daily if feeling_name else [],
        'feeling_daily_series': feeling_daily_series if feeling_name else [],
        'meals_count': meals_qs.count() if feeling_name else None,
        'feelings_count': feelings_qs.count() if feeling_name else None,
        'feeling_mean_intensity_daily': feeling_mean_intensity_daily if feeling_name else [],
        'feeling_food_effects_simple': feeling_food_effects_simple if feeling_name else [],
        'feeling_high_rate_logged': rows_rate_logged if feeling_name else [],
        'feeling_high_rate_all_days': rows_rate_alldays if feeling_name else [],
    })


@login_required
def insights_v2_api(request: HttpRequest) -> HttpResponse:
    """Simplified insights:
    - Poop goodness based on Bristol (1–7), goodness g = 1 - min(|b-4|,3)/3
    - Food → Poop: Δ mean goodness (same day, next day)
    - Calories → Poop: Pearson r and simple slope with mean Bristol and mean goodness
    - Feelings kept minimal: mean and high-rate for fatigue if requested via outcome=feeling:name
    """
    from_date = request.GET.get('from')
    to_date = request.GET.get('to')
    if not from_date or not to_date:
        today = date.today(); yesterday = today - timedelta(days=1)
        from_date = from_date or yesterday.isoformat()
        to_date = to_date or today.isoformat()

    meals_qs = Meal.objects.filter(user=request.user, date__gte=from_date, date__lte=to_date)
    stools_qs = StoolEntry.objects.filter(user=request.user, date__gte=from_date, date__lte=to_date)

    # Day-level maps
    from collections import defaultdict
    exposure_by_day = defaultdict(set)
    calories_by_day = defaultdict(float)
    for m in meals_qs.prefetch_related('foods__food'):
        day = m.date.isoformat()
        for mf in m.foods.all():
            exposure_by_day[day].add((mf.food.name or '').strip().lower())
            # Use new calculation system for calories
            cal = mf.get_calculated_macros()['calories']
            calories_by_day[day] += cal

    def goodness(b: int) -> float:
        try:
            d = abs(int(b) - 4)
        except Exception:
            return 0.0
        d = min(d, 3)
        return 1.0 - d/3.0

    poop_by_day = defaultdict(list)   # list of bristol
    g_by_day = defaultdict(list)      # list of goodness
    stools_list = []  # for time-aware windows
    def is_bad_stool_entry(entry):
        if getattr(entry, 'fatty', False) or getattr(entry, 'soft_tail', False):
            return True
        if (entry.bristol or 0) >= 6:
            return True
        urg = entry.urgency or 0
        if urg >= 4:
            return True
        if entry.bristol == 5 and urg >= 3:
            return True
        return False
    def is_good_stool_entry(entry):
        return (entry.bristol == 4) and ((entry.urgency is None) or (entry.urgency <= 2)) and (not entry.fatty) and (not entry.soft_tail)
    for s in stools_qs:
        day = s.date.isoformat()
        poop_by_day[day].append(s.bristol)
        g_by_day[day].append(goodness(s.bristol))
        # build timestamp for windows (default noon if missing time)
        if s.time is not None:
            s_dt = datetime.combine(s.date, s.time)
        else:
            s_dt = datetime.combine(s.date, datetime.min.time()) + timedelta(hours=12)
        stools_list.append({'dt': s_dt, 'good': 1 if is_good_stool_entry(s) else 0, 'bad': 1 if is_bad_stool_entry(s) else 0})

    def mean(lst):
        return (sum(lst)/len(lst)) if lst else None

    # compute per-day aggregates
    all_days = sorted(list(set(list(exposure_by_day.keys()) + list(g_by_day.keys()) + list(calories_by_day.keys()))))
    mean_bristol_by_day = {d: mean(poop_by_day.get(d, [])) for d in all_days}
    mean_g_by_day = {d: mean(g_by_day.get(d, [])) for d in all_days}

    # Food → Poop (same day, next day)
    def food_effects(window: str):
        rows = []
        # build exposure set for same/next day
        top_foods = set()
        for d in all_days:
            for nm in exposure_by_day.get(d, set()):
                top_foods.add(nm)
        for name in sorted(top_foods):
            with_days = []
            without_days = []
            for d in all_days:
                dd = d
                if window == 'next':
                    # shift exposure to previous day
                    try:
                        y, m, dd_, = [int(x) for x in d.split('-')]
                        cur = date(y, m, dd_)
                        prev = (cur - timedelta(days=1)).isoformat()
                        exp = name in exposure_by_day.get(prev, set())
                    except Exception:
                        exp = False
                else:
                    exp = name in exposure_by_day.get(d, set())
                mg = mean_g_by_day.get(dd)
                if mg is None:
                    continue
                if exp:
                    with_days.append(dd)
                else:
                    without_days.append(dd)
            if with_days and without_days:
                mw = mean([mean_g_by_day[d] for d in with_days])
                mo = mean([mean_g_by_day[d] for d in without_days])
                rows.append({'label': name, 'delta_mean_g': (mw - mo), 'with_mean_g': mw, 'without_mean_g': mo, 'n_with': len(with_days), 'n_without': len(without_days)})
        rows.sort(key=lambda x: abs(x['delta_mean_g']), reverse=True)
        return rows[:15]

    food_same = food_effects('same')
    food_next = food_effects('next')

    # Food → Poop counts (0–24h after each meal)
    meals_list = []
    for m in meals_qs.prefetch_related('foods__food'):
        if m.time is not None:
            m_dt = datetime.combine(m.date, m.time)
        else:
            m_dt = datetime.combine(m.date, datetime.min.time()) + timedelta(hours=12)
        foods = set([(mf.food.name or '').strip().lower() for mf in m.foods.all()])
        meals_list.append({'dt': m_dt, 'foods': foods})
    food_counts = defaultdict(lambda: {'good': 0, 'bad': 0, 'meals_with_stools': 0})
    for mwrap in meals_list:
        m_dt = mwrap['dt']; foods = mwrap['foods']
        # collect stools 0-24h after meal
        after = [rec for rec in stools_list if 0 <= (rec['dt'] - m_dt).total_seconds()/3600.0 < 24]
        if not after:
            continue
        good_c = sum(rec['good'] for rec in after)
        bad_c = sum(rec['bad'] for rec in after)
        for name in foods:
            food_counts[name]['good'] += good_c
            food_counts[name]['bad'] += bad_c
            food_counts[name]['meals_with_stools'] += 1
    food_poops_counts_0_24 = []
    for name, cnt in food_counts.items():
        food_poops_counts_0_24.append({'label': name, 'good': cnt['good'], 'bad': cnt['bad'], 'meals_with_stools': cnt['meals_with_stools']})
    food_poops_counts_0_24.sort(key=lambda x: (x['bad'], x['good']), reverse=True)

    # Calories → Poop
    xs = []
    ys_b = []
    ys_g = []
    for d in all_days:
        c = calories_by_day.get(d)
        b = mean_bristol_by_day.get(d)
        g = mean_g_by_day.get(d)
        if c is None or b is None or g is None:
            continue
        xs.append(c); ys_b.append(b); ys_g.append(g)

    def corr_and_slope(x, y):
        n = len(x)
        if n < 3:
            return None
        mx = sum(x)/n; my = sum(y)/n
        num = sum((a-mx)*(b-my) for a,b in zip(x,y))
        denx = sum((a-mx)**2 for a in x); deny = sum((b-my)**2 for b in y)
        if denx <= 0 or deny <= 0:
            r = 0.0
            slope = 0.0
        else:
            r = num / ((denx**0.5)*(deny**0.5))
            slope = num / (denx or 1.0)
        return {'r': r, 'slope': slope, 'n': n, 'mean_x': mx, 'mean_y': my}

    calories_vs_bristol = corr_and_slope(xs, ys_b)
    calories_vs_goodness = corr_and_slope(xs, ys_g)

    return JsonResponse({
        'poop_goodness': {'definition': 'g = 1 - min(|bristol-4|,3)/3 (1 best, 0 worst)'},
        'food_poops_same_day': food_same,
        'food_poops_next_day': food_next,
        'food_poops_counts_0_24h': food_poops_counts_0_24,
        'calories_vs_bristol': calories_vs_bristol,
        'calories_vs_goodness': calories_vs_goodness,
        'days': len(all_days),
    })


@login_required
@csrf_exempt
def parse_meal_text(request: HttpRequest):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    data = _json(request)
    text = (data.get('text') or '').strip()
    if not text:
        return JsonResponse({'detail': 'text required'}, status=422)
    # First, try to parse using Nutritionix natural language API (fast path)
    print("[log] parse_meal_text called text=", text)

    # Check if user has Nutritionix configured
    try:
        integ = UserIntegration.objects.filter(user=request.user).first()
        provider = integ.parser_provider if integ else 'openai'
        nutritionix_app_id = (integ.nutritionix_app_id or '').strip() if integ else ''
        nutritionix_api_key = (integ.nutritionix_api_key or '').strip() if integ else ''
    except Exception:
        provider = 'openai'
        nutritionix_app_id = ''
        nutritionix_api_key = ''

    # Try Nutritionix first for natural language processing
    if provider == 'nutritionix' and nutritionix_app_id and nutritionix_api_key:
        try:
            print("[log] 🚀 PARSER: Using Nutritionix natural language API")
            print(f"[log] 📝 Input text: {repr(text)}")
            import requests
            headers = {
                'x-app-id': nutritionix_app_id,
                'x-app-key': nutritionix_api_key,
                'Content-Type': 'application/json',
            }
            resp = requests.post('https://trackapi.nutritionix.com/v2/natural/nutrients',
                               json={'query': text}, headers=headers, timeout=12)
            resp.raise_for_status()
            data_nx = resp.json()
            print(f"[log] 🔍 Nutritionix raw response: {data_nx}")

            foods = []
            for f in data_nx.get('foods', []):
                # Get the serving size that Nutritionix returned
                serving_weight = f.get('serving_weight_grams', 100)  # Default to 100g if not provided

                # Calculate per-100g values from Nutritionix response
                if serving_weight > 0:
                    factor = 100.0 / serving_weight
                    per_100g_calories = f.get('nf_calories', 0) * factor
                    per_100g_protein = f.get('nf_protein', 0) * factor
                    per_100g_carbs = f.get('nf_total_carbohydrate', 0) * factor
                    per_100g_fat = f.get('nf_total_fat', 0) * factor
                    per_100g_fiber = f.get('nf_dietary_fiber', 0) * factor
                else:
                    per_100g_calories = f.get('nf_calories', 0)
                    per_100g_protein = f.get('nf_protein', 0)
                    per_100g_carbs = f.get('nf_total_carbohydrate', 0)
                    per_100g_fat = f.get('nf_total_fat', 0)
                    per_100g_fiber = f.get('nf_dietary_fiber', 0)

                # Try to extract the original weight from the text using robust regex
                import re
                food_name = f.get('food_name', '').lower()
                original_weight = None

                # Look for weight patterns in the original text with multiple strategies
                text_lower = text.lower()

                # Strategy 1: Look for exact food name matches with weights
                weight_patterns = [
                    rf"{re.escape(food_name)}\s*\((\d+(?:\.\d+)?)\s*g\)",  # "food (25g)"
                    rf"(\d+(?:\.\d+)?)\s*g\s+{re.escape(food_name)}",      # "25g food"
                    rf"{re.escape(food_name)}\s+(\d+(?:\.\d+)?)\s*g",       # "food 25g"
                ]

                for pattern in weight_patterns:
                    match = re.search(pattern, text_lower)
                    if match:
                        original_weight = float(match.group(1))
                        print(f"[log] 🔍 Found weight {original_weight}g for {food_name} using pattern: {pattern}")
                        break

                # Strategy 2: If no exact match, try partial food name matching
                if original_weight is None:
                    # Split food name into words and try matching each word
                    food_words = food_name.split()
                    for word in food_words:
                        if len(word) > 3:  # Only try words longer than 3 characters
                            partial_patterns = [
                                rf"{re.escape(word)}\s*\((\d+(?:\.\d+)?)\s*g\)",
                                rf"(\d+(?:\.\d+)?)\s*g\s+{re.escape(word)}",
                                rf"{re.escape(word)}\s+(\d+(?:\.\d+)?)\s*g",
                            ]
                            for pattern in partial_patterns:
                                match = re.search(pattern, text_lower)
                                if match:
                                    original_weight = float(match.group(1))
                                    print(f"[log] 🔍 Found weight {original_weight}g for {food_name} using partial match: {word}")
                                    break
                            if original_weight is not None:
                                break

                # Strategy 3: Look for any weight in the same line as the food
                if original_weight is None:
                    # Find the line containing this food
                    for line in text.split('\n'):
                        line_lower = line.lower()
                        if any(word in line_lower for word in food_name.split() if len(word) > 3):
                            # Look for any weight pattern in this line
                            weight_match = re.search(r'(\d+(?:\.\d+)?)\s*g', line_lower)
                            if weight_match:
                                original_weight = float(weight_match.group(1))
                                print(f"[log] 🔍 Found weight {original_weight}g for {food_name} in same line: {line.strip()}")
                                break

                # Strategy 4: If still no weight found, use the serving weight from Nutritionix
                if original_weight is None:
                    original_weight = serving_weight
                    print(f"[log] ⚠️ No weight found for {food_name}, using Nutritionix serving: {serving_weight}g")

                # Calculate macros for the original weight using per-100g values
                weight_factor = original_weight / 100.0
                calculated_calories = per_100g_calories * weight_factor
                calculated_protein = per_100g_protein * weight_factor
                calculated_carbs = per_100g_carbs * weight_factor
                calculated_fat = per_100g_fat * weight_factor
                calculated_fiber = per_100g_fiber * weight_factor

                foods.append({
                    'name': f.get('food_name'),
                    'weight_grams': original_weight,
                    'calories': calculated_calories,
                    'protein': calculated_protein,
                    'carbs': calculated_carbs,
                    'fat': calculated_fat,
                    'fiber': calculated_fiber,
                    'amount_text': None
                })

                print(f"[log] 🔍 {f.get('food_name')}: Nutritionix serving={serving_weight}g, original={original_weight}g, per-100g={per_100g_calories:.1f} cal")

            foods = [f for f in foods if f['name']]
            if foods:
                # Check for potential issues that might indicate we should fall back to GPT
                fallback_reasons = []

                # Check 1: Are we using too many Nutritionix default servings?
                default_servings = sum(1 for f in foods if f['weight_grams'] == serving_weight)
                if default_servings > len(foods) * 0.5:  # More than 50% are default servings
                    fallback_reasons.append(f"Too many default servings ({default_servings}/{len(foods)})")

                # Check 2: Are the weights significantly different from what we expected?
                # Count how many foods have weights that don't match common patterns
                unexpected_weights = 0
                for f in foods:
                    weight = f['weight_grams']
                    # Check if weight is a "standard" serving size (common Nutritionix defaults)
                    standard_servings = [12, 15, 16, 20, 28, 30, 32, 40, 50, 60, 80, 100, 120, 150, 200]
                    if weight in standard_servings and weight != serving_weight:
                        unexpected_weights += 1

                if unexpected_weights > len(foods) * 0.3:  # More than 30% have unexpected weights
                    fallback_reasons.append(f"Too many unexpected weights ({unexpected_weights}/{len(foods)})")

                # Check 3: Are the nutritional values suspiciously low or high?
                suspicious_nutrition = 0
                for f in foods:
                    if f['calories'] < 1 or f['calories'] > 1000:  # Very low or very high calories
                        suspicious_nutrition += 1

                if suspicious_nutrition > len(foods) * 0.4:  # More than 40% have suspicious nutrition
                    fallback_reasons.append(f"Too many suspicious nutrition values ({suspicious_nutrition}/{len(foods)})")

                # If we have multiple issues, fall back to GPT
                if len(fallback_reasons) >= 2:
                    print(f"[log] ⚠️ PARSER: Nutritionix has quality issues, falling back to GPT:")
                    for reason in fallback_reasons:
                        print(f"[log]   - {reason}")
                    # Don't return, continue to GPT fallback
                else:
                    print(f"[log] ✅ PARSER: Nutritionix SUCCESS - parsed {len(foods)} foods with corrected weights")
                    for food in foods:
                        print(f"[log]   - {food['name']}: {food['weight_grams']}g, {food['calories']:.1f} cal")
                    return JsonResponse({'foods': foods, 'original_text': text})
            else:
                print("[log] ⚠️ PARSER: Nutritionix returned no foods")
        except Exception as e:
            print(f"[log] ❌ PARSER: Nutritionix FAILED - {e}")
    else:
        print(f"[log] ⏭️ PARSER: Skipping Nutritionix - provider={provider}, has_creds={bool(nutritionix_app_id and nutritionix_api_key)}")

    # Fallback: try to match foods from existing database (simple fast path)
    existing_foods = UserFood.objects.filter(user=request.user)
    matched_foods = []

    # Simple heuristic: look for exact food names in text
    text_lower = text.lower()
    import re

    for food in existing_foods:
        food_name_lower = food.name.lower()

        # Check if food name appears in text (exact match)
        if food_name_lower in text_lower:
            # Try to extract weight from text
            weight = None
            amount_text = None

            try:
                # Pattern 1: "food (25g)" - exact weight in parentheses
                weight_pattern1 = rf"{re.escape(food_name_lower)}\s*\((\d+(?:\.\d+)?)\s*g\)"
                match1 = re.search(weight_pattern1, text_lower)
                if match1:
                    weight = float(match1.group(1))
                    amount_text = f"({weight}g)"

                # Pattern 2: "25g food" - weight before food name
                if not weight:
                    weight_pattern2 = rf"(\d+(?:\.\d+)?)\s*g\s+{re.escape(food_name_lower)}"
                    match2 = re.search(weight_pattern2, text_lower)
                    if match2:
                        weight = float(match2.group(1))
                        amount_text = f"({weight}g)"

                # Default estimate if no weight found
                if not weight:
                    weight = 25  # Default 25g
                    amount_text = "estimated"

                if weight and weight > 0:
                    # Calculate macros for this weight
                    macros = food.calculate_macros_for_weight(weight)
                    matched_foods.append({
                        'name': food.name,
                        'weight_grams': weight,
                        'calories': macros['calories'],
                        'protein': macros['protein'],
                        'carbs': macros['carbs'],
                        'fat': macros['fat'],
                        'fiber': macros['fiber'],
                        'amount_text': amount_text
                    })
            except Exception as e:
                print(f"[log] Error matching food {food.name}: {e}")
                continue

    # Count food lines for comparison
    food_lines = [line for line in text.split('\n') if line.strip() and (line.strip().startswith('•') or line.strip().startswith('-'))]

    print(f"[log] 🔍 DATABASE FAST PATH analysis:")
    print(f"[log] - Found {len(matched_foods)} foods in database: {[f['name'] for f in matched_foods]}")
    print(f"[log] - Detected {len(food_lines)} food lines: {food_lines}")

    if matched_foods and len(matched_foods) == len(food_lines):
        print("[log] ✅ PARSER: Database fast path SUCCESS - found all foods in database")
        for food in matched_foods:
            print(f"[log]   - {food['name']}: {food['weight_grams']}g, {food['calories']} cal")
        return JsonResponse({'foods': matched_foods, 'original_text': text})
    elif matched_foods:
        print(f"[log] ⚠️ PARSER: Database fast path PARTIAL - found {len(matched_foods)}/{len(food_lines)} foods, falling back to GPT")
    else:
        print("[log] ❌ PARSER: Database fast path FAILED - no foods found, falling back to GPT")

    # If user has an OpenAI key, try to parse via OpenAI; fallback to heuristic
    try:
        api_key = (integ.openai_api_key or '').strip() if integ else ''
    except Exception:
        provider = 'openai'
        api_key = ''

    if provider == 'openai' and api_key:
        try:
            print("[log] 🤖 PARSER: Using OpenAI GPT for meal parsing")
            print(f"[log] 📝 Input text: {repr(text)}")
            # Lazy import to avoid dependency when unused
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            system = (
                "You are a nutrition parser. Given a free-text meal, output strict JSON with a 'foods' array. "
                "Each food has: name (string), weight_grams (number|null), calories, protein, carbs, fat, fiber (numbers for the portion). "
                "Estimate reasonable weights if not provided (e.g., 1 egg ~ 50g). Values should reflect the portion described, not per 100g."
            )
            example = '{"foods": [{"name": "...", "weight_grams": 123, "calories": 0, "protein": 0, "carbs": 0, "fat": 0, "fiber": 0}]}'
            user = f"Meal: {text}\\nRespond ONLY JSON: {example}"
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0.2,
            )
            content = resp.choices[0].message.content or ''
            print(f"[log] 📊 OpenAI raw content length: {len(content)}")

            # Try strict JSON first; otherwise extract the first JSON object/array
            parsed = None
            try:
                parsed = json.loads(content)
            except Exception:
                import re
                m = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", content)
                if m:
                    try:
                        parsed = json.loads(m.group(1))
                    except Exception:
                        parsed = None
            if parsed is None:
                print("[warn] OpenAI response not JSON-parsable; falling back")
                raise ValueError("openai_invalid")

            print("[log] OpenAI parsed keys=", list(parsed.keys()))

            def unify_food(f: dict) -> dict:
                # Map possible key variants from model responses
                def pick(d, keys):
                    for k in keys:
                        if k in d and d[k] is not None:
                            return d[k]
                    return None
                name = (pick(f, ['name','food','item']) or '').strip()
                weight = pick(f, ['weight_grams','grams','weight','g'])
                calories = pick(f, ['calories','kcal','cal'])
                protein = pick(f, ['protein','protein_g'])
                carbs = pick(f, ['carbs','carbohydrates','carbs_g'])
                fat = pick(f, ['fat','fat_g'])
                fiber = pick(f, ['fiber','fiber_g'])
                qty = pick(f, ['amount_text','quantity','qty','count'])
                if isinstance(qty, (int,float)):
                    qty = str(qty)
                return {
                    'name': name,
                    'weight_grams': weight,
                    'calories': calories,
                    'protein': protein,
                    'carbs': carbs,
                    'fat': fat,
                    'fiber': fiber,
                    'amount_text': qty,
                }

            foods = [unify_food(f) for f in (parsed.get('foods') or [])]
            foods = [f for f in foods if f['name']]
            if foods:
                print(f"[log] ✅ PARSER: OpenAI SUCCESS - parsed {len(foods)} foods")
                for food in foods:
                    print(f"[log]   - {food.get('name', 'Unknown')}: {food.get('weight_grams', 0)}g, {food.get('calories', 0)} cal")
                return JsonResponse({'foods': foods, 'original_text': text})
            else:
                print("[log] ⚠️ PARSER: OpenAI returned no foods")
        except Exception as e:
            print(f"[log] ❌ PARSER: OpenAI FAILED - {e}")
    else:
        print(f"[log] ⏭️ PARSER: Skipping OpenAI - provider={provider}, has_key={bool(api_key)}")

    # Nutritionix option
    if provider == 'nutritionix' and integ and integ.nutritionix_app_id and integ.nutritionix_api_key:
        try:
            import requests
            headers = {
                'x-app-id': integ.nutritionix_app_id,
                'x-app-key': integ.nutritionix_api_key,
                'Content-Type': 'application/json',
            }
            resp = requests.post('https://trackapi.nutritionix.com/v2/natural/nutrients', json={'query': text}, headers=headers, timeout=12)
            resp.raise_for_status()
            data_nx = resp.json()
            foods = []
            for f in data_nx.get('foods', []):
                foods.append({
                    'name': f.get('food_name'),
                    'weight_grams': f.get('serving_weight_grams'),
                    'calories': f.get('nf_calories'),
                    'protein': f.get('nf_protein'),
                    'carbs': f.get('nf_total_carbohydrate'),
                    'fat': f.get('nf_total_fat'),
                    'fiber': f.get('nf_dietary_fiber'),
                })
            foods = [f for f in foods if f['name']]
            if foods:
                return JsonResponse({'foods': foods, 'original_text': text})
        except Exception as e:
            print('[warn] Nutritionix parsing failed:', repr(e))

    # Heuristic fallback: split by commas and conjunctions, preserve leading counts
    import re
    parts = re.split(r",|\band\b|\+|/", text, flags=re.IGNORECASE)
    foods = []
    for p in parts:
        name = p.strip()
        if not name:
            continue
        # capture leading count as amount_text, keep food name after count
        m = re.match(r"^(?P<count>\d+[xX]?)\s+(?P<rest>.+)$", name)
        amount_text = None
        if m:
            amount_text = m.group('count').lower().replace('x','')
            name = m.group('rest')

        # strip trailing units from the rest of the name
        g_match = re.search(r"(?P<num>\d+)\s*(g|grams|gram)\b", name, flags=re.IGNORECASE)
        weight_grams = int(g_match.group('num')) if g_match else None
        name = re.sub(r"\b\d+\s*(g|grams|gram|ml|oz|tbsp|tsp)\b", "", name, flags=re.IGNORECASE)
        name = name.strip(" -•·×✕")
        if not name:
            continue
        foods.append({ 'name': name, 'weight_grams': weight_grams, 'amount_text': amount_text })
    if not foods:
        foods = [{ 'name': text, 'weight_grams': None }]
    return JsonResponse({'foods': foods, 'original_text': text})


@login_required
def export_event(request, event_id):
    """Export an event and all its items to JSON format"""
    event = get_object_or_404(Event, id=event_id, user=request.user)
    items = EventItem.objects.filter(event=event).order_by('date', 'time')

    # Create JSON export data
    export_data = {
        'event': {
            'title': event.title,
            'color': event.color
        },
        'items': []
    }

    for item in items:
        item_data = {
            'title': item.title,
            'date': item.date.strftime('%Y-%m-%d'),
            'time': item.time or '',
            'notes': item.notes or ''
        }
        export_data['items'].append(item_data)

    # Convert to formatted JSON string
    export_text = json.dumps(export_data, indent=2)

    return JsonResponse({
        'export_text': export_text,
        'event_title': event.title,
        'items_count': items.count()
    })


@login_required
def export_full_log(request: HttpRequest):
    """Export entire user's log as JSON without requiring any AI reprocessing."""
    meals = Meal.objects.filter(user=request.user).prefetch_related('foods__food')
    feelings = FeelingEntry.objects.filter(user=request.user).select_related('type')
    stools = StoolEntry.objects.filter(user=request.user)
    pills = PillIntake.objects.filter(user=request.user).select_related('pill')
    food_items = UserFood.objects.filter(user=request.user)
    payload = {
        'version': 1,
        'meals': [m.to_dict() for m in meals],
        'feelings': [f.to_dict() for f in feelings],
        'stools': [s.to_dict() for s in stools],
        'pills': [p.to_dict() for p in pills],
        'food_items': [{
            'id': fi.id,
            'name': fi.name,
            'calories_per_100g': fi.calories_per_100g,
            'protein_per_100g': fi.protein_per_100g,
            'carbs_per_100g': fi.carbs_per_100g,
            'fat_per_100g': fi.fat_per_100g,
            'fiber_per_100g': fi.fiber_per_100g,
        } for fi in food_items],
    }
    return JsonResponse(payload)


@login_required
@csrf_exempt
def import_full_log(request: HttpRequest):
    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])
    data = _json(request)
    if not isinstance(data, dict):
        return JsonResponse({'detail': 'Invalid JSON'}, status=400)
    # Upsert FoodItems first
    name_to_food = {}
    for fi in data.get('food_items', []) or []:
        name = (fi.get('name') or '').strip()
        if not name:
            continue
        obj, _ = UserFood.objects.get_or_create(user=request.user, name=name, defaults={
            'calories_per_100g': fi.get('calories_per_100g') or 0.0,
            'protein_per_100g': fi.get('protein_per_100g') or 0.0,
            'carbs_per_100g': fi.get('carbs_per_100g') or 0.0,
            'fat_per_100g': fi.get('fat_per_100g') or 0.0,
            'fiber_per_100g': fi.get('fiber_per_100g') or 0.0,
        })
        # Update macros if provided
        obj.calories_per_100g = fi.get('calories_per_100g', obj.calories_per_100g)
        obj.protein_per_100g = fi.get('protein_per_100g', obj.protein_per_100g)
        obj.carbs_per_100g = fi.get('carbs_per_100g', obj.carbs_per_100g)
        obj.fat_per_100g = fi.get('fat_per_100g', obj.fat_per_100g)
        obj.fiber_per_100g = fi.get('fiber_per_100g', obj.fiber_per_100g)
        obj.save()
        name_to_food[name.lower()] = obj

    # Meals and MealFood
    created_meals = 0
    for m in data.get('meals', []) or []:
        try:
            d = datetime.strptime(m.get('date'), '%Y-%m-%d').date()
        except Exception:
            continue
        t = None
        if m.get('time'):
            try:
                t = datetime.strptime(m.get('time')[:5], '%H:%M').time()
            except Exception:
                t = None
        natural = dict(user=request.user, date=d, time=t, original_text=m.get('original_text') or '')
        obj, created = Meal.objects.get_or_create(**natural, defaults={'notes': m.get('notes') or ''})
        if created:
            created_meals += 1
        else:
            obj.notes = m.get('notes') or obj.notes
            obj.save()
        # foods
        obj.foods.all().delete()
        for fd in m.get('foods', []) or []:
            fname = (fd.get('food_name') or '').strip()
            fobj = name_to_food.get(fname.lower())
            if not fobj:
                # Create UserFood with macros from the meal food data
                # This ensures we don't create foods with zero macros
                fobj, created = UserFood.objects.get_or_create(
                    user=request.user,
                    name=fname,
                    defaults={
                        'calories_per_100g': 0.0,  # Will be calculated from meal data
                        'protein_per_100g': 0.0,
                        'carbs_per_100g': 0.0,
                        'fat_per_100g': 0.0,
                        'fiber_per_100g': 0.0,
                        'source': 'import'
                    }
                )
                if created and fd.get('weight_grams') and fd.get('weight_grams') > 0:
                    # Calculate per-100g values from the meal food data
                    weight = fd.get('weight_grams')
                    fobj.calories_per_100g = (fd.get('calories') or 0) * 100 / weight
                    fobj.protein_per_100g = (fd.get('protein') or 0) * 100 / weight
                    fobj.carbs_per_100g = (fd.get('carbs') or 0) * 100 / weight
                    fobj.fat_per_100g = (fd.get('fat') or 0) * 100 / weight
                    fobj.fiber_per_100g = (fd.get('fiber') or 0) * 100 / weight
                    fobj.save()
                name_to_food[fname.lower()] = fobj
            MealFood.objects.create(
                meal=obj,
                food=fobj,
                weight_grams=fd.get('weight_grams'),
                amount_text=fd.get('amount_text') or '',
                calories=fd.get('calories'),
                protein=fd.get('protein'),
                carbs=fd.get('carbs'),
                fat=fd.get('fat'),
                fiber=fd.get('fiber'),
                notes='',
            )

    # Feelings
    for f in data.get('feelings', []) or []:
        name = (f.get('type_name') or '').strip()
        if not name:
            continue
        ft, _ = FeelingType.objects.get_or_create(user=request.user, name=name)
        try:
            d = datetime.strptime(f.get('date'), '%Y-%m-%d').date()
        except Exception:
            continue
        t = None
        if f.get('time'):
            try: t = datetime.strptime(f.get('time')[:5], '%H:%M').time()
            except Exception: t=None
        FeelingEntry.objects.get_or_create(user=request.user, type=ft, date=d, time=t, defaults={'intensity': int(f.get('intensity') or 0), 'notes': f.get('notes') or ''})

    # Stools
    for s in data.get('stools', []) or []:
        try:
            d = datetime.strptime(s.get('date'), '%Y-%m-%d').date()
        except Exception:
            continue
        t = None
        if s.get('time'):
            try: t = datetime.strptime(s.get('time')[:5], '%H:%M').time()
            except Exception: t=None
        StoolEntry.objects.get_or_create(
            user=request.user, date=d, time=t,
            defaults={
                'bristol': int(s.get('bristol') or 4),
                'quantity': int(s.get('quantity') or 1),
                'urgency': (int(s.get('urgency')) if s.get('urgency') is not None else None),
                'floats': bool(s.get('floats')), 'fatty': bool(s.get('fatty')), 'soft_tail': bool(s.get('soft_tail')),
                'smell': (int(s.get('smell')) if s.get('smell') is not None else None),
                'notes': s.get('notes') or '',
            }
        )

    # Pills
    for p in data.get('pills', []) or []:
        name = (p.get('pill_name') or '').strip()
        if not name:
            continue
        pt, _ = PillType.objects.get_or_create(user=request.user, name=name)
        try:
            d = datetime.strptime(p.get('date'), '%Y-%m-%d').date()
        except Exception:
            continue
        t = None
        if p.get('time'):
            try: t = datetime.strptime(p.get('time')[:5], '%H:%M').time()
            except Exception: t=None
        PillIntake.objects.get_or_create(user=request.user, pill=pt, date=d, time=t, defaults={'dose': p.get('dose') or '', 'notes': p.get('notes') or ''})

    return JsonResponse({'ok': True, 'created_meals': created_meals})

@login_required
@csrf_exempt
def import_data(request):
    """Import events and items from JSON format"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    try:
        data = json.loads(request.body)
        import_text = data.get('data', '').strip()

        if not import_text:
            return JsonResponse({'error': 'No data provided'}, status=400)

        events_created = 0
        items_created = 0

        # Parse JSON import data
        try:
            import_data = json.loads(import_text)
        except json.JSONDecodeError as e:
            return JsonResponse({'error': f'Invalid JSON format: {str(e)}'}, status=400)

        # Validate JSON structure
        if 'event' not in import_data or 'items' not in import_data:
            return JsonResponse({'error': 'Invalid JSON structure. Expected "event" and "items" keys.'}, status=400)

        event_data = import_data['event']
        items_data = import_data['items']

        if 'title' not in event_data:
            return JsonResponse({'error': 'Event title is required'}, status=400)

        # Check if event with same name already exists
        event_title = event_data['title']
        existing_event = Event.objects.filter(user=request.user, title=event_title).first()

        if existing_event:
            print(f"Debug: Event '{event_title}' already exists, using existing event")
            current_event = existing_event
        else:
            current_event = Event(
                user=request.user,
                title=event_title,
                color=event_data.get('color', get_random_color())
            )
            current_event.save()
            events_created += 1
            print(f"Debug: Created new event '{event_title}'")

                # Create items
        for item_data in items_data:
            if 'title' not in item_data or 'date' not in item_data:
                print(f"Debug: Skipping item - missing title or date: {item_data}")
                continue

            try:
                # Parse date
                item_date = datetime.strptime(item_data['date'], '%Y-%m-%d').date()

                                # Check if item with same title AND date already exists in this event
                existing_item = EventItem.objects.filter(
                    event=current_event,
                    title=item_data['title'],
                    date=item_date
                ).first()

                if existing_item:
                    print(f"Debug: Item '{item_data['title']}' on date '{item_data['date']}' already exists in event '{event_title}', skipping")
                    continue

                # Create item
                EventItem.objects.create(
                    event=current_event,
                    title=item_data['title'],
                    date=item_date,
                    time=item_data.get('time', ''),
                    description=item_data.get('description', ''),
                    notes=item_data.get('notes', '')
                )
                items_created += 1
                print(f"Debug: Created item '{item_data['title']}' for event '{event_title}'")

            except ValueError as e:
                print(f"Debug: Invalid date format for item '{item_data.get('title', 'Unknown')}': {item_data.get('date', 'No date')}")
                continue
            except Exception as e:
                print(f"Debug: Error creating item '{item_data.get('title', 'Unknown')}': {str(e)}")
                continue

        return JsonResponse({
            'success': True,
            'events_created': events_created,
            'items_created': items_created
        })

    except Exception as e:
        return JsonResponse({'error': f'Import failed: {str(e)}'}, status=400)


@login_required
@csrf_exempt
def strip_dates_from_item_titles(request):
    """Strip trailing date patterns from item titles for the current user's items.
    Patterns removed include:
      - ' - 12th Aug, 2025'
      - ' - 2025-08-12'
      - ' 12th Aug, 2025'
      - ' 2025-08-12'
    Only trailing occurrences are removed to avoid damaging legitimate titles.
    """
    # Regex for common date suffixes at end, optional leading dash/space
    patterns = [
        r"\s*-\s*\d{4}-\d{2}-\d{2}$",              # ' - 2025-08-12'
        r"\s*\d{4}-\d{2}-\d{2}$",                   # ' 2025-08-12'
        r"\s*-\s*\d{1,2}(st|nd|rd|th)\s+[A-Za-z]{3},\s+\d{4}$",  # ' - 12th Aug, 2025'
        r"\s*\d{1,2}(st|nd|rd|th)\s+[A-Za-z]{3},\s+\d{4}$",       # ' 12th Aug, 2025'
    ]

    compiled = [re.compile(p) for p in patterns]

    items = EventItem.objects.filter(event__user=request.user)
    changed = 0
    for it in items:
        original = it.title or ""
        new = original
        for rx in compiled:
            new = rx.sub("", new)
        new = new.strip()
        if new != original:
            it.title = new
            it.save(update_fields=["title"])
            changed += 1

    return JsonResponse({"updated": changed})


def calendar_summary_api(request):
    """Get summary data for calendar indicators - which days have meals, feelings, stools"""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Not authenticated"}, status=401)

    # Get all data for the user
    meals = Meal.objects.filter(user=request.user).values('date')
    feelings = FeelingEntry.objects.filter(user=request.user).values('date')
    stools = StoolEntry.objects.filter(user=request.user).values('date')
    pills = PillIntake.objects.filter(user=request.user).values('date')

    # Create sets of dates that have each type of data
    meal_dates = set(meal['date'].isoformat() for meal in meals)
    feeling_dates = set(feeling['date'].isoformat() for feeling in feelings)
    stool_dates = set(stool['date'].isoformat() for stool in stools)
    pill_dates = set(pill['date'].isoformat() for pill in pills)

    # Combine all dates
    all_dates = meal_dates | feeling_dates | stool_dates | pill_dates

    # Create summary object
    summary = {}
    for date in all_dates:
        summary[date] = {
            'meals': date in meal_dates,
            'feelings': date in feeling_dates,
            'stools': date in stool_dates,
            'pills': date in pill_dates
        }

    return JsonResponse(summary)


@login_required
def user_targets_api(request):
    """Get user's target macros for charts and calculations"""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Not authenticated"}, status=401)

    try:
        prefs = UserPreferences.objects.get(user=request.user)
        return JsonResponse(prefs.to_dict())
    except UserPreferences.DoesNotExist:
        # Return default values if no preferences exist
        return JsonResponse({
            "target_calories": 2300,
            "target_carbs": 95,
            "target_fat": 135,
            "target_protein": 150,
            "target_fiber": 40,
        })


