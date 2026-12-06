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
	Publisher   string `json:"publisher"`
	SourceURL   string `json:"source_url"`
	PublishedAt int64  `json:"published_at"`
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
		Publisher:   req.Publisher,
		SourceURL:   req.SourceURL,
		PublishedAt: req.PublishedAt,
	}

	if err := h.service.Ingest(req.Text, metadata); err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{
			"error": err.Error(),
		})
		return
	}

	c.JSON(http.StatusOK, gin.H{"status": "ok"})
}
