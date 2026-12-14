# P5: the backend API

**Built:** a FastAPI server behind the web app: analysis with paths, sources, precedents for and
against, a checked summary, matters with an audit trail (SQLite) and Law Watch from dated law.

**Concept:** separate what a model may say from what only code may say. The model names articles
and writes prose with `[n]` markers. Sources, quotes, links, dates and numbers come from the graph.

**A hard problem:** a model can cite a case that sounds right and does not exist. Asking it not to
is not enough, so the server resolves every source in HydraDB and then reads the model's own
sentences: an unknown number loses its marker, and a sentence naming a case or article the graph
does not hold is removed and reported.

**Interview questions**
- *Why two model calls?* The first is the exact benchmarked prompt, so the published scores
  describe the product. The second only explains, with numbered sources.
- *What does "citation verified" guarantee?* The document exists in the graph and is the one
  shown. Not that it proves the point; a human still reads it.
- *Why can't a 512 MB server be taken for granted?* The libraries, the TF-IDF index and the
  embedding model are about 470 MB before the graph database starts.
