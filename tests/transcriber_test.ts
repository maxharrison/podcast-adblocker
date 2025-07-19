import { assertEquals } from "https://deno.land/std@0.208.0/assert/mod.ts";
import { CloudflareWhisperTranscriber } from "../source/transcriber.ts";

Deno.test("CloudflareWhisperTranscriber transcribes audio (mocked API)", async () => {
  // Mock fetch to simulate Cloudflare Whisper API
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (input, init) => {
    return {
      ok: true,
      json: async () => ({
        success: true,
        result: {
          words: [
            { start: 0, end: 1, word: "Hello" },
            { start: 1, end: 2, word: "world" }
          ]
        }
      })
    } as Response;
  };

  const transcriber = new CloudflareWhisperTranscriber("dummy", "dummy");
  const dummyAudio = new ArrayBuffer(8);
  const segments = await transcriber.transcribe(dummyAudio);
  assertEquals(segments.length, 2);
  assertEquals(segments[0].text, "Hello");
  assertEquals(segments[1].text, "world");

  // Restore original fetch
  globalThis.fetch = originalFetch;
}); 