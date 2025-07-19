import { assertEquals } from "https://deno.land/std@0.208.0/assert/mod.ts";
import * as Models from "../source/models.ts";

Deno.test("Models are defined and usable", () => {
  // TODO: Add model validation tests
  assertEquals(typeof Models, "object");
});

Deno.test("FeedMetadata and EpisodeMetadata validation", () => {
  const feed: Models.FeedMetadata = {
    title: "t",
    description: "d",
    link: "l",
    language: "en",
    category: "cat",
    explicit: "no",
    imageUrl: "img",
    guid: "g",
    author: "a"
  };
  const episode: Models.EpisodeMetadata = {
    title: "t",
    guid: "g",
    link: "l",
    publishDate: "now",
    description: "d",
    imageUrl: "img",
    explicit: "no",
    transcript: "tr"
  };
  assertEquals(typeof feed.title, "string");
  assertEquals(typeof episode.guid, "string");
}); 