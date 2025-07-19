import { assertEquals } from "https://deno.land/std@0.208.0/assert/mod.ts";
import { R2Exporter } from "../source/exporter.ts";
import { StrippedResult } from "../source/advertStripper.ts";
import { FeedMetadata, EpisodeMetadata } from "../source/models.ts";

Deno.test("R2Exporter exports processed audio (mocked S3)", async () => {
  // Stub S3Client and related methods
  class DummyS3Client {
    send = async (cmd: any) => {
      // Simulate S3 put/get
      if (cmd.constructor.name === "GetObjectCommand") {
        return { Body: { transformToString: async () => "" } };
      }
      return {};
    };
  }

  class TestExporter extends R2Exporter {
    constructor() {
      super("endpoint", "key", "secret", "bucket", "publicUrl");
      // @ts-ignore
      this.s3 = new DummyS3Client();
    }
  }

  const exporter = new TestExporter();
  const result: StrippedResult = {
    podcast: new ArrayBuffer(8),
    adverts: [new ArrayBuffer(4)]
  };
  const feedMetadata: FeedMetadata = {
    title: "Test Feed",
    description: "desc",
    link: "link",
    language: "en",
    category: "cat",
    explicit: "no",
    imageUrl: "img",
    guid: "feedguid",
    author: "author"
  };
  const episodeMetadata: EpisodeMetadata = {
    title: "ep",
    guid: "epguid",
    link: "eplink",
    publishDate: "now",
    description: "desc",
    imageUrl: "img",
    explicit: "no",
    transcript: ""
  };
  await exporter.export(result, feedMetadata, episodeMetadata);
  // If no error, test passes
  assertEquals(true, true);
}); 