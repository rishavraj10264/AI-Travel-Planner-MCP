"""Planning, export, and destination-content helpers for the Travel Studio app.

This module deliberately has no Streamlit or Agno imports.  That keeps the
offline demo usable on its own and makes the planning logic easy to test.

All prices in a demo plan are illustrative INR estimates for the whole group.
They are not live availability, confirmed prices, or booking instructions.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from typing import Any

from icalendar import Calendar, Event


PREFERENCE_OPTIONS = [
    "Sightseeing",
    "Art & culture",
    "Food & dining",
    "Nature & outdoors",
    "Beach",
    "Shopping",
    "Nightlife",
    "Relaxation & wellness",
    "Family-friendly",
    "Adventure",
    "Photography",
    "Budget-friendly",
]

PACE_OPTIONS = ["Relaxed", "Balanced", "Full"]
STYLE_OPTIONS = ["Budget-friendly", "Balanced", "Comfort", "Luxury"]
ACCOMMODATION_OPTIONS = [
    "Any",
    "Boutique hotel",
    "Apartment / self-catering",
    "Hostel / budget stay",
    "Luxury stay",
]


def _sight(name: str, area: str, description: str, duration: str, tip: str) -> dict[str, str]:
    return {
        "name": name,
        "area": area,
        "description": description,
        "duration": duration,
        "tip": tip,
    }


# Stable, evergreen inspiration is used only in Demo mode.  Live details are
# intentionally left to the MCP/search-enabled Full mode.
PROFILES = [
    {
        "aliases": ["paris"],
        "name": "Paris",
        "country": "France",
        "tagline": "Classic art, grand boulevards, neighborhood cafés, and the Seine.",
        "stay_area": "Le Marais or within a short walk of a Métro station",
        "currency": "Euro (EUR)",
        "language": "French; English is common in tourist areas",
        "emergency": "112 (European emergency number)",
        "entry": "Check passport, visa, and entry rules for your nationality before departure.",
        "weather": "Changeable by season; pack layers, comfortable shoes, and a light rain layer.",
        "transport": "Use the Métro and walking; compare a pass with pay-as-you-go fares for your route.",
        "day_trip": "Versailles for palace gardens and a half-day escape",
        "local_tip": "Greet people with bonjour when entering a shop or café.",
        "foods": ["croque monsieur", "crêpes", "French onion soup", "roast chicken with seasonal vegetables"],
        "sights": [
            _sight("Eiffel Tower & Trocadéro", "Champ de Mars · 7th arrondissement", "A classic skyline view and a relaxed Seine-side walk.", "2 hours", "Reserve timed entry if going inside; the esplanade is free."),
            _sight("Louvre & Tuileries Garden", "1st arrondissement", "World-famous art followed by a garden break.", "3 hours", "Choose a small collection route instead of trying to see everything."),
            _sight("Montmartre & Sacré-Cœur", "18th arrondissement", "Village-like lanes, basilica views, and local cafés.", "3 hours", "Visit early for quieter streets and better photos."),
            _sight("Musée d’Orsay & Saint-Germain", "6th–7th arrondissement", "Impressionist art and elegant neighborhood strolling.", "3 hours", "Check the museum's closed day before setting out."),
            _sight("Le Marais & Place des Vosges", "3rd–4th arrondissement", "Historic streets, independent shops, and casual dining.", "2–3 hours", "Good for a slow afternoon with time for a café stop."),
        ],
    },
    {
        "aliases": ["tokyo"],
        "name": "Tokyo",
        "country": "Japan",
        "tagline": "Temples, neon districts, precise food culture, and quiet gardens.",
        "stay_area": "Shinjuku, Shibuya, or Asakusa near a major train line",
        "currency": "Japanese yen (JPY)",
        "language": "Japanese; translation apps help in smaller shops",
        "emergency": "110 police · 119 fire/ambulance",
        "entry": "Check passport, visa, and arrival-card requirements for your nationality.",
        "weather": "Humid summers and mild winters; plan for rain and pack season-appropriate layers.",
        "transport": "Combine JR lines, Metro, and walking; keep a rechargeable transit card handy.",
        "day_trip": "Kamakura for temples and a coastal half-day trip",
        "local_tip": "Keep noise low on trains and follow queue and cashless-payment conventions.",
        "foods": ["ramen", "sushi or sashimi", "tempura", "okonomiyaki"],
        "sights": [
            _sight("Sensō-ji & Nakamise", "Asakusa", "A historic temple approach, traditional snacks, and old-Tokyo atmosphere.", "2 hours", "Visit early to avoid the busiest crowds."),
            _sight("Meiji Jingū & Harajuku", "Shibuya", "A peaceful shrine forest followed by youth culture and street food.", "3 hours", "Allow time to walk slowly through the wooded approach."),
            _sight("Shibuya & Shinjuku", "West Tokyo", "Neon skylines, observation decks, shops, and lively evening dining.", "4 hours", "Choose one observation deck and save energy for dinner."),
            _sight("Tokyo National Museum & Ueno Park", "Ueno", "Japanese art and history in a convenient green setting.", "3 hours", "Confirm opening hours and closed days before visiting."),
            _sight("Odaiba Waterfront", "Odaiba", "A modern waterfront with views, shops, and a relaxed evening.", "2–3 hours", "Use the train or a water bus for an easier transfer."),
        ],
    },
    {
        "aliases": ["london"],
        "name": "London",
        "country": "United Kingdom",
        "tagline": "Royal landmarks, world-class museums, markets, and river walks.",
        "stay_area": "Bloomsbury, South Bank, or near a Underground station",
        "currency": "British pound (GBP)",
        "language": "English",
        "emergency": "999 or 112",
        "entry": "Check passport, visa, and electronic travel authorisation rules for your nationality.",
        "weather": "Often changeable; pack waterproof layers and comfortable walking shoes.",
        "transport": "Use the Tube, buses, and walking; check contactless payment options before arrival.",
        "day_trip": "Greenwich for the river, maritime history, and park views",
        "local_tip": "Stand on the right on escalators and keep valuables secure in crowded areas.",
        "foods": ["fish and chips", "a full English breakfast", "afternoon tea", "curry in Brick Lane"],
        "sights": [
            _sight("British Museum & Covent Garden", "Bloomsbury", "A broad museum visit followed by theatre-district browsing.", "3–4 hours", "Reserve a timed slot and select a few galleries."),
            _sight("Tower of London & Tower Bridge", "Tower Hamlets", "Medieval history, river views, and a classic London skyline.", "3 hours", "Book ahead for the Tower and check security rules."),
            _sight("Westminster & South Bank", "City of Westminster", "Parliament, Big Ben, and a walk beside the Thames.", "3 hours", "Combine the landmarks into one compact walking route."),
            _sight("Notting Hill & Kensington Gardens", "West London", "Colorful streets, gardens, and independent shops.", "3 hours", "Good for a slower afternoon with a café break."),
            _sight("Camden & Regent’s Canal", "Camden", "Market browsing, street art, and a gentle canal walk.", "2–3 hours", "Check market opening days before planning around them."),
        ],
    },
    {
        "aliases": ["new york", "new york city", "nyc"],
        "name": "New York City",
        "country": "United States",
        "tagline": "Iconic skylines, diverse neighborhoods, theater, and food in every direction.",
        "stay_area": "Midtown for convenience or Brooklyn for a slower neighborhood feel",
        "currency": "US dollar (USD)",
        "language": "English",
        "emergency": "911",
        "entry": "Check passport, visa, and arrival requirements for your nationality.",
        "weather": "Four distinct seasons; pack layers and prepare for wind and rain.",
        "transport": "Use the subway and walking; allow extra time for security and rush-hour crowds.",
        "day_trip": "Brooklyn Heights or a half-day Hudson Valley escape",
        "local_tip": "Use official transport routes and keep a little cash for small purchases.",
        "foods": ["a New York bagel", "pizza by the slice", "a neighborhood diner breakfast", "international street food"],
        "sights": [
            _sight("Central Park & The Met", "Upper East Side", "A green escape paired with one of the world's great art collections.", "4 hours", "Choose a few Met galleries rather than the whole museum."),
            _sight("Times Square & Broadway", "Midtown", "Bright lights, theater energy, and a classic first-evening experience.", "3 hours", "Book a show in advance if theater is a priority."),
            _sight("Statue of Liberty & Battery Park", "Lower Manhattan", "Harbor views and a walk through historic Lower Manhattan.", "4 hours", "Allow extra time for ferry security and reservations."),
            _sight("Brooklyn Bridge & DUMBO", "Brooklyn", "A famous bridge walk with skyline views and neighborhood dining.", "3 hours", "Go early for a quieter bridge walk."),
            _sight("The High Line & Chelsea Market", "Chelsea", "Elevated park views, public art, and food-hall browsing.", "3 hours", "Combine the two for an easy, mostly walkable afternoon."),
        ],
    },
    {
        "aliases": ["rome", "roma"],
        "name": "Rome",
        "country": "Italy",
        "tagline": "Ancient landmarks, baroque squares, grand art, and long leisurely dinners.",
        "stay_area": "Near the historic center or a Metro A station",
        "currency": "Euro (EUR)",
        "language": "Italian; English is common in tourist areas",
        "emergency": "112 (European emergency number)",
        "entry": "Check passport, visa, and entry rules for your nationality before departure.",
        "weather": "Hot summers and mild, sometimes wet winters; plan outdoor time for cooler hours.",
        "transport": "Walk central sights and use buses/Metro for longer hops; watch for pickpockets.",
        "day_trip": "Ostia Antica for an archaeological half-day escape",
        "local_tip": "Dress respectfully for churches and allow time for an unhurried dinner.",
        "foods": ["cacio e pepe", "margherita pizza", "supplì", "gelato"],
        "sights": [
            _sight("Colosseum & Roman Forum", "Centrale Montemartini area", "Ancient history in one of the city's most important archaeological areas.", "4 hours", "Reserve timed entry and carry water in warm weather."),
            _sight("Pantheon & Piazza Navona", "Historic center", "Baroque squares, fountains, and a compact architectural walk.", "2–3 hours", "Check current church access rules before visiting."),
            _sight("Vatican Museums & St. Peter’s", "Vatican City", "Art, architecture, and a major religious landmark.", "4–5 hours", "Book ahead and plan for security lines and dress codes."),
            _sight("Trastevere", "West bank of the Tiber", "Lively lanes, casual trattorias, and an atmospheric evening.", "2–3 hours", "Good for dinner after a slower afternoon."),
            _sight("Borghese Gallery & Villa Borghese", "Pincian Hill", "Sculpture, gardens, and panoramic city views.", "3 hours", "Reserve gallery entry and allow time for the park."),
        ],
    },
    {
        "aliases": ["barcelona", "barna"],
        "name": "Barcelona",
        "country": "Spain",
        "tagline": "Gaudí architecture, Mediterranean light, markets, and neighborhood energy.",
        "stay_area": "Eixample or near a Metro/L4 station",
        "currency": "Euro (EUR)",
        "language": "Catalan and Spanish; English is common in tourist areas",
        "emergency": "112 (European emergency number)",
        "entry": "Check passport, visa, and entry rules for your nationality before departure.",
        "weather": "Mediterranean summers can be hot; pack sun protection and a light layer.",
        "transport": "Combine walking, Metro, and buses; keep valuables secure on busy routes.",
        "day_trip": "Montserrat for mountain scenery and a monastery visit",
        "local_tip": "Meal times run later than in many countries; keep valuables secure in crowded markets.",
        "foods": ["paella", "tapas", "crema catalana", "a fresh seafood dish"],
        "sights": [
            _sight("Sagrada Família", "Eixample", "Gaudí's extraordinary basilica and its surrounding neighborhood.", "2 hours", "Reserve a timed ticket well in advance."),
            _sight("Park Güell & Gràcia", "Gràcia", "Colorful architecture, gardens, and a village-like afternoon.", "3 hours", "Book the monumental zone and bring sun protection."),
            _sight("Gothic Quarter & Cathedral", "Ciutat Vella", "Medieval lanes, small squares, and historic architecture.", "2–3 hours", "Explore early or late to avoid the densest crowds."),
            _sight("La Rambla & Boqueria Market", "Ciutat Vella", "Market browsing and a classic central-city food experience.", "2 hours", "Go for lunch and watch for pickpockets."),
            _sight("Barceloneta Waterfront", "Maritime district", "A relaxed seaside walk and a casual seafood dinner.", "2–3 hours", "Pair the waterfront with a later, leisurely meal."),
        ],
    },
    {
        "aliases": ["bhubaneswar", "bhubaneswar"],
        "name": "Bhubaneswar",
        "country": "India · Odisha",
        "tagline": "Temple architecture, museum treasures, green spaces, and Odia flavors.",
        "stay_area": "Near the city center or a quiet, well-connected residential area",
        "currency": "Indian rupee (INR)",
        "language": "Odia and English are widely used",
        "emergency": "112",
        "entry": "Check passport, visa, and domestic/international entry requirements for your situation.",
        "weather": "Expect heat and humidity in much of the year; plan outdoor visits for morning or evening.",
        "transport": "Use app-based cabs or local transport for longer hops and allow extra time in traffic.",
        "day_trip": "Dhauli or Konark for history and coastal scenery",
        "local_tip": "Dress modestly at religious sites and ask before photographing people.",
        "foods": ["Odia dalma", "pakhala bhata", "chhena poda", "local seafood"],
        "sights": [
            _sight("Lingaraj Temple", "Old Town", "A significant example of Kalinga temple architecture and daily city life.", "1–2 hours", "Follow local dress and photography guidance."),
            _sight("Dhauli Shanti Stupa", "Dhauli", "A peaceful memorial with views and a quieter half-day escape.", "2–3 hours", "Allow extra travel time from the city center."),
            _sight("Odisha State Museum", "City center", "Artifacts and exhibits that add context to the region's history.", "2 hours", "Confirm opening hours before planning your visit."),
            _sight("Ekamra Kanan", "Near Bindusagar", "A green urban escape with gardens and a place to slow down.", "1–2 hours", "Pair it with a relaxed local meal."),
            _sight("Local food market", "Choose a well-reviewed neighborhood market", "A practical way to discover ingredients, snacks, and everyday life.", "1–2 hours", "Carry some cash and ask about hygiene and dietary options."),
        ],
    },
]


def profile_for(destination: str) -> dict[str, Any]:
    """Return curated demo inspiration, or an explicitly generic profile."""
    normalized = (destination or "").strip().lower()
    for profile in PROFILES:
        if any(alias in normalized for alias in profile["aliases"]):
            return profile

    name = destination.strip() or "Your destination"
    return {
        "aliases": [],
        "name": name,
        "country": "Destination details to verify",
        "tagline": f"A flexible, interest-led itinerary for {name}.",
        "stay_area": "A well-connected central area with easy airport access",
        "currency": "Check the local currency and card fees",
        "language": "Check local languages and translation options",
        "emergency": "Check the local emergency number before departure",
        "entry": "Check passport, visa, and entry requirements for your nationality.",
        "weather": "Check the forecast close to departure and pack layers plus rain protection.",
        "transport": "Use official local transport apps and allow extra time between neighborhoods.",
        "day_trip": "Choose a nearby landscape, historic town, or nature reserve",
        "local_tip": "Ask locally about dress, dining, and photography etiquette.",
        "foods": ["a local signature dish", "a neighborhood market lunch", "a casual dinner", "a local sweet"],
        "sights": [
            _sight(f"{name} historic center", "City center", "An orientation walk through architecture and everyday local life.", "2 hours", "Use Full mode for exact addresses and current opening hours."),
            _sight("Local museum or gallery", "Confirm the nearest branch", "A flexible culture stop that can be swapped for your strongest interest.", "2–3 hours", "Verify closed days and reserve tickets when needed."),
            _sight("Neighborhood market", "Confirm locally", "A food and everyday-life stop with room for discovery.", "1–2 hours", "Carry some cash and ask before photographing people."),
            _sight("Park, garden, or viewpoint", "Confirm locally", "A slower outdoor break to balance busier sightseeing.", "1–2 hours", "Check seasonal access and weather."),
            _sight("Nearby day trip", "Confirm locally", "A half-day escape selected around your interests and transport.", "Half day", "Use Full mode for routes, distances, and current transport."),
        ],
    }


def indian_grouped(value: float) -> str:
    """Format a non-negative number using Indian digit grouping."""
    digits = str(int(round(max(0, value))))
    if len(digits) <= 3:
        return digits
    last_three = digits[-3:]
    remaining = digits[:-3]
    groups = []
    while remaining:
        groups.insert(0, remaining[-2:])
        remaining = remaining[:-2]
    return ",".join(groups + [last_three])


def format_inr(value: float, approximate: bool = False) -> str:
    prefix = "~" if approximate else ""
    return f"{prefix}₹{indian_grouped(value)}"


def _money(value: float) -> str:
    return format_inr(value, approximate=True)


def _budget_breakdown(total: int, style: str) -> list[dict[str, Any]]:
    splits = {
        "Budget-friendly": [30, 25, 20, 15, 5, 5],
        "Balanced": [38, 22, 18, 12, 5, 5],
        "Comfort": [45, 20, 16, 11, 4, 4],
        "Luxury": [55, 18, 13, 8, 3, 3],
    }
    percentages = splits.get(style, splits["Balanced"])
    categories = [
        "Accommodation",
        "Food & dining",
        "Activities & tickets",
        "Local transport",
        "Arrival & departure",
        "Contingency",
    ]
    amounts = [int(round(total * pct / 100)) for pct in percentages]
    # Make the rounded categories add up exactly to the requested budget.
    amounts[-1] += total - sum(amounts)
    notes = [
        "Estimated nightly stay × trip nights",
        "Breakfast, lunch, dinner, and snacks",
        "Entry fees and reserved experiences",
        "Airport, city, and day-trip transport",
        "Flights, trains, or transfers",
        "Held back for price changes and surprises",
    ]
    return [
        {
            "category": category,
            "amount": amount,
            "percent": pct,
            "note": note,
        }
        for category, amount, pct, note in zip(categories, amounts, percentages, notes)
    ]


def _activity(time: str, title: str, description: str, location: str,
              cost: str, tip: str, transport: str = "Walk / local transit") -> dict[str, str]:
    return {
        "time": time,
        "title": title,
        "description": description,
        "location": location,
        "cost": cost,
        "tip": tip,
        "transport": transport,
    }


def _prioritized_sights(profile: dict[str, Any], preferences: str) -> list[dict[str, str]]:
    """Put sights matching the traveler's interests first, stably."""
    text = preferences.lower()
    groups = [
        (("art", "museum", "gallery"), ("museum", "gallery", "louvre", "orsay", "met", "borghese", "vatican")),
        (("food", "dining", "market", "eat"), ("market", "food", "dining", "marais", "camden", "chelsea", "boqueria")),
        (("nature", "outdoors", "park", "beach", "adventure"), ("park", "garden", "waterfront", "dhauli", "ekamra", "nature")),
        (("shopping", "nightlife", "photography", "photo"), ("market", "shibuya", "shinjuku", "times", "camden", "chelsea", "marais", "harajuku")),
        (("history", "culture", "temple"), ("temple", "historic", "colosseum", "sagrada", "lingaraj", "vatican", "tower")),
    ]

    def score(sight: dict[str, str]) -> int:
        haystack = " ".join(sight.values()).lower()
        value = 0
        for preference_words, sight_words in groups:
            if any(word in text for word in preference_words):
                value += sum(2 for word in sight_words if word in haystack)
        return value

    indexed = list(enumerate(profile["sights"]))
    indexed.sort(key=lambda pair: (-score(pair[1]), pair[0]))
    return [sight for _, sight in indexed]


