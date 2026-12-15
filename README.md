# Render API client

Set `API_KEY` in the environment, edit `.config`, and run the app from this
directory:

```sh
export API_KEY="your-api-key"
python -m src
```

`.config` is JSON with `api_url`, `endpoint`, `start_date`, `end_date`, and
`output_directory`. Set provider-specific query values under `request_params`
(for example, `{"query": "London"}` for the Weatherstack current endpoint).
Dates must be valid ISO calendar dates, and the start date must not be after
the end date.

To inspect an endpoint's response status and JSON shape without printing
response values or credentials, run:

```sh
python -m src.testapiresponse
```

The client writes date-partitioned JSONL files, `quarantine.jsonl`, and
`run_summary.json` into the output directory. External post-processing is
optional. Add a command list containing `{file}` to `.config` to run it once
per date-partitioned JSONL file; for example:

```json
"external_command": ["validator", "--input", "{file}"],
"external_command_timeout_seconds": 30
```

Each command's exit code and timeout status are included in the run summary.