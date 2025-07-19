import { S3Client, GetObjectCommand, PutObjectCommand } from 'npm:@aws-sdk/client-s3';
import { StrippedResult } from './advertStripper.ts';
import { FeedMetadata, EpisodeMetadata } from './models.ts';
import { parseBuffer } from 'npm:music-metadata';
import * as xml2js from 'npm:xml2js';


export interface Exporter {
    export(
        result: StrippedResult,
        feedMetadata: FeedMetadata,
        episodeMetadata: EpisodeMetadata
    ): Promise<void>;
}


export class R2Exporter implements Exporter {
    private s3: S3Client;
    private bucketName: string;
    private publicUrl: string;

    constructor(
        s3Endpoint: string,
        accessKeyId: string,
        secretAccessKey: string,
        bucketName: string,
        publicUrl: string
    ) {
        this.bucketName = bucketName;
        this.publicUrl = publicUrl;
        this.s3 = new S3Client({
            region: 'auto',
            endpoint: s3Endpoint,
            credentials: {
                accessKeyId,
                secretAccessKey,
            },
        });
    }

    async export(
        result: StrippedResult,
        feedMetadata: FeedMetadata,
        episodeMetadata: EpisodeMetadata
    ): Promise<void> {
        const { podcast, adverts } = result;

        const episodeFileName = `${feedMetadata.guid}/${episodeMetadata.guid}.mp3`;
        const episodeUrl = `${this.publicUrl}/${episodeFileName}`;

        // Upload main episode audio
        await this.s3.send(new PutObjectCommand({
            Bucket: this.bucketName,
            Key: episodeFileName,
            Body: Buffer.from(podcast),
            ContentType: 'audio/mpeg',
        }));

        // Upload adverts
        for (let i = 0; i < adverts.length; i++) {
            const advertKey = `${feedMetadata.guid}/advert-${i + 1}-${episodeMetadata.guid}.mp3`;
            await this.s3.send(new PutObjectCommand({
                Bucket: this.bucketName,
                Key: advertKey,
                Body: Buffer.from(adverts[i]),
                ContentType: 'audio/mpeg',
            }));
        }

        // Calculate audio metadata
        const episodeDuration = Math.floor((await parseBuffer(Buffer.from(podcast), 'audio/mpeg')).format.duration ?? 0).toString();
        const episodeLengthBytes = podcast.byteLength;
        const episodeCodec = 'audio/mpeg';

        // Load existing feed
        let existingFeed: any;
        const feedKey = `${feedMetadata.guid}/feed.xml`;
        try {
            const feedResponse = await this.s3.send(new GetObjectCommand({
                Bucket: this.bucketName,
                Key: feedKey,
            }));

            const body = await feedResponse.Body?.transformToString();
            existingFeed = await xml2js.parseStringPromise(body || '');
        } catch (e) {
            // If not found, initialize new feed
            existingFeed = {
                rss: {
                    $: {
                        version: '2.0',
                        'xmlns:itunes': 'http://www.itunes.com/dtds/podcast-1.0.dtd',
                        'xmlns:atom': 'http://www.w3.org/2005/Atom',
                        'xmlns:podcast': 'https://podcastindex.org/namespace/1.0',
                    },
                    channel: [{
                        'atom:link': [{
                            $: {
                                href: `${this.publicUrl}/${feedKey}`,
                                rel: 'self',
                                type: 'application/rss+xml',
                            },
                        }],
                        title: [`${feedMetadata.title} - Adblocked`],
                        description: [`${feedMetadata.description}`],
                        link: [feedMetadata.link],
                        language: [feedMetadata.language],
                        'itunes:category': [{ $: { text: feedMetadata.category } }],
                        'itunes:explicit': [feedMetadata.explicit],
                        'itunes:image': [{ $: { href: feedMetadata.imageUrl } }],
                        'podcast:locked': ['true'],
                        'podcast:guid': [`${feedMetadata.guid}-podcast-adblocker`],
                        'itunes:author': [feedMetadata.author],
                        item: [],
                    }],
                },
            };
        }

        const items = existingFeed.rss.channel[0].item || [];
        const existingGuids = new Set(items.map((item: any) => item.guid?.[0]));

        const newGuid = `${episodeMetadata.guid}-podcast-adblocker`;
        if (existingGuids.has(newGuid)) {
            console.log('Episode already exists in feed, skipping update');
            return;
        }

        // Create new episode item
        const newItem = {
            title: [episodeMetadata.title ?? ''],
            enclosure: [{
                $: {
                    length: episodeLengthBytes.toString(),
                    type: episodeCodec,
                    url: episodeUrl,
                },
            }],
            guid: [newGuid],
            link: [episodeMetadata.link ?? ''],
            pubDate: [episodeMetadata.publishDate ?? new Date().toUTCString()],
            description: [episodeMetadata.description ?? ''],
            'itunes:duration': [episodeDuration],
            'itunes:image': [{ $: { href: episodeMetadata.imageUrl ?? '' } }],
            'itunes:explicit': [episodeMetadata.explicit ?? 'no'],
            'podcast:transcript': [episodeMetadata.transcript ?? ''],
        };        

        existingFeed.rss.channel[0].item.unshift(newItem); // Insert at top

        // Convert back to XML
        const builder = new xml2js.Builder({ cdata: true });
        const updatedRssXml = builder.buildObject(existingFeed);

        // Upload updated RSS
        await this.s3.send(new PutObjectCommand({
            Bucket: this.bucketName,
            Key: feedKey,
            Body: updatedRssXml,
            ContentType: 'application/rss+xml',
        }));

        console.log('Updated RSS feed uploaded.');
    }
}
