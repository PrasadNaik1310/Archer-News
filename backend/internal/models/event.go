package models

type Event struct {
	EventID   string   `json:"event_id" bson:"event_id"`
	EventKey  string   `json:"event_key" bson:"event_key"`
	StoryID   string   `json:"story_id" bson:"story_id"`
	Summary   string   `json:"summary" bson:"summary"`
	Sentiment string   `json:"sentiment" bson:"sentiment"`
	Entities  []string `json:"entities" bson:"entities"`
	Timestamp int64    `json:"timestamp" bson:"timestamp"`
}
