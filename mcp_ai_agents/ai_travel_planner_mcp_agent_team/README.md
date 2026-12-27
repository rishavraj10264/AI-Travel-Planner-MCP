# ✈️ Trip Studio — MCP AI Travel Planner

Trip Studio is a Streamlit travel planner with three tabs:

1. **Trip details** — trip inputs, generated plans, live results, and downloads.
2. **Live places & routes** — Google Places, hotel matches, routes, and provider quotes.
3. **Weather** — current conditions and trip-day forecasts from Open-Meteo.

## What is included

- **From / To trip form:** origin, destination, dates, days, travelers, INR budget,
  pace, travel style, stay preference, and interests.
- **Offline Demo mode:** a clearly labeled sample itinerary with estimated prices.
- **Full MCP + Ollama mode:** optional tool-assisted research using Agno, MCP
  servers, and a local Ollama model.
- **Live Google workflow:** selectable place and hotel matches, addresses,
  coordinates, photos when available, and Routes API distance/duration.
- **Live result summary:** selected places, hotel details, and clearly sourced
  hotel/travel quotes.
- **Weather lookup:** current conditions, forecasts, and packing suggestions.
- **Portable exports:** Markdown, ICS calendar, and JSON for generated plans.

## Important data rules

> **Demo is not live data.** Its attractions, stay suggestions, transport, and
> prices are illustrative estimates. It cannot provide exact places, fares, or
> hotel prices.
>
> **Full MCP output is an unverified agent draft.** It is collapsed in the UI and
> labeled in exports. Confirm every place, hotel, fare, and price with its provider.
>
> **Google Places and Google Routes have different capabilities.** Places can
> supply selected place/hotel names and addresses. Routes supplies returned road
> distance and driving duration, **not a taxi fare**. Exact hotel prices and taxi
> fares require a booking/transport provider or an explicitly labeled user quote.
> Missing values remain **unavailable** instead of being invented.

Live Google and Open-Meteo requests require network access. The preview sandbox
has previously blocked Google TLS connections; run the app on a network with
Google API access if you see a TLS/network error.

## Quick start

```bash
cd mcp_ai_agents/ai_travel_planner_mcp_agent_team

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Alternatively, run the launcher:

```bash
./run.sh
```

Open **http://localhost:8501**. Demo mode works without API keys, Ollama, MCP
servers, or internet access. The app does not automatically generate a sample
itinerary.

## Build a live place and route result

1. Open **Live places & routes**.
2. Enter your Google Maps API key in **Google Maps API key for live lookup**, or
   set `GOOGLE_MAPS_API_KEY`. In Full mode, the sidebar key can also be used.
3. Enter **From / pickup point** and a place name or address.
4. Click **Search places**, choose the exact Google match, and click
   **Load place & route**.
5. Click **Add to route** for each selected place in visit order, then click
   **Calculate route**.

The result shows the selected Google place name, address, coordinates, available
photo/attribution, Google Maps link, and returned route distance, duration, and
steps. The **Trip details → Live trip result** section collects the live places,
hotel, and travel information.

### Hotel details and price

Expand **Hotel & exact nightly price**:

1. Search for a hotel, select the exact Google Places match, and load it.
2. Enter the nightly amount and booking-page/source from your hotel provider.

Google Places can confirm the hotel name/address; it does not provide the exact
nightly price. The price is stored as a traveler-entered provider quote.

### Travel and activity prices

Expand **Optional provider prices** in the route builder to enter provider-confirmed
amounts for selected places or individual travel legs. A quoted travel total is
shown only when every leg has a quote. Google Routes distance/duration is never
used as a fare.

## Planner modes

### Demo — offline sample

Demo needs no API keys, Ollama, MCP servers, or internet connection. Enter the
trip details and click **Create trip plan** to generate an offline sample with
Markdown/ICS/JSON downloads. Its estimates are not bookings or verified prices.

### Full MCP + Ollama — optional agent research

Full mode requires:

- Node.js/npx for the configured Airbnb and travel-planner MCP servers.
- Ollama running with a model, for example:

  ```bash
  ollama serve
  ollama pull llama3.1:8b
  ```

- A Google Maps API key for Full mode and Maps-related tools, entered in the
  sidebar, the Live tab, or through `GOOGLE_MAPS_API_KEY`.
- Optional Google Search credentials: `GOOGLE_API_KEY` and `GOOGLE_CSE_ID`.

`OLLAMA_MODEL` and `OLLAMA_HOST` can override the model and host. Full-mode output
is an agent draft, not a verified booking; check sources and provider availability
before using it.

## Weather

Open **Weather** and click **Get weather**. Open-Meteo does not require an API key,
but the app needs internet access. The report can include current conditions,
trip-day forecasts, and packing tips. If the service is unavailable, the app shows
an error rather than inventing weather values. Forecasts outside the available
window are labeled instead of guessed.

## Downloads

Downloads are available for a generated trip plan. The buttons provide:

- `destination-trip-plan.md` — readable trip briefing.
- `destination-calendar.ics` — calendar events for itinerary days.
- `destination-trip-data.json` — structured trip data.

When present, saved weather, Google place research, live routes, and hotel quote
details are appended to the Markdown/JSON exports. Full-mode drafts include an
unverified-draft notice.

## Project structure

```text
├── app.py                  # Streamlit UI, planner modes, Maps/weather workflows, exports
├── planner.py              # Demo profiles, INR budgets, Markdown/ICS/JSON exports
├── maps_service.py         # Google Places, Photos, and Routes server integration
├── weather_service.py      # Open-Meteo geocoding, current weather, and forecasts
├── requirements.txt        # Python dependencies and compatible agent pins
├── run.sh                  # One-command local launcher
├── README.md               # Feature, setup, and data-source guide
├── RUN.md                  # Operational run and troubleshooting guide
├── assets/trip_studio_hero.jpg
└── .streamlit/config.toml  # Server and visual configuration
```

## Configuration and security

- Enable **Places API (New)** and **Routes API** in Google Cloud. Place Photos uses
  Places API; the optional map image uses **Maps Static API**.
- Enter API keys directly in the app or configure environment variables. Do not
  paste keys into chat or commit them to Git.
- The server fetches place photos so API keys are not embedded in browser image
  URLs.

## Troubleshooting

- **Google TLS/network error:** the sandbox may block outbound Google connections.
  Run locally or on another host with Google access; this error does not validate
  the key or billing.
- **Google HTTP error:** check the key, billing, and enabled Places/Routes APIs.
- **Import errors:** recreate the virtual environment and reinstall
  `requirements.txt`. The `agno==2.2.11` and `mcp>=1.8,<2` pins are intentional.
- **Full mode cannot reach Ollama/MCP:** start Ollama, pull the model, and verify
  Node.js/npx and internet access, or use Demo mode.
- **Weather lookup error:** check internet access; Open-Meteo needs no key.
- **Port already in use:** run
  `streamlit run app.py --server.port 8502`.

See [RUN.md](RUN.md) for the operational quick reference.
