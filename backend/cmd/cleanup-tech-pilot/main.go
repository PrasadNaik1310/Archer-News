package main

import (
	"bufio"
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"os"
	"sort"
	"strings"
	"time"

	archermongo "PrasadNaik1310/archer/internal/db/mongo"
	archervector "PrasadNaik1310/archer/internal/db/vector"

	"github.com/joho/godotenv"
	"go.mongodb.org/mongo-driver/bson"
	mongodriver "go.mongodb.org/mongo-driver/v2/mongo"
)

const openAIStoryID = "251e7fe0-67d6-4065-bae8-2e2c7b87a91e"

type expectedArticle struct {
	title     string
	sourceURL string
}

var targetArticles = []expectedArticle{
	{
		title:     "Asterion releases Orion model for structured research tasks",
		sourceURL: "https://example.com/archer-demo/tech-ai/2026-01-12-asterion-releases-orion-model-for-structured-research-tasks",
	},
	{
		title:     "Asterion opens Orion API to independent software teams",
		sourceURL: "https://example.com/archer-demo/tech-ai/2026-02-24-asterion-opens-orion-api-to-independent-software-teams",
	},
	{
		title:     "Asterion selects Cloudmere for Orion inference regions",
		sourceURL: "https://example.com/archer-demo/tech-ai/2026-04-07-asterion-selects-cloudmere-for-orion-inference-regions",
	},
	{
		title:     "Asterion replaces Orion preview seat fees with usage tiers",
		sourceURL: "https://example.com/archer-demo/tech-ai/2026-05-19-asterion-replaces-orion-preview-seat-fees-with-usage-tiers",
	},
	{
		title:     "Independent evaluation urges clearer uncertainty signals for Orion",
		sourceURL: "https://example.com/archer-demo/tech-ai/2026-07-08-independent-evaluation-urges-clearer-uncertainty-signals-for-orion",
	},
	{
		title:     "Asterion adds workflow tools as Orion passes 500 integrations",
		sourceURL: "https://example.com/archer-demo/tech-ai/2026-09-23-asterion-adds-workflow-tools-as-orion-passes-500-integrations",
	},
}

type chunkRecord struct {
	ChunkID   string `bson:"chunk_id"`
	EventID   string `bson:"event_id"`
	Title     string `bson:"title"`
	Publisher string `bson:"publisher"`
	SourceURL string `bson:"source_url"`
}

type eventRecord struct {
	EventID  string   `bson:"event_id"`
	StoryID  string   `bson:"story_id"`
	Entities []string `bson:"entities"`
}

type storyAction struct {
	StoryID         string
	Remaining       int
	DeleteStory     bool
	RebuiltEntities []string
}

func loadEnvironment() error {
	for _, path := range []string{".env", "../.env", "../../.env"} {
		if err := godotenv.Load(path); err == nil {
			break
		}
	}

	if os.Getenv("MONGO_URI") == "" {
		return errors.New("MONGO_URI not found; check your root .env file")
	}

	if os.Getenv("PINECONE_API_KEY") == "" {
		return errors.New("PINECONE_API_KEY not found")
	}

	if os.Getenv("PINECONE_INDEX_HOST") == "" &&
		os.Getenv("PINECONE_HOST") == "" {
		return errors.New("PINECONE_INDEX_HOST not found")
	}

	return nil
}

func findChunks(
	ctx context.Context,
	collection *mongodriver.Collection,
) ([]chunkRecord, error) {
	urls := make([]string, 0, len(targetArticles))

	for _, article := range targetArticles {
		urls = append(urls, article.sourceURL)
	}

	cursor, err := collection.Find(ctx, bson.M{
		"source_url": bson.M{"$in": urls},
	})
	if err != nil {
		return nil, err
	}
	defer cursor.Close(ctx)

	var chunks []chunkRecord

	if err := cursor.All(ctx, &chunks); err != nil {
		return nil, err
	}

	return chunks, nil
}

