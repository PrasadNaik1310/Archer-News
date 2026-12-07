package ingestion

import (
	"PrasadNaik1310/archer/internal/models"
	"net/http"

	"github.com/gin-gonic/gin"
)

type Handler struct {
	service *Service
}

type ingestRequest struct {
	Text        string `json:"text" binding:"required"`
	Title       string `json:"title"`
	StoryTitle  string `json:"story_title"`
	Publisher   string `json:"publisher"`
	SourceURL   string `json:"source_url"`
	PublishedAt int64  `json:"published_at"`
	CategoryID  string `json:"category_id"`
	StoryKey    string `json:"story_key"`
	EventKey    string `json:"event_key"`
}

func NewHandler(service *Service) *Handler {
	return &Handler{service: service}
}

func (h *Handler) Ingest(c *gin.Context) {
	var req ingestRequest

	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{
			"error": "invalid request: " + err.Error(),
		})
		return
	}

	metadata := models.ArticleMetadata{
		Title:       req.Title,
		StoryTitle:  req.StoryTitle,
		StoryKey:    req.StoryKey,
		Publisher:   req.Publisher,
		SourceURL:   req.SourceURL,
		PublishedAt: req.PublishedAt,
		CategoryID:  req.CategoryID,
		EventKey:    req.EventKey,
	}

	if err := h.service.Ingest(req.Text, metadata); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{
			"error": err.Error(),
		})
		return
	}

	c.JSON(http.StatusOK, gin.H{"status": "ok"})
}
