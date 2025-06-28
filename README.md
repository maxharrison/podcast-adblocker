# podcast-adblocker

This is a podcast adblocker, that uses various AI tools to remove adverts from podcast feeds and then publish the new feeds for consumption on podcast apps. This is not meant to be offered as a service, and I am doing this as a tool for myself, but mostly as a pretty small fun project I am play around with new tools and languages.

A lot of the inital code is kind of crap and error prone - most of it is written by LLMs. I am just trying to get a working version running and then I will go in and add tests, and refactor mostly manually to a point where I like it.

Todos:

- Rewrite in Go, maybe as command line tool that the container runs as a cron job?
- Add tests for each module
- Parallelise the transcription calls so its quick, and make the chunks duration configurable
- Improve the prompt
    - Add context to the podcast series into the prompt
    - Tell the LLM there might be transcription errors and to use judgement
    - Describe common types of adverts or promos to cut out
- Dont think we actually need to transcribe it to opus, do some testing with just shorter chunk durations to speed up transcription time with parallelisation
- Make (maybe) commands for running and builidng the image and running tests etc
- Linting
- Github actions for CI
- Speed up GH actions, and docker builds
