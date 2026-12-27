# ✈️ Trip Studio — MCP AI Travel Planner

A polished Streamlit travel dashboard that turns a **From / To** route, dates,
budget, and travel style into a complete, portable trip briefing.

The page is designed to answer the practical questions in one place: **where to
stay, what to do each day, how to get around, where to eat, what will it cost,
what to book, what to pack, and what to check before departure.**

## What is included

- **Clean three-section page:** Trip details, Live places & routes, and Weather.
- **Short trip form:** From, To / destination, dates, days, travelers, and INR
  budget; optional preferences are collapsed.
- **Compact itinerary:** essential schedule items and a collapsible budget
  breakdown, without the old sample dashboard or redundant sections.
- **Live Google places and routes:** selectable real place names, hotel matches,
  photos, route legs, directions, and clearly sourced provider quotes.
- **Live trip result:** the selected places to visit, exact hotel name/address,
  quoted nightly hotel price, and exact travel cost for each quoted leg.
- **Current weather and trip forecast** from Open-Meteo.
- **Portable exports:** Markdown, ICS calendar, and JSON trip data.
- **Two planner modes:** offline Demo and optional Full MCP + Ollama in the sidebar.

> **Demo mode is an offline planning draft, not live availability.** It includes
> curated inspiration for several destinations and a clearly labeled generic
> fallback for other destinations. Prices, opening hours, distances, and weather
> guidance are estimates. **Demo cannot provide exact places, fares, or hotel
> prices.** Use Live places & routes for provider data, or Full mode for
> tool-assisted research when configured.

## Quick start — no keys needed

