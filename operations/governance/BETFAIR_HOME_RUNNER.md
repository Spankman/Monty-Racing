# Betfair live prices via a home runner — setup steps and status

Owner: Peter (Windows PC, separate standard account "monty"). Status 6 Dec 2026: **paused mid-setup by the owner**.

## Why a home runner
Betfair refuses API logins from GitHub-hosted runners (US addresses): the 5 Dec read-only check got HTTP 403 from
`identitysso.betfair.com.au`, runner location US. The owner's secrets (`BETFAIR_APP_KEY` = 1.0-Delay key,
`BETFAIR_USERNAME`, `BETFAIR_PASSWORD`) are already stored and verified present. A login fix shipped in #486.
Routing GitHub through a VPN to disguise its location was rejected (Betfair terms; account risk).

## Steps (Windows)
1. Python: install **Python Install Manager** from the Microsoft Store (python.org's official route; the python.org
   MSIX can trigger a SmartScreen warning). In PowerShell, `python` installs the latest version. Install it in the
   account that will run the runner (Store installs are per user).
2. Runner download: github.com/Spankman/Monty-Private-Archive/settings/actions/runners/new → Windows, x64.
   Paste each Download line into PowerShell **without the leading `$`**. Signed-out browsers show 404 for the
   private repo — sign in first.
3. Configure: run the `./config.cmd --url … --token …` line. Answers: group Enter; name `monty-home`; labels
   `betfair-au`; work folder Enter; **run as service: N** (the "monty" standard account cannot install a Windows
   service; the owner chose not to use his admin account).
4. Start: `./run.cmd` → "Listening for Jobs"; keep the window open (minimised). After a reboot: log into monty,
   `cd C:\actions-runner` (or `$HOME\actions-runner`), `./run.cmd`.
5. Check: …/settings/actions/runners shows **monty-home — Idle** (green).

## Where it stopped (6 Dec ~21:30) and how to resume
A first configure attempt answered **Y** to the service question and failed for lack of admin rights, leaving a
half-made configuration; `./config.cmd remove` then also asks for admin. Resume with:
```
cd C:\actions-runner            # or cd $HOME\actions-runner
Remove-Item .runner, .cred*, .service -Force
```
Remove any stale **monty-home** entry on the GitHub runners page, refresh the "new runner" page for a fresh token,
re-run Configure answering **N** for service, then `./run.cmd`. Tip: open this chat at claude.ai on the PC to
copy and paste commands.

## After the runner is up (Claude)
Add a read-only workflow in the private archive with `runs-on: [self-hosted, betfair-au]` that logs in, reads
AU thoroughbred WIN markets and writes prices to the private archive for Monty; rerun `operations/betfair_check.py`
first. Never places bets. Keep the PC awake during racing (Sleep: Never on mains); VPN off or an Australian server.

## Value (honest)
Moderate: enables the exchange-discount market-trap signal (PI, disabled until live data) and roughly 25–30
extra Saturday races at country meetings PuntersEdge does not price; does not fix card-tier staleness.