def _preference_note(preferences: str) -> str:
    text = preferences.lower()
    if any(word in text for word in ["food", "dining", "market"]):
        return "Food-first touches: market lunches, local specialties, and dinner recommendations are built in."
    if any(word in text for word in ["art", "museum", "gallery", "culture"]):
        return "Culture-first touches: museums, historic sights, and art-focused stops are prioritized."
    if any(word in text for word in ["nature", "outdoors", "beach", "adventure"]):
        return "Outdoors-first touches: parks, waterfronts, and flexible nature stops are prioritized."
    if any(word in text for word in ["relax", "wellness", "slow"]):
        return "Slow-travel touches: longer buffers and unhurried afternoon breaks are built in."
    if any(word in text for word in ["nightlife", "photo", "shopping"]):
        return "Your interests shape the neighborhood and evening stops; keep the flexible slots open for discovery."
    return "Built around your selected interests; any stop can be swapped without changing the overall budget framework."


def _normal_day(profile: dict[str, Any], day_number: int, num_days: int,
                pace: str, preferences: str, activity_budget: float,
                food_budget: float, start_date: date) -> dict[str, Any]:
    sights = _prioritized_sights(profile, preferences)
    primary = sights[(day_number - 1) % len(sights)]
    secondary = sights[day_number % len(sights)]
    food = profile["foods"][(day_number - 1) % len(profile["foods"])]
    next_food = profile["foods"][day_number % len(profile["foods"])]
    themes = [
        "Arrival & orientation",
        "Icons & local history",
        "Art, culture & neighborhoods",
        "Markets & local flavors",
        "Day trip or nature escape",
        "Shopping, wellness & slow living",
        "Flexible discovery & departure",
    ]
    theme = themes[(day_number - 1) % len(themes)]
    if day_number == 5 and num_days >= 5:
        theme = "Day trip or nature escape"
        secondary = _sight(
            profile["day_trip"], "Nearby excursion",
            "A half-day change of pace with time for the journey there and back.",
            "Half day", "Confirm transport and opening times before booking.",
        )

    daily_activity = activity_budget / max(num_days, 1)
    daily_food = food_budget / max(num_days, 1)
    if pace == "Relaxed":
        slots = ["10:00–12:00", "13:00–14:00", "15:30–17:30", "19:00–20:30"]
    elif pace == "Full":
        slots = ["08:30–10:30", "11:00–12:00", "12:30–13:30", "15:00–17:30", "19:00–20:30"]
    else:
        slots = ["09:00–11:30", "12:00–13:00", "14:30–17:00", "19:00–20:30"]

    activities = [
        _activity(slots[0], primary["name"], primary["description"], primary["area"],
                  _money(daily_activity * 0.45), primary["tip"]),
    ]
    if pace == "Full":
        activities.append(_activity(
            slots[1], "Neighborhood exploration",
            "A flexible stop for a local shop, photo walk, or an unplanned discovery.",
            "Around today's route", "Free / low cost",
            "Keep this slot flexible so the day does not feel rushed.", "Walk",
        ))
        lunch_index = 2
        afternoon_index = 3
        evening_index = 4
    else:
        lunch_index = 1
        afternoon_index = 2
        evening_index = 3

    activities.extend([
        _activity(slots[lunch_index], f"Local lunch: {food}",
                  "A relaxed meal built around a local specialty and a short rest.",
                  "Near today's afternoon stop", _money(daily_food * 0.35),
                  "Ask about dietary needs and reserve popular places when possible.", "Walk"),
        _activity(slots[afternoon_index], secondary["name"], secondary["description"],
                  secondary["area"], _money(daily_activity * 0.45), secondary["tip"]),
        _activity(slots[evening_index], f"Dinner & local flavor: {next_food}",
                  "An evening meal with time to try something beyond the usual tourist menu.",
                  "Near your stay or today's final stop", _money(daily_food * 0.45),
                  "Check reservation policies and closing times.", "Walk / taxi"),
    ])

    # Arrival and departure days get a gentler, more useful shape.
    if day_number == 1:
        activities = [
            _activity("14:00–15:00", "Check in & orientation",
                      "Drop your bags, confirm the next day's route, and get oriented.",
                      profile["stay_area"], "Included in stay",
                      "Keep a offline copy of your booking and address.", "Arrival transfer"),
            _activity("15:30–17:30", primary["name"], primary["description"], primary["area"],
                      _money(daily_activity * 0.35), primary["tip"]),
            _activity("18:00–19:00", f"Welcome dinner: {food}",
                      "A casual first dinner near your accommodation.",
                      "Near your stay", _money(daily_food * 0.40),
                      "Keep the evening easy after travel.", "Walk"),
            _activity("20:00–21:30", "Evening neighborhood stroll",
                      "A short, flexible walk to find your bearings and a late snack.",
                      "Nearest lively square or waterfront", "Free / low cost",
                      "Return before you are too tired; use official transport.", "Walk / taxi"),
        ]
    elif day_number == num_days and num_days > 1:
        activities = [
            _activity("08:30–09:30", "Checkout & breakfast",
                      "Check out, have breakfast, and prepare for the final day.",
                      profile["stay_area"], _money(daily_food * 0.20),
                      "Leave time for checkout and luggage storage.", "Walk"),
            _activity("10:00–11:30", primary["name"], primary["description"], primary["area"],
                      _money(daily_activity * 0.25), primary["tip"]),
            _activity("12:00–13:00", "Final local lunch",
                      "A last chance to try a local favorite before departure.",
                      "Near your final stop", _money(daily_food * 0.30),
                      "Do not book anything that conflicts with your transfer.", "Walk / taxi"),
            _activity("14:00–16:00", "Departure transfer",
                      "Travel to the airport or station with a generous buffer.",
                      "Departure point", _money(daily_activity * 0.10),
                      "Confirm terminal, baggage rules, and pickup time.", "Pre-booked transfer / taxi"),
        ]

    return {
        "day": day_number,
        "date": (start_date + timedelta(days=day_number - 1)).isoformat(),
        "theme": theme,
        "buffer": "Relaxed" if pace == "Relaxed" else "Built-in 20–30 minute buffers" if pace == "Balanced" else "Fast-paced with short buffers",
        "preference_note": _preference_note(preferences),
        "activities": activities,
    }


