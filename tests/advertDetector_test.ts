import { assertEquals } from "https://deno.land/std@0.208.0/assert/mod.ts";
import { OpenAIGPTAdvertDetector } from "../source/advertDetector.ts";
import { TextSegment } from "../source/models.ts";

Deno.test("OpenAIGPTAdvertDetector detects adverts (mocked AI API)", async () => {
  // Patch the OpenAI client used in the detector
  class TestDetector extends OpenAIGPTAdvertDetector {
    constructor() {
      super("dummy", "dummy");
      // Override the openai.responses.parse method
      this.openai = {
        responses: {
          parse: async (_: any) => ({
            output_parsed: {
              advertSegments: [
                {
                  startSeconds: 10,
                  endSeconds: 20,
                  description: "Test advert segment."
                }
              ]
            }
          })
        }
      } as any;
    }
  }

  const detector = new TestDetector();
  const segments: TextSegment[] = [
    { startSeconds: 0, endSeconds: 10, text: "Intro" },
    { startSeconds: 10, endSeconds: 20, text: "Buy our product!" },
    { startSeconds: 20, endSeconds: 30, text: "Main content" }
  ];
  const result = await detector.detectAdvertSegments(segments);
  assertEquals(result.length, 1);
  assertEquals(result[0].description, "Test advert segment.");
  assertEquals(result[0].startSeconds, 10);
  assertEquals(result[0].endSeconds, 20);
}); 