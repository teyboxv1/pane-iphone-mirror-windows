# Copyright

Pane: iPhone and iPad mirroring and remote control for Windows.

Copyright (C) 2026 the Pane contributors listed below.

This program is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation, version 3.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License along with this program.
If not, see <https://www.gnu.org/licenses/>. The full text is in [LICENSE](LICENSE).

SPDX-License-Identifier: GPL-3.0-only

## Licence history

| Releases | Licence as shipped |
| --- | --- |
| 1.0.0, 1.0.1, 1.0.2 | GNU GPL v3. The executable's version resource said `GPL-3.0-or-later`. Copies of those releases keep that grant. |
| After 1.0.2 | GPL-3.0-only for code written by the Pane maintainer. Contributions keep the terms they were made under (see below). |

## Contributors

Each contributor keeps the copyright in their own contribution. Pane has no copyright
assignment and no CLA, so no single person can relicense the whole of Pane.

| Contributor (GitHub) | Contribution | Terms |
| --- | --- | --- |
| [teyboxv1](https://github.com/teyboxv1) | Original author and maintainer; all files except the lines below | GPL-3.0-only from the release after 1.0.2; GPL-3.0-or-later as shipped in 1.0.0 to 1.0.2 |
| [estelledc](https://github.com/estelledc) | Windows mobile hotspot discovery in `handset/wifi.py` and its test in `tests/test_handset.py` (PR 10, commit `3ea47c6`) | Contributed under the project licence at the time (GPL v3; "or later" per the shipped exe metadata). Pane distributes it under GPL-3.0-only. |
| [liuyyx](https://github.com/liuyyx) | Full iPad screen decoding, rotation, and touch mapping in `handset/web/mirror.js` and related files (PR 11, commit `1f57821`) | Contributed under the project's GPL v3 licence. Pane distributes the combined program under GPL-3.0-only. |

New contributors are added when their first pull request is merged. Every commit from
now on must carry a `Signed-off-by` line under the [DCO](DCO); see
[CONTRIBUTING.md](CONTRIBUTING.md).

Parts of Pane were written with an AI coding assistant (commits carry a
`Co-authored-by: Cursor` trailer). The copyright status of machine-generated text depends
on the country. Nothing here claims more authorship than the law gives.

## Third-party code

Pane depends on and bundles third-party software that keeps its own copyright and
licence. See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). Nothing in this file
changes those licences.
