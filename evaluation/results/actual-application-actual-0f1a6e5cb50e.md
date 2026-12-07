# Actual Archer clustering benchmark

- Run ID: actual-0f1a6e5cb50e
- Dataset: 160 synthetic article payloads from the existing labeled corpus; 10 ground-truth stories and 40 ground-truth events. Payloads contained no story_key or event_key. Source URLs were unique per article.
- Ingestion: 160/160 successful sequential POST /ingest requests; 0 failures.
- Mapping: 160/160 articles unambiguous; 0 unmapped; each article produced exactly one chunk.
- Story Pairwise Precision: 0.8414533443435177
- Story Pairwise Recall: 0.8491666666666666
- Story Pairwise F1: 0.8452924097884694
- Event Pairwise Precision: 0.865546218487395
- Event Pairwise Recall: 0.8583333333333333
- Event Pairwise F1: 0.8619246861924686
- Model and services: local Docker backend; EMBEDDING_MODE=online; all-MiniLM-L6-v2 loaded; CPU-only PyTorch image; spaCy en_core_web_sm loaded; actual Go pipeline, MongoDB, and Pinecone used.
- Isolation: MongoDB database ArcherEval_actual-0f1a6e5cb50e; Pinecone namespace archer-eval-actual-0f1a6e5cb50e.
- Cleanup: dedicated Pinecone namespace deleted, dedicated MongoDB database dropped, temporary container removed.
- Limitation: ground truth is synthetic. Results characterize this corpus and this sequential run, not live-news or production-scale quality.

Pairwise metrics were independently recalculated from the saved article predictions and ground-truth labels. Detailed predictions and counts are in actual-clustering-actual-0f1a6e5cb50e.json.