```bash
cd mcp_ai_agents/ai_travel_planner_mcp_agent_team

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Or run the launcher:

```bash
./run.sh
```

Open **http://localhost:8501**. The app opens in **Demo (offline — no keys
needed)** mode with a clean trip-details form; no sample itinerary is shown
automatically. Enter your details and click **Create trip plan** to generate an
offline draft. Enter both **From** and **To / destination** to keep the route
context visible in the result and exports. Use the other two tabs for live
places/routes, hotel quotes, and current weather.

## Full MCP + Ollama mode

Full mode keeps the original Agno + Ollama + MCP architecture and asks the agent
for a more complete, source-aware trip briefing.

Prerequisites:

1. **Node.js/npx** for the Airbnb and travel-planner MCP servers.
2. **Ollama** running with a model pulled:

   ```bash
   ollama serve
   ollama pull llama3.1:8b
   ```

   The model and optional host can be changed in the sidebar or with
   `OLLAMA_MODEL` and `OLLAMA_HOST`.
3. **Google Maps API key** from [Google Cloud Console](https://console.cloud.google.com/apis/credentials).
   Enter it in the sidebar or set `GOOGLE_MAPS_API_KEY`.
4. Optional Google Search credentials: `GOOGLE_API_KEY` and `GOOGLE_CSE_ID`.

Select **Full MCP + Ollama** in the sidebar, enter the required settings, and
click **Create trip plan**. The agent is instructed to use available
tools, include sources for live facts, and leave exact values unavailable when a
provider did not supply them. No OpenAI API key is required.

## Live Google places, exact routes, and quoted fares

Open the **Live places & routes** tab. Enter your own Google Maps API key (or set
`GOOGLE_MAPS_API_KEY`), a full pickup address, and a place name or address. Click
**Search places**, then choose the exact Google match from the displayed
candidates. Click **Load place & route**.

The result card shows the selected Google place name, address, coordinates,
rating, opening hours when available, a place photo with attribution, and a
Google Maps link. Photos are fetched by the server so the API key is not embedded
in browser image URLs. The route card shows the road distance, duration, and
turn-by-turn steps returned by Google Routes. Addresses and place IDs are sent as
top-level Routes waypoint fields; coordinates use `location.latLng`.

To build a multi-stop itinerary, click **Add to route** after each selected place.
Add stops in visit order, optionally enter provider-confirmed prices in the
collapsed price editor, and click **Calculate route**. Each leg uses the
previous selected place's coordinates, avoiding another ambiguous text search.
The live route and its values are included in the **Live places & routes** tab and
Markdown/JSON downloads.

Under **Hotel & exact nightly price**, search Google Places for a hotel, choose
the exact match, and load it. Enter the nightly amount and source from the hotel's
booking provider. The hotel name/address comes from Google Places; the price is
labeled as a traveler-entered provider quote, not a Google price.

The **Trip details → Live trip result** summarizes the From/To route, selected
places to visit, hotel name and quoted nightly price, and travel cost for every
leg. A travel total appears only when all legs have provider-confirmed quotes;
otherwise it remains unavailable.

Enable **Places API (New)** and **Routes API** in Google Cloud. Place Photos uses
the Places API. The optional map image uses **Maps Static API**; if it is not
enabled, the place photo and Google Maps link still work. The Directions link
opens the route in Google Maps.

**Fare and exact-price limitation:** Google Routes provides distance and duration,
not a taxi quote. The live UI does **not** calculate or display a taxi estimate.
Optionally enter the exact amount shown by your taxi app and its source; it is
labeled as a user-supplied quote, not independently verified. Hotel, attraction,
restaurant, and other prices must come from their provider or booking page. Blank
price fields remain **unavailable** rather than being filled with invented amounts.

## Current weather and trip forecast

Open the **Weather** tab and click **Get weather**.
Open-Meteo provides current conditions and daily forecasts **without an API key**.
The report includes temperature, feels-like temperature, humidity, precipitation,
wind, weather conditions, trip-day forecasts, and packing recommendations.

An internet connection is required. If the service is unreachable, the app shows
the error and does not invent weather values. The matching **Weather** tab and
Markdown/JSON exports include the report; forecasts outside the available window
are labeled instead of being guessed.

**Exact-price note:** Demo itinerary amounts are estimates and are labeled as an
offline sample. Exact hotel, attraction, restaurant, and taxi prices require live
provider or booking data. The live workflow leaves missing prices unavailable and
only displays a taxi amount when you enter a quote from a taxi app or driver.

## Output tabs and downloads

The main page has three tabs:

1. **Trip details** — the From/To form, live trip result, compact itinerary, budget details, and downloads.
2. **Live places & routes** — selected Google places/hotels, photos, route legs, and optional provider quotes.
3. **Weather** — current conditions and trip-day forecast; packing tips are collapsed.

Full-mode responses appear as the itinerary in **Trip details**. The complete
response and all planning details remain available in the downloads.

Use the download buttons below the itinerary to save:

- `destination-trip-plan.md` — a complete readable trip briefing.
- `destination-calendar.ics` — one all-day calendar event per itinerary day.
- `destination-trip-data.json` — structured data for other tools.

## Project structure

```text
├── app.py                 # Streamlit dashboard, UI, and Full-mode agent
├── planner.py             # Demo planning, profiles, budgets, and exports
├── maps_service.py        # Server-side Google Places, Photos, and Routes integration
├── weather_service.py     # Key-free Open-Meteo current weather and forecasts
├── requirements.txt       # Pinned compatible Python dependencies
├── run.sh                 # One-command local launcher
├── RUN.md                 # Detailed run and troubleshooting guide
├── assets/trip_studio_hero.jpg # Compact header artwork
└── .streamlit/config.toml # Server and visual theme
```

## Troubleshooting

- **`ModuleNotFoundError` or agent import errors:** create a fresh venv and
  reinstall `requirements.txt`. The pinned `agno==2.2.11` and `mcp>=1.8,<2`
  combination is intentional.
- **Full mode cannot reach Ollama:** run `ollama serve` and pull the selected
  model, or use Demo mode.
- **Full mode MCP/npx errors:** check `node --version` and internet access; npx
  downloads MCP packages on first use.
- **Google Maps `HTTP network error` / TLS connection closed:** the preview
  sandbox blocks outbound connections to `places.googleapis.com` and
  `routes.googleapis.com`. This happens before Google validates the key or
  billing. Run `./run.sh` on your computer or another host with Google API
  access, then enter your key in the app and retry.
- **Port already in use:** run `streamlit run app.py --server.port 8502`.

See [RUN.md](RUN.md) for the compact operational guide.