def build_demo_plan(destination: str, num_days: int, preferences: str, budget: int,
                    start_date: date, travelers: int = 1, pace: str = "Balanced",
                    travel_style: str = "Balanced", accommodation: str = "Any",
                    interests: list[str] | None = None) -> dict[str, Any]:
    """Build a complete, exportable offline planning draft.

    The result is a dictionary rather than one Markdown blob so the UI can
    present useful sections and the exports remain structured.
    """
    dest = (destination or "Paris").strip() or "Paris"
    days = max(1, min(int(num_days), 30))
    group_size = max(1, min(int(travelers), 20))
    total_budget = max(100, int(budget))
    prefs = (preferences or "General sightseeing").strip() or "General sightseeing"
    interest_text = ", ".join(interests or [])
    if interest_text and interest_text not in prefs:
        prefs = f"{prefs}, {interest_text}" if prefs else interest_text
    profile = profile_for(dest)
    start = start_date if isinstance(start_date, date) else date.today()
    end = start + timedelta(days=days - 1)
    breakdown = _budget_breakdown(total_budget, travel_style)
    by_category = {item["category"]: item for item in breakdown}
    nights = max(days - 1, 1)
    nightly = by_category["Accommodation"]["amount"] / nights
    activity_budget = by_category["Activities & tickets"]["amount"]
    food_budget = by_category["Food & dining"]["amount"]

    days_data = [
        _normal_day(profile, d, days, pace, prefs, activity_budget, food_budget, start)
        for d in range(1, days + 1)
    ]

    recommended_index = {
        "Budget-friendly": 0,
        "Balanced": 1,
        "Comfort": 2,
        "Luxury": 2,
    }.get(travel_style, 1)
    stay_specs = [
        ("Smart base", nightly * 0.75, "Best value", "Prioritize location, recent reviews, and a flexible cancellation policy."),
        ("Balanced stay", nightly, "Best overall fit", "Look for a kitchen or breakfast and a walkable transit connection."),
        ("Premium stay", nightly * 1.35, "Extra comfort", "Compare breakfast, workspace, transport, and cancellation terms."),
    ]
    accommodation_names = {
        "Apartment / self-catering": ["Self-catering value", "Apartment with kitchen", "Premium apartment"],
        "Hostel / budget stay": ["Budget hostel", "Private hostel room", "Boutique guesthouse"],
        "Boutique hotel": ["Boutique value stay", "Boutique hotel", "Premium boutique hotel"],
        "Luxury stay": ["Luxury value pick", "Luxury stay", "Signature luxury stay"],
    }
    if accommodation in accommodation_names:
        names = accommodation_names[accommodation]
        stay_specs = [
            (names[index], spec[1], spec[2], spec[3])
            for index, spec in enumerate(stay_specs)
        ]
        if accommodation == "Apartment / self-catering":
            stay_specs = [
                (spec[0], spec[1], spec[2], "Confirm a kitchen, laundry, check-in process, and nearby transit.")
                for spec in stay_specs
            ]
        elif accommodation == "Luxury stay":
            recommended_index = 2
    stays = []
    for index, (name, price, best_for, booking) in enumerate(stay_specs):
        stays.append({
            "name": name,
            "price": _money(price),
            "area": profile["stay_area"],
            "best_for": best_for,
            "booking": booking,
            "recommended": index == recommended_index,
        })

    daily_food = food_budget / days
    food = {
        "meals": [
            {"name": "Breakfast", "what": "Bakery, café, or included hotel breakfast", "estimate": _money(daily_food * 0.20), "tip": "Check whether your stay includes breakfast."},
            {"name": "Lunch", "what": f"Market or casual local lunch — try {profile['foods'][0]}", "estimate": _money(daily_food * 0.35), "tip": "Markets are useful for trying several small dishes."},
            {"name": "Dinner", "what": f"Neighborhood restaurant — try {profile['foods'][-1]}", "estimate": _money(daily_food * 0.45), "tip": "Reserve popular restaurants and confirm dietary needs."},
        ],
        "dishes": profile["foods"],
        "dietary_note": "Tell restaurants about allergies, vegetarian/vegan needs, and religious restrictions before ordering.",
    }
    transport = [
        {"title": "Arrival transfer", "detail": "Compare official airport transport with a pre-booked transfer; avoid unofficial solicitors.", "estimate": _money(by_category["Arrival & departure"]["amount"] * 0.60), "tip": "Keep your arrival details offline."},
        {"title": "Getting around", "detail": profile["transport"], "estimate": _money(by_category["Local transport"]["amount"] * 0.70), "tip": "Allow extra time for traffic, security, and walking."},
        {"title": "Day trip / intercity", "detail": profile["day_trip"], "estimate": _money(by_category["Local transport"]["amount"] * 0.30), "tip": "Check return transport before committing to the excursion."},
        {"title": "Accessibility", "detail": "Choose step-free routes where needed and confirm lift, station, and venue accessibility directly.", "estimate": "Ask locally", "tip": "Do not assume a listed attraction is fully accessible."},
    ]
    practical = {
        "Currency": profile["currency"],
        "Language": profile["language"],
        "Emergency": profile["emergency"],
        "Entry & documents": profile["entry"],
        "Weather & clothing": profile["weather"],
        "Health": "Arrange travel insurance and carry any prescribed medication in its original packaging.",
        "Connectivity": "Compare roaming, eSIM, and local SIM options; download offline maps before departure.",
        "Safety": "Use official transport, secure valuables, and keep emergency contacts accessible.",
        "Local etiquette": profile["local_tip"],
    }
    month = start.month
    if month in (12, 1, 2):
        clothing = "Warm coat, thermals, and a waterproof outer layer"
    elif month in (6, 7, 8):
        clothing = "Light breathable clothing, sun hat, and sunscreen"
    else:
        clothing = "Layers, a light jacket, and comfortable walking shoes"
    packing = [
        "Passport/ID, visas, insurance, and offline booking confirmations",
        clothing,
        "Comfortable walking shoes and a second pair for wet weather",
        "Phone charger, power adapter, and offline maps",
        "Prescribed medication, basic first-aid supplies, and travel insurance details",
        "Reusable water bottle, day bag, and a little local cash",
        "A reusable shopping bag and any items needed for planned activities",
    ]
    booking_checklist = [
        {"when": "Now", "task": "Reserve a refundable stay in a well-connected area."},
        {"when": "1–4 weeks before", "task": "Check timed-entry tickets and reserve priority attractions."},
        {"when": "1–4 weeks before", "task": "Arrange arrival/departure transfers and review baggage rules."},
        {"when": "Before departure", "task": "Verify passport, visa, insurance, and entry requirements."},
        {"when": "48 hours before", "task": "Recheck weather, opening hours, transport, and restaurant reservations."},
        {"when": "Each evening", "task": "Confirm the next day's route and save addresses offline."},
    ]
    highlights = [
        profile["tagline"],
        f"A {pace.lower()}-pace plan shaped around {prefs}.",
        f"A practical base: {profile['stay_area']}.",
        f"A protected {format_inr(by_category['Contingency']['amount'])} contingency and a booking checklist included.",
    ]
    summary = (
        f"Your {days}-day {dest} trip is organized around {prefs.lower()}, "
        f"with {group_size} traveler{'s' if group_size != 1 else ''}, a {format_inr(total_budget)} total budget, "
        f"and a {pace.lower()}-pace rhythm. Use the day-by-day route as a flexible framework, "
        "then confirm live details before booking."
    )
    return {
        "mode": "Demo",
        "destination": dest,
        "country": profile["country"],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "num_days": days,
        "travelers": group_size,
        "budget": total_budget,
        "currency": "INR",
        "pace": pace,
        "travel_style": travel_style,
        "accommodation": accommodation,
        "preferences": prefs,
        "summary": summary,
        "highlights": highlights,
        "budget_breakdown": breakdown,
        "nightly_stay": _money(nightly),
        "per_person": _money(total_budget / group_size),
        "days": days_data,
        "stays": stays,
        "food": food,
        "transport": transport,
        "practical": practical,
        "packing": packing,
        "booking_checklist": booking_checklist,
        "assumptions": [
            "Demo mode is an offline planning draft, not live availability or a confirmed booking.",
            "Prices, opening hours, distances, and weather guidance are estimates; verify official sources before booking.",
            "The budget and all planning estimates are shown in Indian rupees (INR); accommodation is estimated per night.",
            "Switch to Full MCP + Ollama mode for tool-assisted live research when configured.",
        ],
    }


