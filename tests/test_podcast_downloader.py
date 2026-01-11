import pytest
import respx
import httpx
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.podcast_downloader import PodcastDownloader
from src.models import FeedMetadata, EpisodeMetadata


def load_fixture(filename):
    fixture_path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
    with open(fixture_path, "r") as f:
        return f.read()


SAMPLE_AUDIO_DATA = b"fake-mp3-audio-data-for-testing"


@pytest.mark.asyncio
class TestPodcastDownloader:
    @pytest.mark.parametrize(
        "fixture_file,expected_feed,expected_episode,audio_url",
        [
            (
                "darknet-diaries.xml",
                FeedMetadata(
                    title="Darknet Diaries",
                    description="""Explore true stories of the dark side of the Internet with host Jack Rhysider as he takes you on a journey through the chilling world of hacking, data breaches, and cyber crime.\n\n¿Hablas español? Escucha en español aquí ➔ <a href="https://darknetdiaries.com/es/">https://darknetdiaries.com/es/</a>""",
                    language="en-us",
                    image_url="https://f.prxu.org/7057/images/68ff605a-20f3-437f-9ba9-2d17316724b1/uploads_2F1562951997273-pdd2keiryql-99f75240ab90a579e25720d85d3057b2_2Fdarknet-diaries-rss.jpg",
                    author="Jack Rhysider (podcast@darknetdiaries.com)",
                    guid="157a72a2d301d759",
                    link="https://darknetdiaries.com",
                ),
                EpisodeMetadata(
                    title="161: mg",
                    guid="prx_7057_4c3a915a-797a-490f-b55e-385512c3ef61",
                    publish_date="Tue, 15 Jul 2025 07:00:00 -0000",
                    description="""<p>In this episode we talk with mg (<a href="https://x.com/_MG_"><strong>https://x.com/</strong><strong><em>MG</em></strong></a>), the brilliant (and notorious) hacker and hardware engineer behind the OMG Cable. A seemingly ordinary USB cable with extraordinary offensive capabilities.</p><p>Learn more about mg at: <a href="https://o.mg.lol/"><strong>o.mg.lol</strong></a></p><h3>Sponsors</h3><p>Support for this show comes from <a href="https://www.threatlocker.com/"><strong>ThreatLocker®</strong></a>. ThreatLocker® is a Zero Trust Endpoint Protection Platform that strengthens your infrastructure from the ground up. With ThreatLocker® Allowlisting and Ringfencing™, you gain a more secure approach to blocking exploits of known and unknown vulnerabilities. ThreatLocker® provides Zero Trust control at the kernel level that enables you to allow everything you need and block everything else, including ransomware! Learn more at <a href="https://www.threatlocker.com/"><strong>www.threatlocker.com</strong></a>.</p><p>Support for this show comes from <a href="https://axonius.com/darknet"><strong>Axonius</strong></a>. Axonius transforms asset intelligence into intelligent action. With the Axonius Asset Cloud, customers preemptively tackle high-risk and hard-to-spot threat exposures, misconfigurations, and overspending. The integrated platform brings together data from every system in an organization’s IT infrastructure to optimize mission-critical risk, performance, and cost measures via actionable intelligence. Covering cyber assets, software, SaaS applications, identities, vulnerabilities, infrastructure, and more, Axonius is the one place to go for Security, IT, and GRC teams to continuously drive actionability across the organization. Bring truth to action with Axonius. Learn more at <a href="https://axonius.com/"><strong>axonius.com</strong></a>.</p>""",
                ),
                "https://www.podtrac.com/pts/redirect.mp3/dovetail.prxu.org/7057/4c3a915a-797a-490f-b55e-385512c3ef61/darknet-diaries-ep161-mg.mp3",
            ),
            (
                "ft-news-briefing.xml",
                FeedMetadata(
                    title="FT News Briefing",
                    description="""A rundown of the most important global business stories you need to know for the coming day, from the newsroom of the Financial Times. Available every weekday morning.<hr /><p style="color: grey; font-size: 0.75em;"> Hosted on Acast. See <a href="https://acast.com/privacy" rel="noopener noreferrer" style="color: grey;" target="_blank">acast.com/privacy</a> for more information.</p>""",
                    language="en",
                    image_url="https://assets.pippa.io/shows/621e1a5bf5df83377cc948b8/1706278122517-493986eb673bb33dd830c424a3f966d7.jpeg",
                    author="Forhecz Topher",
                    guid="157a72a2d301d759",
                    link="https://www.ft.com/news-briefing-podcast",
                ),
                EpisodeMetadata(
                    title="Is Ukraine sliding into authoritarianism?",
                    guid="68798ae881b46e59565e1b82",
                    publish_date="Fri, 18 Jul 2025 04:00:00 GMT",
                    description="""<p>Ukrainian President Volodymyr Zelenskyy is accused of authoritarianism after favoring loyalists in anti-corruption raids, and the Meta board settles a multibillion-dollar lawsuit over failing to prevent data breaches. Plus, FT columnist Ruchir Sharma explains why investors are going all in on Israel.&nbsp;</p><br /><p><strong>Mentioned in this podcast:</strong></p><p><a href="https://on.ft.com/4eRMCJi" rel="noopener noreferrer" target="_blank">Volodymyr Zelenskyy accused of authoritarian slide after anti-corruption raids</a></p><p><a href="https://on.ft.com/3Gymyq6" rel="noopener noreferrer" target="_blank">Meta board settles Delaware case over multibillion-dollar cost of data breaches</a></p><p><a href="https://on.ft.com/3UizNy9" rel="noopener noreferrer" target="_blank">The markets are signalling a clear winner in the Middle East</a></p><p><a href="http://ft.com/festival" rel="noopener noreferrer" target="_blank">FT Weekend Fest</a><strong> </strong>Promo code: FTPodcasts</p><br /><p>Today’s FT News Briefing was produced by Sonja Hutson, Katya Kumkova, and Marc Filippino. Additional help from Kelly Garry, Michael Lello and David da Silva. Our acting co-head of audio is Topher Forhecz. Our intern is Michaela Seah. The show’s theme song is by Metaphor Music.&nbsp;</p><br /><p><a href="https://www.ft.com/content/f4d85950-99d7-46f1-90b7-5099e69ccebb" rel="noopener noreferrer" target="_blank"><strong>Read a transcript of this episode on FT.com</strong></a></p><hr /><p style="color: grey; font-size: 0.75em;"> Hosted on Acast. See <a href="https://acast.com/privacy" rel="noopener noreferrer" style="color: grey;" target="_blank">acast.com/privacy</a> for more information.</p>""",
                ),
                "https://sphinx.acast.com/p/acast/s/ftnewsbriefing/e/68798ae881b46e59565e1b82/media.mp3",
            ),
            (
                "the-daily.xml",
                FeedMetadata(
                    title="The Daily",
                    description="""This is what the news should sound like. The biggest stories of our time, told by the best journalists in the world. Hosted by Michael Barbaro, Rachel Abrams and Natalie Kitroeff. Twenty minutes a day, five days a week, ready by 6 a.m.

Unlock full access to New York Times podcasts and explore everything from politics to pop culture. Subscribe today at nytimes.com/podcasts or on Apple Podcasts and Spotify.

Listen to this podcast in New York Times Audio, our new iOS app for news subscribers. Download now at nytimes.com/audioapp""",
                    language="en",
                    image_url="https://image.simplecastcdn.com/images/7f2f4c05-9c2f-4deb-82b7-b538062bc22d/73549bf1-94b3-40ff-8aeb-b4054848ec1b/3000x3000/the-daily-album-art-original.jpg?aid=rss_feed",
                    author="The New York Times",
                    guid="157a72a2d301d759",
                    link="https://www.nytimes.com/column/the-daily",
                ),
                EpisodeMetadata(
                    title="'The Interview': Sandra Oh Knows What's Great About Middle Age",
                    guid="2932a361-527b-40d1-b8f5-bd045305ed9b",
                    publish_date="Sat, 19 Jul 2025 10:00:00 +0000",
                    description="""The actress discusses discrimination in Hollywood, what she’s learned about herself in her 50s and her iconic role on "Grey\'s Anatomy.”Unlock full access to New York Times podcasts and explore everything\nfrom politics to pop culture. Subscribe today at nytimes.com/podcasts or\non Apple Podcasts and Spotify.""",
                ),
                "https://dts.podtrac.com/redirect.mp3/pdst.fm/e/pfx.vpixl.com/6qj4J/nyt.simplecastaudio.com/03d8b493-87fc-4bd1-931f-8a8e9b945d8a/episodes/e38ab944-4fd6-4fa0-8b25-83a47ff6be58/audio/128/default.mp3?aid=rss_feed&awCollectionId=03d8b493-87fc-4bd1-931f-8a8e9b945d8a&awEpisodeId=e38ab944-4fd6-4fa0-8b25-83a47ff6be58&feed=54nAGcIl",
            ),
            (
                "the-news-agents.xml",
                FeedMetadata(
                    title="The News Agents",
                    description="""Emily Maitlis, Jon Sopel and Lewis Goodall – three of the UK's top journalists – host an award-winning daily news podcast: The News Agents.  \n\nThey're not just here to tell you what\'s happening, but why. Expect\xa0astute analysis and explanation of the day\'s news\xa0– and a healthy dose of scepticism and the ability to laugh at it all when needed.\n\nEpisodes are available every weekday afternoon. You can listen to The News Agents on Alexa, just say "Alexa ask Global Player to play The News Agents"\n\nThe News Agents is a Global Player Original podcast.\n\nFor advertising opportunities on this podcast email: dax@global.com\n\nAnd The News Agents now have merch! Click here to buy yours now: https://store.global.com/collections/the-news-agents""",
                    language="en",
                    image_url="https://artwork.captivate.fm/58f6e4cb-452b-498a-aa9f-f2712f51923b/BwI612Bfc8clOS-joY07s7rz.jpg",
                    author="Global",
                    guid="157a72a2d301d759",
                    link="https://www.global.com/podcasts/the-news-agents/",
                ),
                EpisodeMetadata(
                    title="Q&A: Afghan data leak, Diane Abbott, and the Coldplay couple",
                    guid="e90d9c6f-403a-4772-bbc9-211032953216",
                    publish_date="Fri, 18 Jul 2025 16:00:00 +0100",
                    description="""<p>This Friday, Jon and Lewis answer your questions about the Afghan data leak - what were the legal loopholes? Why hasn’t the Speaker resigned? And is there a situation where you\'d ever disobey a super injunction? </p><p>Later, why is the Labour party at war with Diane Abbott? And is the story of the couple caught having an affair at a Coldplay concert really a public interest story worth our attention?</p><p>The News Agents is brought to you by HSBC UK - <a href="https://www.hsbc.co.uk/" rel="noopener noreferrer" target="_blank">https://www.hsbc.co.uk/</a></p>""",
                ),
                "https://episodes.captivate.fm/episode/e90d9c6f-403a-4772-bbc9-211032953216.mp3?aw_0_1st.episodeid=e90d9c6f-403a-4772-bbc9-211032953216&aw_0_1st.showid=c49390b9-6909-4cd3-a974-e270cf686f27",
            ),
            (
                "the-rest-is-politics.xml",
                FeedMetadata(
                    title="The Rest Is Politics",
                    description="""Alastair Campbell and Rory Stewart break down current affairs in the UK and abroad.

The Rest Is Politics, analyses the latest international news, provides debate on global issues, and reveals secrets from Westminster, whilst bringing back the lost art of disagreeing agreeably. With insider perspectives and expert analysis, The Rest Is Politics is the go-to podcast for anyone seeking intelligent, engaging discussions on British and global politics.

The Rest Is Politics Plus: Become a member for exclusive bonus content, early access to Question Time episodes and live show tickets, ad-free listening for both TRIP and Leading, our exclusive newsletter, discount book prices on titles mentioned on the pod, and our members' chatroom on Discord. Just head to therestispolitics.com to sign up with a free trial today.

For more Goalhanger Podcasts, head to www.goalhanger.com.""",
                    language="en",
                    image_url="https://megaphone.imgix.net/podcasts/ebd5041a-2425-11ee-9505-bbe771b4af3b/image/4217ea0b26c6bdc041942c816637aa13.png?ixlib=rails-4.3.1&max-w=3000&max-h=3000&fit=crop&auto=format,compress",
                    author="Goalhanger",
                    guid="157a72a2d301d759",
                    link="https://shows.acast.com/therestispolitics",
                ),
                EpisodeMetadata(
                    title="How Trump Ditched Ideology",
                    guid="9330057c-6310-11f0-9c70-03df15498f54",
                    publish_date="Thu, 17 Jul 2025 23:00:00 -0000",
                    description="""Does Trump already see himself as America’s king? Have he and Vance swapped ideology for a medieval approach to politics? Will reality finally catch up with the MAGA coalition?



Join Rory and Alastair as they answer questions exclusively from members of The Rest Is Politics Plus.



The Rest Is Politics Plus: Join with a FREE TRIAL at therestispolitics.com, for exclusive bonus content including Rory and Alastair’s first ever miniseries The Real JD Vance, early access to Question Time episodes and live show tickets, ad free listening for both TRIP and Leading, our exclusive newsletter, discount book prices on titles mentioned on the pod, and our members’ chatroom on Discord.



The Rest Is Politics is powered by Fuse Energy. Fuse are giving away FREE TRIP+ membership for all of 2025 to new sign ups 🎉 TRIP+ gets you ad-free listening, discounts, and early access to episodes and pre-sale tickets for live shows! To sign up and for terms and conditions, visit GetFuse.com/Politics ⚡



﻿Get our exclusive NordVPN deal here ➼ nordvpn.com/restispolitics It's risk-free with Nord's 30 day money back guarantee ✅



For more Goalhanger Podcasts, head to www.goalhanger.com



Instagram: @restispolitics

Twitter: @restispolitics

Email: therestispolitics@goalhanger.com



Social Producer: Celine Charles

Video Editor: Josh Smith

Assistant Producer: Evan Green, India Dunkley

Producer: Nicole Maslen, Fiona Douglas

Senior Producer: Dom Johnson

Head of Content: Tom Whiter

Exec Producers: Tony Pastor, Jack Davenport
Learn more about your ad choices. Visit podcastchoices.com/adchoices""",
                ),
                "https://pdst.fm/e/chrt.fm/track/A27C8C/traffic.megaphone.fm/GLT3589719507.mp3?updated=1752834997",
            ),
        ],
    )
    @respx.mock
    async def test_rss_parsing(
        self, fixture_file, expected_feed, expected_episode, audio_url
    ):
        downloader = PodcastDownloader()
        xml_content = load_fixture(fixture_file)

        respx.get("https://example.com/rss").mock(
            return_value=httpx.Response(
                200,
                text=xml_content,
                headers={"content-type": "application/rss+xml"},
            )
        )
        respx.get(audio_url).mock(
            return_value=httpx.Response(200, content=SAMPLE_AUDIO_DATA)
        )

        (
            audio_buffer,
            feed_metadata,
            episode_metadata,
        ) = await downloader.download_latest_episode("https://example.com/rss")

        assert audio_buffer == SAMPLE_AUDIO_DATA

        assert feed_metadata.title == expected_feed.title
        assert feed_metadata.language == expected_feed.language
        assert feed_metadata.image_url == expected_feed.image_url
        assert feed_metadata.author == expected_feed.author
        assert feed_metadata.guid == expected_feed.guid

        assert episode_metadata.title == expected_episode.title
        assert episode_metadata.guid == expected_episode.guid
        assert episode_metadata.publish_date == expected_episode.publish_date

    @pytest.mark.parametrize(
        "fixture_file,expected_feed,expected_episode,audio_url",
        [
            (
                "darknet-diaries.xml",
                FeedMetadata(
                    title="Darknet Diaries",
                    description="""Explore true stories of the dark side of the Internet with host Jack Rhysider as he takes you on a journey through the chilling world of hacking, data breaches, and cyber crime.\n\n¿Hablas español? Escucha en español aquí ➔ <a href="https://darknetdiaries.com/es/">https://darknetdiaries.com/es/</a>""",
                    language="en-us",
                    image_url="https://f.prxu.org/7057/images/68ff605a-20f3-437f-9ba9-2d17316724b1/uploads_2F1562951997273-pdd2keiryql-99f75240ab90a579e25720d85d3057b2_2Fdarknet-diaries-rss.jpg",
                    author="Jack Rhysider (podcast@darknetdiaries.com)",
                    guid="157a72a2d301d759",
                    link="https://darknetdiaries.com",
                ),
                EpisodeMetadata(
                    title="161: mg",
                    guid="prx_7057_4c3a915a-797a-490f-b55e-385512c3ef61",
                    publish_date="Tue, 15 Jul 2025 07:00:00 -0000",
                    description="""<p>In this episode we talk with mg (<a href="https://x.com/_MG_"><strong>https://x.com/</strong><strong><em>MG</em></strong></a>), the brilliant (and notorious) hacker and hardware engineer behind the OMG Cable. A seemingly ordinary USB cable with extraordinary offensive capabilities.</p><p>Learn more about mg at: <a href="https://o.mg.lol/"><strong>o.mg.lol</strong></a></p><h3>Sponsors</h3><p>Support for this show comes from <a href="https://www.threatlocker.com/"><strong>ThreatLocker®</strong></a>. ThreatLocker® is a Zero Trust Endpoint Protection Platform that strengthens your infrastructure from the ground up. With ThreatLocker® Allowlisting and Ringfencing™, you gain a more secure approach to blocking exploits of known and unknown vulnerabilities. ThreatLocker® provides Zero Trust control at the kernel level that enables you to allow everything you need and block everything else, including ransomware! Learn more at <a href="https://www.threatlocker.com/"><strong>www.threatlocker.com</strong></a>.</p><p>Support for this show comes from <a href="https://axonius.com/darknet"><strong>Axonius</strong></a>. Axonius transforms asset intelligence into intelligent action. With the Axonius Asset Cloud, customers preemptively tackle high-risk and hard-to-spot threat exposures, misconfigurations, and overspending. The integrated platform brings together data from every system in an organization's IT infrastructure to optimize mission-critical risk, performance, and cost measures via actionable intelligence. Covering cyber assets, software, SaaS applications, identities, vulnerabilities, infrastructure, and more, Axonius is the one place to go for Security, IT, and GRC teams to continuously drive actionability across the organization. Bring truth to action with Axonius. Learn more at <a href="https://axonius.com/"><strong>axonius.com</strong></a>.</p>""",
                ),
                "https://www.podtrac.com/pts/redirect.mp3/dovetail.prxu.org/7057/4c3a915a-797a-490f-b55e-385512c3ef61/darknet-diaries-ep161-mg.mp3",
            ),
        ],
    )
    @respx.mock
    async def test_get_latest_episode_metadata(
        self, fixture_file, expected_feed, expected_episode, audio_url
    ):
        """Test fetching RSS metadata without downloading audio."""
        downloader = PodcastDownloader()
        xml_content = load_fixture(fixture_file)

        respx.get("https://example.com/rss").mock(
            return_value=httpx.Response(
                200,
                text=xml_content,
                headers={"content-type": "application/rss+xml"},
            )
        )

        (
            feed_metadata,
            episode_metadata,
            returned_audio_url,
        ) = await downloader.get_latest_episode_metadata("https://example.com/rss")

        # Verify metadata extracted correctly
        assert feed_metadata.title == expected_feed.title
        assert feed_metadata.language == expected_feed.language
        assert feed_metadata.image_url == expected_feed.image_url
        assert feed_metadata.author == expected_feed.author
        assert feed_metadata.guid == expected_feed.guid

        assert episode_metadata.title == expected_episode.title
        assert episode_metadata.guid == expected_episode.guid
        assert episode_metadata.publish_date == expected_episode.publish_date

        # Verify audio URL returned
        assert returned_audio_url == audio_url

        # Verify audio was NOT downloaded (only 1 HTTP request to RSS feed)
        assert len(respx.calls) == 1
