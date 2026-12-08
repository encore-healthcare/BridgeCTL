
# Tableau BridgeCTL
A command-line utility to build, run, and monitor Tableau Bridge Agents in containers.

[![Community Supported](https://img.shields.io/badge/Support%20Level-Community%20Supported-457387.svg)](https://www.tableau.com/support-levels-it-and-developer-tools)
[![GitHub](https://img.shields.io/badge/license-AP2-brightgreen.svg)](/LICENSE.txt)

### Introduction
BridgeCTL will help you build your Tableau Bridge Linux container images including downloading and 
installing the right database drivers and bridge rpm installer. Then it will help you easily configure and 
run your bridge containers in Docker or Kubernetes with the correct connection settings. It has a convenient 
log viewer for bridge container logs in docker, kubernetes. It will also monitor the status and configuration of your 
running bridge agents and can send you an alert if one of your agents becomes disconnected. 
BridgeCTL can be installed on Linux, Windows or Mac.

### Fork changes

This is Encore Healthcare's fork of [Tab-SE/BridgeCTL](https://github.com/Tab-SE/BridgeCTL) 2.5.12, modified by Encore Healthcare, 2026.
Changed files carry a "Modified by Encore Healthcare" header. Changes:
- Self-update points at this fork (`2.5.12+encore.1`); deploy it as a git checkout.
- Bridge RPM list starts at 2026.1 (20261.26.0605.2203). On the command line an unknown or unavailable version fails the build instead of being reset; the Build page keeps an unlisted version selected.
- Root images of Bridge 2024.3 and later start through `run-bridge.sh`, which runs `tabminerva` and `TabBridgeClientWorker`. In 2026.1, `tabminerva`'s config hard-codes `/root`, so run those images as root. With `user_as_tableau` the image starts `TabBridgeClientWorker` directly, without `tabminerva`.
- The entrypoint `exec`s Bridge. With `--init`, `docker stop` returns at once instead of after its 10 s timeout; without it, the 10 s timeout still applies. Bridge's processes are killed either way, not shut down cleanly.
- rhel9 images install the el9 build of `mysql-connector-odbc` 8.0.33.
- Containers started by BridgeCTL run with `--restart unless-stopped` and `--init`, take an optional `mem_limit` from `bridge_settings.yml`, and bind-mount the Bridge Logs folder (the path in the image's `tableau_bridge_logs_path` label) to `log/bridge/<container name>` on the host. `tableau`-user images built before this fork don't get the mount; rebuild them to get it. The generated `docker run` scripts add `--restart unless-stopped --init` only. `unless-stopped` retries a failing container forever, so watch its `RestartCount`.
- Container disk usage counts the container's own filesystem only (`du -x`), not mounts.
- `runOnSave = false`, the systemd unit generator uses `sudo tee`, the ubi8/ubi9 labels are fixed, and `scripts/check.sh` runs local checks.

### Setup

BridgeCTL is easy to install. Just download and run the bridgectl_setup.py script using the following two commands:

```
curl -OL https://github.com/tab-se/bridgectl/releases/download/setup/bridgectl_setup.py
python bridgectl_setup.py
```

Requirements
- Python >= 3.10
- Docker Desktop
- BridgeCTL works on Windows, Linux or Mac

Note python 3.10 or greater is required. Please use the appropriate python command on your machine to run the setup script, for example instead of "python" you may need to use "python3" or "python3.11". 
The BridgeCTL setup script will create a folder "bridgectl" in the current directory and a python virtual environment named "tabenv". It will then create a shortcut function `bridgectl` so that you can conveniently use that global command from the terminal.

[Detailed Installation Instructions](../../wiki/Installation)

Optional Requirement:  If you would like to run bridge agents containers in Kubernetes you will need access to AWS Elastic Container Registry and a Kubernetes cluster.

---
### Quickstart Demo Video
![Home](assets/bridgectl_quickstart2.gif)

---

### Features
- Build Tableau Bridge docker container images. [detail](../../wiki/Build-Bridge-Linux-Containers)
  - Download and install the bridge rpm and selected database drivers in the image.
  - Follow best practices for building containers.
- Run bridge containers in Docker
- Reports
  - Display Jobs Report
  - Display Bridge Agent Status
- Analyze bridge logs [detail](../../wiki/Analyze-Bridge-Logs)
  - Log viewer with ability to filter and sort logs
  - Analyze logs from local docker containers, local disk or from kubernetes containers (pods)
- Monitor bridge agent health [detail](../../wiki/Monitor-Bridge)
  - BridgeCTL provides a monitoring feature to send a Slack or Pager Duty notifications when any bridge agent becomes disconnected. 
- Run bridge containers in Kubernetes
  - After importing your kubeconfig file, you can spin up bridge agent containers in a Kubernetes cluster
- Manage bridge containers in Docker or Kubernetes
  - View configuration settings of bridge containers or delete bridge containers
  - View current bridge agent activity (standard output logs)
  - Show snapshot metrics about resource utilization
- Example Dockerfile Scripts [detail](../../wiki/Example-Scripts)
  - In addition to building your bridge images for you, BridgeCTL can show you how to create and customize your own bridge docker files using best practices and also with different database drivers.

### Supportability & Help
BridgeCTL is Community-Supported as defined [here](https://www.tableau.com/support/itsupport). BridgeCTL has a great deal of helpful documentaion in this wiki. Also, questions can be posted in the Tableau DataDev Slack workspace in the channel [#help-bridge](https://tableau-datadev.slack.com/archives/C07TTGRTLP9), or in the Tableau Community forums.

### Documentation for Tableau Bridge
See [official Tableau documentation](https://help.tableau.com/current/online/en-us/to_bridge_linux_install.htm) for creating bridge containers on Linux


### Release Notes
[Release Notes](../../wiki/Release_Notes)

<br><br><br>
### User interface screenshots

<img width="566" alt="image" src="https://github.com/user-attachments/assets/65e10255-bc3e-43d8-a614-cd7b2022e95d" />

&nbsp;
&nbsp;

<img width="1385" alt="image" src="https://github.com/user-attachments/assets/da702889-a75e-4f50-8215-0fb2a7d1ae56" />

