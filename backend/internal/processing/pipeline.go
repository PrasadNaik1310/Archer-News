package processing

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"strings"
	"time"

	"PrasadNaik1310/archer/internal/db/mongo"
	"PrasadNaik1310/archer/internal/db/vector"
	"PrasadNaik1310/archer/internal/models"

	"github.com/google/uuid"
)

type Pipeline struct {
	processor  *Processor
	chunkRepo  *mongo.ChunkRepository
	eventRepo  *mongo.EventRepository
	storyRepo  *mongo.StoryRepository
	vectorRepo *vector.VectorRepo
}

type eventCandidate struct {
	event models.Event
	score float32
}

func NewPipeline(
	processor *Processor,
	chunkRepo *mongo.ChunkRepository,
	eventRepo *mongo.EventRepository,
	storyRepo *mongo.StoryRepository,
	vectorRepo *vector.VectorRepo,
) *Pipeline {
	return &Pipeline{
		processor:  processor,
		chunkRepo:  chunkRepo,
		eventRepo:  eventRepo,
		storyRepo:  storyRepo,
		vectorRepo: vectorRepo,
	}
}

func (p *Pipeline) ProcessArticle(article string, metadata models.ArticleMetadata) error {
	if article == "" {
		return errors.New("article text is required")
	}

	storyKey := strings.TrimSpace(metadata.StoryKey)
	eventKey := strings.TrimSpace(metadata.EventKey)

	if (storyKey == "") != (eventKey == "") {
		return errors.New("story_key and event_key must be provided together")
	}

	chunks := p.processor.ProcessArticle(article, metadata)

	for _, chunk := range chunks {
		chunk.ContentHash = hashContent(chunk.Text)

		exists, err := p.chunkRepo.ExistsByContentHashOrText(
			chunk.ContentHash,
			chunk.Text,
		)
		if err != nil {
			return err
		}

		if exists {
			continue
		}

		if err := p.chunkRepo.Create(chunk); err != nil {
			return err
		}

		embedding64, err := GetEmbedding(chunk.Text)
		if err != nil {
			return err
		}

		embedding32 := toFloat32Slice(embedding64)

		if err := p.vectorRepo.StoreEmbedding(chunk.ChunkID, embedding32); err != nil {
			return err
		}

		matches, err := p.vectorRepo.FindSimilar(embedding32, 5)
		if err != nil {
			return err
		}

		candidates := make([]eventCandidate, 0, len(matches))

		for _, match := range matches {
			if match.ID == "" || match.ID == chunk.ChunkID {
				continue
			}

			similarChunk, err := p.chunkRepo.GetByID(match.ID)
			if err != nil || similarChunk.EventID == "" {
				continue
			}

			event, err := p.eventRepo.GetByID(similarChunk.EventID)
			if err != nil {
				continue
			}

			candidates = append(candidates, eventCandidate{
				event: event,
				score: match.Score,
			})
		}

		// Determine the story before assigning the event.
		storyID, err := p.assignStoryID(
			chunk,
			candidates,
			storyKey,
		)
		if err != nil {
			return err
		}

		// Restrict similarity candidates to the selected story
		// when an explicit story key is provided.
		eventCandidates := candidates

		if storyKey != "" {
			eventCandidates = make([]eventCandidate, 0)

			for _, candidate := range candidates {
				if candidate.event.StoryID == storyID {
					eventCandidates = append(eventCandidates, candidate)
				}
			}
		}

		// Explicit event keys take priority over vector matching.
		eventID := ""

		if eventKey != "" {
			existingEvent, found, err := p.eventRepo.GetByStoryAndEventKey(
				storyID,
				eventKey,
			)
			if err != nil {
				return err
			}

			if found {
				eventID = existingEvent.EventID
			} else {
				eventID = chunk.ChunkID
			}
		} else {
			eventID = assignEventID(chunk, eventCandidates)
		}

		chunk.EventID = eventID

		if err := p.chunkRepo.UpdateEventID(chunk.ChunkID, eventID); err != nil {
			return err
		}

		event := models.Event{
			EventID:   eventID,
			EventKey:  eventKey,
			StoryID:   storyID,
			Summary:   chunk.Summary,
			Entities:  chunk.Entities,
			Sentiment: chunk.Sentiment,
			Timestamp: chunk.Timestamp,
		}

		if eventID == chunk.ChunkID {
			if err := p.eventRepo.Create(event); err != nil {
				return err
			}
		} else {
			existingEvent, err := p.eventRepo.GetByID(eventID)
			if err != nil {
				return err
			}

			event.Summary = mergeSummaries(
				existingEvent.Summary,
				chunk.Summary,
				5,
			)

			event.Entities = mergeEntities(
				existingEvent.Entities,
				chunk.Entities,
			)

			event.Sentiment = mergeSentiment(
				existingEvent.Sentiment,
				chunk.Sentiment,
			)

			if existingEvent.Timestamp > event.Timestamp {
				event.Timestamp = existingEvent.Timestamp
			}

			if err := p.eventRepo.Update(event); err != nil {
				return err
			}
		}

		if err := p.createOrUpdateStory(
			storyID,
			chunk.Entities,
			metadata.CategoryID,
			metadata.StoryTitle,
			storyKey,
		); err != nil {
			return err
		}
	}

	return nil
}

