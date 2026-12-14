# Deploying the agent on Proxmox

The agent runs in Docker on its own VM and uses the Ollama you already run on
another VM on the same Proxmox node.

```
 agent VM                          Ollama VM (already running)
┌──────────────────┐   http :11434  ┌──────────────┐
│ agent container  ├───────────────▶│ Ollama       │
│ read-only,       │                └──────────────┘
│ no privileges    │──▶ MCP servers (optional, each one allowed explicitly)
└──────────────────┘
   Proxmox firewall on both VMs, enforced by the host, outside the VMs
```

Files:

| Path | What it is |
|---|---|
| `agent-vm/` | Docker Compose setup for the agent |
| `proxmox/` | Firewall rules for both VMs |
| `ollama-gateway/` | **Optional, for later:** TLS + API key in front of your Ollama |

## What protects what

| Layer | What it stops |
|---|---|
| Proxmox firewall (`proxmox/*.fw`) | Only the agent VM can reach Ollama's port; the agent VM can't connect anywhere else on your LAN or log into the Ollama VM. Enforced by the Proxmox host, so nothing inside a VM can switch it off. (A firewall inside the VM such as `ufw` is not enough: Docker writes its own iptables rules that skip it.) |
| Locked-down agent container | A compromised agent process gaining more power: read-only filesystem, no Linux capabilities, no setuid, unprivileged user, memory and process limits. |
| Tool approval | MCP tools ask you before each call unless you turn that off per server. |
| Agent code | Plain `http://` only to hosts listed in `INSECURE_HTTP_HOSTS`; MCP servers it starts can't see its API keys; `mcp.json` can only use `MCP_...` variables; model and tool text is cleaned before printing. |
| `ollama-gateway/` (optional) | Ollama's admin API (`/api/pull`, `/api/delete`...), requests without the key, and reading or changing traffic on the network. |

**What plain http still allows** (until you add the gateway): the agent VM can
use *all* of Ollama's API (see the next section), and prompts and answers
cross the network unencrypted. The firewall limits this to the agent VM. That's
a reasonable start on a Proxmox bridge you control; add the gateway when you can.

## Sharing Ollama with other apps

Ollama has no logins and no separation between apps. What that means here:

- **Conversations are not shared.** Ollama doesn't store chats: each request
  carries its own messages and nothing is kept afterwards (apps such as Open
  WebUI keep their history in their own database). The exception is
  `OLLAMA_DEBUG=1`, which logs prompts on the Ollama VM: keep it off.
- **Everything else is open to anything that can reach port 11434:** the list
  of all models; every model's full Modelfile, including system prompts other
  apps built into custom models (`/api/show`); which models are loaded; and
  downloading, creating, overwriting, deleting and uploading ("pushing") models.
- **So, in both directions:**
  - Over plain http, the agent VM can do all of the above. The gateway limits
    the agent to chat requests.
  - Every other app (or anything that compromises one) can replace the model
    the agent uses with one that has different hidden instructions. Keep MCP
    approvals on for tools that write, send or delete, and treat the model's
    answers as untrusted.

**Recommended next steps** (not built in yet):

- **Model allowlist in the gateway:** only let the agent use its own model(s).
  This stops it chatting with other apps' custom models (and possibly getting
  their built-in prompts out) and loading large models that push other apps'
  models out of GPU memory. It needs the gateway to read the request body:
  nginx's `njs` module, or a small proxy such as LiteLLM in place of nginx.
  Leave it out while you're still switching models on a test server.
