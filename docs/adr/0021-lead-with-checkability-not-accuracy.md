# 0021: the pitch is that answers can be checked, and the tie is published as it is

status: accepted, 2026-12-14

## context
on the 300 frozen test cases the graph system, vector rag and the model alone are within noise of
each other on every metric (`bench/results/test.md`). the site, readme and launch material have
to say what stare is good for.

## decision
- every place that shows a test score shows all three systems and says they are level; the
  benchmark page and readme also show all four metrics, intervals and paired differences.
- the headline claim is what can be checked: sources that resolve, the path, precedents on both
  sides, the rule in force on a date, "needs review". no claim of higher accuracy anywhere.
- development numbers stay visible, labelled, including the headline where the graph was behind.
- the date check is always labelled as our own supplementary set, with a link to 0011.

## consequences
- the pitch cannot lean on a benchmark win; it has to be shown in the product.
- "ten seconds to check" is a target that no measurement here supports yet (`docs/launch/gtm.md`
  says how to test it).