func (p *Pipeline) assignStoryID(
	chunk models.Chunk,
	candidates []eventCandidate,
	storyKey string,
) (string, error) {
	storyKey = strings.TrimSpace(storyKey)

	// Explicit story key takes priority over heuristic matching.
	if storyKey != "" {
		story, found, err := p.storyRepo.GetByStoryKey(storyKey)
		if err != nil {
			return "", err
		}

		if found {
			return story.StoryID, nil
		}

		return uuid.New().String(), nil
	}

	// Existing heuristic matching for requests without a story key.
	for _, candidate := range candidates {
		if candidate.score >= 0.7 && candidate.event.StoryID != "" {
			overlap := entityOverlap(
				chunk.Entities,
				candidate.event.Entities,
			)

			if overlap > 0 {
				return candidate.event.StoryID, nil
			}
		}
	}

	stories, err := p.storyRepo.GetAll()
	if err != nil {
		return "", err
	}

	var selectedStoryID string
	bestOverlap := 0.0

	for _, existing := range stories {
		overlap := entityOverlap(
			chunk.Entities,
			existing.Entities,
		)

		if overlap > bestOverlap {
			bestOverlap = overlap
			selectedStoryID = existing.StoryID
		}
	}

	if bestOverlap >= 0.3 && selectedStoryID != "" {
		return selectedStoryID, nil
	}

	return uuid.New().String(), nil
}

func (p *Pipeline) createOrUpdateStory(
	storyID string,
	entities []string,
	categoryID string,
	storyTitle string,
	storyKey string,
) error {
	story, err := p.storyRepo.GetByID(storyID)

	if err == nil {
		story.Entities = mergeEntities(story.Entities, entities)

		if story.CategoryID == "" {
			story.CategoryID = categoryID
		}

		if story.StoryKey == "" {
			story.StoryKey = storyKey
		}

		return p.storyRepo.Update(
			context.Background(),
			storyID,
			&story,
		)
	}

	now := time.Now()

	return p.storyRepo.Create(models.Story{
		StoryID:    storyID,
		StoryKey:   storyKey,
		Title:      storyTitleOrDefault(storyTitle),
		Entities:   entities,
		CategoryID: categoryID,
		CreatedAt:  now,
		UpdatedAt:  now,
	})
}

func storyTitleOrDefault(title string) string {
	if strings.TrimSpace(title) == "" {
		return "Auto Generated Story"
	}

	return strings.TrimSpace(title)
}

func assignEventID(
	chunk models.Chunk,
	candidates []eventCandidate,
) string {
	if len(candidates) == 0 {
		return chunk.ChunkID
	}

	selected := candidates[0]

	for _, candidate := range candidates[1:] {
		if candidate.score > selected.score {
			selected = candidate
		}
	}

	if selected.score >= 0.8 {
		return selected.event.EventID
	}

	return chunk.ChunkID
}

func entityOverlap(a, b []string) float64 {
	if len(a) == 0 || len(b) == 0 {
		return 0
	}

	matches := 0

	for _, x := range a {
		for _, y := range b {
			if x == y {
				matches++
				break
			}
		}
	}

	return float64(matches) / float64(len(a))
}

func mergeEntities(base []string, extra []string) []string {
	seen := map[string]struct{}{}
	merged := make([]string, 0, len(base)+len(extra))

	for _, entity := range base {
		if _, ok := seen[entity]; !ok {
			seen[entity] = struct{}{}
			merged = append(merged, entity)
		}
	}

	for _, entity := range extra {
		if _, ok := seen[entity]; !ok {
			seen[entity] = struct{}{}
			merged = append(merged, entity)
		}
	}

	return merged
}

func mergeSummaries(existing, incoming string, limit int) string {
	summaries := make([]string, 0)
	seen := make(map[string]struct{})

	for _, summary := range strings.Split(existing+"\n"+incoming, "\n") {
		summary = strings.TrimSpace(summary)

		if summary == "" {
			continue
		}

		if _, exists := seen[summary]; exists {
			continue
		}

		seen[summary] = struct{}{}
		summaries = append(summaries, summary)
	}

	if limit > 0 && len(summaries) > limit {
		summaries = summaries[len(summaries)-limit:]
	}

	return strings.Join(summaries, "\n")
}

func mergeSentiment(existing, incoming string) string {
	existing = strings.ToLower(strings.TrimSpace(existing))
	incoming = strings.ToLower(strings.TrimSpace(incoming))

	if existing == "" {
		return incoming
	}

	if incoming == "" {
		return existing
	}

	if existing == incoming {
		return existing
	}

	if existing == "neutral" {
		return incoming
	}

	if incoming == "neutral" {
		return existing
	}

	return "mixed"
}

func toFloat32Slice(values []float64) []float32 {
	result := make([]float32, len(values))

	for i, value := range values {
		result[i] = float32(value)
	}

	return result
}

func hashContent(text string) string {
	normalized := strings.ToLower(
		strings.Join(strings.Fields(text), " "),
	)

	hash := sha256.Sum256([]byte(normalized))

	return hex.EncodeToString(hash[:])
}
