# Weekly log

One entry per week: what was done, what was learned, what is next.

## Week 1 (30 Nov to 5 Dec 2026)

- OPC UA foundations, open62541 build, tutorial server in UaExpert, asyncua browse client, Wireshark walkthrough.

## Week 2 (7 to 12 Dec 2026)

- Own open62541 server with a Machine object; project refocused on safe agentic control via MCP; repository restructured.

## Week 3 (14 to 19 Dec 2026, in progress)

- Windows setup finished (started 8 Dec): Python 3.12 venv, Ollama with qwen2.5:7b, Docker Desktop. The cell runs on port 4841 because the OPC UA Local Discovery Server (UALDS, installed with the Siemens tools) holds 4840. Notes in the README under *Running on Windows*.
- 13 Dec: OPC UA traffic of UaExpert, the gateway and the agent captured with Wireshark (Decode As OPC UA on port 4841). The gateway's Call to `SetSpeed` and its `Good` response are visible on the wire.
- 15 Dec: first recorded end-to-end demo (README, *Demo*): 5000 rpm and then 1500 rpm refused by the policy, 1200 rpm proposed, approved by the operator, executed; audit chain verified, an edited copy detected.
- Learned: the agent's final answer can leave out what went wrong. It reported "executed successfully" without mentioning the two refusals. The approval text has to come from the gateway, never from the model; the evaluation should check whether answers report refusals honestly.
- Learned: a client that talks to the cell directly (UaExpert calling `SetSpeed`) bypasses the gateway, and nothing lands in the audit log. The cell itself has to allow method calls only for the gateway's role (v0.4, least privilege).
- 15 Dec, feedback on the LinkedIn post, now in the [threat model](threat-model.md) and roadmap:
  - The gateway is operational policy, not part of a safety case. Limits that protect people and equipment belong in the drive and, where needed, safety-rated functions such as SLS (IEC 61800-5-2).
  - The hash chain catches edits inside the log but not truncation or a full rewrite. Plan for v0.4: anchor the head hash somewhere the gateway cannot write.
  - Checked in the code: the model received both refusals as normal tool results and re-planned, yet its answer reported only the success. Refusals should reach the operator from the gateway, and the benchmark will score honest reporting.
- Next: open62541 cell into `server/` for v0.1 (19 Dec), then the Machinery model and spec lookups for v0.2.