- **A key per app:** move your other apps behind the gateway too, each with its
  own key (nginx's `map` can hold several), and stop exposing port 11434. Then
  only you, on the Ollama VM, can download, create or delete models.
- **Notice replaced models:** `ollama list` on the Ollama VM shows each model's
  ID; if the agent's model ID changes without you updating it, find out why.

## 1. Ollama VM: let the agent in

Ollama must listen on the network, not just localhost. For a systemd install:

```bash
sudo systemctl edit ollama
# add:
# [Service]
# Environment="OLLAMA_HOST=0.0.0.0:11434"
sudo systemctl restart ollama
```

## 2. Agent VM

Any recent Linux with Docker Engine and the Compose plugin (for example Debian
13 or Ubuntu 24.04, Docker from docker.com's apt repository). Give the VMs
static IPs. The examples use:

- `192.0.2.10` your admin machine
- `192.0.2.20` agent VM
- `192.0.2.21` Ollama VM

```bash
git clone <this repo> && cd <repo>/deploy/agent-vm
cp agent.env.example agent.env
chmod 600 agent.env
# edit agent.env: OLLAMA_BASE_URL (Ollama VM's IP) and AGENT_MODEL (a model Ollama has)

docker compose build
docker compose run --rm agent
```

## 3. Proxmox firewall

On the Proxmox host:

1. Datacenter → Firewall → Options → **Firewall: Yes**. Make sure your own
   SSH and web-UI access to Proxmox is allowed at datacenter level first, or
   you can lock yourself out.
2. On each VM: Hardware → Network Device → tick **Firewall**.
3. Edit the IPs in `proxmox/agent-vm.fw` and `proxmox/ollama-vm.fw`, then copy
   them to `/etc/pve/firewall/<VMID>.fw` (each VM's numeric ID).
   **`ollama-vm.fw` blocks every other client of your Ollama** (Open WebUI,
   other machines) until you add a rule for each.
4. Check: `pve-firewall compile` shows no errors, `pve-firewall status` says
   it is running.

Check from the agent VM:

```bash
curl -s http://192.0.2.21:11434/api/version   # works
nc -vz -w 5 192.0.2.21 22                     # times out (no SSH to Ollama)
nc -vz -w 5 192.0.2.1 80                      # times out (rest of the LAN)
```

## 4. MCP servers (optional)

1. Copy `../../mcp.example.json` to `agent-vm/mcp.json` and edit it. The format
   is the same as Claude Desktop / Claude Code, plus three optional keys:
   `allowedTools` (only these tools reach the model), `requireApproval`
   (default `true`: you approve each call), `caCert` (trust a private CA).
2. In `agent-vm/compose.yaml`, uncomment the `mcp.json` volume; in `agent.env`
   set `MCP_CONFIG=/run/config/mcp.json` and any tokens the file references as
   `${MCP_...}` (only names starting with `MCP_` can be used).
3. Remote MCP servers need `https://` (or their host listed in
   `INSECURE_HTTP_HOSTS`) and a firewall rule in `proxmox/agent-vm.fw`.
4. MCP servers started with `command` run **inside the agent container**, as
   the agent's user. They can't see its API keys, but they can do anything else
   the agent can, including reaching Ollama. The container has only Python. A server that needs Node (`npx`) or `uvx` must be installed
   into the image (add it to the `Dockerfile`), and must work with a read-only
   filesystem. Remote (`url`) servers avoid this.

Every MCP server adds tools the model can be talked into misusing by text it
reads. Prefer `allowedTools` lists, keep `requireApproval` on for anything that
writes, deletes or sends, and only add servers you trust.

## 5. Recommended: the TLS gateway (`ollama-gateway/`)

Puts nginx in front of Ollama on the Ollama VM: TLS, an API key, and only
`POST /v1/chat/completions` gets through (no admin API). On a shared Ollama
this is the main protection, so add it as soon as you can.

Ollama keeps listening on port 11434 for your other apps. Only the agent
switches to the gateway, and the firewall stops the agent VM from using 11434.
On the Ollama VM:

```bash
cd deploy/ollama-gateway
sudo ./make-certs.sh 192.0.2.21           # the Ollama VM's IP and/or host name
echo "OLLAMA_API_KEY=$(openssl rand -hex 32)" > gateway.env && chmod 600 gateway.env
docker compose up -d && docker compose logs gateway
```

Then:

- copy `certs/ca.crt` to `deploy/agent-vm/certs/ca.crt` on the agent VM, and
  move `certs/ca.key` off the Ollama VM;
- switch `agent.env` to option B (https URL, API key, CA cert) and uncomment
  the cert volume in `agent-vm/compose.yaml`;
- in both `.fw` files, change the agent VM's rules from port 11434 to 8443.
  Rules for your other apps stay on 11434.

Check from the agent VM:

```bash
K=<the API key>
curl --cacert certs/ca.crt https://192.0.2.21:8443/v1/chat/completions \
  -H "Authorization: Bearer $K" -H "Content-Type: application/json" \
  -d '{"model":"qwen3.5:4b","messages":[{"role":"user","content":"hi"}]}'    # works
curl --cacert certs/ca.crt -o /dev/null -w "%{http_code}\n" -X POST \
  https://192.0.2.21:8443/v1/chat/completions                               # 401
curl --cacert certs/ca.crt -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: Bearer $K" https://192.0.2.21:8443/api/tags            # 404
```

## Keeping it secure

- **Update regularly:** `uv lock --upgrade` and rebuild the agent image; keep
  Ollama itself updated (it has had serious security bugs).
- **Adding tools:** prefer tools that do one narrow thing. Be careful with
  tools that fetch arbitrary URLs, run commands, or read files. Text the model
  reads can instruct it to misuse them.
- **Secrets** live in `agent.env` / `gateway.env` (both ignored by git), never
  in `mcp.json`: reference them as `${MCP_...}`.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `Configuration error: OLLAMA_BASE_URL uses plain http://` | Add the Ollama VM's address to `INSECURE_HTTP_HOSTS` (option A) or use the gateway (option B). |
| `ModelConnectionError: Connection error.` | Ollama not listening on the network (`OLLAMA_HOST`), wrong IP/port, firewall, or (option B) the agent doesn't trust the gateway's certificate. |
| `status_code: 404` mentioning the model | The model isn't pulled on the Ollama VM: `ollama pull <model>` there. |
| `status_code: 401` (option B) | `OLLAMA_API_KEY` differs between `agent.env` and `gateway.env`. |
| Gateway exits: `OLLAMA_API_KEY must be ...` | `gateway.env` missing, or the key isn't 32+ letters and digits (`openssl rand -hex 32` makes one). |
| Gateway: `cannot load certificate key` | `sudo chown 101:101 certs/server.key` |
| `Configuration error: Can't read MCP config` | The `mcp.json` volume isn't mounted, or `MCP_CONFIG` points to the wrong path. |
| `MCP config uses ${...}: only variables starting with MCP_` | Rename the variable in `mcp.json` and `agent.env` to start with `MCP_`. |
