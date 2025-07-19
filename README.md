# Podcast Adblocker

## Usage (Deno 2)

1. Install [Deno](https://deno.com/manual/getting_started/installation) if you haven't already.

2. Run the main script:

```sh
deno run -A source/main.ts
```

- The `-A` flag grants all permissions (network, env, file system, etc). You can restrict as needed.
- Deno will automatically fetch npm and node dependencies as needed.

## Project Structure

- All code is in the `source/` directory.
- No `package.json` or `tsconfig.json` is needed.

## Environment Variables

- You can use a `.env` file for environment variables. Deno will load it if you use `npm:dotenv` in your code.

## More Info

- See [Deno Manual](https://deno.land/manual) for more details.
