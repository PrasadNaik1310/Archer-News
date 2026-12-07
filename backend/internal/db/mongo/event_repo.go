package mongo

import (
	"PrasadNaik1310/archer/internal/models"
	"context"
	"errors"
	"time"

	"go.mongodb.org/mongo-driver/bson"
	"go.mongodb.org/mongo-driver/v2/mongo"
)

type EventRepository struct {
	collection *mongo.Collection
}

func NewEventRepository(db *mongo.Database) *EventRepository {
	return &EventRepository{
		collection: db.Collection("events"),
	}
}

func (r *EventRepository) Create(event models.Event) error {
	if event.Timestamp == 0 {
		event.Timestamp = time.Now().Unix()
	}
	_, err := r.collection.InsertOne(context.Background(), event)
	return err
}

func (r *EventRepository) GetByID(eventID string) (models.Event, error) {
	var event models.Event
	err := r.collection.FindOne(context.Background(), bson.M{"event_id": eventID}).Decode(&event)
	return event, err
}
func (r *EventRepository) GetByStoryAndEventKey(
	storyID string,
	eventKey string,
) (models.Event, bool, error) {
	var event models.Event

	err := r.collection.FindOne(
		context.Background(),
		bson.M{
			"story_id":  storyID,
			"event_key": eventKey,
		},
	).Decode(&event)

	if errors.Is(err, mongo.ErrNoDocuments) {
		return event, false, nil
	}

	if err != nil {
		return event, false, err
	}

	return event, true, nil
}
func (r *EventRepository) GetByStoryID(storyID string) ([]models.Event, error) {
	var events []models.Event
	ctx := context.Background()

	// We filter by story_id to get the whole timeline
	cursor, err := r.collection.Find(ctx, bson.M{"story_id": storyID})
	if err != nil {
		return nil, err
	}
	defer cursor.Close(ctx)

	if err = cursor.All(ctx, &events); err != nil {
		return nil, err
	}

	return events, nil
}

func (r *EventRepository) UpdateStoryID(eventID string, storyID string) error {
	_, err := r.collection.UpdateOne(
		context.Background(),
		bson.M{"event_id": eventID},
		bson.M{"$set": bson.M{"story_id": storyID}},
	)
	return err
}

// Update the whole event instead of just one story ID
func (r *EventRepository) Update(event models.Event) error {
	result, err := r.collection.UpdateOne(
		context.Background(),
		bson.M{"event_id": event.EventID},
		bson.M{
			"$set": bson.M{
				"story_id":  event.StoryID,
				"summary":   event.Summary,
				"entities":  event.Entities,
				"sentiment": event.Sentiment,
				"timestamp": event.Timestamp,
				"event_key": event.EventKey,
			},
		},
	)
	if err != nil {
		return err
	}

	if result.MatchedCount == 0 {
		return mongo.ErrNoDocuments
	}

	return nil
}