def plan_to_markdown(plan: dict[str, Any]) -> str:
    """Render a structured demo plan as a portable, complete Markdown brief."""
    route_title = f"{plan.get('origin', '')} → {plan['destination']}" if plan.get("origin") else plan["destination"]
    lines = [
        f"# {route_title} — {plan['num_days']}-day travel plan",
        "",
        f"**{plan['start_date']} → {plan['end_date']} · {plan['travelers']} traveler(s) · {format_inr(plan['budget'])} total budget**",
        "",
        "> Offline Demo planning draft. Prices and opening details are estimates; verify before booking.",
        "",
        "## Trip overview",
        plan["summary"],
        "",
        "### Highlights",
    ]
    lines.extend(f"- {item}" for item in plan["highlights"])
    lines += ["", "## Budget at a glance", "", "| Category | Estimate | Share | Notes |", "|---|---:|---:|---|"]
    for item in plan["budget_breakdown"]:
        lines.append(f"| {item['category']} | {format_inr(item['amount'])} | {item['percent']}% | {item['note']} |")
    lines += ["", f"**Per person:** {plan['per_person']} · **Estimated nightly stay:** {plan['nightly_stay']}", ""]
    lines += ["## Day-by-day itinerary"]
    for day in plan["days"]:
        lines += ["", f"### Day {day['day']} — {day['theme']} ({day['date']})", ""]
        if day.get("preference_note"):
            lines += [f"*Personalization: {day['preference_note']}*", ""]
        for activity in day["activities"]:
            lines += [
                f"- **{activity['time']} · {activity['title']}**",
                f"  - {activity['description']}",
                f"  - Location: {activity['location']} · Cost: {activity['cost']} · Transport: {activity['transport']}",
                f"  - Tip: {activity['tip']}",
            ]
    lines += ["", "## Accommodation options", ""]
    for stay in plan["stays"]:
        lines += [
            f"### {stay['name']}{' · Recommended' if stay['recommended'] else ''}",
            f"- Estimated price: **{stay['price']} per night**",
            f"- Area: {stay['area']}",
            f"- Best for: {stay['best_for']}",
            f"- Booking check: {stay['booking']}",
            "",
        ]
    lines += ["## Food plan", ""]
    for meal in plan["food"]["meals"]:
        lines.append(f"- **{meal['name']}** — {meal['what']} ({meal['estimate']}): {meal['tip']}")
    lines += ["", "**Dishes to try:** " + ", ".join(plan["food"]["dishes"]), "", plan["food"]["dietary_note"], ""]
    lines += ["## Transportation plan", ""]
    for item in plan["transport"]:
        lines += [f"### {item['title']}", f"- {item['detail']}", f"- Estimate: {item['estimate']} · Tip: {item['tip']}", ""]
    lines += ["## Booking checklist", ""]
    for item in plan["booking_checklist"]:
        lines.append(f"- [ ] **{item['when']}** — {item['task']}")
    lines += ["", "## Packing list", ""]
    lines.extend(f"- [ ] {item}" for item in plan["packing"])
    lines += ["", "## Practical information", ""]
    for key, value in plan["practical"].items():
        lines.append(f"- **{key}:** {value}")
    lines += ["", "## Assumptions & verification", ""]
    lines.extend(f"- {item}" for item in plan["assumptions"])
    lines += ["", "---", "Made with MCP AI Travel Planner · Trip Studio", ""]
    return "\n".join(lines)


