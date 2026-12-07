package models

import "time"

type Story struct {
	// We use string here so we can control the IDs
	StoryID    string    `json:"story_id" bson:"story_id"`
	StoryKey   string    `json:"story_key" bson:"story_key"`
	Title      string    `json:"title" bson:"title"`
	Entities   []string  `json:"entities" bson:"entities"`
	CreatedAt  time.Time `json:"created_at" bson:"created_at"`
	UpdatedAt  time.Time `json:"updated_at" bson:"updated_at"`
	CategoryID string    `json:"category_id" bson:"category_id"`
}

// Add these to internal/models/story.go
type FullStoryResponse struct {
	Story  Story             `json:"story"`
	Events []EventWithChunks `json:"events"`
}

type EventWithChunks struct {
	Event  Event   `json:"event"`
	Chunks []Chunk `json:"chunks"`
}
