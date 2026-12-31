# Four-publisher window comparison

The New York Times and Washington Post inputs are pasted article copies from two tabs of the research document. CBS and Fox inputs are the previously reviewed article bodies. The source audit lists URLs, date evidence, and exclusions. Washington Post URL dates backed only by an update date are identified as such. Two live blogs and one out-of-window Washington Post timeline were excluded. The corpus includes opinion pieces where the source selection included them.

For the four-publisher comparison, both methods use the same cleaned article-body sentences, split by NLTK Punkt. This differs from the original CBS/Fox cosine analysis, which used selected portrayal sentences. Sentence weights are equal within a window.

- Cosine similarity compares normalized means of normalized all-mpnet-base-v2 sentence embeddings (model revision e8c3b32edf5434bc2275fc9bab85f82640a19130).
- VADER assigns negative at compound <= -0.05, positive at >= 0.05, and neutral otherwise. The window proportions are the shares of sentences assigned each label. The distance matrix uses base-2 Jensen–Shannon distance.
- Blank cells represent missing windows. Sentiment labels describe general sentence tone.

The exports contain aggregate results and source links.