def plan_to_ics(plan: dict[str, Any]) -> bytes:
    """Create one all-day calendar event per itinerary day."""
    cal = Calendar()
    cal.add("prodid", "-//MCP AI Travel Planner//Trip Studio//")
    cal.add("version", "2.0")
    for day in plan["days"]:
        day_date = datetime.strptime(day["date"], "%Y-%m-%d").date()
        event = Event()
        event.add("summary", f"Day {day['day']}: {day['theme']} — {plan['destination']}")
        description = "\n".join(
            f"{a['time']} — {a['title']}\n{a['description']}\nLocation: {a['location']}\nCost: {a['cost']}\nTip: {a['tip']}"
            for a in day["activities"]
        )
        event.add("description", description)
        event.add("dtstart", day_date)
        event.add("dtend", day_date + timedelta(days=1))
        event.add("dtstamp", datetime.now())
        cal.add_component(event)
    return cal.to_ical()


def generate_ics_content(plan_text: str, start_date: datetime | date | None = None) -> bytes:
    """Create an ICS file from a raw Full-mode Markdown response.

    This fallback is used for live responses that are not structured dictionaries.
    It recognizes common ``Day 1``, ``### Day 1``, and ``## Day 1`` headings.
    """
    if isinstance(start_date, datetime):
        start = start_date.date()
    elif isinstance(start_date, date):
        start = start_date
    else:
        start = datetime.today().date()

    cal = Calendar()
    cal.add("prodid", "-//MCP AI Travel Planner//Trip Studio//")
    cal.add("version", "2.0")
    heading = re.compile(r"(?im)^\s{0,3}(?:#{1,6}\s*)?Day\s+(\d+)\b[^\n]*$")
    matches = list(heading.finditer(plan_text or ""))
    if not matches:
        event = Event()
        event.add("summary", "Travel itinerary")
        event.add("description", plan_text or "Travel itinerary")
        event.add("dtstart", start)
        event.add("dtend", start + timedelta(days=1))
        event.add("dtstamp", datetime.now())
        cal.add_component(event)
        return cal.to_ical()

    for index, match in enumerate(matches):
        day_number = int(match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(plan_text)
        content = (plan_text[match.end():end]).strip()
        day_date = start + timedelta(days=max(day_number - 1, 0))
        event = Event()
        event.add("summary", f"Day {day_number} itinerary")
        event.add("description", content or match.group(0))
        event.add("dtstart", day_date)
        event.add("dtend", day_date + timedelta(days=1))
        event.add("dtstamp", datetime.now())
        cal.add_component(event)
    return cal.to_ical()


def plan_to_json(plan: dict[str, Any]) -> str:
    return json.dumps(plan, ensure_ascii=False, indent=2)
