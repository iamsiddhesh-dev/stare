# submission checklist

**Deadline: 15 December 2026, 09:00 IST.** Aim to submit the night before.

## publish the site and repository

- [ ] Review and rebase-merge the launch PR.
- [ ] Wait for Render to redeploy the web app and the API, then open https://stare-law.onrender.com/benchmark and check it shows 81.0, 80.7, 82.1 and "A statistical tie".
- [ ] On the landing page, check the hero example shows LexGLUE #8698.
- [ ] Repository is public and the README images and diagram render on GitHub.
- [ ] `uv run python scripts/smoke_deploy.py https://stare-law-api.onrender.com --origin https://stare-law.onrender.com`

## check the claims (10 minutes)

- [ ] Open [the hallucination cases database](https://www.damiencharlotin.com/hallucinations/). If the count has moved on from 2,419, keep the figure with its "12 Dec 2026" date, or update both.
- [ ] Open each link under "why now" in `docs/launch/gtm.md`.
- [ ] Check the quote used in the launch video against the Supreme Court order.

## record

- [ ] Wake the server: open https://stare-law-api.onrender.com/health and wait for `ready`.
- [ ] Run the sample analysis once.
- [ ] Walkthrough: follow `walkthrough-script.md` (face and screen, your voice).
- [ ] Launch video: follow `launch-video.md`.
- [ ] Watch both once with sound off and once without looking: captions readable, voice clear, no private tabs, no `.env`, keys or email addresses on screen.

## upload

- [ ] Upload both videos (unlisted or public, as the hackathon asks) and open each link in a private window.
- [ ] Publish the X article from `x-article.md`; add the screenshot and the video.

## submit

| field | what to paste |
|---|---|
| project name | Stare: stand by the source |
| one line | Finds the legal provisions that apply to a matter, on the date that matters, with every citation checked against a graph |
| demo | https://stare-law.onrender.com |
| repository | https://github.com/iamsiddhesh-dev/stare |
| benchmark | https://github.com/iamsiddhesh-dev/stare/blob/main/bench/results/test.md |
| walkthrough video | your link |
| launch video | your link |

Short description:

> Stare reads the facts of a matter and lists the provisions that likely apply, with the graph path, numbered sources, precedents for and against, and the rule in force on your date. Built on HydraDB and SelfGraph. Benchmarked on LexGLUE ECtHR with 300 test cases frozen in advance: it matches a strong vector RAG baseline and the model alone within noise, and every answer can be checked.

- [ ] Confirm the form accepted the submission and save a screenshot.
- [ ] Leave the keep-warm workflow on until judging ends (repository variable `KEEP_WARM_URL`).
