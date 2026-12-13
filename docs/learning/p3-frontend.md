# p3: the web app, on a mock backend

- **built:** `frontend/` (vite, react, typescript, tailwind): landing, analyze with every state (waking, loading, error, result, needs review), matters, one matter, benchmark. the api it expects is in `docs/api.md`.
- **concept, contract first:** the screens call one `Api` interface. a mock and a real http client both implement it, and one build variable picks which. the backend is then "return these shapes", not "guess what the page wants".
- **concept, porting a design:** tokens went into the tailwind theme and the component css was copied, not retyped. screenshots of the prototype and the app taken side by side are the test.
- **hard problem:** the big score numbers came out tiny. i had wrapped them in extra `<span>`s for screen readers, and the page css styles every `span` inside a score tile as small grey text. types, lint and build all passed; only looking at the screen caught it.
- **surprise:** the design inherited some real faults: headline tops invisible on dark green, a broken selected row on phones, a clipped table column, and two claims that stopped being true once the frozen graph system changed (it now costs more tokens than vector rag, not fewer).

## interview questions

**why a mock instead of waiting for the backend?** the two can be built in parallel, and writing the types first forces the awkward questions early, such as how to show "in force on this date" (send every version of a rule with its date range and let the page pick).

**what makes an element reveal on scroll, and what broke it?** an `IntersectionObserver`. a threshold like "15% visible" never fires for a table taller than the screen; a margin from the bottom edge does.

**how do you know a port is faithful?** same viewport, both pages, screenshot, compare page heights and then pixels by eye. heights matched exactly on the matters screens.
