package models

type Chunk struct {
	ChunkID     string   `json:"chunk_id" bson:"chunk_id"`
	EventID     string   `json:"event_id" bson:"event_id"`
	ContentHash string   `json:"content_hash,omitempty" bson:"content_hash,omitempty"`
	Text        string   `json:"text" bson:"text"`
	Summary     string   `json:"summary" bson:"summary"`
	Entities    []string `json:"entities" bson:"entities"`
	Sentiment   string   `json:"sentiment" bson:"sentiment"`
	EmbeddingID string   `json:"embedding_id" bson:"embedding_id"`
	Timestamp   int64    `json:"timestamp" bson:"timestamp"`
	Title       string   `json:"title,omitempty" bson:"title,omitempty"`
	Publisher   string   `json:"publisher,omitempty" bson:"publisher,omitempty"`
	SourceURL   string   `json:"source_url,omitempty" bson:"source_url,omitempty"`
	PublishedAt int64    `json:"published_at,omitempty" bson:"published_at,omitempty"`
}
