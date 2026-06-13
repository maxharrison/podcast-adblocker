{
  description = "Podcast Adblocker — local transcription, ad detection, RSS publishing";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
  };

  outputs = { self, nixpkgs }: {
    # Expose source root so the server flake can reference it as a path.
    # Usage in server flake: inputs.podcast-adblocker (evaluates to store path)
    packages = builtins.mapAttrs
      (_system: _pkgs: { default = self; })
      nixpkgs.legacyPackages;
  };
}
