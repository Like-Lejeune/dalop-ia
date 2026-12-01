# DaLoP IA

*English · [Français](README.fr.md)*

**DaLoP IA** (Data Loss Prevention for AI) protects the sensitive data that employees send to
AI assistants (ChatGPT, Claude, Gemini, Copilot…). It detects and **masks** CEMAC bank account
numbers (RIB), IBANs, mobile money numbers, Cameroonian tax IDs (NIU) and national ID numbers,
card numbers and technical secrets before they leave the organisation. **All analysis runs on
your own machines**: no text is sent to an outside service, and logs never contain content.

Free software (AGPL-3.0) developed by **PsikaLab**, designed first for microfinance
institutions, banks, clinics and NGOs in Central Africa, and usable by any organisation that
wants to keep control of its data.

## What DaLoP IA does

- **100 % local engine**: rules with validators (RIB key, IBAN, Luhn), context words, optional
  local AI layer (GLiNER).
- **Open rule packs** in YAML (CEMAC finance, mobile money, Cameroon identity, secrets…) that an
  auditor or regulator can read, each with examples that are tested automatically. Your internal
  formats (staff IDs, file numbers) go in your own private packs.
- **Masking by default**: the assistant receives `[TELEPHONE_1]` instead of the phone number.
- **No content stored**: logs hold metadata only (types, counts, decision, pseudonymised user).
- **Transparency screen** for employees: what is checked, what is recorded, what never is.
- Three entry points: a **browser extension** (Chrome, Edge), an **API gateway** compatible
  with OpenAI and Anthropic (streaming included), and **SDKs** for Python and PHP / Laravel.

| Folder | Purpose |
| --- | --- |
| `engine/dlp_engine/packs/` | Open rule packs (YAML) — [format and contribution guide](engine/dlp_engine/packs/README.md) |
| `engine/dlp_engine/layers/` | Detection layers: rules + validators, optional GLiNER |
| `engine/dlp_engine/api/` | Engine API: `/v1/scan`, `/v1/redact`, `/v1/restore`, `/health` |
| `gateway/dlp_gateway/` | Gateway for OpenAI and Anthropic APIs (mask on the way out, restore on the way back), extension route, transparency screen |
| `extension/` | Chrome/Edge extension: masks data before it is sent on ChatGPT, Claude… |
| `admin/dlp_admin/` | Simple console (optional): visual analysis of events |
| `sdks/python/`, `sdks/php/` | Python SDK and dependency-free PHP SDK with Laravel integration |
| `ml/` | Synthetic annotated Cameroonian corpus and benchmark (precision, recall, latency) |
| `deploy/` | Automated local deployment (Windows PowerShell, Bash) and smoke tests |

## Quick start

Requirements: Python 3.11+. No Docker, no API key: by default a simulated AI provider is used
and nothing leaves the machine.

```powershell
powershell -ExecutionPolicy Bypass -File .\deploy\local\deploy.ps1 -WithAdmin   # Windows
./deploy/local/deploy.sh --with-admin                                         # Linux, macOS
```

The script installs everything, runs the tests, starts the services and checks them end to end.
Then:

- test page for the extension: http://127.0.0.1:8090/dlp-test/
- transparency screen: http://127.0.0.1:8090/transparence
- simple console: http://127.0.0.1:8070
- load the `extension/` folder in Chrome or Edge (developer mode) and paste the token shown at
  the end of the deployment — see [extension/README.md](extension/README.md).

Details: [deploy/README.md](deploy/README.md). For a whole organisation: server install as
Windows/Linux services or Docker behind HTTPS ([deploy/serveur](deploy/serveur/README.md)), browser
extension enforced by group policy with a heartbeat, and discovery of the AI tools used on the
network from DNS/proxy logs ([deploy/entreprise](deploy/entreprise/README.md)). Full documentation (in French, the project's
working language): [README.fr.md](README.fr.md).

## Using the gateway from an application

Applications only change their base URL; the AI provider receives tokens, and the application
gets the answer back with the real values.

```python
from openai import OpenAI
from anthropic import Anthropic

openai = OpenAI(base_url="http://localhost:8090/openai/v1")      # usual OpenAI key
claude = Anthropic(base_url="http://localhost:8090/anthropic")   # usual Anthropic key
```

## Status

Early version, tested on the test page and in automated tests. Before production use:

- check extension masking on each real AI site (their interfaces change often);
- validate the CEMAC RIB key formula, NIU / CNI formats and mobile prefixes on real,
  anonymised data;
- measure detection on real (anonymised) texts — the synthetic benchmark is optimistic;
- add mutual TLS between components; until then, expose services on the internal network only.

## Open core

DaLoP IA follows an **open core** model:

- **Open (this repository, AGPL-3.0)**: engine, rule packs, gateway, extension, transparency
  screen, simple console, SDKs, local deployment — everything needed to protect an organisation
  and to verify what the tool does.
- **DaLoP IA Enterprise (private, later)**: multi-site and multi-organisation console, managed
  deployment (GPO), high availability, compliance reports, support and training. This funds
  the open project.

Contributors sign a Contributor License Agreement ([CLA.md](CLA.md)) so that PsikaLab can also
offer the enterprise edition; in return PsikaLab commits that every accepted contribution stays
available here under a free licence.

## Contributing

Contributions are welcome, especially **rule packs** for other countries and sectors. See
[CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence

Copyright © 2026 PsikaLab. Licensed under the GNU Affero General Public License, version 3 or
later (`AGPL-3.0-or-later`): see [LICENSE](LICENSE).
