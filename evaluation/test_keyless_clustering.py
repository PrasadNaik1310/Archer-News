#!/usr/bin/env python3
"""Regression tests for final event-to-story projection in the replay."""
import unittest

from keyless_clustering import resolve_final_story_ids


class FinalStoryProjectionTests(unittest.TestCase):
    def test_prior_articles_follow_event_after_story_reassignment(self):
        article_event = {
            "prior-report": "shared-event",
            "reassigning-report": "shared-event",
        }
        event_story = {"shared-event": "story-before"}

        # Processing the second article selects a different StoryID and updates
        # the existing event, just as the production pipeline does.
        event_story["shared-event"] = "story-after"

        final_stories = resolve_final_story_ids(article_event, event_story)
        self.assertEqual(final_stories["prior-report"], "story-after")
        self.assertEqual(final_stories["reassigning-report"], "story-after")
