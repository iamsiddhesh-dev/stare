# I built a legal graph, tested it fairly, and it tied

*A solo build log for Stare. Paste into X as an article; the screenshot is `docs/img/analyze-result.jpg`.*

In July 2026, India's Supreme Court set aside two tribunal orders that relied on judgments which did not exist or did not say what was claimed. It is not only India, and not only lawyers: courts in the US and the UK have dealt with invented citations too.

The problem is not that software writes badly. It writes well, and that is what makes an invented source hard to spot.

So I built **Stare**, "stand by the source". You describe the facts of a case and give one date. It lists the provisions of the European Convention on Human Rights that are likely to apply, with the path that led to each, numbered quotes you can open, similar past cases where the claim won and where it failed, and the version of the rule in force on your date.

## the graph

The graph lives in HydraDB and is written through SelfGraph. It holds the Convention articles, 175 legal concepts extracted from their text, 9,000 past European Court cases linked to the articles they alleged and the ones found violated, and dated rules from the protocols that changed them. It has 9,338 entities and 24,536 edges.

For a new set of facts, Stare finds the most similar past cases, walks from them to articles, and counts. Not only "how many similar cases alleged Article 5" but "compared with how often anyone alleges it". Article 6, fair trial, turns up in most cases, so seeing it among the neighbours means little. That ratio is shown to the user in plain words.

## the rule I set before building

Before any system existed, I drew 300 cases from the official test split of LexGLUE ECtHR with a fixed random seed, committed their ids to git, and did not touch them. All tuning happened on development cases. Each final system would run on those 300 once, and whatever came out would be published.

The comparison had three systems: the model alone, ordinary vector RAG, and RAG plus my graph. Same model (Gemini 3.5 Flash-Lite, free tier), same budget for the facts.

## what went wrong

My first graph system replaced RAG's evidence with a shortlist of articles from the graph. It lost to RAG on development data. When I read the errors, the model was obeying the list: most of its wrong articles were on it, and most of the ones it missed were not.

I tried showing a neutral table of numbers for every article instead. That was worse.

Then I asked the narrowest question: keep RAG's context exactly as it is and add one short block of graph evidence. Does that help? On development cases it still came out slightly behind. Naming an article is a suggestion, even when the number next to it says "no more common than usual".

I froze that version anyway, because the deadline for choosing had arrived and it was the best graph variant on the headline metric.

## the result

On the 300 frozen cases, micro-F1 on which articles a case raises:

- model alone: 82.1
- RAG plus graph: 81.0
- vector RAG: 80.7

The difference between the graph system and RAG is +0.3, with a 95% interval from -1.5 to +2.1. None of the differences is significant. The model alone scored highest.

**On the official test split, the graph system matched a strong vector RAG baseline and the model alone, within noise. I publish it as it came out.**

My best explanation: the model already knows the Convention well, so on this task extra retrieved context has little left to add.

## so why keep the graph

Because a score is not what a lawyer signs.

A lawyer signs a citation. In Stare, the model never writes a source. It can only point at numbered ones, and code checks that each number resolves to a node in the graph before the answer is shown. A sentence that names something the graph does not hold is removed, and the page says so. When the model and the graph disagree, the provision is marked "needs review". Verified means the document exists, not that it proves the sentence. That last step is yours.

Then there are dates. I made a small check of my own, built from the Protocol texts, with its limits written down: 33 questions about which rule applied on a given day. The graph, which stores when each rule was valid, answered 33. Vector RAG, reading today's text, answered 21. It is not an independent benchmark, but it shows the kind of mistake that matters: telling someone they have four months to file when the rule on their date said six, or the reverse.

## the unglamorous hard part

The free server has 512 MB of memory, and it has to hold the database and the API together. My API alone used about 480.

I measured step by step. Much of it was buffers from loading the embedding model, freed but never returned to the system, and copies of index arrays that could have stayed on disk. One fix looked right and was wrong: a low allocator threshold saved memory and made every request slower. Calling `malloc_trim` once after loading saved the same memory with no cost. The whole thing now peaks around 420 MB, and the prompts it builds are byte for byte the ones I benchmarked.

## try it

- Demo: https://stare-law.onrender.com (free server: the first request may take a moment)
- Code, harness, frozen ids and every logged run: https://github.com/iamsiddhesh-dev/stare
- `make eval` rebuilds the result tables from the cached answers with no API key.

It is a research tool, not legal advice. If you draft applications to the Court, I would like to hear where it is wrong.
