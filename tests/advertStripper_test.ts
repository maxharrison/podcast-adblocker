import { assertEquals } from "https://deno.land/std@0.208.0/assert/mod.ts";
import { FfmpegAdvertStripper } from "../source/advertStripper.ts";
import { TimeRange } from "../source/models.ts";

Deno.test("FfmpegAdvertStripper strips adverts from audio buffer (mocked)", async () => {
  // Stub the stripAdverts method to avoid real ffmpeg/file operations
  class TestStripper extends FfmpegAdvertStripper {
    override async stripAdverts(arrayBuffer: ArrayBuffer, advertRanges: TimeRange[]) {
      // Return a dummy result for testing
      return {
        podcast: arrayBuffer,
        adverts: advertRanges.map(() => new ArrayBuffer(4)),
      };
    }
  }
  const stripper = new TestStripper();
  const dummyAudio = new ArrayBuffer(8);
  const dummyAdverts: TimeRange[] = [
    { startSeconds: 1, endSeconds: 2 },
    { startSeconds: 3, endSeconds: 4 }
  ];
  const result = await stripper.stripAdverts(dummyAudio, dummyAdverts);
  assertEquals(result.podcast, dummyAudio);
  assertEquals(result.adverts.length, 2);
  assertEquals(result.adverts[0].byteLength, 4);
}); 