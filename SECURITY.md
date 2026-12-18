# Security Policy

## Reporting a vulnerability

Please report security issues privately through GitHub Security
Advisories on this repository rather than opening a public issue.

## Scope and expectations

- The dashboard binds to `127.0.0.1` by default and has **no
  authentication**. It is a local, read-only view. Do not expose it to
  the internet or an untrusted network; if you bind another host, put
  your own authenticated reverse proxy in front of it.
- The JSON store contains buyer names, phone numbers, and payment
  history. Treat `kisti.json` and its backups as confidential business
  records: keep them out of git (the shipped `.gitignore` does this),
  encrypt backups you move off-machine, and limit file permissions.
- This tool records payments; it does not process them. It never asks
  for bank credentials, card numbers, or mobile-banking PINs.
