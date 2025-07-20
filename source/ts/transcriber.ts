import { TextSegment, TextSegmentSchema } from './models.ts';
import { z } from 'npm:zod';
import { Buffer } from 'node:buffer';
import { promises as fs } from 'node:fs';
import { exec } from 'node:child_process';
import { promisify } from 'node:util';
import { join } from 'node:path';
import { tmpdir } from 'node:os';



export interface Transcriber {
	transcribe(audio: ArrayBuffer): Promise<TextSegment[]>;
}


export class CloudflareWhisperTranscriber implements Transcriber {
	private execAsync = promisify(exec);

	constructor(private accountId: string, private apiToken: string) {}	

	async transcribeSingleSegment(audio: ArrayBuffer): Promise<TextSegment[]> {
		const api_url = `https://api.cloudflare.com/client/v4/accounts/${this.accountId}/ai/run/@cf/openai/whisper`;

		const response = await fetch(api_url, {
			method: "POST",
			headers: {
				"Authorization": `Bearer ${this.apiToken}`,
				"Content-Type": "application/octet-stream"
			},
			body: Buffer.from(audio)
		});

		if (!response.ok) {
			throw new Error(`Transcription request failed: ${response.statusText}`);
		}

		const resJson = await response.json();

		if (!resJson.success || !resJson.result) {
			throw new Error("Transcription failed");
		}

		const result = resJson.result;
		let wordsArray: any[] = [];

		if (result.words) {
			if (Array.isArray(result.words)) {
				wordsArray = result.words;
			} else {
				wordsArray = [result.words];
			}
		} else if (result.text) {
			wordsArray = [{
				word: result.text,
				start: 0,
				end: 1
			}];
		}

		if (wordsArray.length === 0) {
			throw new Error("No transcription data found");
		}

		const segments: TextSegment[] = wordsArray
			.map((word: any) => {
				let { start, end, word: text } = word;

				if (start == null && end == null) return null;

				// If only one is null, copy the other
				if (start == null) start = end;
				if (end == null) end = start;

				// Ensure the text is a string
				if (typeof text !== 'string') return null;

				return {
					startSeconds: start,
					endSeconds: end,
					text
				};
			})
			.filter((segment: TextSegment | null): segment is TextSegment => segment !== null);
	

		const transcription = z.array(TextSegmentSchema).parse(segments);

		if (transcription.length === 0) {
			throw new Error("No transcription segments found");
		}

		return transcription;
	}

	private async splitAudioIntoSegments(audio: ArrayBuffer): Promise<{ filePath: string; offsetSeconds: number }[]> {
		const tempDir = tmpdir();
		const timestamp = Date.now();
		const inputFile = join(tempDir, `audio_${timestamp}.wav`);
		const outputPattern = join(tempDir, `segment_${timestamp}_%03d.mp3`);

		try {
			await fs.writeFile(inputFile, Buffer.from(audio));

			const ffmpegCommand = `ffmpeg -i "${inputFile}" -f segment -segment_time 60 -c:a libmp3lame -b:a 64k -ar 16000 "${outputPattern}"`;
			await this.execAsync(ffmpegCommand);

			const segmentFiles = await fs.readdir(tempDir);
			const segments = segmentFiles
				.filter(file => file.startsWith(`segment_${timestamp}_`))
				.sort()
				.map(async (file, index) => {
					const filePath = join(tempDir, file);
					const stats = await fs.stat(filePath);
					console.log(`Segment ${index}: ${file}, size: ${(stats.size / 1024 / 1024).toFixed(2)} MB`);
					return {
						filePath,
						offsetSeconds: index * 60
					};
				});

			const segmentResults = await Promise.all(segments);
			await fs.unlink(inputFile);
			return segmentResults;
		} catch (error) {
			try {
				await fs.unlink(inputFile);
			} catch {}
			throw new Error(`Failed to split audio: ${error}`);
		}
	}

	private async processSegmentFile(filePath: string): Promise<ArrayBuffer> {
		const buffer = await fs.readFile(filePath);
		return buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength);
	}

	private adjustSegmentTimestamps(segments: TextSegment[], offsetSeconds: number): TextSegment[] {
		return segments.map(segment => ({
			...segment,
			startSeconds: segment.startSeconds + offsetSeconds,
			endSeconds: segment.endSeconds + offsetSeconds
		}));
	}

	async transcribe(audio: ArrayBuffer): Promise<TextSegment[]> {
		const segments = await this.splitAudioIntoSegments(audio);
		
		try {
			const transcriptionPromises = segments.map(async (segment) => {
				const segmentAudio = await this.processSegmentFile(segment.filePath);
				const transcription = await this.transcribeSingleSegment(segmentAudio);
				return this.adjustSegmentTimestamps(transcription, segment.offsetSeconds);
			});

			const results = await Promise.all(transcriptionPromises);
			
			await Promise.all(segments.map(segment => 
				fs.unlink(segment.filePath).catch(() => {})
			));

			return results.flat().sort((a, b) => a.startSeconds - b.startSeconds);
		} catch (error) {
			await Promise.all(segments.map(segment => 
				fs.unlink(segment.filePath).catch(() => {})
			));
			throw error;
		}
	}

}
