package processing

import (
	"reflect"
	"testing"

	"PrasadNaik1310/archer/internal/models"
)

func TestAssignEventID(t *testing.T) {
	chunk := models.Chunk{ChunkID: "new-chunk"}

	tests := []struct {
		name       string
		candidates []eventCandidate
		expected   string
	}{
		{
			name:       "no candidates",
			candidates: nil,
			expected:   "new-chunk",
		},
		{
			name: "similarity below threshold",
			candidates: []eventCandidate{
				{
					event: models.Event{EventID: "event-1"},
					score: 0.75,
				},
			},
			expected: "new-chunk",
		},
		{
			name: "reuse event above threshold",
			candidates: []eventCandidate{
				{
					event: models.Event{EventID: "event-1"},
					score: 0.85,
				},
			},
			expected: "event-1",
		},
		{
			name: "select highest scoring candidate",
			candidates: []eventCandidate{
				{
					event: models.Event{EventID: "event-1"},
					score: 0.82,
				},
				{
					event: models.Event{EventID: "event-2"},
					score: 0.91,
				},
			},
			expected: "event-2",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := assignEventID(chunk, tt.candidates)

			if got != tt.expected {
				t.Errorf("got %q, want %q", got, tt.expected)
			}
		})
	}
}

func TestEntityOverlap(t *testing.T) {
	tests := []struct {
		name     string
		a        []string
		b        []string
		expected float64
	}{
		{
			name:     "empty entities",
			a:        nil,
			b:        []string{"OpenAI"},
			expected: 0,
		},
		{
			name:     "complete overlap",
			a:        []string{"OpenAI", "API"},
			b:        []string{"OpenAI", "API"},
			expected: 1,
		},
		{
			name:     "partial overlap",
			a:        []string{"OpenAI", "API"},
			b:        []string{"OpenAI"},
			expected: 0.5,
		},
		{
			name:     "no overlap",
			a:        []string{"OpenAI"},
			b:        []string{"Google"},
			expected: 0,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := entityOverlap(tt.a, tt.b)

			if got != tt.expected {
				t.Errorf("got %f, want %f", got, tt.expected)
			}
		})
	}
}

func TestMergeEntities(t *testing.T) {
	base := []string{"OpenAI", "API"}
	extra := []string{"API", "AI"}

	expected := []string{"OpenAI", "API", "AI"}
	got := mergeEntities(base, extra)

	if !reflect.DeepEqual(got, expected) {
		t.Errorf("got %v, want %v", got, expected)
	}
}

func TestMergeSummaries(t *testing.T) {
	tests := []struct {
		name     string
		existing string
		incoming string
		limit    int
		expected string
	}{
		{
			name:     "merge unique summaries",
			existing: "First",
			incoming: "Second",
			limit:    5,
			expected: "First\nSecond",
		},
		{
			name:     "remove duplicate summaries",
			existing: "First\nSecond",
			incoming: "Second\nThird",
			limit:    5,
			expected: "First\nSecond\nThird",
		},
		{
			name:     "respect summary limit",
			existing: "First\nSecond",
			incoming: "Third",
			limit:    2,
			expected: "Second\nThird",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := mergeSummaries(
				tt.existing,
				tt.incoming,
				tt.limit,
			)

			if got != tt.expected {
				t.Errorf("got %q, want %q", got, tt.expected)
			}
		})
	}
}

func TestMergeSentiment(t *testing.T) {
	tests := []struct {
		existing string
		incoming string
		expected string
	}{
		{"positive", "positive", "positive"},
		{"neutral", "positive", "positive"},
		{"negative", "neutral", "negative"},
		{"positive", "negative", "mixed"},
		{"", "positive", "positive"},
		{"positive", "", "positive"},
	}

	for _, tt := range tests {
		got := mergeSentiment(tt.existing, tt.incoming)

		if got != tt.expected {
			t.Errorf(
				"mergeSentiment(%q, %q) = %q, want %q",
				tt.existing,
				tt.incoming,
				got,
				tt.expected,
			)
		}
	}
}

func TestHashContent(t *testing.T) {
	first := hashContent("OpenAI launches a new API")
	second := hashContent("  openai   launches a new API  ")

	if first != second {
		t.Errorf("normalized identical content produced different hashes")
	}

	third := hashContent("Google launches a new API")

	if first == third {
		t.Errorf("different content produced the same hash")
	}
}
