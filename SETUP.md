# Setup on a new laptop

Everything you need to move this project to another machine and carry on where you left off.
Tested target: **Ubuntu 24.04** (native or dual boot). On Windows, use **WSL2 with Ubuntu 24.04** for everything except UaExpert.

---

## 1. Project at a glance

| | |
|---|---|
| Project | Safe Agentic AI Control via MCP (OPC UA case study) |
| Repository | https://github.com/nikspolaroid/safe-agentic-mcp-opcua |
| Schedule | Mon to Sat, 3 to 4 h a day, push every working day, 30 Nov 2026 to 6 Feb 2027 |
| Current release | v0.1 Plant, due Sat 19 Dec 2026 |
| Plan and slides | In the Claude project "Research: OPC UA/ Industry 4.0 Case study" |

## 2. Install the tools

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip build-essential cmake \
     wireshark docker.io docker-compose-v2
sudo usermod -aG docker,wireshark "$USER"     # log out and back in afterwards
```

| Tool | Why | How |
|---|---|---|
| Python 3.11 or newer | Gateway, simulator, agent, tests | `python3 --version` (Ubuntu 24.04 ships 3.12) |
| Ollama | Local AI model for the LangGraph agent | `curl -fsSL https://ollama.com/install.sh \| sh` then `ollama pull qwen2.5:7b` |
| open62541 | The C OPC UA server in `server/` | Section 6 |
| UaExpert | Graphical OPC UA client | Free download from unified-automation.com (registration needed) |
| Wireshark | Look at OPC UA traffic | Installed above; filter `opcua` |
| Docker | Grafana, InfluxDB, Mosquitto, simulator image | Installed above |
| .NET 10 SDK (optional) | OPC Foundation's generic MCP server, the "no safety" baseline (week 4) | dotnet.microsoft.com |
| VS Code (optional) | Editor; also works as an MCP client | code.visualstudio.com |

## 3. Get the code

```bash
git clone https://github.com/nikspolaroid/safe-agentic-mcp-opcua.git
cd safe-agentic-mcp-opcua

# Commit as yourself, with your GitHub no-reply address
git config user.name  "nikspolaroid"
git config user.email "206416511+nikspolaroid@users.noreply.github.com"
```

Sign in to GitHub on the new laptop for pushing, for example with the GitHub CLI: `sudo apt install gh && gh auth login`.

## 4. Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,agent]"
pytest -q            # expect: 28 passed
ruff check .         # expect: All checks passed!
```

## 5. Run it

Open three terminals, each with `source .venv/bin/activate` in the project folder.

```bash
# Terminal 1: the simulated cell (Motor2 overheats after a few seconds)
cell-sim --fault Motor2
#   other options: plain `cell-sim`, or `cell-sim --inject` for the prompt-injection test

# Terminal 2: chat with the LangGraph agent (starts the MCP gateway itself)
safe-mcp-agent
#   try: "Why did Motor2 stop?"   "Raise Motor1 to 1100 rpm."   "Set Motor1 to 5000 rpm."
#   when it proposes a change, the terminal asks you to approve it

# Terminal 3: operator tools
safe-mcp-admin list          # pending proposals
safe-mcp-admin stop          # kill switch on;  `resume` turns it off
safe-mcp-admin verify-log    # check the audit log has not been changed
```

Runtime files (proposals, audit log, kill switch) go in `state/`, which git ignores. Settings come from environment variables:

| Variable | Default |
|---|---|
| `OPCUA_URL` | `opc.tcp://localhost:4840/safe-cell/` |
| `POLICY_PATH` | `policies/default.yaml` |
| `STATE_DIR` | `state/` |
| `OLLAMA_MODEL` | `qwen2.5:7b` |
| `DRY_RUN` | `false` |

To use the gateway from another MCP client (Claude Desktop, VS Code), point it at the `safe-mcp-opcua` command; the README has the JSON snippet.

## 6. Build open62541 (for `server/`)

Check the latest release tag on github.com/open62541/open62541/releases and use it in place of `v1.4.x`.

```bash
cd ~ && git clone --branch v1.4.x --depth 1 https://github.com/open62541/open62541.git
cd open62541 && mkdir build && cd build
cmake -DCMAKE_BUILD_TYPE=Release -DUA_ENABLE_AMALGAMATION=OFF -DUA_BUILD_EXAMPLES=ON ..
make -j"$(nproc)" && sudo make install && sudo ldconfig
```

Then copy your weeks 1 to 2 server code from the old laptop into `server/` and commit it. It should expose the same nodes as the simulator (see `server/README.md`) so the gateway works with both.

## 7. Move your work from the old laptop

1. On the old laptop: `git status`, commit anything left, and `git push`.
2. Copy anything git does not hold: your open62541 server code if it lives elsewhere, Wireshark captures, screenshots, notes.
3. Never copy `state/`, `.venv/` or certificate and key files through git. `.gitignore` already blocks them.
4. On the new laptop: sections 2 to 5, then `pytest -q`.

## 8. Where you are and what is next

Done:

- Week 1: OPC UA basics, open62541 build, UaExpert, asyncua browse client, Wireshark walkthrough.
- Repository: gateway with seven safety layers, LangGraph agent with operator approval, cell simulator, 28 tests, CI.

Next, week 2 and 3:

- Wed 9 Dec: add MotorType with two instances; DisplayName, Description, EngineeringUnits and EURange on every node.
- Thu 10 Dec: methods Start, Stop, Reset, SetSpeed; the server refuses out-of-range values itself.
- Fri 11 Dec: asyncua tests for read, write and method calls.
- Sat 12 Dec: move the server into `server/`, Dockerfile, CI green.
- Mon 14 to Sat 19 Dec: subscriptions, InfluxDB and Grafana, alarms, fault scenarios; tag **v0.1**.

Update `docs/weekly-log.md` every Sunday.

## 9. Common problems

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: safe_mcp_opcua` | Activate the venv, then run `pip install -e ".[dev,agent]"` again |
| Agent cannot reach the model | Start Ollama (`ollama serve`) and check `ollama list` shows `OLLAMA_MODEL` |
| `Connection refused` on port 4840 | Start `cell-sim` first, or check `OPCUA_URL` |
| `Address already in use` on 4840 | Another server is running: `pkill -f cell-sim` |
| Docker needs sudo | Log out and in after `usermod -aG docker` |
| Proposal says expired | Approvals last 60 s (`policies/default.yaml`, `approval.expiry_seconds`) |
| `verify-log` reports tampering | Someone edited `state/audit.jsonl`; start a fresh `state/` and note it in the weekly log |
