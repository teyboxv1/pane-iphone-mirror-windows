# Contributing to Pane

Thanks for helping. Bug reports, fixes and device test results are all welcome.

## Before you start

- Search the [issues](https://github.com/teyboxv1/pane-iphone-mirror-windows/issues)
  first. For a black screen, check the iOS version: live video needs iOS / iPadOS 27.
- For a larger change, open an issue first so the approach can be agreed.
- Security problems go through [SECURITY.md](SECURITY.md), not public issues.
- Everyone follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence of your contribution

Pane is licensed under the **GNU GPL v3 only** (`GPL-3.0-only`). By contributing you
agree that your contribution is licensed under those terms (inbound = outbound). You
keep your copyright. There is no CLA and no copyright assignment.

Don't submit code you can't license under GPL-3.0-only: code copied from a project with
an incompatible licence (for example GPL-2.0-only, or any "non-commercial" licence),
code from your employer without permission, or decompiled Apple code.

If your change includes code from another open-source project, say so in the pull
request, keep its copyright notice, and add it to
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Sign your commits (DCO)

Every commit must carry a `Signed-off-by` line. It certifies the
[Developer Certificate of Origin 1.1](DCO): that you wrote the change or otherwise have
the right to submit it under the project's licence.

```powershell
git commit -s -m "Fix the thing"
```

That adds:

```
Signed-off-by: Your Name <you@example.com>
```

Use a name you are known by and an address that works (a GitHub `noreply` address is
fine). To sign commits you already made:

```powershell
git rebase --signoff main
```

The license-check workflow fails a pull request that has an unsigned commit.

### AI-assisted changes

You may use AI tools. You are still responsible for the change and must be able to sign
the DCO for it. Say in the pull request that a tool was used. Keep tool attribution
trailers such as `Co-authored-by:` if your tool adds them.

## Dependencies

- Don't add a dependency without discussing it in an issue first.
- Every runtime dependency must have a GPL-3.0-compatible licence. The license-check
  workflow lists them and fails on unknown or incompatible licences.
- If you change `requirements.txt`, the release lock
  (`packaging/requirements-release.txt`) must be updated in the same pull request; see
  [COMPLIANCE.md](COMPLIANCE.md#pinned-dependencies). A maintainer can do this for you.

## New files

Start new source files with:

```python
# SPDX-License-Identifier: GPL-3.0-only
```

(use `//` in JavaScript, `/* */` in CSS and `<!-- -->` in HTML).

## Pull requests

- Keep each pull request to one change.
- Run the tests: `python -m unittest discover -s tests`.
- Describe what you tested on real hardware (device, iOS version, USB or Wi-Fi).
- Add a line to `CHANGELOG.md` for user-visible changes.