func findEvents(
	ctx context.Context,
	collection *mongodriver.Collection,
	eventIDs []string,
) ([]eventRecord, error) {
	cursor, err := collection.Find(ctx, bson.M{
		"event_id": bson.M{"$in": eventIDs},
	})
	if err != nil {
		return nil, err
	}
	defer cursor.Close(ctx)

	var events []eventRecord

	if err := cursor.All(ctx, &events); err != nil {
		return nil, err
	}

	return events, nil
}

func uniqueStrings(values []string) []string {
	seen := make(map[string]bool)
	result := make([]string, 0, len(values))

	for _, value := range values {
		if value == "" || seen[value] {
			continue
		}

		seen[value] = true
		result = append(result, value)
	}

	sort.Strings(result)
	return result
}

func contains(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}

	return false
}

func buildStoryActions(
	ctx context.Context,
	eventCollection *mongodriver.Collection,
	storyIDs []string,
	targetEventIDs map[string]bool,
) ([]storyAction, error) {
	actions := make([]storyAction, 0, len(storyIDs))
	openAIStoryPreserved := false

	for _, storyID := range storyIDs {
		events, err := findStoryEvents(ctx, eventCollection, storyID)
		if err != nil {
			return nil, err
		}

		remaining := make([]eventRecord, 0)

		for _, event := range events {
			if !targetEventIDs[event.EventID] {
				remaining = append(remaining, event)
			}
		}

		action := storyAction{
			StoryID:     storyID,
			Remaining:   len(remaining),
			DeleteStory: len(remaining) == 0,
		}

		entitySet := make(map[string]bool)

		for _, event := range remaining {
			for _, entity := range event.Entities {
				if entity != "" {
					entitySet[entity] = true
				}
			}
		}

		for entity := range entitySet {
			action.RebuiltEntities = append(
				action.RebuiltEntities,
				entity,
			)
		}

		sort.Strings(action.RebuiltEntities)

		if storyID == openAIStoryID {
			if action.DeleteStory {
				return nil, errors.New(
					"OpenAI story has no remaining events; refusing cleanup",
				)
			}

			if !contains(action.RebuiltEntities, "OpenAI") {
				return nil, errors.New(
					"OpenAI story's original event could not be verified",
				)
			}

			openAIStoryPreserved = true
		}

		actions = append(actions, action)
	}

	if !openAIStoryPreserved {
		return nil, errors.New(
			"expected contaminated OpenAI story was not found; refusing cleanup",
		)
	}

	return actions, nil
}

func findStoryEvents(
	ctx context.Context,
	collection *mongodriver.Collection,
	storyID string,
) ([]eventRecord, error) {
	cursor, err := collection.Find(ctx, bson.M{
		"story_id": storyID,
	})
	if err != nil {
		return nil, err
	}
	defer cursor.Close(ctx)

	var events []eventRecord

	if err := cursor.All(ctx, &events); err != nil {
		return nil, err
	}

	return events, nil
}

