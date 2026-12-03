{
  pkgs,
  lib,
  config,
  inputs,
  ...
}:

{
  languages.python = {
    enable = true;
    uv.enable = true;
    venv.enable = true;
  };

  dotenv.enable = true;
}
