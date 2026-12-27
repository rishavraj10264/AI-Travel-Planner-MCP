# AI Travel Planner MCP Agent Team

This repository section contains **Trip Studio**, a Streamlit travel planner for
creating trip drafts and exploring live Google Places, hotel matches, routes, and
weather.

## Project documentation

- [Trip Studio README](mcp_ai_agents/ai_travel_planner_mcp_agent_team/README.md)
- [Run and troubleshooting guide](mcp_ai_agents/ai_travel_planner_mcp_agent_team/RUN.md)

## Quick start

```bash
cd mcp_ai_agents/ai_travel_planner_mcp_agent_team
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Alternatively, run `./run.sh` from the project directory. Open
**http://localhost:8501**.

## Features

- From/To trip details, dates, travelers, and INR budget.
- Offline Demo plans with clearly labeled estimates.
- Optional Full MCP + Ollama agent research.
- Selectable Google Places and hotel matches with addresses and available photos.
- Google Routes distance and driving-duration information.
- Provider-quote fields for hotel, activity, and travel-leg prices.
- Open-Meteo current conditions and trip-day forecasts.
- Markdown, ICS calendar, and JSON downloads for generated plans.

## Important limitations

- **Demo output is an offline sample, not live data.** Its places and prices are
  estimates.
- **Full MCP output is an unverified agent draft.** Confirm places, hotels, fares,
  and prices with their providers.
- **Google Places** can supply selected place/hotel names and addresses.
- **Google Routes** supplies returned road distance and duration, **not a taxi
  fare**.
- Exact hotel prices and taxi fares require a booking/transport provider or an
  explicitly labeled user quote. Missing values remain unavailable instead of
  being invented.
- Live Google and Open-Meteo requests require network access. The preview sandbox
  has previously blocked Google TLS connections.

## Configuration

For live Google results, enter your own Google Maps API key in the
**Live places & routes** tab or configure `GOOGLE_MAPS_API_KEY`. Enable
**Places API (New)** and **Routes API** in Google Cloud. Optional map images use
**Maps Static API**.

Full MCP + Ollama mode additionally requires Node.js/npx, Ollama with a pulled
model, and the configured MCP servers. Optional environment variables include
`OLLAMA_MODEL`, `OLLAMA_HOST`, `GOOGLE_API_KEY`, and `GOOGLE_CSE_ID`.

Do not paste API keys into chat or commit them to Git.

## Project files

```text
mcp_ai_agents/ai_travel_planner_mcp_agent_team/
├── app.py
├── planner.py
├── maps_service.py
├── weather_service.py
├── requirements.txt
├── run.sh
├── README.md
├── RUN.md
├── assets/trip_studio_hero.jpg
└── .streamlit/config.toml
```

See the [project README](mcp_ai_agents/ai_travel_planner_mcp_agent_team/README.md)
for the complete workflow and the [run guide](mcp_ai_agents/ai_travel_planner_mcp_agent_team/RUN.md)
for troubleshooting.
