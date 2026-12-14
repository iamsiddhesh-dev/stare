# Polish: say only what is true on screen

**What we built.** Four small front-end fixes before submission: the copied analysis names the key date correctly, the version of the Convention shows next to the filing limit, the India preview can no longer be "analysed" into an error, and saving a matter says it is public.

**The concept.** A screen makes claims. Each label has to match what the data behind it means: a key date is not the day the facts were read, and a preview pack is not a failed analysis.

**One hard problem.** The server sends the version name for the key date only, but the screen also lets you read the law on a second date. Showing the line there would attach one date's version to another. So it shows only while the key date is selected, and not for a date before that version began.

**Interview questions.**
- *Why not work out the other date's version in the browser?* The dated rules live in the graph. A second copy in the front end could disagree with it.
- *Why disable the button instead of hiding the India option?* The option tells people the pack exists; the note says what it can do and links to it.
- *Why warn about public matters instead of adding accounts?* It is a demo with no sign-in, and a plain sentence is honest and safe to ship on the last day.

## Phones

**The bug.** On an older iPhone, boxes cut their text. The build had rewritten `max-width: 640px` as `width <= 640px`, which iOS reads only from 16.4, so every screen-size rule was silently ignored.

**The fix.** Tell the build which browsers to write for (`vite.config.ts`), then measure every page at 320 to 393px for text that leaves its box.

**Interview question.** *Why did it look fine on the laptop?* The laptop's browser understands the new form. A bug in what the build emits only shows in a browser older than the form.
