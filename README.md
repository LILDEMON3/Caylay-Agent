# Cornucopia · GitLab transfer

[Download the ZIP (2 MB)](https://raw.githubusercontent.com/LILDEMON3/Caylay-Agent/download/cornucopia-e427070/Cornucopia-GitLab-e427070.zip) · [SHA-256](SHA256SUMS)

Extract the ZIP and open `Cornucopia/START-HERE.md`. The archive includes all 151 commits and 17 GitHub branches as of the export at e427070, plus an offline index and metadata for all 16 open pull requests. The latest application is in `source/` on the `phase/orchestrator-report` branch. This separate download branch was created after the export.

From the extracted folder, verify the archive locally with `python3 restore.py`. To copy the project into a blank GitLab repository and recreate open merge requests, authenticate Git and the GitLab CLI (`glab`) for your destination and replace the URL below.

```sh
python3 restore.py git@gitlab.com:GROUP/PROJECT.git --mrs --apply
```

Omit `--mrs` for Git history only, or omit `--apply` for a dry run. GitLab assigns new merge request IDs, authorship and dates. The original GitHub metadata stays available in the ZIP.