func main() {
	execute := flag.Bool(
		"execute",
		false,
		"perform the cleanup; without this flag, only preview",
	)
	flag.Parse()

	if err := loadEnvironment(); err != nil {
		log.Fatal(err)
	}

	ctx, cancel := context.WithTimeout(
		context.Background(),
		3*time.Minute,
	)
	defer cancel()

	mongoClient, err := archermongo.NewClient()
	if err != nil {
		log.Fatalf("MongoDB connection failed: %v", err)
	}
	defer mongoClient.Conn.Disconnect(context.Background())

	vectorClient, err := archervector.NewClient()
	if err != nil {
		log.Fatalf("Pinecone connection failed: %v", err)
	}

	db := mongoClient.Conn.Database("Archer")

	chunkCollection := db.Collection("chunks")
	eventCollection := db.Collection("events")
	storyCollection := db.Collection("stories")

	// 1. Find only the six exact failed pilot articles.
	chunks, err := findChunks(ctx, chunkCollection)
	if err != nil {
		log.Fatalf("Failed to inspect chunks: %v", err)
	}

	if len(chunks) != len(targetArticles) {
		log.Fatalf(
			"Expected exactly 6 target chunks, found %d. No changes made.",
			len(chunks),
		)
	}

	expected := make(map[string]string)

	for _, article := range targetArticles {
		expected[article.sourceURL] = article.title
	}

	chunkIDs := make([]string, 0, len(chunks))
	eventIDList := make([]string, 0, len(chunks))
	chunkIDSet := make(map[string]bool)

	for _, chunk := range chunks {
		expectedTitle, ok := expected[chunk.SourceURL]

		if !ok || chunk.Title != expectedTitle {
			log.Fatalf(
				"Unexpected chunk found: %s. No changes made.",
				chunk.SourceURL,
			)
		}

		if chunk.Publisher != "Archer Technology Wire (Synthetic)" {
			log.Fatalf(
				"Unexpected publisher for %s: %q. No changes made.",
				chunk.Title,
				chunk.Publisher,
			)
		}

		if chunk.ChunkID == "" || chunk.EventID == "" {
			log.Fatalf(
				"Missing chunk_id or event_id for %s. No changes made.",
				chunk.Title,
			)
		}

		if chunkIDSet[chunk.ChunkID] {
			log.Fatalf("Duplicate chunk ID: %s", chunk.ChunkID)
		}

		chunkIDSet[chunk.ChunkID] = true
		chunkIDs = append(chunkIDs, chunk.ChunkID)
		eventIDList = append(eventIDList, chunk.EventID)
	}

	sort.Strings(chunkIDs)

	// 2. Inspect all events associated with those chunks.
	eventIDs := uniqueStrings(eventIDList)

	events, err := findEvents(ctx, eventCollection, eventIDs)
	if err != nil {
		log.Fatalf("Failed to inspect events: %v", err)
	}

	if len(events) != len(eventIDs) {
		log.Fatalf(
			"Expected %d event records, found %d. No changes made.",
			len(eventIDs),
			len(events),
		)
	}

	targetEventSet := make(map[string]bool)
	storyIDList := make([]string, 0)

	for _, event := range events {
		targetEventSet[event.EventID] = true
		storyIDList = append(storyIDList, event.StoryID)

		if event.StoryID == "" {
			log.Fatalf(
				"Event %s has no story ID. No changes made.",
				event.EventID,
			)
		}
	}

	// 3. Confirm no unrelated chunks share the target events.
	allEventChunks, err := findChunksForEvents(
		ctx,
		chunkCollection,
		eventIDs,
	)
	if err != nil {
		log.Fatalf("Failed to inspect event chunks: %v", err)
	}

	if len(allEventChunks) != len(chunks) {
		log.Fatalf(
			"Target events contain additional or missing chunks. "+
				"Found %d associated chunks, expected %d. No changes made.",
			len(allEventChunks),
			len(chunks),
		)
	}

	for _, chunk := range allEventChunks {
		if !chunkIDSet[chunk.ChunkID] {
			log.Fatalf(
				"Event contains an unrelated chunk %s. No changes made.",
				chunk.ChunkID,
			)
		}
	}

	storyIDs := uniqueStrings(storyIDList)

	// 4. Determine which stories can be deleted and which must remain.
	actions, err := buildStoryActions(
		ctx,
		eventCollection,
		storyIDs,
		targetEventSet,
	)
	if err != nil {
		log.Fatalf("Story safety check failed: %v", err)
	}

	fmt.Println("\n========== CLEANUP PREVIEW ==========")
	fmt.Printf("Target chunks: %d\n", len(chunkIDs))
	fmt.Printf("Target events: %d\n", len(eventIDs))
	fmt.Printf("Affected stories: %d\n", len(storyIDs))

	fmt.Println("\nChunks selected:")
	for _, chunk := range chunks {
		fmt.Printf(
			"- %s | chunk=%s | event=%s\n",
			chunk.Title,
			chunk.ChunkID,
			chunk.EventID,
		)
	}

	fmt.Println("\nStory actions:")
	for _, action := range actions {
		if action.DeleteStory {
			fmt.Printf(
				"- DELETE story %s (no remaining events)\n",
				action.StoryID,
			)
		} else {
			fmt.Printf(
				"- PRESERVE story %s (%d remaining events); rebuild entities: %v\n",
				action.StoryID,
				action.Remaining,
				action.RebuiltEntities,
			)
		}
	}

	fmt.Println("\nOriginal OpenAI story will be preserved.")

	if !*execute {
		fmt.Println("\nPreview only. No database or vector records were changed.")
		fmt.Println("To execute, rerun with --execute.")
		return
	}

	fmt.Print("\nType DELETE TECH PILOT to confirm: ")

	reader := bufio.NewReader(os.Stdin)
	confirmation, _ := reader.ReadString('\n')

	if strings.TrimSpace(confirmation) != "DELETE TECH PILOT" {
		fmt.Println("Confirmation did not match. Nothing deleted.")
		return
	}

	// 5. Remove the six exact Pinecone vectors.
	if err := vectorClient.Index.DeleteVectorsById(ctx, chunkIDs); err != nil {
		log.Fatalf("Pinecone deletion failed: %v", err)
	}

	fmt.Println("Deleted target vectors from Pinecone.")

	// 6. Delete the target MongoDB chunks.
	chunkResult, err := chunkCollection.DeleteMany(
		ctx,
		bson.M{"chunk_id": bson.M{"$in": chunkIDs}},
	)
	if err != nil {
		log.Fatalf("MongoDB chunk deletion failed: %v", err)
	}

	if chunkResult.DeletedCount != int64(len(chunkIDs)) {
		log.Fatalf(
			"Expected to delete %d chunks, deleted %d.",
			len(chunkIDs),
			chunkResult.DeletedCount,
		)
	}

	fmt.Printf("Deleted %d MongoDB chunks.\n", chunkResult.DeletedCount)

	// 7. Delete target events.
	eventResult, err := eventCollection.DeleteMany(
		ctx,
		bson.M{"event_id": bson.M{"$in": eventIDs}},
	)
	if err != nil {
		log.Fatalf("MongoDB event deletion failed: %v", err)
	}

	if eventResult.DeletedCount != int64(len(eventIDs)) {
		log.Fatalf(
			"Expected to delete %d events, deleted %d.",
			len(eventIDs),
			eventResult.DeletedCount,
		)
	}

	fmt.Printf("Deleted %d MongoDB events.\n", eventResult.DeletedCount)

	// 8. Delete empty Asterion stories and repair surviving story entities.
	for _, action := range actions {
		if action.DeleteStory {
			result, err := storyCollection.DeleteOne(
				ctx,
				bson.M{"story_id": action.StoryID},
			)
			if err != nil {
				log.Fatalf(
					"Failed to delete story %s: %v",
					action.StoryID,
					err,
				)
			}

			if result.DeletedCount != 1 {
				log.Fatalf(
					"Expected to delete story %s, deleted %d.",
					action.StoryID,
					result.DeletedCount,
				)
			}

			fmt.Printf("Deleted empty story %s.\n", action.StoryID)
			continue
		}

		_, err := storyCollection.UpdateOne(
			ctx,
			bson.M{"story_id": action.StoryID},
			bson.M{
				"$set": bson.M{
					"entities":   action.RebuiltEntities,
					"updated_at": time.Now(),
				},
			},
		)
		if err != nil {
			log.Fatalf(
				"Failed to repair story %s: %v",
				action.StoryID,
				err,
			)
		}

		fmt.Printf("Rebuilt entities for story %s.\n", action.StoryID)
	}

	fmt.Println("\nCleanup completed.")
}

func findChunksForEvents(
	ctx context.Context,
	collection *mongodriver.Collection,
	eventIDs []string,
) ([]chunkRecord, error) {
	cursor, err := collection.Find(ctx, bson.M{
		"event_id": bson.M{"$in": eventIDs},
	})
	if err != nil {
		return nil, err
	}
	defer cursor.Close(ctx)

	var chunks []chunkRecord

	if err := cursor.All(ctx, &chunks); err != nil {
		return nil, err
	}

	return chunks, nil
}
