{ pkgs, lib, ... }:

{
  packages = [
    pkgs.just
    pkgs.graphviz
    pkgs.watchexec
    pkgs.bencher-cli
  ]
  ++ lib.optionals pkgs.stdenv.isDarwin (
    [ pkgs.zlib pkgs.xz ]
  );

  languages.python = {
    enable = true;
    uv = {
      enable = true;
      sync.enable = true;
    };
    venv.enable = true;
    version = "3.14";
  };

  languages.rust = {
    channel = "stable";
    enable = true;
    components = [ "rustc" "cargo" "clippy" "rustfmt" "rust-analyzer" ];
  };

}
