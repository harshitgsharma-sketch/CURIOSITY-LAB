# Can you beat chance? — a 90-minute workshop

For a class, a college club or a community group in Udaipur (ages 14+, no maths beyond percentages). Participants guess whether
ten popular claims hold up, say how sure they are, and get scored with the **Brier score**: the score that rewards being right
*and* being honest about how sure you were. Then they see how the site tested each claim against chance.

Everything runs from the public site; nothing is installed.

| What | Where |
|---|---|
| The quiz, with the workshop's fixed ten claims | `site/quiz.html?set=workshop` (on the live site: `quiz.html?set=workshop`) |
| Slides (12, arrow keys or click; press P to print) | `site/workshop/slides.html` |
| Printable claim cards (A4, 4 to a page; each answer is a strip to fold under or cut off) | `site/workshop/cards.html` |
| Score sheet for groups without phones | the last page of `cards.html` |

The ten claims are listed in `site/workshop/set.js`. Verdicts are read from the live site when the page opens, so if a data refresh
ever changes one, the cards and the quiz change with it. Check the cards the day before.

## Before the session (15 minutes)

- Open `cards.html` and print it single-sided: one set per group of 3–4. Cut along the dotted lines; keep the answer strips apart.
- Open `slides.html` on the projector. Check the quiz loads on one phone (it saves answers only on that phone).
- Have a coin ready (slide 3).

## Plan

| Time | Part | What happens |
|---|---|---|
| 0–10 | **Hook** | Slide 2: "Udaipur's summers are hotter than they used to be." Hands up: true or false? How sure? Write it down. Don't reveal. |
| 10–20 | **Chance makes patterns** | Slide 3: everyone flips a coin 10 times and writes the results. Who got a streak of 4 or more? (Usually about half the room.) A streak is not proof of a hot hand. |
| 20–30 | **How sure are you?** | Slides 4–5: the Brier score. Saying 90% and being wrong costs much more than saying 60% and being wrong. Guessing one-third each scores 0.67; lower is better. |
| 30–60 | **Play** | In groups, with phones (`quiz.html?set=workshop`) or the printed cards and score sheet. Ten claims; for each, pick Holds up / Partly holds / Doesn't hold and a confidence. 3 minutes a claim. |
| 60–75 | **Reveal and argue** | Slides 6–10, one claim at a time: the verdict, the chart, and "what would chance alone give?". Ask the group that was most confident and wrong what fooled them. |
| 75–85 | **Shuffle the universe** | Slide 11: open one claim page (e.g. `claim.html?id=cr-toss`) and press the replay. Watch the shuffled worlds pile up; see where the real result lands. |
| 85–90 | **Take home** | Slide 12: three habits (ask "compared with what?", ask "how many tries?", say how sure you are). Lowest group Brier score wins. |

## Facilitator notes

- **The point isn't to know cricket or climate.** People who say "I'm not sure" (around 40–60%) usually beat confident people on the
  Brier score. Say this out loud when the scores come in.
- **"Partly holds"** means the pattern passed before the correction for running many tests, or is real but small. It's the hardest
  answer to guess; expect most of the room to get those wrong.
- **Local claims land best.** Udaipur's summers (the trend is weaker than people think), milder winters (real), the tourist season in
  Wikipedia reading (real), Rajasthan Royals at home (partly).
- **If someone asks "who decided the answer?"**, open the claim page: the test, the chance comparison and the data source are all
  there, and the test was written down before the data were analysed (`research/PREREGISTRATION.md`).
- **Brier score by hand** (c = your confidence, as a fraction): if your answer was right, **1.5 × (1 − c)²**; if wrong,
  **0.5 + 1.5 × c²**. So right at 90% scores 0.015, wrong at 90% scores 1.72; a pure guess (c = ⅓) scores 0.67 either way. The score
  sheet has these in a table. Average over the ten claims; lower is better.
- Phones: answers stay in the phone's browser. Nothing is sent anywhere, so it's fine for school use.

## Adapting it

- **45 minutes:** skip the coin flips and the replay; play five claims (the first five in the set).
- **Hindi-medium group:** the cards print the claims in Hindi under the English when the site has a translation
  (`site/assets/hi.js`).
- **Your own set:** `quiz.html?ids=id1,id2,…` plays any claims from `claims.html` in that order.
