# Reader-submitted claims

Readers ask for claims to be tested; once a month, the ones we tested go out as **You asked, we tested** (`site/asked.html`, with
the latest month also shown on the hub).

## How claims come in

1. **GitHub issue** with the *Test a claim for me* form (`.github/ISSUE_TEMPLATE/claim.yml`). It needs a GitHub account and gets
   the `reader-claim` label.
2. **Optional form without an account.** If you set one up (any free static form service), put its URL in
   `site/assets/submit.js` (`form`) and, if you like, in `.github/ISSUE_TEMPLATE/config.yml`. Copy each submission into a GitHub
   issue yourself so everything is triaged in one place. Nothing on this site collects data by itself.

## Triage (`reader/triage.json`)

One entry per request, added by hand:

```json
{"ref": "#12", "received": "2027-01-04", "claim": "Fateh Sagar overflows only once every few years", "place": "Udaipur",
 "status": "tested", "month": "2027-02", "claim_ids": ["lk-rain"], "note": "Tested as L1 with satellite water areas."}
```

| Field | Meaning |
|---|---|
| `ref` | The issue number (or `form-YYYY-MM-DD-n` for the optional form). **No names, emails or phone numbers.** |
| `received` | Date the request arrived. |
| `claim` | The claim in the reader's words (edit out anything personal). |
| `place` | Udaipur / Rajasthan / India / The world. |
| `status` | `new` → `testable` / `untestable` / `duplicate` → `tested`. |
| `month` | For `tested`, `untestable` and `duplicate`: the monthly round it's reported in (`YYYY-MM`). |
| `claim_ids` | The site's claim ids that answer it (existing ones for duplicates, new ones once built). |
| `note` | One line: how it was tested, or why it can't be. |

A request that needs a new test is pre-registered in `research/PREREGISTRATION.md` **before** the test runs, like every other test.

## Monthly routine (first week of the month)

1. Go through issues labelled `reader-claim`; add or update their `triage.json` entries.
2. For each `testable` one: pre-register it, build it, then set `status: tested`, `month` and `claim_ids`.
3. Run `run.py`. The build reads `triage.json` and writes `site/data/asked.js`: verdicts come from the live claims, so a later
   refresh that changes a verdict changes it here too.
4. Reply on each issue with the link to its claim page, and close it. (That's a public post, so it's the owner's call.)
