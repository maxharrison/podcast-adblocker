import { assertEquals } from "https://deno.land/std@0.208.0/assert/mod.ts";
import { PodcastDownloaderOpus } from "../source/podcastDownloader.ts";
import { Buffer } from "node:buffer";

// --- Mock HTTP server setup ---
const PODCAST_XML = `<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0">
  <channel>
    <title>Test Podcast</title>
    <description>Test Description</description>
    <link>http://localhost:8080/</link>
    <language>en</language>
    <item>
      <title>Episode 1</title>
      <guid>ep1</guid>
      <link>http://localhost:8080/audio.mp3</link>
      <pubDate>Mon, 01 Jan 2024 00:00:00 GMT</pubDate>
      <description>Episode 1 Description</description>
      <enclosure url="http://localhost:8080/audio.mp3" type="audio/mpeg"/>
      <itunes:image>http://localhost:8080/image.jpg</itunes:image>
      <itunes:explicit>false</itunes:explicit>
    </item>
    <itunes:category>Technology</itunes:category>
    <itunes:explicit>false</itunes:explicit>
    <itunes:image>http://localhost:8080/image.jpg</itunes:image>
    <itunes:author>Test Author</itunes:author>
  </channel>
</rss>`;

const AUDIO_BYTES = new Uint8Array([1,2,3,4,5]); // Dummy audio file

function startMockServer() {
  return Deno.serve({ port: 8080 }, (req) => {
    if (req.url.endsWith("/feed.xml")) {
      return new Response(PODCAST_XML, { headers: { "Content-Type": "application/xml" } });
    }
    if (req.url.endsWith("/audio.mp3")) {
      return new Response(AUDIO_BYTES, { headers: { "Content-Type": "audio/mpeg" } });
    }
    if (req.url.endsWith("/image.jpg")) {
      return new Response(new Uint8Array([0]), { headers: { "Content-Type": "image/jpeg" } });
    }
    return new Response("Not found", { status: 404 });
  });
}

Deno.test("PodcastDownloaderOpus downloads and parses podcast feed (mocked)", async () => {
  const server = startMockServer();
  // Patch ffmpeg-related methods to avoid real processing
  class TestDownloader extends PodcastDownloaderOpus {
    protected override async convertToOpus(inputBuffer: Buffer): Promise<Buffer> {
      // Return the input buffer as-is for testing
      return inputBuffer;
    }
    protected override async splitOpusBufferIntoChunks(inputBuffer: Buffer): Promise<Buffer[]> {
      // Return the buffer in a single chunk for testing
      return [inputBuffer];
    }
  }
  const downloader = new TestDownloader();
  const result = await downloader.downloadLatestEpisode("http://localhost:8080/feed.xml");
  assertEquals(result.feedMetadata.title, "Test Podcast");
  assertEquals(result.episodeMetadata.title, "Episode 1");
  assertEquals(new Uint8Array(result.originalAudioBuffer), AUDIO_BYTES);
  server.shutdown();
}); 