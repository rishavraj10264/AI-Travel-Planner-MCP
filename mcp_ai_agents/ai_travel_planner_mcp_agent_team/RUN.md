# ▶️ Run Trip Studio

Trip Studio is a Streamlit web app with two modes:

| Mode | Requirements | Result |
|---|---|---|
| **Demo (offline — no keys needed)** | Python and the packages in `requirements.txt` | Compact offline itinerary and exports after you create a plan |
| **Full MCP + Ollama** | Node.js/npx, Ollama + a pulled model, Google Maps API key | Tool-assisted research and a detailed Markdown trip briefing |

## Demo: fastest start

```bash
cd mcp_ai_agents/ai_travel_planner_mcp_agent_team
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Alternatively, run `./run.sh` to create the environment and start the app.

Open **http://localhost:8501**. The page starts with a clean form and no automatic
sample itinerary. Enter **From** and **To / destination**, then your travel details,
and click **Create trip plan**. Use the three
main tabs—Trip details, Live places & routes, and Weather—and download Markdown,
ICS, or JSON below the itinerary.

Demo mode needs **no API keys, Ollama, MCP servers, or internet connection**.
Its content is an offline planning draft with estimates, not live bookings. It
cannot provide exact places, fares, or hotel prices; use the Live places & routes
tab for provider-backed place and route data. Exact hotel and fare amounts still
require a provider quote.

## Full MCP + Ollama

Install and start the prerequisites:

```bash
# Node.js must provide npx; then Ollama must be running with a model.
ollama serve
ollama pull llama3.1:8b
```

Get a Google Maps API key from the
[Google Cloud Console](https://console.cloud.google.com/apis/credentials).
Enter it in the sidebar, or set `GOOGLE_MAPS_API_KEY`. The model and host can
be changed in the sidebar or with `OLLAMA_MODEL` and `OLLAMA_HOST`.

Optional Google Search credentials are `GOOGLE_API_KEY` and `GOOGLE_CSE_ID`.
Without them, Full mode can still use the MCP tools.

Start the app as above, select **Full MCP + Ollama** in the sidebar, and click
**Create trip plan**. No OpenAI key is used.

## What changed in this version

- Simplified the page to a compact header, short From/To trip form, focused itinerary, and three main tabs.
- Added a live result with selected place names, exact hotel name/address, and clearly sourced hotel/travel quotes.
- Standardized budgets and planning estimates in INR (₹), including Indian digit grouping.
- Added richer offline planning profiles and a generic destination fallback.
- Added group size, pace, travel style, stay preference, and interests.
- Added budget visuals, booking/packing checklists, practical guidance, and
  Markdown/ICS/JSON exports.
- Kept the UI visible without API keys and retained a working offline demo.
- Improved the Full-mode prompt to request sources, distances, reservations,
  alternatives, and explicit unavailable states instead of invented exact values.
- Fixed dependency pins and the MCP cleanup guard from the earlier version.

## Live Google places and exact routes

Open the **Live places & routes** tab and enter your own Google Maps API
key, a full pickup address, and a place name/address. Enable **Places API (New)**
and **Routes API** in Google Cloud; Place Photos uses Places API. The optional
map image uses Maps Static API.

Click **Search places**, choose the exact Google match from the candidates,
and click **Load place & route**. The result shows the real place,
address, coordinates, photo, Google Maps link, road distance, duration, and route
steps. To create a multi-stop itinerary, add each selected place in visit order
and click **Calculate route**. Optional price fields accept
only provider-confirmed amounts; blank fields stay unavailable.

Use **Hotel & exact nightly price** to search and select a real Google Places
hotel. Enter its nightly amount and booking-page source separately: Google Places
confirms the hotel name/address, not its price. The **Trip details → Live trip
result** shows the hotel, selected places, and each travel quote. A travel total
is shown only when every leg has a quote; otherwise it stays unavailable.

The live UI does **not** calculate taxi estimates. Google Routes does not provide
a taxi fare. If you have an exact quote, enter its amount and source for the
relevant leg; it will be labeled as a user-supplied provider quote, not
independently verified. Obtain hotel, attraction, restaurant, and other exact
prices from their providers.

## Current weather

Open the **Weather** tab and click **Get weather**.
Open-Meteo needs no API key, but the app needs internet access. The report shows
current conditions, trip-day forecasts, and packing recommendations. Matching
weather is included in the Weather tab and Markdown/JSON exports. If the service
is unreachable, the app shows an error instead of inventing conditions.

Exact hotel, attraction, restaurant, and taxi prices require live provider data;
offline planning estimates are labeled as estimates, and missing live prices are
left unavailable rather than invented.

## Troubleshooting

- **Import errors:** recreate the venv and reinstall `requirements.txt`.
- **Ollama connection errors:** run `ollama serve` and pull the selected model.
- **MCP/npx errors:** verify Node.js and internet access; first use downloads
  the MCP packages.
- **Weather lookup errors:** check internet access. Open-Meteo needs no key;
  the app will not substitute fabricated weather data.
- **Google Maps `HTTP network error` / TLS connection closed:** the preview
  sandbox blocks outbound connections to `places.googleapis.com` and
  `routes.googleapis.com`. This happens before Google validates the key or
  billing. Run `./run.sh` on your computer or another host with Google API
  access, then enter your key in the app and retry. If Google responds with an
  HTTP error instead, check the key, billing, and enabled APIs.
- **Port busy:** use `streamlit run app.py --server.port 8502`.
