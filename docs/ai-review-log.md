# Defects found in generated code

Only defects that really happened are recorded here.

| Date | Defect | How it was found | Fix |
|---|---|---|---|
| 2026-12-07 | The first version of the format hook ran `ruff check --fix` with unused imports fixable, so an import added one edit before its use would have been deleted | A test written before the hook, expecting this risk, failed on the first version | Ignore `F401` in the hook; CI still reports it |
| 2026-12-07 | The hook command assumed the project directory always holds the script. In a session moved to the project after it started, every file write reported a Python error | The hook ran while it was being written, and showed the error | Run the script only if it exists (test added first); CI remains the safety net |
| 2026-12-07 | Running the tests against a remote server would have given the application role the local password published in the repository | Isolation review by a second agent | Tests refuse a non-local server, except the CI database with its own password (tests added first) |
| 2026-12-07 | The migration sent the application password in clear text in `ALTER ROLE`, where server logs can keep it | Isolation review by a second agent | Send a SCRAM hash built on the client (test added first) |
| 2026-12-07 | The documentation said the market total never reveals the other organisation. It can be estimated within about a point | Isolation review by a second agent, then measured on the loaded data | Claim corrected and the limit recorded in ADR 0001 |
| 2026-12-07 | All demonstration accounts, in both organisations, had the same password: knowing one opened the other organisation | Isolation review by the `tenant-reviewer` agent | A shared password only for a declared local demonstration; otherwise one per account (tests added first) |
| 2026-12-07 | The published example password was accepted on any installation | Isolation review by the `tenant-reviewer` agent | Refused outside a local demonstration (tests added first) |
| 2026-12-07 | Changing a password left the existing sessions of that account valid | Isolation review by the `tenant-reviewer` agent | Delete the account's sessions when its password, organisation or role changes (test added first) |
| 2026-12-07 | Signing in again left the previous session valid although the browser had dropped its cookie | Isolation review by the `tenant-reviewer` agent | Delete the previous session at sign-in (test added first) |
| 2026-12-07 | The session cookie could be overwritten by one set from a sibling subdomain | Isolation review by the `tenant-reviewer` agent | `__Host-` prefix over HTTPS (test added first) |
| 2026-12-07 | The overview tests would still have passed with an unsorted ranking, a share averaged day by day, or figures rounded down | Review by the `tenant-reviewer` agent | Three tests added; each one checked to fail when the code is broken on purpose |
| 2026-12-07 | When the session was replaced from another tab, the page kept showing the previous organisation's channels after the cache was emptied | A test of that situation, written before the code it checks, failed | Rebuild the page when the user changes |
| 2026-12-07 | In the header, the selected language stood out less than the other one | Looking at the screen in a browser; no test could see it | Header-specific button colours |
| 2026-12-07 | On a screen of middle width, the indicator panel showed an empty grey cell next to the third figure (merged with PULSE-8) | Looking at the screen in a browser; no test could see it | A wrapped indicator takes the whole row |
| 2026-12-07 | A chart tooltip left open while the window narrowed kept its old position and let the page scroll sideways by 331 px. A first fix, hiding the tooltip, passed its test and changed nothing: the hidden box still took its place | Measuring the page in a browser after a resize, then again after the first fix | Clip the chart box sideways and keep tooltips inside it (tests added first) |
| 2026-12-07 | On a phone, the last date under the daily curve was cut off | Looking at the screen in a browser; no test could see it | Wider right margin, then measured: no text leaves either chart |
| 2026-12-07 | A foreign channel remained in the URL after the overview had discarded it | Opened a Boréal link in a Sextant session in Chromium | Replace the URL after the list of allowed channels loads |
| 2026-12-07 | The login introduction was outside the page landmarks | Axe reported the introduction in its region check | Mark the introduction as a banner |
| 2026-12-07 | The browser check of isolation looked for a foreign channel only in the channel list: its name leaking into the ranking or a table would have passed | Final review by a second agent, comparing with the planned assertion | Look for the name on the whole page; checked to fail when signed in as its owner |
| 2026-12-07 | Removing a foreign channel from the URL had only a browser test | Final review by a second agent | Unit test added; checked to fail with the removal switched off |
| 2026-12-07 | The documents said CI repeats the local checks, but the GitHub pipeline did not scan for secrets | Final review by a second agent | Job added (test added first, on both pipelines) |
| 2026-12-07 | Comments and a decision record still described work as to be done, or settings that do not exist | Final review by a second agent | Text brought up to date |

