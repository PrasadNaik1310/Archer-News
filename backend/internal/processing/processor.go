package processing

import (
	"time"

	"PrasadNaik1310/archer/internal/models"

	"github.com/google/uuid"
)

type Processor struct{}

func NewProcessor() *Processor {
	return &Processor{}
}

func (p *Processor) ProcessArticle(text string, metadata models.ArticleMetadata) []models.Chunk {

	// 1. chunk text
	chunksText := ChunkText(text, 80)

	var result []models.Chunk

	for _, chunkText := range chunksText {

		// 2. LLM processing
		summary, entities, sentiment := AnalyzeText(chunkText)
		chunkID := uuid.New().String()
		embeddingID := ""

		// 3. embyedding
		embedding, err := GetEmbedding(chunkText)
		if err == nil && len(embedding) > 0 {
			embeddingID = chunkID
		}

		chunk := models.Chunk{
			ChunkID:     chunkID,
			Text:        chunkText,
			Summary:     summary,
			Entities:    entities,
			Sentiment:   sentiment,
			EmbeddingID: embeddingID,
			Timestamp:   articleTimestamp(metadata.PublishedAt),
			Title:       metadata.Title,
			Publisher:   metadata.Publisher,
			SourceURL:   metadata.SourceURL,
			PublishedAt: metadata.PublishedAt,
		}

		result = append(result, chunk)
	}

	return result
}

func articleTimestamp(publishedAt int64) int64 {
	if publishedAt > 0 {
		return publishedAt
	}
	return time.Now().Unix()
}
