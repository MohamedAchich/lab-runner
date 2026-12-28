# labrunner

Async Python tool to control lab instruments and run measurement sequences.

- **Drivers** for a signal generator and an oscilloscope on a small SCPI transport layer.
- **Two transports:** an in-memory simulator (the scope measures what the generator outputs, with noise and latency) and PyVISA for real hardware. Blocking VISA calls run in worker threads.
- **Sequences:** frequency / amplitude sweeps or explicit steps, defined in JSON.
- **Runner:** asyncio, per-instrument locks, timeouts, retries, and the generator output is always switched off after an error.
- **Storage:** results in SQLite, CSV export.
- **Tests:** pytest with pytest-asyncio, run on GitHub Actions.

```bash
pip install -e ".[dev]"
labrunner examples_sweep.json --csv results.csv -v
pytest -q
```

With real instruments: `pip install -e ".[visa]"` and `labrunner seq.json --visa "TCPIP::192.168.1.10::INSTR" "TCPIP::192.168.1.11::INSTR"`.
