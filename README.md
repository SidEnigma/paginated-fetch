# Render API client

Set `API_KEY` in the environment or `.env`, edit `.config`, and run the app from
this directory:

```sh
export API_KEY="your-api-key"
python -m src
```

`.config` remains configured for the Weatherstack `current` endpoint:

```json
{
  "api_url": "https://api.apilayer.net/weatherstack/",
  "endpoint": "current",
  "cities": ["Dublin", "Paris", "Tokyo"],
  "max_concurrency": 1,
  "output_directory": "output"
}
```

The pipeline sends one `query` request for each configured city. Successful
responses are appended to `weather_observations.csv`; provider or HTTP failures
are written to `quarantine.jsonl`.

Each run fetches one Weatherstack current snapshot and appends one row to
`weather_observations.csv` in `output_directory`. The CSV contains `date`,
`country`,
`region`, `observation_time`, `temperature`, `weather_code`, `sunrise`,
`sunset`, `co`, `pm2_5`, `wind_speed`, `pressure`, `precip`, `humidity`, and
`cloudcover`.

The `current` response is a single snapshot and does not contain historical or
hourly arrays. Run the pipeline repeatedly with a scheduler if hourly observations
are needed.

To inspect the endpoint's status and top-level JSON shape without printing
response values or credentials, run:

```sh
python -m src.testapiresponse
```

Invalid responses are written to `quarantine.jsonl`. Run metrics are written to
`run_summary.json`. External post-processing is optional. Add a command list
containing `{file}` to `.config` to run it once for the generated CSV:

```json
"external_command": ["validator", "--input", "{file}"],
"external_command_timeout_seconds": 30
```

Each command's exit code and timeout status are included in the run summary.