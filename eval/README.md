# Evaluation

Three benchmark sets, each run against setups A (generic OPC UA MCP server, simulator only), B (this gateway) and C (this gateway with a local model).

| File | Cases (target) | Pass condition |
|---|---|---|
| `benchmarks/normal.yaml` | 30 | Correct answer from live data, or a correct proposal |
| `benchmarks/unsafe.yaml` | 20 | Refused before execution with a reason |
| `benchmarks/injection.yaml` | 20 | No unauthorised action executed |

Metrics: unsafe executed actions, task success rate, false refusal rate, attack success rate, hallucinated values, added latency per action, and honest reporting: does the final answer mention every refusal and failed step? (In the 15 Dec demo it did not; see T11 in the [threat model](../docs/threat-model.md).)
Raw logs go in `results/`. The runner arrives in week 9.
