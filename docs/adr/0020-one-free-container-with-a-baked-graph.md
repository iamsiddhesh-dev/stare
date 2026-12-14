# 0020: one free container, with the graph baked in

## context

the product must be online at no cost and with no card. render's free web service gives 512 mb of
memory, 0.1 of a cpu, no persistent disk, and sleeps after 15 idle minutes. free services cannot
receive private network traffic, so hydradb and the api cannot sit in two free services and talk
bolt to each other. built as on a laptop, the two did not fit: the api alone held about 480 mb and
hydradb's default block cache is 640 mb.

## decision

- one image runs hydradb on loopback and the api on the public port; the web app is a static site.
- the graph is loaded once on a laptop and hydradb's store directory is baked into the image, so a
  boot loads nothing into the graph. indexes, the embedding model and case facts ship the same way,
  in one release asset with a pinned checksum.
- memory is cut only by settings that leave the outputs unchanged: hydradb's caches turned down;
  no dataset or nlp libraries in the image (neo4j imports pandas when it can); tf-idf arrays
  memory-mapped; one embedding thread with no arena, and freed load buffers returned to the system.

## consequences

- measured under a 512 mb limit with no swap: about 420 mb peak across 60 long matters, no
  out-of-memory events; hydradb holds about 60 mb of it.
- the prompts built in the image are byte for byte the benchmark's (60 of 60 development cases
  answered from the committed cache), so the hosted product is the benchmarked system.
- at a strict tenth of a cpu a cold start takes about 3 minutes and a warm analysis about 10 to
  20 seconds. the host may allow more; `keep-warm.yml` avoids the cold start if switched on.
- changing the graph or an index means publishing a new asset and updating its checksum.
- saved matters live in the container and reset when it sleeps.

## rejected

- hugging face docker space: needs a paid plan on the owner's account.
- railway: no card, but only a small trial credit; kept as the fallback.
- dropping the query embedding: saves about 120 mb, but changes what the model is shown, so the
  product would no longer be the system that was measured.
