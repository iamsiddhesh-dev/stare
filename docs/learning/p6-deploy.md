# p6: deploy

- built one container (database and api) that fits a 512 mb free server, plus a static web app.
- concept: precompute and ship. everything slow happens on a laptop; the server only reads files.
- hard problem: memory. the api used 480 mb. measuring step by step showed the embedding model's
  loading buffers (freed, but kept by the allocator) and copies of arrays that could stay on disk.
- the fix that looked right was wrong: a low malloc threshold saved memory but made every request
  slower, because each buffer was mapped and unmapped again. one `malloc_trim` after loading does
  the same saving once.
- proof that nothing changed: the image rebuilds the benchmark's prompts byte for byte.

**q: why is freed memory still counted against a process?**
a: the c allocator keeps freed blocks to reuse them. `malloc_trim` hands them back to the system.

**q: what does memory-mapping the index change?**
a: the arrays stay in the file and are read page by page; under pressure the system can drop those
pages, unlike memory the process allocated itself.

**q: why is the database's store baked into the image?**
a: the free server has no disk that survives sleep. loading the graph at every boot would cost
minutes of a tenth of a cpu; copying files costs nothing.
