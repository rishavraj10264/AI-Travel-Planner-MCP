# ▶️ Run Trip Studio

Trip Studio is a Streamlit app with three tabs: **Trip details**,
**Live places & routes**, and **Weather**.

## Requirements

| Mode | Requirements | Output |
|---|---|---|
| **Demo (offline)** | Python packages from `requirements.txt` | Clearly labeled sample itinerary and exports; estimates only |
| **Full MCP + Ollama** | Node.js/npx, Ollama with a model, and a Google Maps API key | Unverified agent draft with source/verification instructions |
| **Live places & routes** | Google Maps API key with Places API (New) and Routes API | Selected Google places/hotels and returned route distance/duration |

Exact hotel prices and taxi fares require a booking/transport provider or a
user-entered provider quote. Google Routes does not provide taxi fares.

## Setup

```bash
cd mcp_ai_agents/ai_travel_planner_mcp_agent_team
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Or use the launcher:

```bash
./run.sh
```

Open **http://localhost:8501**. The server binds to `0.0.0.0:8501` by default.

## Quick workflow

### Offline Demo

1. Leave the sidebar in **Demo (offline — no keys needed)** mode.
2. Enter **From**, **To / destination**, dates, days, travelers, and budget.
3. Click **Create trip plan**.
4. Review the sample warning and download Markdown, ICS, or JSON.

Demo requires no keys, Ollama, MCP servers, or internet connection. It cannot
provide exact live places, hotel prices, or fares.

### Live Google places, hotels, and routes

1. Open **Live places & routes** and enter your Google Maps API key, or set
   `GOOGLE_MAPS_API_KEY`.
2. Enter a pickup point and place, then click **Search places**.
3. Select the exact Google match and click **Load place & route**.
4. Add places in visit order with **Add to route**, then click **Calculate route**.
5. Use **Hotel & exact nightly price** to select a hotel and enter its booking
   provider's nightly price and source.
6. Use **Optional provider prices** for place or per-leg travel quotes. A travel
   total appears only when every leg has a quote.

The **Trip details → Live trip result** section shows the saved live information.
Downloads are available for generated plans and can include saved live details.

### Full MCP + Ollama

Start the external services first:

```bash
ollama serve
ollama pull llama3.1:8b
```

Then select **Full MCP + Ollama** in the sidebar, configure the model/host and
Google Maps key, and click **Create trip plan**. Node.js/npx must be available for
the MCP servers. Full-mode text is an **unverified agent draft**, not a confirmed
booking.

Optional environment variables:

- `GOOGLE_MAPS_API_KEY`
- `GOOGLE_API_KEY` and `GOOGLE_CSE_ID` for optional Google Search tools
- `OLLAMA_MODEL`
- `OLLAMA_HOST`

## Weather

Open **Weather** and click **Get weather**. Open-Meteo requires internet access but
no API key. If the request fails, the app reports the error and does not substitute
invented conditions.

## Troubleshooting

- **Google TLS/network error:** the preview sandbox may block Google hosts. Run on
  your computer or another network with Google API access. This happens before
  Google validates the key or billing.
- **Google HTTP error:** check the API key, billing, and enabled **Places API
  (New)** and **Routes API**. Place Photos uses Places API; optional map images use
  Maps Static API.
- **Import errors:** recreate the virtual environment and reinstall
  `requirements.txt`. Keep `agno==2.2.11` and `mcp>=1.8,<2` compatible.
- **Ollama connection error:** run `ollama serve` and pull the selected model.
- **MCP/npx error:** verify Node.js, npx, and internet access. First use may download
  MCP packages.
- **Weather error:** check internet access; Open-Meteo needs no key.
- **Port busy:** use `streamlit run app.py --server.port 8502`.

## Quick validation

From this directory, using the project virtual environment:

```bash
python -m py_compile app.py maps_service.py planner.py weather_service.py
pip check
bash -n run.sh
```

For a UI smoke test, start the app and verify the three tabs, Demo generation and
downloads, live-tab key entry, and weather error handling. Live provider results
still require a network with access to the relevant services.
