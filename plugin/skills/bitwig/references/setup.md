# Set up or repair the live connection

The live tools come from [agent-bridge-for-bitwig 2.2.0](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/setup.md): an MCP server that Hermes starts, and a controller script inside Bitwig. The song file route needs none of this.

Status: the bridge's author reports it working with Bitwig 6.1.7 on Linux (Flatpak), macOS and Windows 11. This plugin has not tested it in a live Bitwig yet. The steps below are for Linux; for other systems follow the upstream page.

## 1. Check (changes nothing)

If `bitwig_status` is available, call it first. If it names the project, setup is done. Otherwise:

| Check | Expected |
|---|---|
| `node --version` | 20 or newer |
| `flatpak info com.bitwig.BitwigStudio` (Flatpak only) | Version 6.1 or newer |
| `ls -d ~/"Bitwig Studio" ~/Documents/"Bitwig Studio"` | At least one exists. If not, the user starts Bitwig once |
| `ls "${XDG_CONFIG_HOME:-$HOME/.config}/agent-bridge-for-bitwig"` | `bridge-token` exists if setup ran before. Never print its content |

## 2. Install (ask first)

Tell the user what the command does and wait for a yes:

```sh
npx -y agent-bridge-for-bitwig@2.2.0 setup
```

- Downloads the pinned npm package and its dependencies into the npm cache.
- Creates a secret, `bridge-token`, in `~/.config/agent-bridge-for-bitwig/` (or under `$XDG_CONFIG_HOME`). An existing one is kept.
- Writes `Controller Scripts/Agent Bridge for Bitwig/AgentBridgeForBitwig.control.js`, containing the secret, to the first Bitwig folder found in the check above. It replaces an earlier copy and removes one installed under the old name "Bitwig Agent Bridge".

If the user moved Bitwig's controller scripts, add `--controller-dir "<existing folder>"`. Ignore the printed step about registering the server with an agent: this plugin does that.

## 3. Add the controller (user, once)

1. In Bitwig: Settings > Controllers > Add Controller.
2. Vendor "Agent Bridge for Bitwig", controller of the same name, Add.
3. The power button is on and the message "Agent Bridge for Bitwig online" appears.

After a repeated setup, Bitwig usually reloads the script by itself. If not, switch the controller off and on.

## 4. Load the tools in Hermes

The MCP server exits at start while no secret exists, so the tools are missing until setup has run. Afterwards the user starts a new session (`/new`) or types `/reload mcp`; you cannot do this for them. If the plugin itself is off: `hermes plugins list`, then `hermes plugins enable <name>`.

## 5. Confirm

Call `bitwig_status` and tell the user the project name it returns. Without the tools, with Bitwig open:

```sh
npx -y agent-bridge-for-bitwig@2.2.0 smoke
```

This only reads. `smoke --write` also creates a track "Smoke test", writes and reads a clip, and deletes the track. Run it only with the user's approval and in an empty project.

## Problems

| Symptom | Cause | Fix |
|---|---|---|
| No `bitwig_*` tools | Setup has not run, Node is missing or too old, or the plugin is off | Steps 1, 2 and 4. `hermes logs` shows why a server failed |
| "No Agent Bridge for Bitwig secret found" | Setup has not run, or ran with another `HOME` or `XDG_CONFIG_HOME` than the server | Run setup in the server's environment |
| The same message only from `smoke`, with `XDG_CONFIG_HOME` set | `smoke` does not pass that variable to the server it starts | Use `bitwig_status` instead |
| "Bitwig did not answer ... within ... ms" | Bitwig is closed, or the controller is missing or off | Open Bitwig, check step 3 |
| Same, controller is on; Bitwig may show "wrong auth token" | Controller and server have different secrets | Run setup again, switch the controller off and on |
| Controller not in Bitwig's list | Bitwig looks in another folder | Compare Settings > Locations > My Controller Scripts with the path setup printed; use `--controller-dir` |
| "has no auth token" in Bitwig | The script was copied by hand | Run setup; never copy the file |
| "could not bind UDP port 50701" in the script console | Something else uses the port | `ss -lunp` shows it; the port is fixed |
| "Bitwig's answer is ... bytes, over the 60000-byte limit" | Reply too large | Smaller `limit`, or use `offset` or `query` |

After a timeout on a write, read the state back before trying again: the change may have happened. More: [upstream troubleshooting](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/troubleshooting.md).

## Firewall

Bitwig opens UDP 50701 on all network interfaces ([upstream security policy](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/SECURITY.md)). Requests without the secret are dropped, but on an untrusted network the port should be blocked. Recommend blocking incoming UDP 50701 in the firewall they already use (for ufw, the rule is `deny 50701/udp`); the user decides and does it. Local traffic must stay allowed; ufw's default rules do that. `ss -lun` shows the port while Bitwig runs.

## Uninstall (ask first)

1. The user removes the controller in Settings > Controllers.
2. Delete `Controller Scripts/Agent Bridge for Bitwig/` in Bitwig's user folder.
3. Delete `~/.config/agent-bridge-for-bitwig/` (secret and log).
4. `hermes plugins remove <name>`, and remove the firewall rule if one was added.

npm keeps a cached copy of the package.
