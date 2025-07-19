// import { APIGatewayProxyHandler } from "aws-lambda";
import { PodcastDownloader, PodcastDownloaderOpus } from "./podcastDownloader.ts";
import { Transcriber, CloudflareWhisperTranscriber } from "./transcriber.ts";
import { AdvertDetector, OpenAIGPTAdvertDetector } from "./advertDetector.ts";
import { AdvertStripper, FfmpegAdvertStripper, FfmpegAdvertSpeeder } from "./advertStripper.ts";
import { Exporter, R2Exporter } from "./exporter.ts";


export class PodcastProcessor {
	constructor(
		private podcastDownloader: PodcastDownloader,
		private transcriber: Transcriber,
		private advertDetector: AdvertDetector,
		private advertStripper: AdvertStripper,
		private exporter: Exporter,
		private podcastFeedUrl: string,
	) { }

	public async run(): Promise<void> {
		console.log('Downloading latest episode...');
		const {
			audioBuffer,
			// compressedAudioBuffers,
			feedMetadata,
			episodeMetadata
		} = await this.podcastDownloader.downloadLatestEpisode(this.podcastFeedUrl);
		console.log('Podcast downloaded');

		console.log('\nTranscribing podcast...');
		const transcription = await this.transcriber.transcribe(audioBuffer);
		console.log('Podcast transcribed: ', transcription.length, 'length');

		console.log('\nSaving transcription to file...');
		const transcriptionText = transcription
			.map(segment => `[${segment.startSeconds.toFixed(2)}s - ${segment.endSeconds.toFixed(2)}s] ${segment.text}`)
			.join('\n');
		await Deno.writeTextFile('transcription.txt', transcriptionText);
		console.log('Transcription saved to transcription.txt');

		// console.log('\nDetecting advert segments...');
		// const advertSegments = await this.advertDetector.detectAdvertSegments(transcription);
		// console.log('Advert segments detected: ', advertSegments);

		// console.log('\nStripping adverts...');
		// const strippedAudio = await this.advertStripper.stripAdverts(originalAudioBuffer, advertSegments);
		// console.log('Adverts stripped');

		// console.log('\nExporting results...');
		// await this.exporter.export(
		// 	strippedAudio,
		// 	feedMetadata,
		// 	episodeMetadata
		// );
		// console.log('Export completed');
	}
}


async function main(): Promise<Response> {

	const processor = new PodcastProcessor(
		new PodcastDownloaderOpus(),
		new CloudflareWhisperTranscriber(
			Deno.env.get("CLOUDFLARE_ACCOUNT_ID")!,
			Deno.env.get("CLOUDFLARE_API_TOKEN")!
		),
		new OpenAIGPTAdvertDetector(
			Deno.env.get("OPENAI_API_KEY")!,
			Deno.env.get("OPENAI_BASE_URL")!,
		),
		new FfmpegAdvertSpeeder(),
		new R2Exporter(
			Deno.env.get("S3_ENDPOINT")!,
			Deno.env.get("S3_ACCESS_KEY_ID")!,
			Deno.env.get("S3_SECRET_ACCESS_KEY")!,
			Deno.env.get("S3_BUCKET_NAME")!,
			Deno.env.get("S3_PUBLIC_URL")!
		),
		Deno.env.get("PODCAST_URL")!
	);

	await processor.run();
	return new Response(`Success`);
}

main()
