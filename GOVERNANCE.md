# Governance

Pane is a small project with one maintainer. This page says how decisions are made,
so contributors know what to expect.

## Roles

- **Maintainer**: [teyboxv1](https://github.com/teyboxv1). Reviews and merges pull
  requests, cuts releases, owns the GitHub repository and the release build
  setup, and decides when nobody agrees.
- **Contributors**: anyone whose pull request has been merged. They are listed in
  [COPYRIGHT.md](COPYRIGHT.md) and keep the copyright in their work.

New maintainers can be added by the existing maintainer after a record of good
contributions. Each one gets write access only after enabling two-factor
authentication on GitHub.

## Decisions

- Everyday changes: through pull requests and review.
- Bigger changes (new dependency, new feature area, change in supported iOS or Windows
  versions): open an issue first and wait at least a few days for comments.
- The maintainer makes the final call and gives the reason in the issue or pull request.

## Things the project will not do

These protect Pane as free software. They are commitments, not just preferences.

1. **No relicensing to a non-free or more permissive licence.** Pane has no CLA or
   copyright assignment, so its licence can only change with the agreement of every
   copyright holder whose code is affected, and the GPL-3.0-or-later dependencies
   (pymobiledevice3 and others) would keep the combined program under GPL v3 anyway.
2. **No closed "pro" edition, no non-commercial clause, no ban on forks.**
3. **No telemetry or cloud dependency** in the official build without an issue,
   discussion and a clear opt-in.

## Releases

Releases follow the checklist in [COMPLIANCE.md](COMPLIANCE.md#release-checklist). The
maintainer builds `Pane.exe` from the tagged commit with the pinned dependencies and
publishes the source, licence bundle, SBOM and checksums with it.

## If the maintainer is gone

If the maintainer is unreachable for 6 months and the project still has users, anyone
may fork it and continue under the GPL. That needs no permission. A fork must follow
[TRADEMARKS.md](TRADEMARKS.md) until the community agrees it is the continuation of the
project.

## Changing this document

By pull request, approved by the maintainer.
